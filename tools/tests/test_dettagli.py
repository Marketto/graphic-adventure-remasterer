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
    who = {"no_faces": "no dialogues in this game", "close_ups": [{"file": "o.png", "box": [10, 5, 30, 30], "shows": "hand", "keep_original": "test"}], "marks": ["a ring"], "materials": {"skin": ["#c87850"], "suit": ["#283ca0"]}}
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
    card["identity"] = {"no_faces": "no dialogues in this game", "close_ups": [{"file": "o.png", "box": [10, 5, 30, 30], "shows": "hand", "keep_original": "test"}], "marks": ["a gold ring"],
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
    who = {"close_ups": [{"file": "close.png", "shows": "ring", "keep_original": "x"}], "marks": ["blue lenses"], "materials": {"skin": ["#c87850"]}}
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
    who["faces"] = [{"file": "talk0.png", "shows": "smiling", "keep_original": "x"}, {"file": "talk1.png", "shows": "angry", "keep_original": "x"}]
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


def _head(k, eye=(20, 200, 210), hair=(200, 30, 20)):
    im = Image.new("RGBA", (40 * k, 40 * k))
    d = ImageDraw.Draw(im)
    d.ellipse([2 * k, 2 * k, 38 * k, 38 * k], fill=(250, 210, 180, 255))
    d.rectangle([4 * k, 2 * k, 36 * k, 12 * k], fill=(*hair, 255))
    d.rectangle([12 * k, 18 * k, 17 * k, 22 * k], fill=(*eye, 255))
    return im


def test_the_larger_drawings_are_found_and_improved_first(tmp_path):
    from remaster_tools import closeups, klein
    fig = Image.new("RGBA", (40, 140))
    fig.alpha_composite(_head(1))
    ImageDraw.Draw(fig).rectangle([8, 39, 32, 139], fill=(40, 60, 160, 255))
    fig.save(tmp_path / "fig.png")
    dump = tmp_path / "dump"
    dump.mkdir()
    _head(4).save(dump / "talk.png")
    _head(1).save(dump / "small.png")                                        # not larger
    _head(4, (250, 250, 250), (250, 200, 20)).save(dump / "other.png")       # somebody else
    r = closeups.find(str(tmp_path / "fig.png"), [str(dump)], str(tmp_path / "found.json"), sheet=str(tmp_path / "s.png"))
    assert [os.path.basename(x["file"]) for x in r["best"]] == ["talk.png"] and r["best"][0]["times_larger"] > 3 and (tmp_path / "s.png").exists()

    who = {"faces": [{"file": "dump/talk.png", "shows": "neutral"}], "close_ups": [{"file": "dump/other.png", "shows": "x", "keep_original": "too small"}],
           "marks": ["cyan eye"], "materials": {"skin": ["#fad2b4"], "hair": ["#c81e14"]}}
    c, j = tmp_path / "c.json", tmp_path / "job.json"
    c.write_text(json.dumps({"figure": "a man", "identity": who, "poses": [{"id": "a", "original": "fig.png", "drawing": "fig.png", **{k: "x" for k in posecard.NEEDED}}]}))
    j.write_text(json.dumps({"images": [{"out": "o.png", "size": [64, 48], "prompt": "p", "refs": ["fig.png", "round/f0-hd.png"], "character": "c.json"}]}))
    r = closeups.command("job", str(c), out=str(tmp_path / "round"))
    assert r["to_redraw"] == ["f0"]
    x = klein.plan(r["written"])[0]                                          # the first round runs
    assert "a man" not in x["prompt"] and "neutral" in x["prompt"]
    assert x["size"] == (640, 640) and x["out"].endswith("f0-hd.png")
    for act in (lambda: klein.plan(j), lambda: posecard.command("prompt", c, ["a"]), lambda: posecard.command("faces", c, out=tmp_path / "f.png")):
        Image.new("RGB", (8, 8)).save(tmp_path / "round" / "f0-hd.png")
        with pytest.raises(ValueError, match="prima il giro"):
            act()                                                            # the second does not, yet
    with pytest.raises(ValueError, match="allontanato"):
        closeups.command("confirm", str(c), ["f0"], by="me")
    _head(16, (30, 180, 190), (235, 90, 80)).save(tmp_path / "round" / "f0-hd.png")                 # right shapes, faded colours
    assert closeups.command("check", str(c))["elements"]["f0"]["colours_off"]
    assert closeups.command("recolour", str(c), ["f0"])["f0"]["colours"] >= 3
    done = Image.open(tmp_path / "round" / "f0-hd.png")
    assert done.getpixel((320, 100)) == (200, 30, 20) and done.getpixel((320, 450)) == (250, 210, 180)
    assert closeups.command("recolour", str(c), ["f0"]) and Image.open(tmp_path / "round" / "f0-hd-prima.png").getpixel((320, 100))[:3] == (235, 90, 80)
    _head(16).save(tmp_path / "round" / "f0-hd.png")
    r = closeups.command("check", str(c), out=str(tmp_path / "k.png"))["elements"]["f0"]
    assert r["agree"] > .95 and not r["colours_off"] and not r["ok"]
    assert closeups.command("confirm", str(c), ["f0"], by="me")["still_to_do"] == []
    blind = _head(16, (250, 210, 180))                                       # the whole agrees, the eye has gone
    spots = closeups.weak_spots(closeups._flat(_head(4)), closeups._flat(blind).resize((160, 160), Image.BOX))
    assert any(abs(x - 58) < 16 and abs(y - 80) < 16 for _, x, y in spots) and closeups.weak_spots(closeups._flat(_head(4)), closeups._flat(_head(4))) == []
    assert closeups.command("check", str(c))["ok"] and klein.plan(j) and posecard.command("prompt", c, ["a"])
    assert closeups.command("job", str(c), out=str(tmp_path / "round2"))["to_redraw"] == []
    _head(16, (255, 255, 255)).save(tmp_path / "round" / "f0-hd.png")         # drawn again: look again
    with pytest.raises(ValueError, match="prima il giro"):
        klein.plan(j)


def _face(path, brows, k=1, mouth=True):
    """a head with two eyebrows at the given height"""
    im = Image.new("RGBA", (60 * k, 60 * k))
    d = ImageDraw.Draw(im)
    d.rectangle([5 * k, 5 * k, 55 * k - 1, 55 * k - 1], fill=(240, 200, 170, 255))
    d.rectangle([5 * k, 5 * k, 55 * k - 1, 10 * k - 1], fill=(20, 20, 20, 255))
    for x in (14, 36):
        d.rectangle([x * k, brows * k, (x + 10) * k - 1, (brows + 2) * k - 1], fill=(20, 20, 20, 255))
        d.rectangle([(x + 3) * k, 28 * k, (x + 7) * k - 1, 32 * k - 1], fill=(40, 160, 60, 255))
    if mouth:
        d.rectangle([20 * k, 44 * k, 40 * k - 1, 48 * k - 1], fill=(200, 30, 40, 255))
    if k > 1:
        im = im.convert("RGB")
    im.save(path)


def test_several_seeds_are_ranked_chosen_and_repaired(tmp_path):
    from remaster_tools import closeups
    _face(tmp_path / "talk.png", 18)
    c = tmp_path / "c.json"
    c.write_text(json.dumps({"figure": "a man", "poses": [{"id": "p", "original": "talk.png"}], "identity": {"faces": [{"file": "talk.png", "shows": "eyes wide open, small mouth"}], "materials": {}}}))
    r = closeups.command("job", c, ["f0"], out=tmp_path / "g", seeds=[1, 2, 3])
    assert r["strong_words"] == {"f0": ["wide open"]} and closeups.strong_words("a squared jaw, small mouth") == []
    jobs = json.loads((tmp_path / "g" / "dettagli.json").read_text())["images"]
    assert [(j["out"], j["seed"]) for j in jobs] == [("f0-s1.png", 1), ("f0-s2.png", 2), ("f0-s3.png", 3)]
    k = jobs[0]["size"][0] // 60
    size = tuple(jobs[0]["size"])
    q = size[0] / 60
    for s, brows, mouth in ((1, 18, False), (2, 14, True), (3, 24, False)):
        _face(tmp_path / "g" / f"f0-s{s}.png", brows, k, mouth)
        Image.open(tmp_path / "g" / f"f0-s{s}.png").resize(size).save(tmp_path / "g" / f"f0-s{s}.png")
    line = closeups.command("rank", c, out=tmp_path / "r.png")["elements"]["f0"]
    assert line[-1]["seed"] == 3 and line[0]["agree"] >= line[1]["agree"] and (tmp_path / "r.png").exists()
    with pytest.raises(ValueError, match="nessun tentativo"):
        closeups.command("choose", c, ["f0"], seeds=[9])
    closeups.command("choose", c, ["f0"], seeds=[2])
    hd = tmp_path / "g" / "f0-hd.png"
    before = np.asarray(Image.open(hd)).astype(int)
    row = lambda a, y, x=19: a[round((y + 1) * q), round(x * q)].max()                    # noqa: E731
    assert row(before, 14) < 100 < row(before, 18)
    with pytest.raises(ValueError, match="nessuna linea"):
        closeups.command("graft", c, ["f0"], seeds=[1], zones=[[16, 12, 20, 22]])         # the line crosses the box
    closeups.command("graft", c, ["f0"], seeds=[1], zones=[[12, 12, 27, 22], [34, 12, 49, 22, 35, 17, 47, 21]])
    after = np.asarray(Image.open(hd)).astype(int)
    for x in (19, 41):
        assert row(after, 18, x) < 100 < row(after, 14, x)                                 # moved, and no trace of the old one
    assert (after[int(25 * q):] == before[int(25 * q):]).all() and (after[:int(11 * q)] == before[:int(11 * q)]).all()
    assert closeups.command("recolour", c, ["f0"])["f0"]["kept"] and (np.asarray(Image.open(hd)) == after).all()
