"""hair and clothes led by a 3D guide: the root stays, nothing gets longer, nothing tears, the cycle closes"""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from remaster_tools import follow, masses  # noqa: E402

K = np.arange(follow.N) / follow.N
WALK = lambda x, y: np.stack([x + 9 * np.cos(2 * np.pi * K), y + 4 * np.cos(4 * np.pi * K)], 1)  # noqa: E731
LINES = [[[x, 30], [x + 4, 110], [x, 200], [x + 6, 280]] for x in (60, 100, 140, 180)]


def _cloak():
    img = np.zeros((320, 240, 4), np.float32)
    img[20:290, 40:200] = (130, 40, 24, 1)
    for x in (80, 120, 160):
        img[60:290, x:x + 3] = (8, 8, 8, 1)
    return img


def _region(guide, img=None, **k):
    img = _cloak() if img is None else img
    spec = {"name": "h", "kind": "strands", "mask": [[20, 0], [220, 0], [220, 319], [20, 319]], "strands": LINES, "guide": guide, **k}
    return follow.Follow(img, [spec]).drive(WALK)


@pytest.mark.parametrize("matter", list(masses.MATTER))
def test_a_guide_keeps_root_and_length_and_closes(matter):
    f = _region(matter)
    for q in f.st[0].locks:
        for t in np.arange(0, 1, .125):
            line = q.p + q.guided(t)[:, :2]
            assert np.hypot(*(line[0] - q.p[0])) < .5
            assert np.hypot(*np.diff(line, axis=0).T).sum() < 1.06 * q.length
    assert np.ptp([q.guided(t)[-1, 0] for t in K[::8] for q in f.st[0].locks[:1]]) > 3
    assert np.abs(f.at(0.) - f.at(1.)).max() < 1e-2


def test_nothing_tears():
    f = _region("hair")
    for t in np.arange(0, 1, .125):
        a = f.at(t)[60:240, :, 3] > .5
        assert (np.diff(a.astype(int), axis=1) == 1).sum(1).max() == 1                 # one piece in every row: no crack between the masses


def test_cloth_goes_together_more_than_ribbons():
    apart = {}
    for m in ("heavy", "ribbon"):
        tips = np.array([[q.guided(t)[-1, 0] for q in _region(m).st[0].locks] for t in K[::12]])
        apart[m] = np.ptp(tips - tips.mean(1, keepdims=True), 0).max()
    assert apart["heavy"] < apart["ribbon"]


def test_a_still_body_leaves_the_drawing_alone():
    img = _cloak()
    spec = {"name": "h", "kind": "strands", "mask": [[20, 0], [220, 0], [220, 319], [20, 319]], "strands": LINES, "guide": "hair"}
    f = follow.Follow(img, [spec]).drive(lambda x, y: np.zeros((follow.N, 2)))
    assert np.abs(f.at(.3) - img).mean() < .5


def test_the_hem_opens_with_the_thighs():
    r = _region({"matter": "cloth", "legs": .5}).st[0]
    wide = lambda t: np.ptp(np.nonzero(r.at(0., t)[270, :, 3] > .5)[0])  # noqa: E731
    assert wide((-.4, .4)) > wide((0, 0)) + 40


def test_a_guide_says_what_is_wrong():
    for bad in ("jelly", {"matter": "hair", "boh": 1}, {"damping": [0, 1]}, {"together": [2, 0]}):
        with pytest.raises(ValueError):
            masses.settings(bad)


def test_the_covered_part_is_filled_and_the_approved_one_stays(tmp_path):
    im = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(im).rectangle([40, 20, 160, 180], fill=(130, 40, 24, 255))
    im.save(tmp_path / "hair.png")
    hole = Image.new("RGBA", (200, 200))
    ImageDraw.Draw(hole).rectangle([80, 80, 120, 180], fill=(255, 255, 255, 255))
    hole.save(tmp_path / "hole.png")
    job = masses.blank(str(tmp_path / "hair.png"), str(tmp_path / "hole.png"), str(tmp_path / "in.png"), 256)
    assert job["colour"] == [130, 40, 24]
    new = Image.open(tmp_path / "in.png").convert("RGB")                                    # "the model" draws it all in another colour, with a line
    a = np.asarray(new).copy()
    a[a.min(2) < 200] = (90, 60, 160)
    a[:, 126:130] = np.where((a[:, 126:130].min(2) < 200)[..., None], 5, a[:, 126:130])
    Image.fromarray(a).save(tmp_path / "new.png")
    r = masses.join(str(tmp_path / "in.png.json"), str(tmp_path / "new.png"), str(tmp_path / "out.png"))
    o = np.asarray(Image.open(tmp_path / "out.png")).astype(int)
    assert r["filled"] > .97
    assert np.abs(o[50, 60, :3] - (130, 40, 24)).max() <= 2                                  # what was approved does not change
    assert o[130, 92, 0] > 1.8 * o[130, 92, 2]                                               # the new part has its colour, not the model's
    assert o[130, 100, :3].max() < 60                                                        # and its lines


def test_check_reads_a_walk(tmp_path):
    from test_seguito import _walk
    lines = [[[x, 32], [x, 80], [x, 138]] for x in (38, 60, 82)]
    _walk(tmp_path, {"follow": [{"name": "cloak", "kind": "strands", "image": "c.png", "behind": True, "strands": lines, "guide": "heavy"}]})
    r = masses.check(str(tmp_path / "w.json"), str(tmp_path / "look.png"), 4)
    assert set(r["regions"]) == {"right/cloak", "front/cloak"} and (tmp_path / "look.png").exists()
    assert all(v["root_moves"] < 1 and v["longer"] < .06 for v in r["regions"].values())
    s = json.loads((tmp_path / "w.json").read_text())
    for v in s["views"].values():
        del v["follow"]
    (tmp_path / "w.json").write_text(json.dumps(s))
    with pytest.raises(ValueError, match="guide"):
        masses.check(str(tmp_path / "w.json"))
