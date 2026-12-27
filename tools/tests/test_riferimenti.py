"""Cross references: backgrounds that show the same area, sprites redrawn from close-ups (synthetic data)."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import _cli  # noqa: E402
from remaster_tools import refpack, related  # noqa: E402


def _scene(seed, w=640, h=400):
    """a drawn place: many shapes of different size and colour"""
    r = np.random.default_rng(seed)
    im = Image.new("RGB", (w, h), tuple(int(v) for v in r.integers(60, 200, 3)))
    d = ImageDraw.Draw(im)
    for _ in range(140):
        x, y, a, b = int(r.integers(0, w)), int(r.integers(0, h)), int(r.integers(8, 90)), int(r.integers(8, 70))
        c = tuple(int(v) for v in r.integers(0, 255, 3))
        (d.rectangle if r.random() < .5 else d.ellipse)([x, y, x + a, y + b], fill=c, outline=(0, 0, 0))
    return im


@pytest.fixture(scope="module")
def places(tmp_path_factory):
    d = tmp_path_factory.mktemp("bg")
    big = _scene(1)
    big.resize((320, 200), Image.BOX).save(d / "piazza.png")
    big.crop((200, 100, 520, 300)).save(d / "fontana.png")       # zoom 2x: scale 0.5, dx 100, dy 50
    _scene(2).resize((320, 200), Image.BOX).save(d / "porto.png")
    _scene(3).resize((320, 200), Image.BOX).save(d / "cantina.png")
    return d, big


def test_find_places_the_zoom_and_nothing_else(places, tmp_path):
    d, _ = places
    r = related.find(str(d), str(tmp_path / "r.json"), sheet=str(tmp_path / "s.png"), workers=1)
    rel = json.load(open(tmp_path / "r.json"))["relations"]
    assert r["relations"] == len(rel) == 1 and (tmp_path / "s.png").exists()
    x = rel[0]
    assert (x["pan"], x["detail"], x["kind"], x["status"]) == ("piazza", "fontana", "zoom", "da verificare")
    assert abs(x["scale"] - .5) < .02 and abs(x["dx"] - 100) < 4 and abs(x["dy"] - 50) < 4


def test_find_overlapping_portions(tmp_path):
    d = tmp_path / "bg"
    d.mkdir()
    big = _scene(5, 500, 200)
    big.crop((0, 0, 320, 200)).save(d / "a.png")
    big.crop((110, 0, 430, 200)).save(d / "b.png")
    related.find(str(d), str(tmp_path / "r.json"), workers=1)
    rel = json.load(open(tmp_path / "r.json"))["relations"]
    assert len(rel) == 1 and rel[0]["kind"] == "porzione" and abs(rel[0]["dx"] - 110) < 4
    # both images can be widened, each on the side where the other goes on
    rel[0].update(status="ok", scale=1.0, dx=110, dy=0)
    json.dump({"relations": rel}, open(tmp_path / "r.json", "w"))
    r = related.apply(str(tmp_path / "r.json"), str(d), str(tmp_path / "o"), "widen", 40)["results"]
    assert r["b"][0]["covered_left"] == 1 and r["b"][0]["covered_right"] == 0
    assert r["a"][0]["covered_right"] == 1 and r["a"][0]["covered_left"] == 0


def test_widen_uses_the_real_drawing_and_keeps_the_centre(places, tmp_path):
    d, big = places
    rel = {"pan": "piazza", "detail": "fontana", "scale": .5, "dx": 100, "dy": 50, "kind": "zoom"}
    f = tmp_path / "r.json"
    json.dump({"relations": [dict(rel, status="da verificare")]}, open(f, "w"))
    assert related.apply(str(f), str(d), str(tmp_path / "o"), "widen", 50)["images"] == 0   # never unchecked
    json.dump({"relations": [dict(rel, status="ok")]}, open(f, "w"))
    r = related.apply(str(f), str(d), str(tmp_path / "o"), "widen", 50)["results"]["fontana"][0]
    im = np.asarray(Image.open(tmp_path / "o" / r["file"]), np.float32)
    det = np.asarray(Image.open(d / "fontana.png"), np.float32)
    assert im.shape == (200, 420, 3) and (im[:, 50:370] == det).all() and r["covered"] == 1
    true = np.asarray(big.crop((150, 100, 570, 300)), np.float32)
    wrong = np.abs(im[:, ::-1] - true)
    assert np.abs(im[:, :50] - true[:, :50]).mean() < 25 < wrong[:, :50].mean()
    assert not np.asarray(Image.open(tmp_path / "o" / r["file"].replace(".png", ".manca.png"))).any()


def test_enrich_brings_detail_without_moving_tones(places):
    d, big = places
    pan, det = (np.asarray(Image.open(d / f), np.float32) for f in ("piazza.png", "fontana.png"))
    hd = np.asarray(Image.open(d / "piazza.png").resize((640, 400), Image.BICUBIC), np.float32)
    im, data = related.enrich_one(pan, det, {"scale": .5, "dx": 100, "dy": 50}, hd)
    true = np.asarray(big, np.float32)
    zone = (slice(130, 270), slice(230, 490))
    assert np.abs(im[zone] - true[zone]).mean() < .6 * np.abs(hd[zone] - true[zone]).mean()
    assert (im[:80] == hd[:80].clip(0, 255).astype(np.uint8)).all() and .15 < data["enriched"] < .3


def _sprite(path, dx=0):
    im = Image.new("RGBA", (24, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([7 + dx, 12, 16 + dx, 26], fill=(30, 90, 50, 255))
    d.rectangle([8 + dx, 3, 15 + dx, 11], fill=(210, 150, 110, 255))
    d.rectangle([8 + dx, 27, 15 + dx, 38], fill=(60, 60, 110, 255))
    im.save(path)
    return str(path)


def test_pack_and_import_round_trip(tmp_path):
    frames = [_sprite(tmp_path / "f1.png"), _sprite(tmp_path / "f2.png", 3)]
    Image.new("RGB", (60, 60), (210, 150, 110)).save(tmp_path / "ritratto.png")
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = tmp_path / "pack"
    r = json.loads(_cli.run(["gfx", "ref-pack", *frames, "--refs", tmp_path / "ritratto.png", "--style", "cartoon", "--card",
                             os.path.join(root, "references", "scheda-personaggio.example.json"), "--out", out],
                            check=True).stdout)
    assert r["frames"] == 2 and r["zoom"] == int(r["zoom"])
    text = (out / "prompt.txt").read_text(encoding="utf-8")
    assert text.index("KEEP EXACTLY") < text.index("REDRAW") < text.index("DO NOT")
    assert "white anchor" in text and "uncertain" in text and "image 2" in text
    # a faithful answer, moved a little, comes back in place; one with another shape is refused
    sheet = Image.open(out / "1-sprite.png")
    ans = Image.new("RGB", sheet.size, refpack.MAGENTA)
    ans.paste(sheet, (9, -6))
    ans.save(tmp_path / "ok.png")
    r = refpack.import_sheet(str(out), str(tmp_path / "ok.png"), str(tmp_path / "hd"), 3)
    assert r["ok"] == 2 and all(x["iou"] > .95 for x in r["results"])
    hd = Image.open(tmp_path / "hd" / "f1.png")
    assert hd.size == (72, 120) and hd.getpixel((0, 0))[3] == 0 and hd.getpixel((36, 60))[:3] == (30, 90, 50)
    ImageDraw.Draw(ans).rectangle([0, 300, 1535, 700], fill=(30, 90, 50))
    ans.save(tmp_path / "no.png")
    assert refpack.import_sheet(str(out), str(tmp_path / "no.png"), str(tmp_path / "hd2"), 3)["ok"] == 0


def test_unkey_removes_magenta_only():
    im = Image.new("RGB", (5, 1))
    for i, c in enumerate([(255, 0, 255), (200, 30, 40), (30, 60, 200), (128, 45, 152), (240, 240, 240)]):
        im.putpixel((i, 0), c)
    _, a = refpack.unkey(im)
    assert a[0, 0] == 0 and (a[0, [1, 2, 4]] == 1).all() and .5 < a[0, 3] <= 1


def test_styles_are_complete():
    for name, s in refpack.styles().items():
        assert {"look", "light", "materials", "avoid"} <= set(s), name
    with pytest.raises(ValueError):
        refpack.pack(["x.png"], "out", style="inesistente")


def test_model_registry_blocks_unsuitable_licences(monkeypatch):
    from remaster_tools import modelli, scalers
    monkeypatch.delenv(modelli.ALLOW, raising=False)
    for m in modelli.registry():
        assert m["uso"] in ("ok", "condizioni", "escluso") and m["licenza"] and m["fonte"].startswith("https://")
        assert m["uso"] == "ok" or m["motivo"]
    with pytest.raises(RuntimeError, match="accademico"):
        scalers.choose_backend("bg", "/x/4x_APISR_RRDB_GAN_generator.pth")
    assert modelli.check("/x/RealESRGAN_x4plus_anime_6B.pth") == "BSD-3-Clause"
    assert "non registrata" in modelli.check("/x/altro.pth")
    monkeypatch.setenv(modelli.ALLOW, "1")
    assert modelli.check("/x/4x_APISR_GRL_GAN_generator.pth")
