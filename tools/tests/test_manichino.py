"""il manichino completo: un corpo finto con le ossa vere, senza scaricare niente"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import mannequin  # noqa: E402


def bones():
    """nome -> (genitore, inizio, fine); y in su, z in avanti, la sinistra e' x positiva"""
    b = {"root": (None, (0, 9, 0), (0, 9.5, 0))}
    up = [("spine05", 9.5), ("spine04", 10), ("spine03", 11), ("spine02", 12), ("spine01", 13), ("neck01", 13.6), ("neck02", 13.9), ("neck03", 14.2), ("head", 14.5)]
    last = "root"
    for (n, y), (_, y2) in zip(up, up[1:] + [("", 16)]):
        b[n] = (last, (0, y, 0), (0, y2, 0))
        last = n
    for k, s in (("L", 1), ("R", -1)):
        def chain(first, rows):
            p = first
            for n, a, z in rows:
                b[f"{n}.{k}"] = (p, (a[0] * s, *a[1:]), (z[0] * s, *z[1:]))
                p = f"{n}.{k}"
        chain("root", [("pelvis", (0, 9, 0), (.8, 9, 0)), ("upperleg01", (.8, 9, 0), (.8, 7, 0)), ("upperleg02", (.8, 7, 0), (.8, 5, 0)), ("lowerleg01", (.8, 5, 0), (.8, 3, 0)),
                       ("lowerleg02", (.8, 3, 0), (.8, 1, 0)), ("foot", (.8, 1, 0), (.8, .3, 1)), ("toe3-1", (.8, .3, 1), (.8, .3, 1.5))])
        chain("spine01", [("clavicle", (.2, 13.3, 0), (1, 13.3, 0)), ("shoulder01", (1, 13.3, 0), (1.4, 13.2, 0)), ("upperarm01", (1.4, 13.2, 0), (2.4, 12.2, 0)),
                          ("upperarm02", (2.4, 12.2, 0), (3.2, 11.4, 0)), ("lowerarm01", (3.2, 11.4, 0), (4, 10.6, .1)), ("lowerarm02", (4, 10.6, .1), (4.8, 9.8, .2)), ("wrist", (4.8, 9.8, .2), (5.1, 9.5, .2))])
        for n in range(2, 6):
            z = .5 - .15 * (n - 2)
            b[f"finger{n}-1.{k}"] = (f"wrist.{k}", (5.3 * s, 9.3, z), (5.6 * s, 9, z))
    return b


def body(folder):
    """una scatola attorno a ogni osso"""
    lines, faces, joints, rig, weights, n = [], [], {}, {}, {}, 0
    for name, (parent, a, z) in bones().items():
        a, z = np.array(a, float), np.array(z, float)
        d = (z - a) / np.linalg.norm(z - a)
        e = np.cross(d, (0, 0, 1.) if abs(d[2]) < .9 else (0, 1., 0))
        e /= np.linalg.norm(e)
        f, r = np.cross(d, e), .45 if name.startswith(("spine", "root", "pelvis", "head")) else .06 if "finger" in name else .28
        for p in (a, z):
            lines += [p + e * r * i + f * r * j for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
        faces += [[n + x + 1 for x in q] for q in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0))]
        joints[name + "_h"], joints[name + "_t"] = [n, n + 1, n + 2, n + 3], [n + 4, n + 5, n + 6, n + 7]
        rig[name] = {"head": name + "_h", "tail": name + "_t", "parent": parent}
        weights[name] = [[n + i, 1.] for i in range(8)]
        n += 8
    os.makedirs(os.path.join(folder, "targets"))
    with open(os.path.join(folder, "base.obj"), "w") as o:
        o.write("".join("v %f %f %f\n" % tuple(v) for v in lines) + "g body\n" + "".join("f " + " ".join(f"{i}/1" for i in q) + "\n" for q in faces))
    with open(os.path.join(folder, "targets", "alto.target"), "w") as o:
        o.write("# prova\n" + "".join(f"{i} 0 0.1 0\n" for i in joints["head_t"]))
    json.dump({"joints": joints, "bones": rig}, open(os.path.join(folder, "default.mhskel"), "w"))
    json.dump({"weights": weights}, open(os.path.join(folder, "default_weights.mhw"), "w"))


SPEC = {"base": "corpo", "size": [240, 320], "floor": 300, "tall": 270, "centre": 120, "frames": 8, "shape": {"alto": 1}, "skin": [230, 170, 140], "heel": 30,
        "zones": [{"colour": [40, 60, 200], "bones": ["spine"], "from": 0, "to": .8}], "skirt": {"from": .58, "to": .42, "colour": [40, 60, 200]}, "hair": {"colour": [120, 40, 20], "locks": 8}}


class Manichino(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = self.t.name
        body(os.path.join(self.d, "corpo"))
        self.spec = os.path.join(self.d, "s.json")
        json.dump(SPEC, open(self.spec, "w"))
        self.b = mannequin.Body(SPEC, self.d)

    def tearDown(self):
        self.t.cleanup()

    def test_il_ciclo_si_chiude_e_i_piedi_toccano_terra(self):
        a, z = self.b.pose(0)[0], self.b.pose(1)[0]
        self.assertLess(np.abs(a - z).max(), 1e-6)
        for t in np.arange(8) / 8:
            v, spikes = self.b.pose(t)[:2]
            self.assertAlmostEqual(min([v[:, 1].min()] + [q[:, 1].min() for q in spikes]), 0, places=6)

    def test_passo_in_linea_e_posa_ferma_con_la_sua_postura(self):
        apart = lambda b: np.mean([abs(b.pose(t)[3][b.at["foot.L"]][0] - b.pose(t)[3][b.at["foot.R"]][0]) for t in np.arange(8) / 8])  # noqa: E731
        plain = apart(self.b)
        self.b.view = {"walk": {"line": 1}}
        self.assertLess(apart(self.b), plain)
        self.assertLess(np.abs(self.b.pose(0)[0] - self.b.pose(1)[0]).max(), 1e-6)
        self.b.view, self.b.still = {}, True
        down = self.b.pose(0)[3][self.b.at["wrist.L"]]
        self.b.s = dict(SPEC, stand={"posture": {"hips": True}})
        up = self.b.pose(0)[3][self.b.at["wrist.L"]]
        self.assertGreater(up[1], down[1])
        self.b.still = False
        self.assertGreater(np.ptp([self.b.pose(t)[3][self.b.at["wrist.L"]][2] for t in np.arange(8) / 8]), .5)     # camminando il braccio oscilla ancora

    def test_vista_con_la_sua_scheda(self):
        s = dict(SPEC, views={"front": {"yaw": 0, "above": .2, "walk": {"line": 1}}, "side": 55}, stand={"posture": {"hips": True}})
        json.dump(s, open(self.spec, "w"))
        r = mannequin.guide(self.spec, os.path.join(self.d, "g"), only=[0])
        self.assertEqual(r["views"], ["front", "side"])
        for v in ("front", "side"):
            self.assertTrue(os.path.exists(os.path.join(self.d, "g", v, "08.png")))

    def test_gambe_prese_da_mezzo_ciclo_dopo_allo_specchio(self):
        g, d = os.path.join(self.d, "g"), os.path.join(self.d, "d")
        for folder in (g, d):
            os.makedirs(folder)

        def figure(near, wrong=False):
            im = Image.new("RGBA", (240, 320))
            q = ImageDraw.Draw(im)
            q.rectangle((90, 20, 150, 170), fill=(40, 160, 60, 255))
            x = {"left": 100, "right": 125}
            for side, low in (("left", 300 if near == "left" else 270), ("right", 300 if near == "right" else 270)):
                q.rectangle((x[side], 171, x[side] + 15, low), fill=(230, 170, 140, 255))
            if wrong:
                q.rectangle((60, 200, 75, 300), fill=(230, 170, 140, 255))
            return im
        for folder in (g, d):
            figure("left").save(os.path.join(folder, "00.png"))
            figure("right", folder == d).save(os.path.join(folder, "04.png"))
        mannequin.legs(d, g, {"04": "00m"}, cloth=[40, 160, 60])
        o = np.asarray(Image.open(os.path.join(d, "04.png")))[..., 3] > 128
        want = np.asarray(Image.open(os.path.join(g, "04.png")))[..., 3] > 128
        self.assertFalse(o[200:300, 60:76].any())
        self.assertGreater((o & want).sum() / (o | want).sum(), .95)
        self.assertTrue(os.path.exists(os.path.join(d, "first_legs", "04.png")))
        with self.assertRaises(ValueError):
            mannequin.legs(d, g, {"04": "00m"})

    def test_braccia_opposte_alle_gambe_e_mano_in_ritardo(self):
        z = lambda bone, t: (lambda r: r[3][self.b.at[bone]][2])(self.b.pose(t))  # noqa: E731
        self.assertGreater(z("lowerleg01.R", 0), z("lowerleg01.L", 0))
        self.assertGreater(z("wrist.L", 0), z("wrist.R", 0))
        t = np.arange(48) / 48
        arm = [self.b.bend(x)[0][self.b.at["upperarm01.R"]][1, 2] for x in t]
        fore = [self.b.bend(x)[0][self.b.at["lowerarm02.R"]][1, 2] for x in t]
        late = (int(np.argmax(np.abs(np.array(fore) - np.mean(fore)))) - int(np.argmax(np.abs(np.array(arm) - np.mean(arm))))) % 24
        self.assertTrue(0 < late < 12, late)

    def test_mani_vere_destra_e_sinistra(self):
        r = self.b.bend(.3)[0]
        self.b.s = dict(SPEC, walk={"stand": True})
        r = self.b.bend(0)[0]
        a, z = r[self.b.at["finger2-1.L"]], r[self.b.at["finger2-1.R"]]
        flip = np.diag([-1, 1, 1])
        self.assertLess(np.abs(a - flip @ z @ flip).max(), 1e-6)

    def test_guida_gonna_e_forme(self):
        r = mannequin.guide(self.spec, os.path.join(self.d, "g"), only=[0, 2])
        self.assertEqual(r["views"], ["front", "side", "back"])
        a = np.asarray(Image.open(os.path.join(self.d, "g", "side", "02.png")).convert("RGBA")).astype(int)
        self.assertGreater(((a[..., 2] > a[..., 0] * 1.5) & (a[..., 3] > 0)).sum(), 200)
        self.assertGreater(a[..., 3].any(1).nonzero()[0][-1], 290)
        with self.assertRaises(ValueError):
            mannequin.guide(self.spec, os.path.join(self.d, "g"), views=["dall'alto"])

    def test_senza_corpo_lo_dice(self):
        with self.assertRaisesRegex(ValueError, "fetch"):
            mannequin.Body(dict(SPEC, base="altrove"), self.d)


class Disegni(unittest.TestCase):
    def figure(self, folder, shift=0, leg=0):
        os.makedirs(folder, exist_ok=True)
        im = Image.new("RGBA", (300, 400))
        d = ImageDraw.Draw(im)
        d.rectangle((110 + shift, 40, 190 + shift, 220), fill=(40, 160, 60, 255), outline=(0, 0, 0, 255), width=4)
        for x in (112, 158 + leg):
            d.rectangle((x + shift, 220, x + 30 + shift, 380), fill=(250, 220, 200, 255), outline=(0, 0, 0, 255), width=4)
        im.save(os.path.join(folder, "00.png"))

    def test_il_disegno_torna_sul_manichino(self):
        try:
            import cv2  # noqa: F401
        except ImportError:
            self.skipTest("serve opencv")
        with tempfile.TemporaryDirectory() as t:
            self.figure(t + "/g")
            self.figure(t + "/d", 7)
            r = mannequin.pin(t + "/d", t + "/g", t + "/o")
            self.assertGreater(r["overlap_after"], max(.85, r["overlap_before"] + .08))
            self.assertTrue(r["ok"])
            self.figure(t + "/d", 0, 90)
            self.assertEqual(mannequin.pin(t + "/d", t + "/g", t + "/o")["draw_again"], ["00.png"])

    def test_tinte_dell_originale_e_neri_fermi(self):
        with tempfile.TemporaryDirectory() as t:
            self.figure(t + "/d")
            r = mannequin.tint(t + "/d", t + "/o", {"pelle": [[250, 220, 200], [227, 130, 97]], "stoffa": [[40, 160, 60], [48, 130, 32]]})
            a = np.asarray(Image.open(t + "/o/00.png"))
            self.assertEqual(r["not_seen"], [])
            self.assertLess(np.abs(a[300, 127, :3].astype(int) - (227, 130, 97)).max(), 4)
            self.assertLess(np.abs(a[130, 150, :3].astype(int) - (48, 130, 32)).max(), 4)
            self.assertLess(a[130, 111, :3].max(), 30)

    def test_testa_disegnata(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "g"))

            def man(face, x, mode):
                im = Image.new(mode, (200, 300), (0, 0, 0, 0) if mode == "RGBA" else (210, 210, 212))
                p = ImageDraw.Draw(im)
                p.rectangle((x - 30, 70, x + 30, 280), fill=(40, 60, 120))
                p.ellipse((x - 25, 20, x + 25, 80), fill=face)
                return im
            man((230, 130, 90), 100, "RGB").save(os.path.join(d, "still.png"))
            man((90, 200, 90), 120, "RGBA").save(os.path.join(d, "g", "00.png"))
            self.assertTrue(mannequin.head(os.path.join(d, "still.png"), os.path.join(d, "g"), os.path.join(d, "o"), 60)["ok"])
            a = np.asarray(Image.open(os.path.join(d, "o", "00.png")))
            self.assertLess(np.abs(a[45, 120].astype(int) - (230, 130, 90)).max(), 4)      # the drawn head, where the head of the mannequin was
            self.assertLess(np.abs(a[200, 120].astype(int) - (40, 60, 120)).max(), 4)      # the body is still the mannequin
            self.assertEqual(len({tuple(a[5, 5]), tuple(a[295, 5])}), 1)
            mannequin.head(os.path.join(d, "still.png"), os.path.join(d, "g"), os.path.join(d, "o"), 60, [[-30, -5], [30, -5], [30, 40], [-30, 40]])
            b = np.asarray(Image.open(os.path.join(d, "o", "00.png")))
            os.makedirs(os.path.join(d, "heads"))
            man((120, 90, 200), 100, "RGB").save(os.path.join(d, "heads", "00.png"))                                        # one head for each frame
            mannequin.head(os.path.join(d, "heads"), os.path.join(d, "g"), os.path.join(d, "o2"), 60)
            self.assertLess(np.abs(np.asarray(Image.open(os.path.join(d, "o2", "00.png")))[45, 120].astype(int) - (120, 90, 200)).max(), 4)
            self.assertLess(np.abs(b[45, 120].astype(int) - (230, 130, 90)).max(), 4)
            self.assertLess(np.abs(b[75, 95].astype(int) - (40, 60, 120)).max(), 4)        # the shoulder is not brought along

    def test_luce_di_bordo(self):
        with tempfile.TemporaryDirectory() as d:
            for n in "gd":
                os.makedirs(os.path.join(d, n))
                im = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
                p = ImageDraw.Draw(im)
                p.rectangle((60, 20, 140, 100), fill=(230, 140, 90))
                p.rectangle((60, 101, 140, 380), fill=(50, 60, 100))
                if n == "d":
                    p.rectangle((132, 200, 140, 300), fill=(230, 140, 90))                # a light along the sleeve
                im.save(os.path.join(d, n, "00.png"))
            c = {"skin": [[230, 140, 90], [200, 110, 80], [230, 140, 90]], "wool": [[50, 60, 100], [40, 50, 90], [50, 60, 100]]}
            for strict, wanted in (((), (200, 110, 80)), (("skin",), (40, 50, 90))):
                mannequin.tint(os.path.join(d, "d"), os.path.join(d, "o"), c, os.path.join(d, "g"), strict)
                a = np.asarray(Image.open(os.path.join(d, "o", "00.png"))).astype(int)
                self.assertLess(np.abs(a[250, 136, :3] - wanted).max(), 12)
                self.assertLess(np.abs(a[60, 100, :3] - (200, 110, 80)).max(), 12)

    def test_scarpa_grigia(self):
        with tempfile.TemporaryDirectory() as d:
            for n, mode, ground in (("g", "RGBA", (0, 0, 0, 0)), ("d", "RGB", (206, 206, 210))):
                os.makedirs(os.path.join(d, n))
                im = Image.new(mode, (400, 1056), ground)
                p = ImageDraw.Draw(im)
                p.rectangle((170, 60, 230, 980), fill=(230, 150, 110), outline=(10, 10, 12), width=4)
                p.rectangle((170, 980, 300, 1030), fill=(84, 84, 88), outline=(10, 10, 12), width=4)
                if n == "d":
                    p.rectangle((60, 1028, 160, 1034), fill=(12, 12, 14))                          # a shadow on the floor
                im.save(os.path.join(d, n, "00.png"))
            mannequin.cut(os.path.join(d, "d"), os.path.join(d, "g"), os.path.join(d, "o"))
            a = np.asarray(Image.open(os.path.join(d, "o", "00.png")))[..., 3]
            self.assertGreater(a[1020, 280], 250)
            self.assertEqual(a[1031, 90], 0)

if __name__ == "__main__":
    unittest.main()
