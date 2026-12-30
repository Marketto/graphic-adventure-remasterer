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
