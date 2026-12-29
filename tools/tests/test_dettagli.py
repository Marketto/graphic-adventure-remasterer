"""Details lost by an upscaler and the pose card (synthetic data)."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import details, posecard  # noqa: E402


def _coat(dots=True, dither=False):
    im = Image.new("RGBA", (40, 40))
    d = ImageDraw.Draw(im)
    d.rectangle([4, 4, 35, 35], fill=(170, 100, 20, 255))
    if dots:
        for x, y in ((10, 10), (20, 12), (12, 24), (26, 26)):
            im.putpixel((x, y), (250, 230, 60, 255))
    if dither:
        for y in range(6, 34):
            for x in range(6 + y % 2, 34, 2):
                im.putpixel((x, y), (230, 160, 80, 255))
    return im


def _up(im):
    return im.resize((im.width * 3, im.height * 3), Image.NEAREST)


def test_lost_dots_are_found_and_put_back():
    o, flat = _coat(), _up(_coat(False))
    assert len(details.lost(o, flat)[1]) == 4
    assert details.lost(o, _up(o))[1] == []
    fixed, _ = details.restore(o, flat)
    assert details.lost(o, fixed)[1] == []
    a, b = np.asarray(flat).astype(int), np.asarray(fixed).astype(int)
    assert (a[90:, 90:] == b[90:, 90:]).all() and (a[..., 3] == b[..., 3]).all()      # the rest is not touched


def test_dithering_may_be_smoothed():
    o = _coat(False, True)
    smooth = o.resize((13, 13), Image.BOX).resize((120, 120), Image.BICUBIC)
    assert not [f for f in details.lost(o, smooth)[1] if 10 < f[1] < 30 and 10 < f[2] < 30]


def test_a_thin_part_that_disappeared_comes_back():
    o = _coat(False)
    for i in range(4):
        o.putpixel((1 + i, 1), (240, 240, 250, 255))
    big = _up(_coat(False))
    assert details.gone(o, big).sum() == 4 and not details.gone(o, _up(o)).any()
    fixed, n = details.bring_back(o, big)
    assert n == 4 and not details.gone(o, fixed).any() and fixed.getpixel((7, 4))[3] > 200


def test_a_changed_face_is_listed_for_redrawing(tmp_path):
    o = _coat(False)
    ImageDraw.Draw(o).rectangle([12, 12, 26, 18], fill=(250, 250, 250, 255))
    (tmp_path / "o").mkdir()
    (tmp_path / "g").mkdir()
    o.save(tmp_path / "o" / "a.png")
    wrong = _up(_coat(False))
    wrong.save(tmp_path / "g" / "a.png")
    assert details.changed(o, wrong).max() == 1
    r = details.run(tmp_path / "o", tmp_path / "g", tmp_path / "f", tmp_path / "s.png")
    assert r["with_losses"] == 1 and r["to_redraw"] == ["a"] and (tmp_path / "s.png").exists()
    assert details.changed(o, Image.open(tmp_path / "f" / "a.png")).mean() < details.changed(o, wrong).mean() / 3
    with pytest.raises(ValueError):
        details.lost(o, wrong.resize((121, 120)))


def _hand(path, finger, k=1):
    im = Image.new("RGBA", (40 * k, 60 * k))
    d = ImageDraw.Draw(im)
    d.rectangle([8 * k, 5 * k, 18 * k - 1, 55 * k - 1], fill=(40, 60, 160, 255))
    d.rectangle([18 * k, 20 * k, 28 * k - 1, 25 * k - 1], fill=(200, 120, 80, 255))
    if finger:
        d.rectangle([28 * k, 22 * k, 32 * k - 1, 23 * k - 1], fill=(200, 120, 80, 255))
    im.save(path)


def test_pose_card(tmp_path):
    _hand(tmp_path / "o.png", False)
    _hand(tmp_path / "fist.png", False, 4)
    _hand(tmp_path / "point.png", True, 4)
    words = {k: "x" for k in posecard.NEEDED}
    card = {"figure": "a man", "poses": [{"id": "fist", "original": "o.png", "drawing": "fist.png", "look_at": {"hand": [27, 22]}, **words, "hands": "closed fist"},
                                         {"id": "point", "original": "o.png", "drawing": "point.png", "look_at": {"hand": [27, 22]}, **words},
                                         {"id": "empty", "original": "o.png", "drawing": "fist.png"}]}
    c = tmp_path / "c.json"
    c.write_text(json.dumps(card))
    assert "closed fist" in posecard.command("prompt", c, ["fist"])["fist"]
    with pytest.raises(ValueError, match="incompleta"):
        posecard.command("prompt", c, ["empty"])
    r = posecard.command("audit", c, out=tmp_path / "a.png")["poses"]
    assert r["point"]["sticks_out"] and not r["fist"]["sticks_out"] and not r["fist"]["ok"]          # nobody has looked yet
    posecard.command("confirm", c, ["fist"], by="me")
    assert posecard.command("audit", c)["poses"]["fist"]["ok"]
    _hand(tmp_path / "fist.png", True, 4)
    assert not posecard.command("audit", c)["poses"]["fist"]["ok"]                                    # another drawing: look again
