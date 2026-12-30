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
    who = {"no_faces": "no dialogues in this game", "close_ups": [{"file": "o.png", "box": [10, 5, 30, 30], "shows": "hand"}], "marks": ["a ring"], "materials": {"skin": ["#c87850"], "suit": ["#283ca0"]}}
    card = {"figure": "a man", "identity": who, "poses": [{"id": "fist", "original": "o.png", "drawing": "fist.png", "look_at": {"hand": [27, 22]}, **words, "hands": "closed fist"},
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


def test_repaired_pictures_replace_only_the_old_enlargements(tmp_path):
    from remaster_tools import framepack, rawframe
    dirs = {n: tmp_path / n for n in ("raw", "old", "new", "pack")}
    for d in dirs.values():
        d.mkdir()
    pal = bytes(range(256)) * 3
    keys = []
    for v in (1, 2):
        px = np.zeros((8, 8), np.uint8)
        px[2:6, 2:6] = v
        r = rawframe.RawFrame(8, 8, 0, pal, px)
        keys.append(r.key)
        rawframe.write_raw(dirs["raw"] / f"{r.key}.raw", r)
        Image.new("RGBA", (24, 24), (10, 10, 10, 255)).save(dirs["old"] / f"{r.key}.png")
        Image.new("RGBA", (24, 24), (99, 10, 10, 255)).save(dirs["new"] / f"{r.key}.png")
    framepack.fill(dirs["raw"], dirs["old"], dirs["pack"])
    redrawn = dirs["pack"] / f"{keys[0]}.png"
    Image.new("RGBA", (24, 24), (0, 200, 0, 255)).save(redrawn)
    assert framepack.fill(dirs["raw"], dirs["new"], dirs["pack"], replace=dirs["old"])["replaced"] == 1
    assert Image.open(redrawn).getpixel((0, 0))[1] == 200 and Image.open(dirs["pack"] / f"{keys[1]}.png").getpixel((0, 0))[0] == 99


def _walker(phase, k):
    """a stick man: the two legs swing in opposite ways, the far one is shorter so the two halves of the cycle differ"""
    im = Image.new("RGBA", (40 * k, 60 * k))
    d = ImageDraw.Draw(im)
    s = np.sin(phase * 2 * np.pi)
    d.rectangle([16 * k, 4 * k, 24 * k, 32 * k], fill=(90, 90, 200, 255))
    d.line([20 * k, 30 * k, int((20 + 12 * s) * k), 56 * k], fill=(200, 90, 90, 255), width=4 * k)
    d.line([20 * k, 30 * k, int((20 - 12 * s) * k), 48 * k], fill=(120, 50, 50, 255), width=4 * k)
    return im


def test_walk_match_finds_the_phase(tmp_path):
    from remaster_tools import rawframe, walkmatch
    (tmp_path / "f").mkdir()
    for i in range(12):
        _walker(i / 12, 4).save(tmp_path / "f" / f"{i:02d}.png")
    raws = []
    for i in range(6):                                       # the game starts from the third phase
        px = (np.asarray(_walker((i * 2 + 2) / 12, 1).getchannel("A")) > 127).astype(np.uint8)
        rawframe.write_raw(tmp_path / f"{i}.raw", rawframe.RawFrame(40, 60, 0, bytes(range(256)) * 3, px))
        raws.append(tmp_path / f"{i}.raw")
    r = walkmatch.match(raws, tmp_path / "f", tmp_path / "o")
    assert r["phases"] == [2, 4, 6, 8, 10, 0] and not r["backwards"] and len(os.listdir(tmp_path / "o")) == 6
    assert sum(r["agree"]) > sum(r["at_regular_steps"])
    with pytest.raises(ValueError):
        walkmatch.match(raws, [tmp_path / "f" / "00.png"])


def test_identity_comes_first_and_colours_are_checked(tmp_path):
    _hand(tmp_path / "o.png", False)
    im = Image.new("RGBA", (160, 240))
    d = ImageDraw.Draw(im)
    d.rectangle([32, 20, 71, 219], fill=(40, 60, 160, 255))
    d.rectangle([72, 80, 111, 99], fill=(250, 215, 190, 255))                 # the model made the skin pale
    d.line([32, 20, 32, 219], fill=(0, 0, 0, 255), width=3)
    im.save(tmp_path / "pale.png")
    card = {"figure": "a man", "poses": [{"id": "a", "original": "o.png", "drawing": "pale.png", **{k: "x" for k in posecard.NEEDED}}]}
    c = tmp_path / "c.json"
    c.write_text(json.dumps(card))
    with pytest.raises(ValueError, match="identit"):
        posecard.command("prompt", c, ["a"])
    assert not posecard.command("audit", c)["poses"]["a"]["ok"]
    card["identity"] = {"no_faces": "no dialogues in this game", "close_ups": [{"file": "o.png", "box": [10, 5, 30, 30], "shows": "hand"}], "marks": ["a gold ring"],
                        "materials": {"skin": ["#c87850", "#f0c8a8"], "suit": ["#283ca0"]}}
    c.write_text(json.dumps(card))
    assert "a gold ring" in posecard.command("prompt", c, ["a"])["a"]
    posecard.command("identity", c, out=tmp_path / "id.png")
    assert Image.open(tmp_path / "id.png").size[0] % 16 == 0
    assert list(posecard.command("audit", c)["poses"]["a"]["colours_off"]) == ["skin"]
    r = posecard.command("recolour", c, [str(tmp_path / "pale.png")], out=tmp_path / "fixed.png", marks=["90,90,5,#301010"])
    assert r["distance_after"]["skin"] < 4 and r["distance_after"]["suit"] < 4
    assert Image.open(tmp_path / "fixed.png").getpixel((90, 90))[:3] == (48, 16, 16)
    assert max(Image.open(tmp_path / "fixed.png").getpixel((32, 150))[:3]) < 60                      # ink stays ink


def test_a_figure_is_not_drawn_without_its_talking_head(tmp_path):
    from remaster_tools import klein
    for n, c in (("guide", "gray"), ("approved", "blue"), ("talk0", "red"), ("talk1", "green"), ("close", "white")):
        Image.new("RGB", (64, 48), c).save(tmp_path / f"{n}.png")
    who = {"close_ups": [{"file": "close.png", "shows": "ring"}], "marks": ["blue lenses"], "materials": {"skin": ["#c87850"]}}
    card = {"figure": "a man", "identity": who, "poses": [{"id": "a", "original": "guide.png", "drawing": "guide.png", **{k: "x" for k in posecard.NEEDED}}]}
    c, j = tmp_path / "c.json", tmp_path / "job.json"

    def job(**x):
        c.write_text(json.dumps(card))
        j.write_text(json.dumps({"images": [{"out": "o.png", "size": [64, 48], "prompt": "p", "refs": ["guide.png", "approved.png"], **x}]}))
        return klein.plan(j)

    with pytest.raises(ValueError, match="character"):
        job()
    assert job(character=None)                                               # scenery
    with pytest.raises(ValueError, match="volti che parlano"):
        job(character="c.json")
    with pytest.raises(ValueError, match="volti che parlano"):
        posecard.command("prompt", c, ["a"])
    who["faces"] = [{"file": "talk0.png", "shows": "smiling"}, {"file": "talk1.png", "shows": "angry"}]
    with pytest.raises(ValueError, match="riferimenti"):
        job(character="c.json")                                              # the approved drawing alone is not enough
    assert job(character="c.json", face_hidden=True)
    assert job(character="c.json", refs=["guide.png", "talk0.png"])
    assert "portraits decide" in posecard.command("prompt", c, ["a"])["a"]
    assert posecard.command("faces", c, ["1"], out=tmp_path / "f.png")["shows"] == ["angry"]
    assert posecard.command("identity", c, out=tmp_path / "id.png")["shows"] == ["smiling", "angry", "ring"]
    assert job(character="c.json", refs=["guide.png", "approved.png", "f.png"]) and job(character="c.json", refs=["guide.png", "id.png"])
    Image.new("RGB", (64, 48), "black").save(tmp_path / "talk0.png")          # another face: the old sheet no longer counts
    with pytest.raises(ValueError, match="riferimenti"):
        job(character="c.json", refs=["guide.png", "f.png"])
