"""la testa tra due viste approvate: parti portate dal giro, pelle continuata, specchio"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import turnhead  # noqa: E402

SKIN, NOSE, EAR = (240, 200, 170), (200, 40, 40), (40, 60, 200)
box = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]  # noqa: E731


class TurnHead(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        for name, parts in {"front": [((90, 90, 110, 120), NOSE)], "side": [((140, 90, 160, 120), NOSE), ((90, 80, 110, 120), EAR)], "back": []}.items():
            im = Image.new("RGBA", (200, 200))
            d = ImageDraw.Draw(im)
            d.ellipse((50, 30, 150, 170), fill=SKIN)
            for b, c in parts:
                d.rectangle(b, fill=c)
            im.save(os.path.join(self.d, name + ".png"))
        flat = [[60, 60, 100], [140, 60, 100], [100, 160, 100], [100, 40, 100]]
        nose = [[90, 90, 150], [110, 90, 150], [100, 120, 150], [100, 90, 150]]
        self.spec = {"axis": 100, "depth": 100, "drawings": {k: k + ".png" for k in ("front", "side", "back")},
                     "shapes": {"all": box(0, 0, 200, 200), "nose": box(85, 85, 115, 125), "ear": box(85, 75, 115, 125)},
                     "clean": {"bare": {"from": "front", "remove": ["nose"]}},
                     "views": {"turned": {"angle": 30, "layers": [{"from": "bare", "shape": "all", "points": flat}, {"from": "front", "shape": "nose", "points": nose}]},
                               "other": {"mirror": "turned"}}}

    def tearDown(self):
        self.tmp.cleanup()

    def run_it(self, spec, only=None):
        f = os.path.join(self.d, "spec.json")
        with open(f, "w", encoding="utf-8") as o:
            json.dump(spec, o)
        r = turnhead.turn(f, os.path.join(self.d, "out"), only)
        return {n: np.asarray(Image.open(os.path.join(self.d, "out", n + ".png"))).astype(int) for n in r["views"]}

    def where(self, a, colour):
        y, x = np.nonzero((np.abs(a[..., :3] - colour).max(2) < 30) & (a[..., 3] > 200))
        return x.mean(), y.mean(), np.ptp(x)

    def test_a_nose_goes_where_the_turn_puts_it(self):
        r = self.run_it(self.spec)
        x, y, wide = self.where(r["turned"], NOSE)
        self.assertLess(abs(x - 125), 1.5)                                                 # 50 ahead of the axis, by the sine of 30
        self.assertLess(abs(y - 105), 1.5)
        self.assertLess(abs(wide - 17.3), 2.5)                                             # its width by the cosine
        self.assertLess(np.abs(r["turned"][105, 95, :3] - SKIN).max(), 6)                  # one nose only
        self.assertTrue((r["other"] == r["turned"][:, ::-1]).all())
        self.assertTrue(os.path.exists(os.path.join(self.d, "out", "sheet.png")))

    def test_the_side_and_the_back_drawing_follow_the_same_turn(self):
        ear = {"from": "side", "shape": "ear", "points": [[90, 80, 60], [110, 80, 60], [100, 120, 60]]}      # on the far left of the front, at the depth of the axis
        v = {"ear": {"angle": 60, "layers": [ear]}, "back": {"angle": 180, "layers": [{"from": "back", "shape": "all", "points": [[60, 60, 100], [140, 60, 100], [100, 160, 100]]}]}}
        r = self.run_it({**self.spec, "views": v})
        self.assertLess(abs(self.where(r["ear"], EAR)[0] - 80), 1.5)
        x, _, wide = self.where(r["back"], SKIN)
        self.assertLess(abs(x - 100), 1.5)
        self.assertLess(abs(wide - 100), 3)                                                # seen from behind it is the drawing itself

    def test_lines_and_fills(self):
        v = {"v": {"angle": 30, "layers": [{"fill": box(20, 20, 80, 80), "colour": [10, 200, 10]}, {"line": [[20, 50], [50, 50], [80, 50]], "width": 6}]}}
        a = self.run_it({**self.spec, "views": v})["v"]
        self.assertLess(a[50, 50, :3].max(), 20)
        self.assertEqual(a[35, 50, :3].tolist(), [10, 200, 10])
        self.assertEqual(a[150, 150, 3], 0)

    def test_specs_that_cannot_work(self):
        layer = self.spec["views"]["turned"]["layers"][1]
        for change, word in (({"points": [[90, 90, 150], [100, 90, 150], [110, 90, 150]]}, "non in fila"), ({"shape": "chin"}, "chin"), ({"from": "top"}, "top"), ({"points": [[1, 2]]}, "nose")):
            with self.assertRaisesRegex(ValueError, word):
                self.run_it({**self.spec, "views": {"v": {"angle": 30, "layers": [{**layer, **change}]}}})
        with self.assertRaisesRegex(ValueError, "sconosciute: up"):
            self.run_it(self.spec, ["up"])


class Glance(unittest.TestCase):
    def test_occhiata(self):
        with tempfile.TemporaryDirectory() as d:
            for n in range(4):
                im = Image.new("RGBA", (200, 400), (0, 0, 0, 0))
                p = ImageDraw.Draw(im)
                p.ellipse((60, 20, 140, 120), fill=(230, 140, 90, 255))
                p.rectangle((88, 110, 112, 160), fill=(230, 140, 90, 255))
                p.rectangle((50, 150, 150, 390), fill=(40, 60, 120, 255))
                p.rectangle((97, 60, 103, 70), fill=(0, 0, 0, 255))                        # the nose
                im.save(os.path.join(d, f"{n:02d}.png"))

            def nose(n):
                a = np.asarray(Image.open(os.path.join(d, f"{n:02d}.png")))
                return np.nonzero(a[65, 62:138, 0] < 120)[0].mean() + 62, a
            for _ in range(2):                                                             # the second run starts from the straight head again
                r = turnhead.glance(d, 100)
                self.assertEqual(r["frames"], 4)
                (x0, a), (x1, _), (x2, b) = nose(0), nose(1), nose(2)
                self.assertAlmostEqual(x1, 100, delta=.6)
                self.assertAlmostEqual(x0 - 100, 100 - x2, delta=.6)
                self.assertTrue(5 < abs(x0 - 100) < 11)
            self.assertTrue((a[160:] == b[160:]).all())                                    # the body does not know
            with self.assertRaises(ValueError):
                turnhead.glance(d, 100, 40)


if __name__ == "__main__":
    unittest.main()
