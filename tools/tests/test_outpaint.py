"""Scenes that go on beyond their edges: only the new part comes from the model. Pictures made here."""
import json
import os
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import outpaint as o  # noqa: E402

RSTOOL = os.path.join(os.path.dirname(__file__), "..", "rstool.py")


def scene(w, h):
    y, x = np.mgrid[:h, :w]
    a = np.dstack([90 + 60 * np.sin(x / 23), 80 + y * .5, 120 + 40 * np.sin((x + y) / 31)])
    a[::40] = 25
    a[:, ::53] = 25
    return a


def test_the_picture_stays_and_the_rest_takes_its_colours(tmp_path):
    full = scene(640, 300)
    src, painted, out = (str(tmp_path / n) for n in ("s.png", "p.png", "o.png"))
    Image.fromarray(full[:, 80:560].astype(np.uint8)).save(src)
    r = o.canvas(src, str(tmp_path / "c.png"), 80, (320, 160))
    assert r["size"] == (320, 160) and abs(r["to_paint"] - .25) < .01
    assert Image.open(tmp_path / "c.png").getpixel((5, 80)) == o.GREY
    # the model gives the whole scene back, two pixels off and with other colours
    Image.fromarray((np.roll(full, 2, 1) * (.8, 1.1, .9) + (30, 0, 10)).clip(0, 255).astype(np.uint8)).save(painted)
    r = o.merge(src, painted, out, 80)
    got = np.asarray(Image.open(out)).astype(float)
    assert r["shift"] == [-2, 0]
    assert np.abs(got[:, 100:540] - full[:, 100:540]).max() < 2          # untouched
    assert np.abs(got[:, 5:70] - full[:, 5:70]).mean() < 8               # new, in the right colours


def test_the_black_around_a_vignette_is_painted_too(tmp_path):
    a = np.zeros((300, 480, 3), np.uint8)
    a[60:240, 100:380] = scene(280, 180)
    Image.fromarray(a).save(tmp_path / "s.png")
    k = o.area(Image.open(tmp_path / "s.png"), True)
    assert k[150, 240] and not k[20, 240] and not k[150, 40] and k[100, 153]
    q = subprocess.run([sys.executable, RSTOOL, "widescreen", "canvas", "s.png", "--out", "c.png", "--side", "80", "--vignette"], cwd=tmp_path, capture_output=True, text=True)
    assert q.returncode == 0, q.stderr
    assert json.loads(q.stdout)["to_paint"] > .7


def save(a, p):
    Image.fromarray(np.asarray(a).clip(0, 255).astype(np.uint8)).save(p)
    return str(p)


def test_another_scene_is_sent_back_even_in_the_dark(tmp_path):
    full = scene(640, 300) * .35
    src = save(full[:, 80:560], tmp_path / "s.png")
    good = o.merge(src, save(full, tmp_path / "g.png"), str(tmp_path / "o.png"), 80)
    assert not good["try_again"] and good["same_scene"] > .9
    y, x = np.mgrid[:300, :640]
    other = np.dstack([20 + 15 * ((x // 37 + y // 29) % 2)] * 3)
    bad = o.merge(src, save(other, tmp_path / "b.png"), str(tmp_path / "o.png"), 80)
    assert bad["try_again"] and "altra scena" in bad["why"]


def test_shift_is_searched_far_enough_and_never_invented(tmp_path):
    full = scene(960, 300)
    src = save(full[:, 80:880], tmp_path / "s.png")
    r = o.merge(src, save(np.roll(full, 5, 1), tmp_path / "p.png"), str(tmp_path / "o.png"), 80)
    assert r["shift"] == [-5, 0] and not r["try_again"]
    r = o.merge(src, save(np.roll(full, 12, 1), tmp_path / "p.png"), str(tmp_path / "o.png"), 80)
    assert "spostamento oltre il limite" in r["why"]
    flat = np.full((300, 480, 3), 90)
    r = o.merge(save(flat, tmp_path / "f.png"), save(np.full((300, 640, 3), 90), tmp_path / "p.png"), str(tmp_path / "o.png"), 80)
    assert r["shift"] == [0, 0]
    with pytest.raises(ValueError):
        o.merge(save(np.zeros((6, 100, 3)), tmp_path / "t.png"), str(tmp_path / "p.png"), str(tmp_path / "o.png"), 10)


def test_invented_things_are_erased_and_the_reference_is_as_wide(tmp_path):
    full = scene(640, 300)
    full[::40] = full[1]
    src = save(full[:, 80:560], tmp_path / "s.png")
    full[130:160, 20:45] = (255, 0, 0)
    p, out = save(full, tmp_path / "p.png"), tmp_path / "o.png"
    red = lambda: int((np.asarray(Image.open(out)).astype(int) @ (1, -1, 0) > 150).sum())  # noqa: E731
    o.merge(src, p, str(out), 80)
    assert red() > 300
    o.merge(src, p, str(out), 80, erase=[(.02, .4, .08, .56)], original=save(np.full((100, 160, 3), 200), tmp_path / "u.png"))
    assert red() == 0
    ref = Image.open(tmp_path / "o.ref.png")
    assert ref.size == (640, 300) and ref.getpixel((320, 150)) == (200, 200, 200) and ref.getpixel((10, 10)) != (200, 200, 200)
    for bad in ((-.02, .4, .08, .56), (10, 20, 60, 80), (.5, .5, .4, .6)):
        with pytest.raises(ValueError):
            o.merge(src, p, str(out), 80, erase=[bad])


def test_every_panel_is_kept_and_hidden_colours_are_not_seen(tmp_path):
    a = np.zeros((300, 480, 3))
    a[60:240, 40:220] = scene(180, 180)
    a[80:220, 280:440] = scene(160, 140)
    k = o.area(Image.fromarray(a.astype(np.uint8)), True)
    assert k[150, 100] and k[150, 350] and not k[150, 250]
    im = Image.new("RGBA", (60, 60), (255, 0, 0, 0))
    im.save(tmp_path / "t.png")
    o.canvas(str(tmp_path / "t.png"), str(tmp_path / "c.png"), 10)
    assert Image.open(tmp_path / "c.png").getpixel((30, 30)) == (0, 0, 0)
