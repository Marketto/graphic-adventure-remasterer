"""Hair and cloth dragged by the body: late, elastic, without seams (synthetic drawings)."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import follow  # noqa: E402

T = np.arange(follow.N) / follow.N
SWAY = np.stack([10 * np.cos(2 * np.pi * T), np.zeros(follow.N)], 1)
HAIR = {"name": "hair", "mask": [[20, 20], [60, 20], [60, 110], [20, 110]], "root": [[20, 20], [60, 20]], "length": 90}


def _img(draw):
    im = Image.new("RGBA", (120, 160))
    draw(ImageDraw.Draw(im))
    a = np.asarray(im).astype(np.float32)
    a[..., 3] /= 255
    a[..., :3] *= a[..., 3:]
    return a


def _lock(d):
    d.rectangle([20, 20, 59, 109], fill=(150, 40, 30, 255))
    d.rectangle([60, 10, 90, 150], fill=(40, 90, 200, 255))


def test_the_spring_is_late_and_closes():
    z = follow.spring(SWAY, 1.8, .3)
    assert abs(z.mean()) < 1e-9 and abs(z[0, 0] - z[-1, 0]) < abs(z).max() * .15
    stiff, loose = (abs(follow.spring(SWAY, w, .3)).max() for w in (6, 1.8))
    assert stiff < loose                                       # short and light things stay with the body
    twice = np.stack([10 * np.cos(4 * np.pi * T), 0 * T], 1)
    assert abs(follow.spring(twice, 2., .15)).max() > abs(follow.spring(twice, 2., .6)).max()
    assert abs(follow.spring(np.ones((follow.N, 2)) * 7, 1.8, .3)).max() < 1e-9


def test_the_root_stays_and_the_tip_moves():
    a = _img(_lock)
    f = follow.Follow(a, [HAIR]).drive(lambda x, y: SWAY)
    left = lambda o, y: np.where(o[y, :, 3] > .5)[0].min()  # noqa: E731
    tips, roots = zip(*((left(f.at(t), 100), left(f.at(t), 24)) for t in T[::8]))
    assert np.ptp(tips) >= 5 and np.ptp(roots) <= 1
    assert np.allclose(f.at(0.), f.at(1.), atol=1e-3)
    for t in T[::8]:
        o = f.at(t)
        assert (o[12:148, 62:89, 3] > .99).all() and np.allclose(o[115:145, 65:85, :3], a[115:145, 65:85, :3], atol=1)       # the body is not touched
        assert o[30:80, 52:62, 3].min() > .92                                    # no hole where hair and body meet


def test_behind_the_body_there_is_no_seam():
    a = _img(_lock)
    f = follow.Follow(a, [{**HAIR, "behind": True}]).drive(lambda x, y: SWAY)
    for t in T[::8]:
        o = f.at(t)
        assert (o[12:148, 62:89, 3] > .99).all() and np.allclose(o[30:100, 64:85, :3], a[30:100, 64:85, :3], atol=1)
        assert o[30:80, 50:64, 3].min() > .93


def test_limits_are_kept():
    a = _img(_lock)
    f = follow.Follow(a, [{**HAIR, "gain": 50, "most": 6}]).drive(lambda x, y: SWAY)
    assert np.hypot(*f.r[0].move.T).max() == pytest.approx(6)
    for bad in ({"mask": HAIR["mask"]}, {**HAIR, "kind": "x"}, {**HAIR, "mask": [[100, 0], [110, 0], [110, 5]]}, {**HAIR, "length": 0}, {**HAIR, "damping": 0},
                {**HAIR, "root": [[20, 20], [20, 20]]}, {**HAIR, "tones": {"in": ["#000000"]}}, {**HAIR, "legs": 1}, {"kind": "soft", "image": "x.png"}):
        with pytest.raises(ValueError):
            follow.Follow(a, [{**bad, "name": "b"}])


def test_a_rough_mask_takes_only_the_hair():
    a = _img(_lock)
    rough = {**HAIR, "mask": [[10, 15], [85, 15], [85, 112], [10, 112]], "tones": {"in": ["#96281e"], "out": ["#285ac8"]}}
    r = follow.Follow(a, [rough]).r[0]
    oy, ox = r.box[0].start, r.box[1].start
    assert r.img[60 - oy, 40 - ox, 3] > .9 and r.img[60 - oy, 75 - ox, 3] < .1


def test_a_skirt_opens_with_the_legs_and_a_belly_moves_inside():
    a = _img(lambda d: d.rectangle([40, 40, 80, 100], fill=(30, 120, 40, 255)))
    skirt = {"name": "skirt", "mask": [[38, 40], [82, 40], [82, 102], [38, 102]], "root": [[40, 40], [80, 40]], "length": 60, "legs": 1, "gain": 0}
    o = follow.Follow(a, [skirt], opening=.25).drive(lambda x, y: SWAY).at(0, (-.2, .25))
    x = np.where(o[97, :, 3] > .5)[0]
    assert x.min() < 34 and x.max() > 88 and np.where(o[44, :, 3] > .5)[0].min() in (39, 40, 41)
    soft = {"name": "belly", "kind": "soft", "mask": [[42, 45], [78, 45], [78, 95], [42, 95]], "most": 5}
    b = _img(lambda d: (d.rectangle([40, 40, 80, 100], fill=(30, 120, 40, 255)), d.ellipse([57, 67, 63, 73], fill=(255, 255, 255, 255))))
    f = follow.Follow(b, [soft]).drive(lambda x, y: SWAY[:, ::-1])
    row = [np.average(np.arange(160), weights=f.at(t)[..., 0].sum(1)) for t in T[::8]]
    assert np.ptp(row) > .5 and np.allclose(f.at(.3)[..., 3], b[..., 3], atol=.02)


def test_two_poses_without_a_skeleton(tmp_path):
    im = Image.new("RGBA", (120, 160))
    _lock(ImageDraw.Draw(im))
    im.save(tmp_path / "a.png")
    s = {"path": {"x": [10, 0, 1]}, "flex": [[0, 0, 0], [150, 6, 0]], "follow": [HAIR], "frames": [{"image": "a.png", "t": 0, "out": "1.png"}, {"image": "a.png", "t": .5, "out": "2.png"}]}
    (tmp_path / "s.json").write_text(json.dumps(s))
    assert follow.still(str(tmp_path / "s.json"), str(tmp_path / "o"))["frames"] == ["1.png", "2.png"]
    p, q = (np.asarray(Image.open(tmp_path / "o" / f"{n}.png"))[..., 3] > 127 for n in (1, 2))
    assert np.where(p[145])[0].min() - np.where(q[145])[0].min() == 12          # the hips go to one side and to the other


def test_hair_as_a_drawing_of_its_own(tmp_path):
    im = Image.new("RGBA", (120, 160))
    ImageDraw.Draw(im).rectangle([20, 20, 100, 109], fill=(150, 40, 30, 255))
    im.save(tmp_path / "hair.png")
    a = _img(lambda d: d.rectangle([60, 10, 90, 150], fill=(40, 90, 200, 255)))
    f = follow.Follow(a, [{"name": "hair", "image": "hair.png", "root": [[20, 20], [100, 20]], "length": 90}], str(tmp_path)).drive(lambda x, y: SWAY)
    for t in T[::12]:
        o = f.at(t)
        assert np.allclose(o[12:148, 61:90, :3], a[12:148, 61:90, :3], atol=1) and o[30:100, 40:91, 3].min() > .99
    Image.new("RGBA", (20, 20), (1, 1, 1, 255)).save(tmp_path / "small.png")
    with pytest.raises(ValueError, match="misura"):
        follow.Follow(a, [{"name": "h", "image": "small.png", "root": [[0, 0], [1, 0]], "length": 9}], str(tmp_path))


def _walk(tmp_path, change):
    """a small doll with a dot on the chest and dark feet, walking to the right and towards us"""
    from remaster_tools import walk
    red, blue, black = (190, 40, 40, 255), (60, 110, 200, 255), (10, 10, 10, 255)
    im = {n: Image.new("RGBA", (120, 176)) for n in "bflc"}
    for n in "bf":
        ImageDraw.Draw(im[n]).rectangle([46, 10, 74, 92], fill=red)
        ImageDraw.Draw(im[n]).rectangle([59, 54, 61, 56], fill=(0, 255, 0, 255))
    for n, xs in (("l", (60,)), ("f", (52, 68))):
        for x in xs:
            ImageDraw.Draw(im[n]).rectangle([x - 6, 84 if n == "l" else 93, x + 6, 146], fill=blue)
            ImageDraw.Draw(im[n]).rectangle([x - 6, 147, x + 6, 158], fill=black)
    ImageDraw.Draw(im["c"]).rectangle([30, 30, 90, 140], fill=(230, 230, 40, 255))
    Image.new("RGBA", (120, 176)).save(tmp_path / "a.png")
    for n, i in im.items():
        i.save(tmp_path / f"{n}.png")
    arm = lambda x: {"mask": [[x - 1, 36], [x, 36], [x, 60]], "joints": [[x, 40], [x, 62], [x, 85], [x, 98]]}  # noqa: E731
    leg = lambda x: {"mask": [[x - 8, 90], [x + 8, 90], [x + 8, 146], [x - 8, 146]], "joints": [[x, 92], [x, 114], [x, 145]],  # noqa: E731
                     "shoe": [[x - 9, 146], [x + 9, 146], [x + 9, 160], [x - 9, 160]]}
    s = {"motion": {"legs": [[25, 3, 9], [15, 4, 6], [3, -4, 0], [-10, -24, -22], [2, -54, -52], [20, -22, -12]]}, "views": {
        "right": {"body": "b.png", "height": 157, "ground": 160, "leg": {"image": "l.png", "joints": [[60, 86], [60, 118], [60, 148]], "foot": [[54, 158], [60, 158], [66, 158]]},
                  "arm": {"image": "a.png", "joints": [[60, 42], [60, 64], [60, 88]]}, "far_shoulder": [62, 42], "spine": {"x": 60, "head": 15, "neck": 34, "shoulder": 42, "waist": 76, "hip": 84}},
        "front": {"facing": "front", "image": "f.png", "height": 157, "axis": 60, "half_width": 16, "half_depth": 8, "neck": 34, "chest": 54, "waist": 75, "crotch": 92, "ground": 158,
                  "arm_left": arm(30), "arm_right": arm(90), "leg_left": leg(52), "leg_right": leg(68)}}}
    for v in s["views"].values():
        v.update(change)
    (tmp_path / "w.json").write_text(json.dumps(s))
    views = walk.load(str(tmp_path / "w.json"))[0]
    return {k: (getattr(f, "func", f).__self__, f) for k, f in views.items()}


@pytest.mark.parametrize("change", [{}, {"flex": [[0, 3, .1], [80, 5, 0], [92, 5, 0], [150, 0, 0]]}])
def test_the_spring_is_pulled_by_the_real_movement(tmp_path, change):
    for name, (view, frame) in _walk(tmp_path, change).items():
        real = []
        for i in range(12):
            o = frame(i / 12)
            w = np.where((o[..., 1] > 120) & (o[..., 0] < 110), o[..., 1] - o[..., 0], 0)
            y, x = np.mgrid[:w.shape[0], :w.shape[1]]
            real.append([(w * x).sum() / w.sum(), (w * y).sum() / w.sum()])
        real, told = np.array(real), view._path(60, 55)[::8]
        assert abs((real - real.mean(0)) - (told - told.mean(0))).max() < .8, name


def test_a_cloak_is_behind_the_legs_too(tmp_path):
    cloak = {"name": "cloak", "image": "c.png", "root": [[30, 32], [90, 32]], "length": 100}
    count = lambda o: ((o[..., 2] > 100) & (o[..., 0] < 100) & (o[..., 3] > .5)).sum()  # noqa: E731
    plain, dressed = _walk(tmp_path, {}), _walk(tmp_path, {"follow": [cloak]})
    for k in plain:
        assert count(dressed[k][1](1 / 3)) > .92 * count(plain[k][1](1 / 3))
        o = dressed[k][1](1 / 3)
        assert ((o[..., 0] > 200) & (o[..., 1] > 200)).sum() > 500


def test_hips_move_and_feet_do_not_slide(tmp_path):
    view = _walk(tmp_path, {"flex": [[84, 9, 0], [160, 0, 0]]})["right"][0]
    bare = _walk(tmp_path, {})["right"][0]
    for t in (0, .2, .5):
        (_, p, _), (_, q, _) = view._leg(t, 1), bare._leg(t, 1)
        n = int(round(70 * view.u))
        assert abs((p - q)[n, 0] - 9 * np.cos(2 * np.pi * t)) < .4 and abs((p - q)[n + 62:, 0]).max() < .6


def test_what_cannot_work_from_the_front_is_refused(tmp_path):
    long = {**HAIR, "mask": [[46, 60], [74, 60], [74, 130], [46, 130]], "root": [[46, 60], [74, 60]], "length": 70}
    with pytest.raises(ValueError, match="cavallo"):
        _walk(tmp_path, {"follow": [long]})


def test_a_big_belly_opens_no_thread(tmp_path):
    a = np.zeros((420, 420, 4), np.float32)
    a[20:400, 20:400] = (120, 60, 30, 1)
    t = np.linspace(0, 2 * np.pi, 40)
    belly = {"name": "belly", "kind": "soft", "mask": [[210 + 150 * np.cos(v), 210 + 150 * np.sin(v)] for v in t], "gain": 3, "most": 13}
    f = follow.Follow(a, [belly]).drive(lambda x, y: SWAY)
    assert min(f.at(v)[25:395, 25:395, 3].min() for v in T[::8]) > .99


def test_mistakes_are_said():
    a = _img(_lock)
    for bad, word in (({**HAIR, "dampng": 9}, "dampng"), ({**HAIR, "behind": "legs"}, "behind")):
        with pytest.raises(ValueError, match=word):
            follow.Follow(a, [bad])
    with pytest.raises(ValueError, match="nome"):
        follow.Follow(a, [HAIR, HAIR])


def test_overlapping_regions_leave_no_hole():
    a = _img(_lock)
    front = {**HAIR, "name": "front", "mask": [[40, 40], [64, 40], [64, 100], [40, 100]], "root": [[40, 40], [64, 40]], "length": 60, "swing": 3}
    f = follow.Follow(a, [front, {**HAIR, "behind": True}]).drive(lambda x, y: SWAY)
    assert min(f.at(v)[45:80, 44:62, 3].min() for v in T[::8]) > .9


def test_the_report_counts_the_skirt():
    a = _img(lambda d: d.rectangle([40, 40, 80, 100], fill=(30, 120, 40, 255)))
    skirt = {"name": "skirt", "mask": [[38, 40], [82, 40], [82, 102], [38, 102]], "root": [[40, 40], [80, 40]], "length": 60, "legs": 1, "gain": 0}
    f = follow.Follow(a, [skirt], opening=.3).drive(lambda x, y: SWAY)
    assert f.amounts(lambda t: (.3 * np.cos(2 * np.pi * t), -.3 * np.cos(2 * np.pi * t)))["skirt"] > 10


def test_shoes_stay_on_the_ground_from_the_front(tmp_path):
    feet = lambda o: np.where((o[140:, :, 3] > .5) & (o[140:, :, :3].max(2) < 60))[1].mean()  # noqa: E731
    bare, hips = (_walk(tmp_path, c)["front"][1] for c in ({}, {"flex": [[84, 9, 0]]}))
    assert max(abs(feet(bare(t)) - feet(hips(t))) for t in (0, .3, .5)) < 1.5
    from remaster_tools import walk
    with pytest.raises(ValueError, match="vista"):
        walk.Motion({"legs": [[0, 0, 0]] * 6, "flex": [[1, 2, 3]]})


def test_loose_hair_goes_over_the_far_arm(tmp_path):
    hair = {"name": "hair", "image": "c.png", "root": [[30, 32], [90, 32]], "length": 100}
    count = lambda o: ((o[..., 2] > 100) & (o[..., 0] < 100) & (o[..., 3] > .5)).sum()  # noqa: E731
    behind, over = (_walk(tmp_path, {"follow": [{**hair, "behind": b}]})["right"][1](1 / 3) for b in (True, "body"))
    assert count(over) < .7 * count(behind)


def test_locks_do_not_move_as_one_piece():
    img = np.zeros((120, 100, 4), np.float32)
    img[10:110, 10:90] = 1
    path = lambda x, y: np.stack([8 * np.cos(2 * np.pi * np.arange(follow.N) / follow.N), 0 * np.arange(follow.N)], 1)  # noqa: E731
    one, many = ({"name": "h", "mask": [[10, 10], [90, 10], [90, 110], [10, 110]], "root": [[10, 10], [90, 10]], "length": 100, "gain": 2, "most": 12, **k}
                 for k in ({}, {"locks": 5}))
    a, b = (follow.Region(s, img).drive(path) for s in (one, many))
    tip = lambda r, t: r.shift(t)[0][r.free > .95]  # noqa: E731
    assert np.ptp(tip(a, .3)) < 1.5 < 3 < max(np.ptp(tip(b, t)) for t in (.1, .3, .5))
    assert np.abs(b.shift(.3)[0][b.free < .02]).max() < .1                      # still on the head
    d = b.shift(.3)[0]
    assert np.abs(np.diff(d, axis=1)).max() < 1                                 # locks slide on each other, the drawing does not tear


def test_strands_keep_their_shape(tmp_path):
    """two locks separated by an ink line: at rest nothing changes; moving, the root stays, the tip goes and the width does not change"""
    img = np.zeros((200, 160, 4), np.float32)
    img[20:180, 40:120] = (130, 40, 24, 1)
    img[20:180, 78:82] = (8, 8, 8, 1)
    spec = {"name": "h", "kind": "strands", "mask": [[20, 0], [140, 0], [140, 199], [20, 199]], "most": 14,
            "strands": [[[60, 40], [60, 100], [60, 178]], [[100, 40], [100, 100], [100, 178]]]}
    k = np.arange(follow.N) / follow.N
    still = follow.Follow(img, [spec]).drive(lambda x, y: np.zeros((follow.N, 2)))
    assert np.abs(still.at(.3) - img).mean() < .5
    f = follow.Follow(img, [spec]).drive(lambda x, y: np.stack([10 * np.cos(2 * np.pi * k), 0 * k], 1))
    assert 8 < f.amounts()["h"] < 40
    left = f.st[0].locks[0]
    wide, places = [], []
    for t in np.arange(0, 1, .125):
        a = left.at(t)[0][..., 3] > .5
        y0, x0 = left.box[0].start, left.box[1].start
        assert abs(np.nonzero(a[45 - y0])[0].min() + x0 - 40) <= 2                       # near the root it does not move
        wide.append(a[165 - y0].sum()), places.append(np.nonzero(a[165 - y0])[0].min())
    assert np.ptp(wide) <= 4 and np.ptp(places) >= 8
    assert (np.abs(f.at(0.) - f.at(1.)).max()) < 1e-2


def test_strands_say_what_is_wrong():
    img = np.zeros((60, 60, 4), np.float32)
    img[10:50, 10:50] = (130, 40, 24, 1)
    for bad in ({"strands": [[[20, 12]]]}, {"strands": []}, {"strands": [[[20, 12], [20, 40]]], "boh": 1}):
        with pytest.raises(ValueError):
            follow.Follow(img, [{"name": "h", "kind": "strands", "mask": [[0, 0], [59, 0], [59, 59], [0, 59]], **bad}])
