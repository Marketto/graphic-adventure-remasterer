"""Side areas that hold together: joints, vanishing point, a wall drawn on."""
import os
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from remaster_tools import walls  # noqa: E402

SPEC = {"edge": 200, "point": (400, 150), "course": 20, "start": 150, "colour": (180, 60, 50), "joint": 40}


def test_the_wall_meets_where_it_was_asked_to():
    w = walls.wall((260, 300), **SPEC)
    a = np.asarray(w)
    assert (a[:, 200:, 3] == 0).all() and (a[:, :200, 3] == 255).all()
    x, y = walls.vanishing(w.convert("RGB"), (10, 10, 190, 290))["point"]
    assert abs(x - 400) < 12 and abs(y - 150) < 6
    g = a[:, 198, :3].mean(1)
    assert all(g[r - 1:r + 2].min() < 70 for r in (90, 110, 130, 150, 170, 190))       # its courses, at the joint


def test_top_foot_and_the_other_side():
    a = np.asarray(walls.wall((260, 300), **SPEC, top=100, foot=200))[..., 3]
    assert a[96, 199] == 0 and a[104, 199] == 255 and a[204, 199] == 0 and a[80, 10] == 255 and a[40, 10] == 0
    with pytest.raises(ValueError, match="specchia"):
        walls.wall((260, 300), **{**SPEC, "point": (100, 150)})
    with pytest.raises(ValueError, match="linee"):
        walls.vanishing(Image.new("RGB", (200, 200)), (10, 10, 190, 190))


def test_another_street_beside_the_scene_is_noticed(tmp_path):
    x = np.arange(500)
    rows = np.where((np.arange(200) % 20 < 3)[:, None, None], (30, 20, 20), (150, 110, 90))
    good = np.broadcast_to(rows, (200, 500, 3)).copy()
    good = (good * (1 + .05 * np.sin(x / 9))[None, :, None]).clip(0, 255).astype(np.uint8)
    src = good[:, 50:450].copy()
    src[:, :100] = src[:, 300:] = 0                                 # a strip on black: the joints are at 150 and 350
    bad = good.copy()
    bad[:, :150] = np.where(((x[:150] + 40) % 50 < 25)[None, :, None], (60, 90, 170), (20, 30, 60))
    for n, i in (("src", src), ("good", good), ("bad", bad)):
        Image.fromarray(i).save(tmp_path / f"{n}.png")
    g, b = (walls.joints(str(tmp_path / f"{n}.png"), str(tmp_path / "src.png"), 50) for n in ("good", "bad"))
    assert g["drawn"] == [100, 300] and not g["look"] and b["look"] and b["left"] > 2 > b["right"]


def test_the_water_goes_on_moving_at_the_sides(tmp_path):
    from remaster_tools import outpaint
    ix = np.ones((40, 60), np.uint8)
    ix[20:30, 15:45] = 5 + (np.arange(30) // 3) % 3                     # three colours that turn, in a scene cut on black
    pal = {1: (120, 40, 30), 5: (30, 190, 190), 6: (30, 140, 120), 7: (20, 100, 110)}
    wide = np.zeros((40, 80, 3), np.uint8)
    wide[:] = pal[1]
    wide[20:30] = (28, 145, 140)
    wide[:8] = (130, 130, 135)
    Image.fromarray(wide).resize((240, 120), 0).save(tmp_path / "w.png")
    r = outpaint.turn_map(ix, (5, 6, 7), str(tmp_path / "w.png"), 10, str(tmp_path / "a.wide.turn"))
    m = np.fromfile(tmp_path / "a.wide.turn", np.uint8).reshape(40, 80)
    assert (m[22:28, 3:77] >= 5).all() and set(np.unique(m)) == {0, 5, 6, 7} and not m[:18].any() and not m[32:].any() and r["added"] > 300
    assert (m[20:30, 25:55] == ix[20:30, 15:45]).all()
    outpaint.turn_map(ix, (5, 6, 7), str(tmp_path / "w.png"), 10, str(tmp_path / "c"), boxes=[[55, 0, 80, 40]], period=9)
    m = np.fromfile(tmp_path / "c", np.uint8).reshape(40, 80)
    assert not m[:, :25].any() and (m[22:28, 60:70] == m[22:28, 51:61]).all()
    with pytest.raises(ValueError):
        outpaint.turn_map(ix, (9,), str(tmp_path / "w.png"), 10, str(tmp_path / "b"))
