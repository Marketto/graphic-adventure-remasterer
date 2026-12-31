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


    def _walk(self):
        """la stessa figura in un solo disegno, con le maschere di gfx walk"""
        whole = Image.new("RGBA", (W, H))
        for n in ("sinistra.png", "destra.png", "busto.png", "testa.png"):
            whole.alpha_composite(Image.open(os.path.join(self.dir, n)))
        whole.save(os.path.join(self.dir, "intera.png"))
        leg = lambda x: {"mask": [[x - 4, 388], [x + 50, 388], [x + 50, 574], [x - 4, 574]], "joints": [[x + 23, 390], [x + 23, 480], [x + 23, 580]],  # noqa: E731
                         "shoe": [[x - 6, 574], [x + 52, 574], [x + 52, 612], [x - 6, 612]]}
        w = {"motion": {"legs": [[25, 3, 9], [15, 4, 6], [3, -4, 0], [-10, -24, -22], [2, -54, -52], [20, -22, -12]]},
             "views": {"front": {"image": "intera.png", "facing": "front", "height": 570, "axis": 240, "neck": 165, "chest": 240, "waist": 320, "crotch": 392, "ground": 610,
                                 "half_width": 60, "leg_left": leg(188), "leg_right": leg(246)}, "left": {"mirror": "right"}}}
        p = os.path.join(self.dir, "passo.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(w, f)
        return p

    def test_dalla_scheda_di_gfx_walk(self):
        p, o = self._walk(), os.path.join(self.dir, "da-walk.json")
        r = solid.from_walk(p, "front", o)
        self.assertEqual(set(r["parts"]), {"body", "head", "leg_left", "leg_right"})
        flats = [m["flat"] for m in r["materials"].values()]
        for c in (SKIN, CLOTH):
            self.assertLess(min(np.abs(np.array(f) - c).max() for f in flats), 14, flats)
        s = solid.Solid(o)
        a = np.asarray(s.draw(.25))
        self.assertGreater((a[..., 3] > 200).sum(), .8 * (np.asarray(Image.open(os.path.join(self.dir, "intera.png")))[..., 3] > 200).sum())
        B, lift = s.pose(0.)
        self.assertGreater(B["foot_l"][2][2], B["foot_r"][2][2] + 20)                                      # davanti c'e' la gamba sinistra
        with self.assertRaisesRegex(ValueError, "specchi"):
            solid.from_walk(p, "left", o)

    def test_dal_lavoro_ai_fotogrammi_finiti(self):
        """un modello finto: colori sbagliati, ombre a caso, una firma; i disegni tornano sulla guida con i colori del gioco"""
        guides, work = os.path.join(self.dir, "guide"), os.path.join(self.dir, "lavoro", "job.json")
        solid.guide(self.path, guides)
        os.makedirs(os.path.dirname(work), exist_ok=True)
        r = solid.job(self.path, guides, work, "a small blue man", notes={3: "only one shoe visible"})
        self.assertEqual(r["ground"], "white")
        with open(work, encoding="utf-8") as f:
            j = json.load(f)
        self.assertEqual(len({tuple(x["size"]) for x in j["images"]}), 1)
        self.assertEqual(sum("only one shoe" in x["prompt"] for x in j["images"]), 1)
        rng = np.random.default_rng(1)
        os.makedirs(os.path.join(os.path.dirname(work), "raw"), exist_ok=True)
        for x in j["images"]:
            a = np.asarray(Image.open(os.path.join(os.path.dirname(work), x["refs"][0]))).astype(float)
            on = np.abs(a - 255).max(2) > 20
            a[on] = (a[on] * (1.04, 1.12, 1.2)).clip(0, 250)
            Y, X = np.mgrid[:a.shape[0], :a.shape[1]]
            a[(np.hypot(X - rng.integers(100, 300), Y - rng.integers(300, 800)) < 90) & on] *= .8
            a[1000:1010, 10:60] = 30
            Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(os.path.join(os.path.dirname(work), x["out"]))
        r = solid.finish(self.path, work, os.path.join(self.dir, "fine"))
        self.assertTrue(r["ok"], r)
        self.assertLess(r["jump"][1], r["jump"][0])
        a = np.asarray(Image.open(os.path.join(r["out"], "05.png"))).astype(int)
        full = a[a[..., 3] > 250][:, :3]
        for c in (SKIN, CLOTH):
            self.assertGreater((np.abs(full - c).max(1) < 12).sum(), 300, c)
        lab, n = solid.ndi.label(a[..., 3] > 12)
        self.assertEqual(n, 1)

    def test_il_fondo_non_e_bianco_per_chi_veste_di_bianco(self):
        self.assertEqual(solid._ground({"a": {"flat": (60, 90, 150), "shade": (30, 50, 90)}}), "white")
        self.assertNotEqual(solid._ground({"a": {"flat": (252, 252, 252), "shade": (190, 190, 200)}}), "white")

    def test_la_posa_ferma_sta_in_piedi_su_tutti_e_due(self):
        for base in (self.path, None):
            if base is None:                                                                               # anche con il passo di gfx walk
                base = os.path.join(self.dir, "da-walk-fermo.json")
                solid.from_walk(self._walk(), "front", base)
            with open(base, encoding="utf-8") as f:
                spec = json.load(f)
            p = os.path.join(self.dir, "fermo.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({**spec, "still": True, "frames": 1}, f)
            s = solid.Solid(p)
            B, lift = s.pose(0.)
            feet = [float((B[f"foot_{k}"][0] @ (s._soles[k].mean(0) - B[f"foot_{k}"][1]) + B[f"foot_{k}"][2])[1]) + lift for k in "lr"]
            self.assertLess(abs(feet[0] - feet[1]), 8)
            self.assertEqual(solid.guide(p, os.path.join(self.dir, "ferma"))["frames"], 1)

    def test_la_spalla_si_fonde_col_petto(self):
        """attorno all'articolazione niente linea tra i due pezzi; il contorno della figura resta"""
        p = os.path.join(self.dir, "fusa.json")
        lines = []
        parts = [{**q, "z": 40} if q["name"] == "gamba s" else q for q in self.spec["parts"]]               # un arto appoggiato sopra, con la sua cima tonda
        for merge in ([], [{"bone": "thigh_l", "radius": 44}]):
            with open(p, "w", encoding="utf-8") as f:
                json.dump({**self.spec, "parts": parts, "merge": merge}, f)
            s = solid.Solid(p)
            k = s.look(0.)
            a = np.asarray(s.draw(0.)).astype(int)
            lines.append((s, k, a))
        s, k, a = lines[1]
        x, y, near = k["joints"][0]
        Y, X = np.mgrid[:H, :W]
        inside = (np.hypot(X - x, Y - y) < near - 3) & (solid.ndi.distance_transform_edt(k["body"]) > 7)
        dark = lambda q: ((q[..., :3].max(2) < 45) & inside).sum()  # noqa: E731
        self.assertGreater(dark(lines[0][2]), 20)
        self.assertLess(dark(a), .3 * dark(lines[0][2]))
        rim = k["body"] & ~solid.ndi.binary_erosion(k["body"], iterations=2)
        self.assertLess(np.median(a[..., :3].max(2)[rim]), 90)

    def test_due_blu_e_un_bianco_restano_distinti(self):
        mats = {"scuro": {"flat": (60, 69, 87), "shade": (38, 45, 60)}, "chiaro": {"flat": (72, 158, 199), "shade": (48, 112, 150)},
                "bianco": {"flat": (252, 252, 252), "shade": (186, 190, 206)}, "grigio": {"flat": (150, 150, 152), "shade": (112, 114, 120)}}
        im = np.zeros((40, 160, 3))
        for i, m in enumerate(mats.values()):
            im[:, i * 40:i * 40 + 40] = m["flat"]
        _, what, _ = solid.flatten(im, np.ones((40, 160), bool), mats)
        self.assertEqual([int(np.median(what[:, i * 40 + 5:i * 40 + 35])) for i in range(4)], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
