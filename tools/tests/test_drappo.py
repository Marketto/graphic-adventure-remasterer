"""pochi disegni stesi sul modello: scelta delle pose, controllo, montaggio, testa; e il ciclo di una camminata vera"""
import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import drape, klein, mocap  # noqa: E402

W, H, PIECES = 160, 272, ["coat", "hand_l", "hand_r", "skull"]
RED, SKIN = np.array((190, 60, 50)), np.array((240, 200, 170))
LO, HI = np.array((-50., -100, 0)), np.array((50., 100, 260))


def passes(folder, view, frame, swing):
    """a coat, a head and two hands on rods that swing: the hands show a palm or a back of their own (rest x)"""
    piece, rest = np.zeros((2 * H, 2 * W), np.uint8), np.zeros((2 * H, 2 * W, 3))
    y, x = np.mgrid[:2 * H, :2 * W] / 2.
    left, up = W / 2 - x, H - 8 - y                                                       # seen from behind: the left is on the left
    for n, (z, r) in {1: ((np.abs(left) < 26) & (up > 60) & (up < 180), (left, up)), 4: ((left ** 2 + (up - 212) ** 2) < 28 ** 2, (left, up))}.items():
        piece[z] = n
        rest[z] = np.stack([np.full(z.sum(), 20.), r[0][z], r[1][z]], 1)
    for n, s in ((2, 1), (3, -1)):
        a = math.radians(swing * s)
        cx, cy = s * (44 + 14 * math.sin(a)), 100 + 20 * math.cos(a)
        u, v = (left - cx) * math.cos(a) + (up - cy) * math.sin(a), -(left - cx) * math.sin(a) + (up - cy) * math.cos(a)
        z = (u / 12) ** 2 + (v / 18) ** 2 < 1
        piece[z] = n
        rest[z] = np.stack([np.full(z.sum(), 10.), s * 60 + u[z], 100 + v[z]], 1)
    seen = piece > 0
    normal = np.zeros((*piece.shape, 3), np.int8)
    normal[seen] = (20, 60, 100)
    np.savez(os.path.join(folder, f"{view}-{frame:02d}.npz"), piece=piece, rest=np.round((rest - LO) / (HI - LO) * 65535 * seen[..., None]).astype(np.uint16), lo=LO, hi=HI, normal=normal,
             depth=np.where(seen, 100., 0).astype(np.float32), pieces=np.array(PIECES))


class Drappo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = cls.tmp.name
        for n in ("passes", "drawings"):
            os.makedirs(os.path.join(cls.d, n))
        for i, a in enumerate((0, 25, 12, 0, -25, -12)):
            passes(os.path.join(cls.d, "passes"), "back", i, a)
        cls.spec = {"passes": "passes", "drawings": "drawings", "frames": 6, "views": {"back": {"mirror": True}},
                    "cloths": {"red": {"flat": RED.tolist(), "shade": (RED // 2).tolist()}, "skin": {"flat": SKIN.tolist(), "shade": (SKIN * .8).tolist(), "ink": True}},
                    "parts": [{"name": "coat", "pieces": ["coat"], "cloth": "red"}, {"name": "hand_l", "pieces": ["hand_l"], "cloth": "skin"}, {"name": "hand_r", "pieces": ["hand_r"], "cloth": "skin"},
                              {"name": "head", "pieces": ["skull"], "head": True}]}
        cls.path = os.path.join(cls.d, "drape.json")
        cls.write(cls.spec)
        drape.guide(cls.path, os.path.join(cls.d, "guide"), workers=2)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    @classmethod
    def write(cls, spec):
        with open(cls.path, "w", encoding="utf-8") as f:
            json.dump(spec, f)

    def draw(self, frame, change=None):
        a = np.asarray(Image.open(os.path.join(self.d, "guide", f"back-{frame:02d}.png"))).astype(np.float32)
        q = drape.Drape(self.path).pose("back", frame)
        z = q["part"] == 1
        a[z & (np.abs(q["rest"][..., 2] - 120) < 4)] = (20, 10, 10)                         # a fold across the coat, drawn by hand
        a[(q["part"] == 1) & (a.mean(2) > 60)] *= .8                                       # and the model has its own idea of red
        if change:
            change(a, q)
        Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(os.path.join(self.d, "drawings", f"back-{frame:02d}-s1.png"))

    def setUp(self):
        for f in os.listdir(os.path.join(self.d, "drawings")):
            os.remove(os.path.join(self.d, "drawings", f))

    def test_one_drawing_is_enough_when_nothing_hides(self):
        r = drape.plan(self.path, workers=2)
        self.assertEqual(len(r["views"]["back"]["draw"]), 1)
        self.assertGreater(r["views"]["back"]["covers"][0], .8)
        first = r["views"]["back"]["draw"][0]
        self.assertNotIn(first, drape.plan(self.path, workers=2, avoid=[f"back:{first}"])["views"]["back"]["draw"])
        with self.assertRaisesRegex(ValueError, "nessuna posa"):
            drape.plan(self.path, workers=2, avoid=[f"back:{i}" for i in range(6)])

    def test_the_whole_cycle_from_one_drawing(self):
        self.draw(0)
        out = os.path.join(self.d, "out")
        r = drape.finish(self.path, out, workers=2)
        self.assertEqual(r["frames"], 6)
        for i in (1, 3):
            a, q = np.asarray(Image.open(os.path.join(out, f"back-{i:02d}.png"))).astype(int), drape.Drape(self.path).pose("back", i)
            fold = (q["part"] == 1) & (np.abs(q["rest"][..., 2] - 120) < 2) & (np.abs(q["rest"][..., 1]) < 15)
            self.assertLess(a[fold][:, :3].mean(), 60)                                     # the fold came along
            plain = (q["part"] == 1) & (np.abs(q["rest"][..., 2] - 150) < 8) & (np.abs(q["rest"][..., 1]) < 15)
            self.assertLess(np.abs(a[plain][:, :3].mean(0) - RED).max(), 14)               # with the approved red
            self.assertTrue((a[..., 3][q["part"] > 0] > 200).all())
        self.assertTrue(drape.steady(self.path, out, workers=2)["ok"])
        f = os.path.join(out, "back-02.png")
        a = np.asarray(Image.open(f)).copy()
        a[drape.Drape(self.path).pose("back", 2)["part"] == 1, :3] //= 3                    # one frame drawn darker than its neighbours
        Image.fromarray(a).save(f)
        self.assertIn("coat", drape.steady(self.path, out, workers=2)["peaks"].get("back", {}))

    def test_a_lost_hand_is_told_and_not_carried(self):
        def lose(a, q):
            a[q["part"] == 2] = 226
        self.draw(0, lose)
        r = drape.check(self.path, workers=2)
        self.assertIn("hand_l", r["off_the_pose"]["back:0"])
        self.assertNotIn("hand_r", r["off_the_pose"]["back:0"])
        r = drape.finish(self.path, os.path.join(self.d, "lost"), workers=2)
        self.assertEqual(r["order"]["back"]["hand_l"], ["0m"])                             # the other hand, flipped
        self.draw(1)
        self.assertNotIn("back:1", drape.check(self.path, workers=2)["off_the_pose"])

    def test_the_approved_head_follows(self):
        im = Image.new("RGBA", (100, 100))
        im.paste((20, 200, 40, 255), (30, 20, 70, 80))
        im.save(os.path.join(self.d, "head.png"))
        self.write({**self.spec, "head": {"back": {"image": "head.png", "points": [[50, 80], [50, 20]], "rest": [[20, 0, 190], [20, 0, 230]]}}})
        try:
            self.draw(0)
            drape.finish(self.path, os.path.join(self.d, "heads"), ["back:1"], workers=1)
            a = np.asarray(Image.open(os.path.join(self.d, "heads", "back-01.png"))).astype(int)
            green = (a[..., 1] > 150) & (a[..., 0] < 90) & (a[..., 3] > 200)
            y, x = np.nonzero(green)
            self.assertLess(abs(x.mean() - W / 2), 2)
            self.assertLess(abs(np.ptp(y) - 40), 4)                                        # 60 pixels of drawing on 40 of model
            self.assertLess(abs(y.max() - (H - 8 - 190)), 3)
            deep = {"image": "head.png", "points": [[50, 80], [50, 20]], "rest": [[20, 0, 160], [20, 0, 230]]}       # the neck ends inside the coat
            seen = []
            for over in ([], ["coat"]):
                self.write({**self.spec, "head": {"back": {**deep, "over": over}}})
                drape.finish(self.path, os.path.join(self.d, "heads"), ["back:1"], workers=1)
                a = np.asarray(Image.open(os.path.join(self.d, "heads", "back-01.png"))).astype(int)
                seen.append(a[H - 8 - 168, W // 2, :3])
            self.assertGreater(seen[0][1], 150)
            self.assertLess(np.abs(seen[1] - RED).max(), 30)                               # the collar stays in front
        finally:
            self.write(self.spec)

    def test_a_view_in_between_has_no_drawings_of_its_own(self):
        self.draw(0)
        for i in range(6):
            passes(os.path.join(self.d, "passes"), "turn", i, 5)
        views = {"back": {"mirror": True}, "turn": {}}
        try:
            self.write({**self.spec, "views": views})
            with self.assertRaisesRegex(ValueError, "turn"):
                drape.finish(self.path, os.path.join(self.d, "turns"), ["turn:1"], workers=1)
            self.write({**self.spec, "views": {**views, "turn": {"from": ["back"]}}})
            r = drape.finish(self.path, os.path.join(self.d, "turns"), ["turn:1"], workers=1)
            self.assertEqual(r["order"]["turn"]["coat"][0].partition(":")[0], "back")
            a, q = np.asarray(Image.open(os.path.join(self.d, "turns", "turn-01.png"))).astype(int), drape.Drape(self.path).pose("turn", 1)
            fold = (q["part"] == 1) & (np.abs(q["rest"][..., 2] - 120) < 2) & (np.abs(q["rest"][..., 1]) < 15)
            self.assertLess(a[fold][:, :3].mean(), 60)
        finally:
            self.write(self.spec)

    def test_specs_that_cannot_work(self):
        bad = json.loads(json.dumps(self.spec))
        bad["parts"][0]["cloth"] = "silk"
        f = os.path.join(self.d, "bad.json")
        for change, word in ((bad, "silk"), ({**self.spec, "parts": self.spec["parts"][:1] + self.spec["parts"][2:]}, "hand_l")):
            with open(f, "w", encoding="utf-8") as o:
                json.dump(change, o)
            with self.assertRaisesRegex(ValueError, word):
                drape.Drape(f)

    def test_the_job_asks_for_three_pictures_at_most(self):
        pic = os.path.join(self.d, "guide", "back-00.png")
        r = drape.job(self.path, os.path.join(self.d, "guide"), os.path.join(self.d, "work", "job.json"), ["back:0"], {"back": "A sailor seen from behind"}, {"back": pic}, {"back": {"0": pic}})
        self.assertEqual(r["images"], 1)
        x = klein.plan(r["out"])[0]
        self.assertEqual(len(x["refs"]), 3)
        with self.assertRaisesRegex(ValueError, "manca"):
            klein.redraw_card(r["out"], self.d)


def bvh(folder, seconds=4, rate=60):
    """a stick man that walks 1.2 a second along z"""
    head = """HIERARCHY ROOT Hips { OFFSET 0 0 0 CHANNELS 6 Xposition Yposition Zposition Zrotation Yrotation Xrotation
 JOINT RightLeg { OFFSET -1 0 0 CHANNELS 3 Zrotation Yrotation Xrotation JOINT RightFoot { OFFSET 0 -5 0 CHANNELS 3 Zrotation Yrotation Xrotation End Site { OFFSET 0 -1 0 } } } }
MOTION Frames: %d Frame Time: %f """ % (seconds * rate, 1 / rate)
    rows = []
    for i in range(seconds * rate):
        t = i / rate
        rows.append([0, 6 + .1 * math.cos(4 * math.pi * t), 1.2 * t, 0, 0, 0, 0, 0, -25 * math.cos(2 * math.pi * t), 0, 0, 0])
    f = os.path.join(folder, "walk.bvh")
    with open(f, "w", encoding="utf-8") as o:
        o.write(head + "\n".join(" ".join(f"{v:.5f}" for v in r) for r in rows))
    return f


class Camminata(unittest.TestCase):
    def test_the_cycle_closes_and_walks_forward(self):
        with tempfile.TemporaryDirectory() as d:
            c = mocap.cycle(bvh(d), names={"hips": "Hips", "foot": "RightFoot"})
            self.assertAlmostEqual(c["seconds"], 1, delta=.02)
            self.assertAlmostEqual(c["stride"], 1.2, delta=.05)
            r = c["turns"]["RightLeg"]
            steps = np.abs(np.diff(np.concatenate([r, r[:1]]), axis=0)).max((1, 2))
            self.assertLess(steps[-1], 1.5 * steps.max() + 1e-6)
            swing = np.degrees(np.arcsin(-r[:, 0, 2]))
            self.assertAlmostEqual(float(np.ptp(swing)), 50, delta=3)

    def test_not_a_bvh(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "bvh"):
            f = os.path.join(d, "x.bvh")
            open(f, "w").close()
            mocap.read(f)


if __name__ == "__main__":
    unittest.main()
