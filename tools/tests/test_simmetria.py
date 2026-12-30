"""A cut building completed over its own axis."""
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from remaster_tools import symmetry  # noqa: E402

SKY, WALL, DARK, RED = (120, 180, 230), (200, 170, 90), (40, 30, 30), (220, 30, 30)


def scene(axis=60):
    """a building cut by the left border: door and windows around its axis, a letterbox on one side only"""
    im = Image.new("RGB", (300, 200), SKY)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 180, 300, 200), fill=(110, 110, 110))
    d.rectangle((axis - 90, 40, axis + 90, 180), fill=WALL)
    d.rectangle((axis - 12, 130, axis + 12, 180), fill=DARK)
    for k in (-1, 1):
        d.rectangle((axis + k * 40 - 8, 70, axis + k * 40 + 8, 100), fill=DARK)
        d.rectangle((axis + k * 70 - 6, 70, axis + k * 70 + 6, 100), fill=DARK)
    d.rectangle((axis + 55, 140, axis + 65, 160), fill=RED)
    return im


SPEC = {"sky": [200, 170], "ground": {"y": 180, "colour": [250, 190]},
        "parts": [{"axis": 60, "area": [[-30, 40], [0, 40], [0, 180], [-30, 180]], "once": [[112, 137, 129, 164]]}]}


def test_the_axis_is_found_on_a_cut_building():
    assert abs(symmetry.axis(scene(), (0, 45, 150, 178))[0]["x"] - 60) <= 1.5
    with pytest.raises(ValueError, match="asse"):
        symmetry.axis(Image.new("RGB", (200, 100), WALL), (0, 0, 200, 100))


def test_the_building_ends_and_the_scene_is_untouched(tmp_path):
    s, o = tmp_path / "s.png", tmp_path / "o.png"
    scene().save(s)
    r = symmetry.mirror(s, o, 100, SPEC)
    a = np.asarray(Image.open(o)).astype(int)
    assert a.shape == (200, 500, 3) and (a[:, 100:400] == np.asarray(scene())).all()
    near = lambda x, y, c: np.abs(a[y, x + 100] - c).max() < 12     # noqa: E731
    assert near(-10, 85, DARK) and near(-20, 120, WALL)             # the second window, turned over
    assert near(-60, 100, SKY) and near(-60, 190, (110, 110, 110)) and r["buildings_end"]["left"] == -30


def test_what_exists_once_is_not_repeated(tmp_path):
    s, o = tmp_path / "s.png", tmp_path / "o.png"
    scene(20).save(s)
    part = {"axis": 20, "area": [[-70, 40], [0, 40], [0, 180], [-70, 180]]}
    red = lambda: (np.asarray(Image.open(o)).astype(int)[:, :100] @ [1, -1, 0] > 120).sum()     # noqa: E731
    symmetry.mirror(s, o, 100, {**SPEC, "parts": [part]})
    assert red() > 50
    symmetry.mirror(s, o, 100, {**SPEC, "parts": [{**part, "once": [[72, 137, 89, 164]]}]})
    assert red() == 0


def test_an_area_without_its_other_half_is_refused(tmp_path):
    s = tmp_path / "s.png"
    scene().save(s)
    with pytest.raises(ValueError, match="visibile"):
        symmetry.mirror(s, tmp_path / "o.png", 400, {**SPEC, "parts": [{"axis": 60, "area": [[-300, 40], [0, 40], [0, 180], [-300, 180]]}]})
