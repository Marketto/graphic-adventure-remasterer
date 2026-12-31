"""Proportions between poses, prints on a 3D torso, light from the game's masks (synthetic data)."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import _cli  # noqa: E402
from remaster_tools import decal, klein, lighting, modelli, pose  # noqa: E402

REF = os.path.join(os.path.dirname(__file__), "..", "..", "references")


def _figure(path, knee, foot):
    im = Image.new("RGBA", (120, 220))
    d = ImageDraw.Draw(im)
    d.rectangle([50, 10, 70, knee], fill=(40, 60, 160, 255))
    d.rectangle([50, knee, 70, foot], fill=(60, 90, 200, 255))
    d.rectangle([50, foot, 90, foot + 12], fill=(240, 240, 240, 255))      # the shoe: must stay rigid
    im.save(path)


@pytest.fixture
def spec(tmp_path):
    _figure(tmp_path / "a.png", 100, 160)
    _figure(tmp_path / "b.png", 100, 190)                                  # shin 90 instead of 60
    s = {"reference": "a", "poses": {
        "a": {"image": "a.png", "limbs": {"leg": [[60, 10], [60, 100], [60, 160]]}},
        "b": {"image": "b.png", "limbs": {"leg": [[60, 10], [60, 100], [60, 190]]},
              "masks": {"leg": {"1": [[40, 100], [110, 100], [110, 219], [40, 219]]}}}}}
    p = tmp_path / "pose.json"
    p.write_text(json.dumps(s))
    return p


def test_check_finds_the_long_shin_only(spec, tmp_path):
    r = json.loads(_cli.run(["gfx", "pose-check", spec, "--out", tmp_path / "r.json"], check=True).stdout)
    bad = {x["segment"]: x["factor"] for x in r["segments"] if not x["ok"]}
    assert not r["ok"] and 0 not in bad and abs(bad[1] - 2 / 3) < .01 and (tmp_path / "r.json").exists()


def test_a_bent_limb_is_not_a_short_limb():
    s = {"reference": "a", "poses": {"a": {"limbs": {"arm": [[0, 0], [0, 50], [0, 100]]}},
                                     "b": {"limbs": {"arm": [[0, 0], [30, 40], [70, 70]]}}}}
    assert pose.check(s)["ok"]                                              # 70 px tall instead of 100, same bones


def test_fit_shortens_the_shin_and_keeps_the_shoe(spec, tmp_path):
    r = pose.fit(str(spec), "b", str(tmp_path / "o.png"))
    assert r["fitted"] and not r["without_mask"]
    a = np.asarray(Image.open(tmp_path / "o.png"))
    ys = np.where((a[..., 3] > 128).any(1))[0]
    assert abs(ys.max() - 172) <= 1 and ys.min() == 10                      # foot where the reference has it
    assert abs(int((a[:, 85, 3] > 128).sum()) - 13) <= 1                    # shoe as thick as before


def test_unknown_limb_is_refused():
    with pytest.raises(ValueError):
        pose.check({"reference": "a", "poses": {"a": {"limbs": {}}, "b": {"limbs": {"tail": [[0, 0], [1, 1]]}}}})


def test_heights_ratio(tmp_path):
    for n, h in (("uno", 62), ("due", 64)):
        im = Image.new("RGBA", (40, 80))
        ImageDraw.Draw(im).rectangle([5, 8, 30, 8 + h - 1], fill=(9, 9, 9, 255))
        im.save(tmp_path / f"{n}.png")
    r = pose.heights([str(tmp_path / "uno.png"), str(tmp_path / "due.png")])
    assert r["reference"] == "uno" and r["frames"]["due"] == {"height": 64, "ratio": round(64 / 62, 4)}


def test_the_back_has_the_mirrored_head_of_the_front(tmp_path):
    front = Image.new("RGBA", (200, 400))
    d = ImageDraw.Draw(front)
    d.ellipse((60, 10, 140, 100), fill=(180, 0, 0, 255))
    d.polygon([(130, 20), (190, 40), (130, 60)], fill=(180, 0, 0, 255))      # a tuft on one side only
    d.rectangle((70, 95, 130, 390), fill=(90, 90, 90, 255))
    front.save(tmp_path / "fronte.png")
    front.transpose(Image.FLIP_LEFT_RIGHT).save(tmp_path / "giusta.png")
    front.save(tmp_path / "girata.png")
    good = pose.views(str(tmp_path / "fronte.png"), str(tmp_path / "giusta.png"), out=str(tmp_path / "foglio.png"))
    assert good["ok"] and good["agree"] > .97 and os.path.exists(good["sheet"])
    bad = pose.views(str(tmp_path / "fronte.png"), str(tmp_path / "girata.png"))
    assert not bad["ok"] and bad["not_mirrored"] > bad["agree"]


def _decal(tmp_path, yaw):
    f = Image.new("RGB", (200, 200), (40, 60, 80))
    ImageDraw.Draw(f).rectangle([80, 60, 120, 140], fill=(220, 220, 220))
    f.save(tmp_path / "f.png")
    Image.new("RGBA", (200, 200), (40, 60, 80, 255)).save(tmp_path / "p.png")
    s = {"front": {"image": "f.png", "axis": 100, "mark": [[80, 60], [120, 60], [120, 140], [80, 140]], "rows": [[40, 50, 40], [160, 50, 40]]},
         "pose": {"image": "p.png", "edge": [[0, 150], [199, 150]], "yaw": yaw}}
    (tmp_path / "d.json").write_text(json.dumps(s))
    return decal.apply(str(tmp_path / "d.json"), str(tmp_path / "o.png"))["box"]


def test_print_narrows_and_moves_to_the_edge_as_the_body_turns(tmp_path):
    a, b, c = (_decal(tmp_path, y) for y in (0, 40, 65))
    assert abs((a[2] - a[0]) - 41) <= 2 and abs((a[0] + a[2]) / 2 - 100) <= 2   # from the front: unchanged
    assert a[2] - a[0] > b[2] - b[0] > c[2] - c[0] > 5
    assert c[2] <= 151 and 150 - c[2] < 150 - a[2]                            # near the outline, never past it


def _band(tmp_path, yaw, bone):
    """a tattoo on a vertical forearm, then on a forearm at another angle"""
    f = Image.new("RGB", (120, 200), (230, 160, 120))
    ImageDraw.Draw(f).rectangle([52, 90, 68, 110], fill=(20, 40, 90))
    f.save(tmp_path / "f.png")
    Image.new("RGBA", (200, 200), (230, 160, 120, 255)).save(tmp_path / "p.png")
    s = {"front": {"image": "f.png", "mark": [[52, 90], [68, 90], [68, 110], [52, 110]], "bone": [[60, 40], [60, 160]], "rows": [[0, 20, 20], [1, 16, 16]]},
         "pose": {"image": "p.png", "bone": bone, "yaw": yaw}}
    (tmp_path / "w.json").write_text(json.dumps(s))
    return decal.apply(str(tmp_path / "w.json"), str(tmp_path / "w.png"))["box"]


def test_a_tattoo_follows_the_limb(tmp_path):
    down = [[100, 40], [100, 160]]
    b = _band(tmp_path, 0, down)
    assert abs(b[0] - 92) <= 1 and abs(b[2] - 109) <= 1 and abs(b[1] - 90) <= 1       # same view: same place
    r, l = _band(tmp_path, 50, down), _band(tmp_path, -50, down)
    assert r[0] > 100 and l[2] < 101 and r[2] - r[0] < 17                              # one turn each side, narrower
    assert abs((r[0] + r[2]) + (l[0] + l[2]) - 402) <= 3                               # and symmetric
    h = _band(tmp_path, 0, [[40, 100], [160, 100]])                                    # arm held out: the mark turns with it
    assert abs((h[2] - h[0]) - 21) <= 2 and abs((h[3] - h[1]) - 17) <= 2


def test_yaw_from_buckle():
    y = np.radians(64)
    half = decal.section(52, 43, y)[1][-1]
    assert abs(decal.yaw_from_mark(52, 43, half, 43 * np.sin(y)) - 64) <= 1


def test_relight_reflects_only_on_the_floor():
    img = np.full((120, 160, 3), 60, np.float32)
    img[20:40, 60:100] = (255, 40, 40)                                      # a red sign
    floor = np.zeros((120, 160), np.float32)
    floor[70:] = 1
    s = {"wet": .4, "glow": 0, "vignette": 0}
    dry, wet = lighting.relight(img, {**s, "wet": 0}, floor), lighting.relight(img, s, floor)
    assert np.allclose(dry[:60], wet[:60]) and (wet[95:115, 80, 0] - wet[95:115, 80, 1]).max() > 5
    lamp = lighting.relight(img, {**s, "ambient": [.5] * 3, "lamps": [{"x": .2, "y": .8, "radius": .2, "color": [255, 255, 255], "strength": 1}]})
    assert lamp[96, 24].mean() > 1.5 * lamp[96, 150].mean()


def test_tone_and_material_colours(tmp_path):
    a = np.full((100, 100, 3), (90, 130, 180), np.uint8)
    a[:, 50:] = (240, 130, 60)
    a[::10] = 5                                                            # ink lines
    b = a.copy()
    b[:, :50] = np.where(b[:, :50] > 10, np.array((70, 145, 190), np.uint8), b[:, :50])
    Image.fromarray(a).save(tmp_path / "a.png")
    Image.fromarray(b).save(tmp_path / "b.png")
    lighting.regions(str(tmp_path / "a.png"), str(tmp_path / "b.png"), ["#5a82b4", "#f0823c"], str(tmp_path / "o.png"))
    o = np.asarray(Image.open(tmp_path / "o.png")).astype(int)
    assert np.abs(o[15, 20] - (70, 145, 190)).max() <= 3 and np.abs(o[15, 80] - (240, 130, 60)).max() <= 3
    assert o[20, 20].max() < 20                                              # the ink stays ink, with no tint
    lighting.tone(str(tmp_path / "a.png"), str(tmp_path / "b.png"), str(tmp_path / "t.png"), 1)
    t = np.asarray(Image.open(tmp_path / "t.png")).astype(float)
    assert abs(t[:, 10:40, 0].mean() - b[:, 10:40, 0].mean()) < 3


def test_redraw_job_is_checked_before_loading_the_model(tmp_path):
    Image.new("RGB", (32, 32)).save(tmp_path / "g.png")
    job = {"images": [{"out": "o.png", "size": [432, 690], "refs": ["g.png"], "character": None, "prompt": "x"}]}
    p = tmp_path / "j.json"
    p.write_text(json.dumps(job))
    with pytest.raises(ValueError, match="multipli di 16"):
        _cli.run(["gfx", "redraw", p, "--dry-run"])
    job["images"][0]["size"] = [432, 688]
    p.write_text(json.dumps(job))
    assert json.loads(_cli.run(["gfx", "redraw", p, "--dry-run"], check=True).stdout)["images"][0]["steps"] == 4
    with pytest.raises(ValueError, match="REMASTER_MODEL_KLEIN"):
        _cli.run(["gfx", "redraw", p, "--model", str(tmp_path / "none")])
    assert klein.TILE == 16 and modelli.lookup("flux-2-klein-4b.safetensors")["licenza"] == "Apache-2.0"


def test_examples_are_valid():
    s = json.load(open(os.path.join(REF, "pose.example.json"), encoding="utf-8"))
    r = pose.check(s)
    assert {x["segment"] for x in r["segments"] if not x["ok"]} >= {1}
    for n in ("decal", "decal-arto", "luci", "ridisegno"):
        json.load(open(os.path.join(REF, f"{n}.example.json"), encoding="utf-8"))


def test_faithful_keeps_strokes_and_undoes_inventions(tmp_path):
    ref = np.full((300, 480, 3), (150, 70, 50), np.uint8)
    ref[:, 240:] = (90, 90, 95)
    new = np.clip(ref.astype(int) + (40, 60, 20), 0, 255).astype(np.uint8)      # other colours
    new[40:260:20, 20:200] = (30, 20, 20)                                       # thin strokes: welcome
    new[100:200, 330:390] = (240, 240, 60)                                      # something that was not there
    ref[:, :12], new[100:200:8, 2:12] = 0, 60                                   # black border, hatched by the model
    new[250:256, 420:426] = (90, 20, 20)                                        # a small one, found by eye
    Image.fromarray(ref).save(tmp_path / "ref.png")
    Image.fromarray(new).save(tmp_path / "new.png")
    r = lighting.faithful(str(tmp_path / "new.png"), str(tmp_path / "ref.png"), str(tmp_path / "o.png"), restore=[(.85, .8, .92, .9)])
    o = np.asarray(Image.open(tmp_path / "o.png")).astype(int)
    assert 0 < r["from_original"] < .5
    assert abs(o[150, 360] - ref[150, 360]).max() < 6 and abs(o[252, 423] - ref[252, 423]).max() < 6
    assert o[:, 2:9].max() < 8
    assert o[60, 100].sum() < ref[60, 100].sum() - 60          # the stroke is there
    assert abs(o[50, 100] - ref[50, 100]).max() < 25           # on the colour of the original


def test_haze_beams_and_the_brake_on_pale_walls():
    img = np.full((120, 240, 3), 200, np.float32)
    s = {"ambient": [.8] * 3, "vignette": 0, "glow": 1}
    base = lighting.relight(img, s)
    haze = lighting.relight(img, {**s, "haze": {"strength": .5, "color": [0, 0, 255], "to": .5}})
    assert haze[2, 120, 0] < base[2, 120, 0] - 20 and abs(haze[100, 120, 0] - base[100, 120, 0]) < 2
    beam = lighting.relight(img * .3, {**s, "beams": [{"from": [1, 0, .05], "to": [1, 1, .1], "color": [255, 255, 255], "strength": .3}]})
    dark = lighting.relight(img * .3, s)
    assert beam[60, 120, 0] > dark[60, 120, 0] + 15 and abs(beam[60, 20, 0] - dark[60, 20, 0]) < 2
    lamp = {**s, "lamps": [{"x": 1, "y": .5, "radius": .5, "color": [255, 220, 160], "strength": 1}]}
    burnt, held = lighting.relight(img, lamp), lighting.relight(img, {**lamp, "knee": .75})
    assert burnt[60, 120].max() > 250 > held[60, 120].max() > held[60, 5].max()
