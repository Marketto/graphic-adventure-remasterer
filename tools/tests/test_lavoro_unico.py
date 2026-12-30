"""Checks born from work that had to be redone: open decisions, undelivered files, side areas, paths, short answers."""
import json
import os
import subprocess
import sys
import time

import pytest
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from remaster_tools import work  # noqa: E402

RSTOOL = os.path.join(os.path.dirname(HERE), "rstool.py")


def test_a_lot_does_not_start_with_open_decisions():
    r = work.ready({"graphics": {"pixel_aspect": {"stretch": None}}}, "widen")
    assert not r["ok"] and [o["key"] for o in r["open"]] == ["graphics.pixel_aspect.stretch", "graphics.widescreen.phones", "graphics.widescreen.paths"]
    done = {"graphics": {"pixel_aspect": {"stretch": 1.0}, "widescreen": {"phones": False, "paths": "analysis/paths.json"}}}
    assert work.ready(done, "widen")["ok"]          # False is an answer
    with pytest.raises(ValueError):
        work.ready(done, "paint")


def test_what_was_made_must_arrive_everywhere(tmp_path):
    (tmp_path / "made").mkdir()
    for n in ("hall", "yard", "trial"):
        (tmp_path / "made" / f"f_{n}.png").write_bytes(b"new")
    (tmp_path / "pack").mkdir()
    old = tmp_path / "pack" / "hall.wide.png"
    old.write_bytes(b"old")
    os.utime(old, (time.time() - 900,) * 2)
    data = {"deliveries": [{"from": "made/f_*.png", "to": ["pack/*.wide.png", "final/*.webp"], "skip": ["trial"]}]}
    r = work.sync(data, str(tmp_path))
    assert not r["ok"] and {(u["name"], u["why"]) for u in r["undelivered"]} == {("hall", "più vecchio"), ("hall", "manca"), ("yard", "manca")}
    r = work.sync(data, str(tmp_path), fix=True)    # another format is not copied: it has to be converted
    assert sorted(r["copied"]) == ["pack/hall.wide.png", "pack/yard.wide.png"] and old.read_bytes() == b"new"
    assert {u["to"] for u in r["undelivered"]} == {"final/hall.webp", "final/yard.webp"}
    with pytest.raises(ValueError):
        work.sync({}, str(tmp_path))


def test_a_wider_picture_is_not_redone(tmp_path):
    for n, side in (("a", 54), ("b", 10), ("c", 18)):
        (tmp_path / f"{n}.jpg").write_bytes(b"")
        (tmp_path / f"{n}.wide.json").write_text(json.dumps({"left": side, "right": side}))
        if n != "c":
            (tmp_path / f"{n}.wide.png").write_bytes(b"")
    (tmp_path / "d.jpg").write_bytes(b"")
    (tmp_path / "menu.png").write_bytes(b"")
    (tmp_path / "e.wide.json").write_text('{"camera": "clamp"}')
    r = work.wide_status(str(tmp_path), 18, fixed=["menu"])
    assert r["enough"] == ["a", "e"] and r["narrow"] == {"b": [10, 10]} and r["missing"] == ["d"] and r["picture_lost"] == ["c"] and r["redo"] == 3


def test_paths_tell_who_walks_out_and_where(tmp_path):
    log = tmp_path / "engine.log"
    lines = [f"Remaster: placed street 0x1 {x} 120 40 60" for x in range(285, 340, 5)]
    lines += ["Remaster: placed street 0x2 310 10 20 20"] * 50      # a lamp cut by the border: it does not move
    lines += [f"Remaster: placed road 0x3 {x} 100 90 50" for x in range(-90, 5, 10)]
    log.write_text("\n".join(lines))
    r = work.paths([str(log)], 320)
    assert set(r) == {"street", "road"} and set(r["street"]) == {"right"} and r["street"]["right"]["feet"] == [180, 180]
    assert r["street"]["right"]["far"] == 55 and r["road"]["left"]["far"] == 90
    assert "up to the right edge;" in work.path_words(["right"]) and "left and right edges" in work.path_words(["right", "left"]) and work.path_words([]) == ""


def test_short_answers_keep_the_whole_one_in_a_file(tmp_path):
    bg = tmp_path / "bg"
    bg.mkdir()
    for k in range(40):
        (bg / f"room{k:02d}.jpg").write_bytes(b"")
    p = subprocess.run([sys.executable, RSTOOL, "--workdir", str(tmp_path), "--brief", "widescreen", "status", str(bg), "--side", "18"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert len(p.stdout) < 400 and "altri 35 di 40" in p.stdout
    assert len(json.loads((tmp_path / ".tmp" / "rstool" / "ultima.json").read_text())["missing"]) == 40


def test_one_sheet_instead_of_many_pictures(tmp_path):
    for k in range(5):
        Image.new("RGB", (400, 200), (k * 40, 90, 90)).save(tmp_path / f"p{k}.png")
    p = subprocess.run([sys.executable, RSTOOL, "review", "sheet", *[str(tmp_path / f"p{k}.png") for k in range(5)], "--out", str(tmp_path / "s.png"),
                        "--cols", "3", "--thumb", "200", "--crop", "50,0,350,200"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert Image.open(tmp_path / "s.png").size[0] == 600


def test_a_road_goes_on_by_its_own_period(tmp_path):
    import numpy as np
    from remaster_tools import outpaint
    x = np.arange(300)
    full = np.zeros((60, 460, 3), np.uint8)
    X = np.arange(460) - 80
    full[:30] = np.where((X % 40 < 8)[None, :, None], (180, 60, 40), (120, 110, 90))     # posts every 40
    full[30:] = np.where((X % 26 < 13)[None, :, None], (230, 230, 230), (60, 60, 60))    # dashes every 26
    seen = full[:, 80:380].copy()
    seen[:, :30] = seen[:, 270:] = 0                                                     # the scene is cut in a shape on black
    Image.fromarray(seen).save(tmp_path / "road.png")
    assert outpaint.period(seen[:30, 30:270])[0] == 40 and len(x) == 300
    r = outpaint.repeat(str(tmp_path / "road.png"), str(tmp_path / "wide.png"), 80, [{"rows": [0, 30], "inside": [30, 270]}, {"rows": [30, 60], "inside": [30, 270]}])
    assert [b["period"] for b in r["bands"]] == [40, 26]
    assert np.abs(np.asarray(Image.open(tmp_path / "wide.png")).astype(int) - full).max() <= 1
    with pytest.raises(ValueError):
        outpaint.repeat(str(tmp_path / "road.png"), str(tmp_path / "w.png"), 80, [{"rows": [0, 30], "inside": [30, 60], "period": 40}])


def test_a_still_thing_takes_the_light_of_the_scene(tmp_path):
    import numpy as np
    from remaster_tools import lighting
    Image.new("RGB", (300, 120), (100, 100, 100)).save(tmp_path / "flat.png")
    Image.new("RGB", (300, 120), (50, 80, 100)).save(tmp_path / "lit.png")
    Image.new("RGBA", (90, 30), (200, 200, 200, 255)).save(tmp_path / "hedge.png")
    r = lighting.settle(str(tmp_path / "hedge.png"), [str(tmp_path / "flat.png")], [str(tmp_path / "lit.png")], str(tmp_path / "o.png"), (20, 20), 3, trim=(30, 60), bottom=28)
    a = np.asarray(Image.open(tmp_path / "o.png")).astype(int)
    assert abs(a[5, 60, :3] - (104, 162, 200)).max() <= 3 and r["light"][0] < r["light"][2]
    assert a[5, 60, 3] == 255 and a[5, 10, 3] == 0 and a[29, 60, 3] == 0        # the cut end and the lower edge fade
