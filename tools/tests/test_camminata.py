"""One walking motion for every direction, and the training set from the reviews (synthetic drawings)."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import _cli  # noqa: E402
from remaster_tools import trainset, walk  # noqa: E402

REF = os.path.join(os.path.dirname(__file__), "..", "..", "references")
STEP = json.load(open(os.path.join(REF, "passo.example.json"), encoding="utf-8"))
BLUE, RED, SKIN, WHITE = (60, 110, 200, 255), (190, 40, 40, 255), (240, 180, 140, 255), (245, 245, 245, 255)


def _limbs(d, x, top, w, parts):
    for h, c in parts:
        d.rectangle([x - w, top, x + w, top + h], fill=c)
        top += h


@pytest.fixture(scope="module")
def puppet(tmp_path_factory):
    """157 px tall: a quarter of the size the constants were tuned on"""
    t = tmp_path_factory.mktemp("walk")
    side, body, front = (Image.new("RGBA", (120, 176)) for _ in range(3))
    for im in (side, body, front):
        d = ImageDraw.Draw(im)
        d.ellipse([50, 5, 70, 34], fill=SKIN)
        d.rectangle([48, 34, 72, 84], fill=RED)
    d = ImageDraw.Draw(side)
    _limbs(d, 60, 84, 8, [(66, BLUE)])
    d.rectangle([52, 150, 82, 158], fill=WHITE)
    _limbs(d, 40, 40, 4, [(48, RED), (12, SKIN)])
    d = ImageDraw.Draw(front)
    d.rectangle([44, 34, 76, 92], fill=RED)
    for x, s in ((52, -1), (68, 1)):
        _limbs(d, x, 92, 7, [(48, BLUE)])
        d.rectangle([x - 7 + 2 * s, 140, x + 7 + 2 * s, 152], fill=WHITE)
    for x in (38, 82):
        _limbs(d, x, 38, 4, [(48, RED), (12, SKIN)])
    for im, n in ((side, "s"), (body, "b"), (front, "f")):
        im.save(t / f"{n}.png")
    leg = lambda x: {"mask": [[x - 8, 90], [x + 8, 90], [x + 8, 140], [x - 8, 140]], "joints": [[x, 92], [x, 114], [x, 139]],  # noqa: E731
                     "shoe": [[x - 12, 140], [x + 12, 140], [x + 12, 153], [x - 12, 153]]}
    arm = lambda x: {"mask": [[x - 6, 36], [x + 5.5, 36], [x + 5.5, 100], [x - 6, 100]], "joints": [[x, 40], [x, 62], [x, 85], [x, 98]]}  # noqa: E731
    face = {"image": "f.png", "height": 157, "axis": 60, "half_width": 16, "neck": 34, "chest": 54, "waist": 75, "crotch": 92, "ground": 152,
            "arm_left": arm(38), "arm_right": arm(82), "leg_left": leg(52), "leg_right": leg(68)}
    spec = {"motion": STEP, "views": {
        "right": {"image": "s.png", "body": "b.png", "height": 157, "ground": 160,
                  "leg": {"mask": [[50, 82], [70, 82], [84, 149], [84, 160], [50, 160]], "joints": [[60, 86], [60, 118], [60, 148]], "foot": [[52, 158], [70, 158], [82, 158]]},
                  "arm": {"mask": [[34, 38], [46, 38], [46, 102], [34, 102]], "joints": [[40, 42], [40, 64], [40, 88]], "pivot": [58, 42]},
                  "far_shoulder": [62, 42], "spine": {"x": 60, "head": 15, "neck": 34, "shoulder": 42, "waist": 76, "hip": 84}},
        "left": {"mirror": "right"}, "front": {"facing": "front", **face}, "back": {"facing": "back", **face}}}
    p = t / "w.json"
    p.write_text(json.dumps(spec))
    return p


def test_every_direction_from_one_motion(puppet, tmp_path):
    r = json.loads(_cli.run(["gfx", "walk", puppet, "--out", tmp_path, "--frames", 4], check=True).stdout)
    assert set(r["views"]) == {"right", "left", "front", "back"} and not any(v["cut_at_the_border"] for v in r["views"].values())
    a = [np.asarray(Image.open(tmp_path / "right" / f"0{i}.png")).astype(int) for i in range(4)]
    b = np.asarray(Image.open(tmp_path / "left" / "00.png")).astype(int)
    assert np.abs(a[0] - b[:, ::-1]).max() <= 1                                # with nothing printed, left is the mirror of right
    assert Image.open(tmp_path / "right.png").size == (480, 176)
    for q in a:                                                                # the lowest foot stays on the ground
        assert abs(np.where((q[..., 3] > 128).any(1))[0].max() - 160) <= 2


def test_the_cycle_closes_and_the_other_leg_does_the_same(puppet):
    m = walk.Motion(STEP)
    assert np.allclose(m.leg(0), m.leg(1)) and np.allclose(m.leg(0), STEP["legs"][0]) and np.allclose(m.leg(.5), STEP["legs"][3])
    assert abs(m.leg(.999)[0] - m.leg(.001)[0]) < .5
    a, b = m.arm_angles(0), m.arm_angles(.5)
    assert a[0] < 0 < b[0]                                                      # leg in front, arm of the same side behind
    v, _ = walk.load(str(puppet))
    assert np.abs(v["front"](0.) - v["front"](1.)).max() < 1e-3


def test_bones_keep_their_length_in_every_pose():
    for an in ((0, 25, 3), (0, 2, -54), (0, -10, -24)):
        s, p, _ = walk.axis((0, 0), [50, 40], [*an, an[-1]], 20, 30, 4)
        k = [int(np.searchsorted(s, v)) for v in (0, 50, 90)]
        assert abs(np.hypot(*np.diff(p[k[0]:k[2] + 1], axis=0).T).sum() - 90) < 1.5


def test_facing_views_use_depth(puppet):
    """in front view the leg left behind is shorter on the picture and its shoe is higher"""
    v, _ = walk.load(str(puppet))
    f = v["front"](1 / 6)                                                       # left foot planted, right foot lifted behind
    white = (f[..., 3] > .5) & (f[..., :3].min(2) > 170)
    low = [np.where(white[:, s].any(1))[0].max() for s in (slice(0, 54), slice(67, 120))]    # away from the middle, where they overlap
    assert low[0] - low[1] >= 2


def test_hands_on_the_hips_and_bare_legs(puppet, tmp_path):
    """arms that do not swing stay with the trunk, and under a bare leg the shoe leaves no gap"""
    s = json.load(open(puppet))
    for v in ("front", "back"):
        for k in ("arm_left", "arm_right"):
            s["views"][v].pop(k)
        s["views"][v].update(lap=4, sole=False)
    p = os.path.join(os.path.dirname(str(puppet)), "hips.json")
    json.dump(s, open(p, "w"))
    v = walk.load(p)[0]
    for k in ("front", "back"):
        f = v[k](0.)
        assert f[..., 3].max() > .9 and np.abs(f - v[k](1.)).max() < 1e-3


def test_a_limb_can_be_its_own_picture_and_long_shoes_are_not_cut(puppet, tmp_path):
    s = json.loads(puppet.read_text())
    im = Image.new("RGBA", (120, 176))
    d = ImageDraw.Draw(im)
    _limbs(d, 60, 84, 8, [(66, BLUE)])
    d.rectangle([52, 150, 100, 158], fill=WHITE)                                # a shoe twice as long
    im.save(puppet.parent / "leg.png")
    v = s["views"]["right"]
    v["leg"] = {k: q for k, q in v["leg"].items() if k != "mask"} | {"image": "leg.png"}
    p = puppet.parent / "w2.json"
    p.write_text(json.dumps(s))
    f = walk.load(str(p))[0]["right"](1 / 3)
    x = np.where(((f[..., 3] > .5) & (f[..., :3].min(2) > 230)).any(0))[0]
    assert x.max() - x.min() >= 45


def test_three_quarters_have_two_different_sides(puppet):
    s = json.loads(puppet.read_text())
    v = s["views"]["right"]
    im = Image.new("RGBA", (120, 176))
    ImageDraw.Draw(im).rectangle([36, 40, 44, 100], fill=(20, 230, 230, 255))                 # the other sleeve has its own colour
    im.save(puppet.parent / "arm_far.png")
    v["far_arm"] = {"image": "arm_far.png", "joints": v["arm"]["joints"]}
    v["far_hip"] = [v["leg"]["joints"][0][0] + 14, v["leg"]["joints"][0][1]]
    own = json.loads(json.dumps(v))
    own["faces"] = "left"
    s["views"]["left"] = own
    p = puppet.parent / "w3.json"
    p.write_text(json.dumps(s))
    views, plain = walk.load(str(p))[0], walk.load(str(puppet))[0]["right"](.25)
    f = views["right"](.25)
    cyan = lambda a: ((a[..., 3] > .5) & (a[..., 1] > 1.5 * a[..., 0].clip(1)) & (a[..., 2] > 120) & (abs(a[..., 1] - a[..., 2]) < 12)).sum()  # noqa: E731
    assert cyan(f) > 40 and cyan(plain) == 0
    feet = lambda a: np.ptp(np.where(a[-30:, :, 3].max(0) > .5)[0])  # noqa: E731
    assert feet(f) != feet(plain)
    assert np.allclose(views["left"](.25), f[:, ::-1], atol=1e-3)                              # prepared facing right, shown facing left


def test_the_face_looks_around(puppet):
    s = json.loads(puppet.read_text())
    s["motion"] = {**STEP, "look": {"phase": 0, "head": 20, "lid": 0, "blink": 1}, "weight": {"shoulders": 0, "pelvis": 0, "sway": 0}, "spine": {"bounce": 0}}
    s["views"]["front"]["head"] = {"axis": 60, "half_depth": 10, "skin": SKIN[:3], "shape": [[5, 3], [12, 10], [28, 10], [33, 3]],
                                   "eyes": [{"shape": [[52, 14], [68, 14], [68, 22], [52, 22]], "pupil": [60, 18, 3], "travel": [-5, 5], "ink": .3}]}
    p = puppet.parent / "w3.json"
    p.write_text(json.dumps(s))
    f, seen = walk.load(str(p))[0]["front"], {}
    for t in (0, .25, .5):
        o = f(t)[4:34, 48:73]
        d = (o[..., 3] > .9) & (o[..., :3].max(2) < 150)
        seen[t] = np.where(d)[1].mean() if d.any() else None
        w = (o[..., :3].min(2) > 200).sum()
        assert (w == 0) if t == .25 else w > 20                                 # eyes shut while they cross
    assert seen[0] - seen[.5] > 8


def test_from_behind_the_head_slides_the_other_way():
    img = np.zeros((40, 40, 4), np.float32)
    img[5:35, 8:32] = (200, 200, 200, 1)
    img[18:22, 19:21, :3] = 0
    h = {"axis": 20, "half_depth": 12, "skin": [0, 0, 0], "shape": [[4, 12], [36, 12]]}
    x = [np.where((walk.look(img, h, (0, y, 0))[20, 10:30, 0] < 100))[0].mean() for y in (15, -15)]
    assert x[0] - x[1] > 3
    assert np.allclose(walk.look(img, h, (0, 15, 0))[..., 3], img[..., 3], atol=.02)   # the outline does not move


def test_a_profile_is_needed(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps({"motion": STEP, "views": {}}))
    with pytest.raises(ValueError, match="profilo"):
        walk.load(str(tmp_path / "x.json"))


def test_training_set(tmp_path):
    for i, c in enumerate(("red", "blue", "green", "red")):
        Image.new("RGB", (64, 48), c).save(tmp_path / f"{i}.png")
    it = [{"image": "0.png", "verdict": "approvata", "rights": "proprie", "caption": "a pier"},
          {"image": "1.png", "verdict": "approvata", "rights": "licenza del gioco", "caption": "a man", "subject": "tizio", "holdout": True},
          {"image": "2.png", "verdict": "bocciata", "rights": "proprie", "caption": "x", "reason": "volto diverso"},
          {"image": "3.png", "verdict": "approvata", "rights": "proprie", "caption": "again"}]
    p = tmp_path / "a.json"
    p.write_text(json.dumps({"triggers": {"stile": "inkscene"}, "items": it}))
    r = json.loads(_cli.run(["gfx", "train-set", p, "--out", tmp_path / "o"], check=True).stdout)
    assert r["counts"] == {"stile/addestramento": 1, "tizio/prova": 1, "stile/bocciate": 1} and r["public_release"] is False and r["notes"]
    assert next((tmp_path / "o/stile/addestramento").glob("*.txt")).read_text() == "inkscene, a pier\n"
    it[2].pop("reason")
    p.write_text(json.dumps({"items": it}))
    with pytest.raises(ValueError, match="motivo"):
        trainset.build(str(p), str(tmp_path / "o2"))


def test_redrawn_frames_enter_the_pack(tmp_path):
    from remaster_tools import rawframe
    pal, out = bytes(range(256)) * 3, tmp_path / "spr"
    os.makedirs(out)
    fr = []
    for i in range(3):
        px = np.zeros((20, 10), np.uint8)
        px[4:18, 3:7] = 5 + i
        f = rawframe.RawFrame(10, 20, 0, pal, px)
        rawframe.write_raw(str(tmp_path / f"{i}.raw"), f)
        a = np.zeros((120, 60, 4), np.uint8)
        a[24:102, 12:36] = 255          # one pixel left of the original and one shorter
        Image.fromarray(a, "RGBA").save(tmp_path / f"{i}.png")
        fr.append(f)
    (out / f"{fr[0].key}.jpg").write_bytes(b"x")
    rawframe.write_index(str(out / "index.dat"), 3, [(fr[2].key, 0, 10, 20)], [pal])
    spec = {"roomlight": True, "groups": [{"name": "destra", "dx": 0, "frames": [{"raw": "0.raw", "image": "0.png"}, {"raw": "1.raw", "image": "1.png"}]}]}
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec))
    r = json.loads(_cli.run(["gfx", "pack-frames", p, "--out", out], check=True).stdout)
    assert (r["packed"], r["indexed"]) == (2, 3) and r["groups"][0]["head_off"] == 1 and r["groups"][0]["feet_off"] == 1
    assert {e[0] for e in rawframe.read_index(str(out / "index.dat"))["entries"]} == {f.key for f in fr}
    assert (out / "freeform.tsv").read_text().split() == sorted([fr[0].key, fr[1].key]) == (out / "roomlight.tsv").read_text().split()
    assert not (out / f"{fr[0].key}.jpg").exists()
    spec["groups"][0].update(dx=1, dy=1)
    p.write_text(json.dumps(spec))
    g = framepack_groups(p, out)
    assert g["head_off"] == 0 and g["feet_off"] == 0 and not g["cut_at_the_border"]
    assert len((out / "freeform.tsv").read_text().split()) == 2         # not listed twice
    spec["groups"][0]["dx"] = 6
    p.write_text(json.dumps(spec))
    assert len(framepack_groups(p, out)["cut_at_the_border"]) == 2


def test_poses_in_between_enter_the_pack(tmp_path):
    from remaster_tools import framepack, rawframe
    pal, keys = bytes(range(256)) * 3, []
    for i in range(3):
        px = np.zeros((20, 10), np.uint8)
        px[4:18, 3:7] = 5 + i
        f = rawframe.RawFrame(10, 20, 0, pal, px)
        rawframe.write_raw(str(tmp_path / f"{i}.raw"), f)
        keys.append(f.key)
    for i in range(6):
        a = np.zeros((60, 30, 4), np.uint8)
        a[12:54, 6 + i:20 + i] = 255
        Image.fromarray(a, "RGBA").save(tmp_path / f"p{i}.png")
    g = {"name": "right", "frames": [{"raw": f"{i}.raw", "image": f"p{j}.png"} for i, j in enumerate((0, 3, 5))],
         "fluid": {"name": "hero-right", "images": [f"p{i}.png" for i in range(6)], "at": [0, 3, None]}}       # the third one stands still
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"scale": 3, "groups": [g]}))
    r = framepack.pack(str(p), str(tmp_path / "spr"))
    assert r["groups"][0]["in_between"] == {"pictures": 6, "cut_at_the_border": []}
    assert sorted(os.listdir(tmp_path / "spr/fluid")) == [f"hero-right-{i:02d}.png" for i in range(6)]
    assert set((tmp_path / "spr/fluid.tsv").read_text().split("\n")) - {""} == {f"{keys[0]}\thero-right\t6\t0", f"{keys[1]}\thero-right\t6\t3"}
    g["fluid"]["at"] = [0, 6, None]
    p.write_text(json.dumps({"scale": 3, "groups": [g]}))
    with pytest.raises(ValueError, match="fluid"):
        framepack.pack(str(p), str(tmp_path / "spr2"))


def framepack_groups(spec, out):
    from remaster_tools import framepack
    return framepack.pack(str(spec), str(out))["groups"][0]


def test_examples_are_valid():
    s = json.load(open(os.path.join(REF, "camminata.example.json"), encoding="utf-8"))
    assert {"destra", "sinistra", "fronte"} == set(s["views"]) and os.path.exists(os.path.join(REF, s["motion"]))
    json.load(open(os.path.join(REF, "addestramento.example.json"), encoding="utf-8"))
    assert json.load(open(os.path.join(REF, "fotogrammi.example.json"), encoding="utf-8"))["groups"][0]["frames"]


def test_pack_fill_adds_only_what_is_missing(tmp_path):
    from remaster_tools import framepack, rawframe
    raw, hd, out = (tmp_path / n for n in ("raw", "hd", "out"))
    raw.mkdir(), hd.mkdir()
    keys = []
    for k in range(3):
        fr = rawframe.RawFrame(4, 5, 0, bytes([k] * 768), np.full((5, 4), k + 1, np.uint8))
        rawframe.write_raw(str(raw / (fr.key + ".raw")), fr)
        keys.append(fr.key)
        if k < 2:
            Image.new("RGBA", (12, 15), (k, 0, 0, 255)).save(hd / (fr.key + ".png"))
    assert framepack.fill(str(raw), str(hd), str(out))["without_picture"] == [keys[2]]
    (out / (keys[0] + ".png")).write_bytes(b"approved")
    Image.new("RGBA", (12, 15)).save(hd / (keys[2] + ".png"))
    r = framepack.fill(str(raw), str(hd), str(out))
    assert r["added"] == 1 and r["indexed"] == 3
    assert (out / (keys[0] + ".png")).read_bytes() == b"approved"
    assert sorted((out / "roomlight.tsv").read_text().split()) == sorted(keys)


def test_small_version_comes_from_the_big_drawings(tmp_path):
    from remaster_tools import framepack, rawframe
    frames = []
    for k in range(3):
        px = np.zeros((32, 16), np.uint8)
        px[2:32, 5 + k % 2:10 + k % 2] = k + 1
        r = rawframe.RawFrame(16, 32, 0, bytes(range(256)) * 3, px)
        rawframe.write_raw(str(tmp_path / f"{k}.raw"), r)
        big = Image.new("RGBA", (480, 640))
        big.paste((200, 40, 30, 255), (200, 20, 280, 620))
        big.save(tmp_path / f"{k}.png")
        frames.append({"raw": f"{k}.raw", "big": f"{k}.png"})
    (tmp_path / "s.json").write_text(json.dumps({"groups": [{"name": "right", "frames": frames}]}))
    g = framepack.small(str(tmp_path / "s.json"), str(tmp_path / "d"), str(tmp_path / "o"))["groups"][0]
    assert g["cut_at_the_border"] == [] and abs(g["feet_off"]) < .5
    im = Image.open(next((tmp_path / "o").glob("*.png")))
    assert im.size == (48, 96) and im.getbbox()[1] in (5, 6, 7) and im.getpixel(((im.getbbox()[0] + im.getbbox()[2]) // 2, 50)) == (200, 40, 30, 255)

    # an introduction that uses a frame of a walk already animated does not take the animation away
    key = rawframe.read_raw(str(tmp_path / "0.raw")).key
    (tmp_path / "o" / "fluid.tsv").write_text(f"{key}\thero-right\t24\t4\n")
    before = (tmp_path / "o" / f"{key}.png").read_bytes()
    Image.new("RGBA", (480, 640), (0, 0, 255, 255)).save(tmp_path / "0.png")
    got = framepack.small(str(tmp_path / "s.json"), str(tmp_path / "d"), str(tmp_path / "o"))
    assert got["already_animated"] == [key]
    assert key in (tmp_path / "o" / "fluid.tsv").read_text() and (tmp_path / "o" / f"{key}.png").read_bytes() == before


def test_small_version_of_somebody_who_walks_away(tmp_path):
    """every frame smaller than the one before, and the foot in front chosen by the silhouette"""
    from remaster_tools import framepack, rawframe

    def man(k, right):
        im = Image.new("RGBA", (48 * k, 64 * k))
        d = ImageDraw.Draw(im)
        d.rectangle([20 * k, 2 * k, 28 * k - 1, 44 * k - 1], fill=(200, 40, 30, 255))
        d.rectangle([(26 if right else 12) * k, 44 * k, (36 if right else 22) * k - 1, 62 * k - 1], fill=(200, 40, 30, 255))
        return im
    man(10, False).save(tmp_path / "l.png")
    man(10, True).save(tmp_path / "r.png")
    frames = []
    for n, z in enumerate((1., .75, .5)):
        a = np.asarray(man(1, n % 2 == 1).resize((round(48 * z), round(64 * z)), Image.NEAREST).getchannel("A")) > 127
        rawframe.write_raw(str(tmp_path / f"{n}.raw"), rawframe.RawFrame(a.shape[1], a.shape[0], 0, bytes(range(256)) * 3, (a * 9).astype(np.uint8)))
        frames.append({"raw": f"{n}.raw", "big": ["l.png", "r.png"]})
    (tmp_path / "s.json").write_text(json.dumps({"groups": [{"name": "away", "each": True, "frames": frames}]}))
    framepack.small(str(tmp_path / "s.json"), str(tmp_path / "d"), str(tmp_path / "o"))
    for n in range(3):
        r = rawframe.read_raw(str(tmp_path / f"{n}.raw"))
        got = np.asarray(Image.open(tmp_path / "o" / f"{r.key}.png").getchannel("A").resize((r.w, r.h), Image.BOX)) > 127
        want = r.pixels > 0
        assert (got & want).sum() / (got | want).sum() > .85


def _side(puppet, **more):
    s = json.loads(puppet.read_text())
    v = next(k for k, x in s["views"].items() if "spine" in x)
    s["views"] = {v: {**s["views"][v], **more}}
    f = os.path.join(os.path.dirname(str(puppet)), "side.json")
    json.dump(s, open(f, "w"))
    fn = walk.load(f)[0][v]
    return getattr(fn, "func", fn).__self__


def test_chest_and_pelvis_are_solid_blocks(puppet):
    """distances inside a block do not change: the trunk is neither jelly nor a sheet that waves"""
    v = _side(puppet)
    sp = v.s["spine"]
    ribs = sp["shoulder"] + .55 * (sp["waist"] - sp["shoulder"])
    for t in np.arange(0, 1, .1):
        f = v._spine(t)
        a, b = (np.array(v._at(60, y, f, False)) for y in (sp["shoulder"], ribs))
        assert abs(np.hypot(*(a - b)) - (ribs - sp["shoulder"])) < .02 * (ribs - sp["shoulder"]) + .1


def test_the_surface_turns_and_the_outline_stays(puppet):
    v = _side(puppet)
    y = int(v.s["spine"]["shoulder"]) + 4
    f = v._spine(.04)                                                    # near leg in front: the near shoulder goes back
    mid, half = v.mid[y], v.half[y]
    slide = [v._at(mid + k * half, y, f)[0] - v._at(mid + k * half, y, f, False)[0] for k in (-.99, 0, .99)]
    assert slide[1] < -.5 and abs(slide[1]) > 3 * abs(slide[0]) and abs(slide[1]) > 3 * abs(slide[2])
    _, size = v._slide(np.full(v.shape[0], 20.))
    assert 1 < size[y] < 1.12


def test_a_mark_on_the_skin_goes_where_its_point_goes(puppet):
    v = _side(puppet, angle=60)
    y, x = int(v.s["spine"]["shoulder"]) + 6, 58
    dot = np.zeros((*v.shape[:2], 4), np.float32)
    dot[y - 1:y + 2, x - 1:x + 2] = 1
    for t in (0, .2, .55, .8):
        f = v._spine(t)
        a = v._bent(v._turned(dot, f[3]), f)[..., 3]
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        px, py = v._at(x, y, f)
        assert abs((a * xx).sum() / a.sum() - px) < .8 and abs((a * yy).sum() / a.sum() - py) < .8


def test_slivers_beside_an_arm_go_and_a_hand_stays():
    a = np.zeros((200, 100, 4), np.float32)
    a[10:150, 20:60] = (14, 14, 14, 1)
    a[14:146, 24:56] = (240, 150, 60, 1)                 # the arm, with its ink
    a[70:74, 30:50] = (14, 14, 14, 1)
    a[80:90, 30:40] = (90, 40, 30, 1)                    # a dark palm in the middle: another colour, not on the cut
    a[100:140, 60:80] = (14, 14, 14, 1)
    a[104:114, 73:80] = (60, 120, 200, 1)                # trousers caught by the mask
    cut = np.zeros(a.shape[:2], bool)
    cut[90:150, 76:82] = True
    o = walk._crumbs(a, cut, 5)
    assert o[109, 76, 3] < .05 and o[125, 78, 3] < .05
    assert np.allclose(o[85, 35], a[85, 35], atol=.01) and np.allclose(o[30, 21], a[30, 21], atol=.2)
