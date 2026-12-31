"""corpo in 3D sotto al disegno: guida, ombre continue, volto"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import solid  # noqa: E402

SKIN, SKIN2, CLOTH, CLOTH2, SHOE = (236, 148, 112), (204, 98, 84), (60, 100, 190), (32, 58, 120), (66, 60, 88)
W, H = 480, 640


def drawing(folder):
    """un omino di quattro pezzi, con la stessa tela"""
    def sheet(name, draw):
        im = Image.new("RGBA", (W, H))
        draw(ImageDraw.Draw(im))
        im.save(os.path.join(folder, name))
    sheet("busto.png", lambda d: (d.rounded_rectangle((180, 160, 300, 390), 30, fill=CLOTH), d.line((200, 300, 280, 310), fill=(10, 8, 10), width=5)))
    sheet("testa.png", lambda d: (d.ellipse((200, 40, 280, 160), fill=SKIN), d.rectangle((225, 140, 255, 180), fill=SKIN), d.ellipse((215, 85, 230, 95), fill=(20, 20, 20)),
                                  d.ellipse((250, 85, 265, 95), fill=(20, 20, 20)), d.line((228, 130, 252, 130), fill=(150, 20, 30), width=4)))
    for n, x in (("sinistra.png", 188), ("destra.png", 246)):
        sheet(n, lambda d, x=x: (d.rounded_rectangle((x, 350, x + 46, 590), 16, fill=SKIN), d.ellipse((x - 2, 575, x + 48, 610), fill=SHOE)))
    leg = lambda k: [[f"thigh_{k}"], [f"shin_{k}", 480, 30], [f"foot_{k}", 575, 20]]  # noqa: E731
    spec = {"size": [W, H], "floor": 610, "view": "front", "frames": 24,
            "materials": {"skin": {"flat": SKIN, "shade": SKIN2}, "cloth": {"flat": CLOTH, "shade": CLOTH2, "folds": True}, "shoe": {"flat": SHOE, "shade": (36, 34, 54)}},
            "bones": {"pelvis": [240, 360], "chest": [240, 260], "head": [240, 160], "thigh_l": [211, 380], "shin_l": [211, 480], "foot_l": [211, 580],
                      "thigh_r": [269, 380], "shin_r": [269, 480], "foot_r": [269, 580]},
            "parts": [{"name": "busto", "image": "busto.png", "chain": [["chest"], ["pelvis", 310, 80]], "hem": {"from": 350, "to": 390}},
                      {"name": "gamba s", "image": "sinistra.png", "chain": leg("l")}, {"name": "gamba d", "image": "destra.png", "chain": leg("r")},
                      {"name": "testa", "image": "testa.png", "chain": [["head"]], "z": 10, "raw": True}],
            "face": {"image": "testa.png", "region": [[212, 75], [268, 75], [262, 140], [218, 140]], "eyes": [[222, 90], [257, 90]]}}
    path = os.path.join(folder, "corpo.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec, f)
    return path, spec


class Solido(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = cls.tmp.name
        cls.path, cls.spec = drawing(cls.dir)
        cls.body = solid.Solid(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_il_piede_in_appoggio_resta_a_terra(self):
        for i in range(24):
            B, lift = self.body.pose(i / 24)
            low = max(float((B[f"foot_{k}"][0] @ (p - B[f"foot_{k}"][1]) + B[f"foot_{k}"][2])[1]) for k in "lr" for p in self.body._soles[k]) + lift
            self.assertLess(abs(low - 610), 6, i)

    def test_il_ciclo_si_chiude(self):
        a, b = self.body.pose(0.), self.body.pose(1.)
        for k in a[0]:
            self.assertLess(np.abs(a[0][k][2] - b[0][k][2]).max(), 1e-6)
        self.assertAlmostEqual(a[1], b[1])

    def test_la_guida_ha_i_colori_dei_materiali_e_due_toni(self):
        a = np.asarray(self.body.draw(.2)).astype(int)
        full = a[a[..., 3] > 250][:, :3]
        for c in (SKIN, CLOTH):
            self.assertGreater((np.abs(full - c).max(1) < 8).sum(), 400)
        self.assertGreater((np.abs(full - CLOTH2).max(1) < 8).sum(), 100)

    def _drawn(self, name):
        """disegni finti: stessa forma, ogni volta un'ombra a caso, piu' una firma staccata"""
        out, rng = os.path.join(self.dir, name), np.random.default_rng(3)
        os.makedirs(out, exist_ok=True)
        for i in range(24):
            if os.path.exists(os.path.join(out, f"{i:02d}.png")):
                continue
            k = self.body.look(i / 24)
            c = self.body.carry(k, "colour")
            y, x = rng.integers(180, 560), rng.integers(180, 300)
            Y, X = np.mgrid[:H, :W]
            dark = (np.hypot(X - x, Y - y) < 60) & (k["ids"] != 4)
            c[dark] *= .78
            a = np.dstack([c, k["body"] * 255.])
            a[20:30, 20:60] = (20, 20, 20, 255)
            Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(os.path.join(out, f"{i:02d}.png"))
        return out

    def test_le_ombre_non_saltano_piu(self):
        a, b = self._drawn("grezzi"), os.path.join(self.dir, "ombre")
        r = solid.shade(self.path, a, b)
        self.assertTrue(r["ok"], r)
        self.assertLess(solid.steady(b)["jump"], solid.steady(a)["jump"] * .7)
        self.assertEqual(np.asarray(Image.open(os.path.join(b, "00.png")))[25, 40, 3], 0)                 # la firma e' sparita

    def test_il_volto_segue_la_testa(self):
        a, b = self._drawn("grezzi"), os.path.join(self.dir, "volto")
        r = solid.face(self.path, a, b)
        self.assertTrue(r["ok"], r)
        for i in (0, 6, 12, 18):
            c = np.asarray(Image.open(os.path.join(b, f"{i:02d}.png"))).astype(int)
            eyes = np.argwhere((c[60:130, 180:300, :3].max(2) < 70) & (c[60:130, 180:300, 3] > 200))
            self.assertGreater(len(eyes), 60, i)

    def test_errori_chiari(self):
        for change, word in (({"view": "sopra"}, "view"), ({"bones": {"pelvis": [1, 1]}}, "chest"), ({"move": {"salto": 1}}, "move")):
            p = os.path.join(self.dir, "x.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({**self.spec, **change}, f)
            with self.assertRaisesRegex(ValueError, word):
                solid.Solid(p)

    def test_di_lato_le_gambe_vanno_nel_piano(self):
        p = os.path.join(self.dir, "lato.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump({**self.spec, "view": "side", "far": {"thigh_r": [250, 380, -20]}}, f)
        s = solid.Solid(p)
        B = s.pose(0.)[0]
        self.assertGreater(B["foot_l"][2][0], B["foot_r"][2][0] + 40)                                      # la vicina e' avanti
        self.assertLess(abs(B["foot_l"][2][2] - B["thigh_l"][2][2]), 1e-6)


if __name__ == "__main__":
    unittest.main()
