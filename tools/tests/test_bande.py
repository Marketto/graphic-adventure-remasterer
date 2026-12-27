"""Bands up to 20:9: geometry, perspective, masks, sprites, paid quote (invented pictures)."""
import base64
import io
import os
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import bands, falai, widescreen  # noqa: E402


def test_a_phone_band_holds_the_16_9_one():
    phone = widescreen.geometry(640, 400, 1.2, widescreen.parse_aspect("20:9"))
    assert phone["left"] == 214 and widescreen.geometry(640, 400, 1.2)["left"] == 107
    for bad in ("wide", "9:20", "32:9", "4:0"):
        with pytest.raises(ValueError):
            widescreen.parse_aspect(bad)


def _room(w, h, x_from, x_to, m1, m2, y1=60, y2=140):
    """Wall between two lines, drawn exactly for the columns x_from..x_to (0 = border)."""
    x = np.arange(x_from, x_to)[None]
    y = np.arange(h)[:, None]
    a = np.full((h, x.shape[1], 3), 30, np.uint8)
    a[(y > y1 + m1 * x) & (y < y2 + m2 * x)] = 200
    return a


@pytest.mark.parametrize("m1,m2", [(-0.3, 0.3), (0.1, 0.4), (0.2, 0.2), (0.0, 0.0), (0.2, -0.1)])
@pytest.mark.parametrize("side", ["left", "right"])
def test_lines_go_on_straight(m1, m2, side):
    h, w, n = 200, 120, 60
    true = _room(w, h, -w + 1, n + 1, m1, m2)
    wide = true.copy()
    wide[:, w:] = 0
    mask = np.zeros((h, w + n), bool)
    mask[:, w:] = True
    box = (0, w)
    if side == "left":
        true, wide, mask, box = true[:, ::-1], wide[:, ::-1], mask[:, ::-1], (n, n + w)
    got = bands.recipe_vanish(wide.copy(), mask, box, **{side: {"y1": 60, "m1": m1, "y2": 140, "m2": m2, "sample": 12}})
    band = mask[0]
    wrong = (np.abs(got[:, band].astype(int) - true[:, band]) > 60).any(2).mean()
    assert wrong < 0.02
    assert (got[:, ~band] == wide[:, ~band]).all()


def test_lines_that_cross_in_the_band_are_refused():
    mask = np.zeros((100, 160), bool)
    mask[:, 100:] = True
    with pytest.raises(ValueError, match="incontrano"):
        bands.recipe_vanish(np.zeros((100, 160, 3), np.uint8), mask, (0, 100), right={"y1": 20, "m1": 1, "y2": 80, "m2": -1})


def test_mask_follows_the_water():
    a = np.zeros((100, 300, 3), np.uint8)
    a[:60] = (180, 150, 120)
    a[60:] = (30, 60, 160)
    a[70:90, 20:40] = (180, 150, 120)       # a pier in the left band
    m = np.zeros((100, 200), np.uint8)
    m[60:] = 255
    out, rep = bands.extend_mask(Image.fromarray(a), Image.fromarray(m), 50, 50)
    o = np.asarray(out) > 0
    assert o.shape == (100, 300) and o[80, 5] and o[80, 290] and not o[30, 5] and not o[80, 30]
    assert (o[:, 50:250] == (m > 0)).all() and rep["right"]["masked_in_the_band"] > .3
    with pytest.raises(ValueError):
        bands.extend_mask(Image.fromarray(a), Image.fromarray(m[:, :90]), 50, 50)


def test_cut_and_parked_sprites(tmp_path):
    def spr(name, x0, x1):
        a = np.zeros((20, 30, 4), np.uint8)
        a[5:15, x0:x1] = 255
        Image.fromarray(a).save(tmp_path / f"{name}.png")
    spr("half", 0, 20)
    spr("whole", 5, 25)
    (tmp_path / "d.tsv").write_text("hall\thalf\t0\t0\nhall\twhole\t-10\t0\nhall\twhole\t325\t0\nhall\twhole\t900\t0\n"
                                    "hall\thalf\t100\t0\nhall\thalf\t-60\t0\n")
    r = widescreen.cut_sprites(str(tmp_path / "d.tsv"), str(tmp_path), 320, 54)
    assert [(e["sprite"], e["side"], e["kind"]) for e in r["found"]] == [
        ("half", "left", "cut"), ("half", "left", "parked"), ("whole", "right", "parked")]
    assert r["found"][0]["missing_px"] == 54 and not r["ok"]


def _poster(sizes):
    def post(payload):
        im = Image.open(io.BytesIO(base64.b64decode(payload["image_url"].split(",")[1])))
        sizes.append(im.size)
        b = io.BytesIO()
        Image.new("RGB", im.size, (9, 9, 9)).save(b, "PNG")
        return {"images": [{"url": "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()}]}
    return post


@pytest.mark.parametrize("side,calls", [(36, 1), (214, 2)])
def test_wide_bands_cost_one_image_per_side(side, calls):
    sizes = []
    budget = falai.Budget(4)
    fill = falai.fill_function(budget, poster=_poster(sizes))
    img = np.full((400, 640 + 2 * side, 3), 100, np.uint8)
    mask = np.zeros(img.shape[:2], np.float32)
    mask[:, :side] = mask[:, -side:] = 1
    out = fill(img, mask)
    assert budget.used == len(sizes) == calls
    assert all(w * h <= falai.MAX_PIXELS and w % 32 == h % 32 == 0 for w, h in sizes)
    assert (out[:, :side] == 9).all() and (out[:, -side:] == 9).all()
    if calls == 2:
        assert (out[:, side:-side] == 100).all()
    assert falai.estimate(10, sides=calls)["max_images"] == 20 * calls
