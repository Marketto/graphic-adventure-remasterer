"""Scenes that go on beyond their edges: only the new part comes from the model. Pictures made here."""
import json
import os
import subprocess
import sys

import numpy as np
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
