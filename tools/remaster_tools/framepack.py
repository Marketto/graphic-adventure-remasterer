"""Puts redrawn character frames into the pack, frame for frame, in place of the original ones.

The redrawn picture does not follow the original pixels, so it goes in with its own outline
(freeform.tsv) and, for games with a palette per scene, with the light of the scene (roomlight.tsv).
Frames are placed by group (a direction, a pose), never one by one: aligning each frame to the
feet of the original makes the character jump at every step."""
import json
import os
import shutil

import numpy as np
from PIL import Image

from . import rawframe


def _marks(alpha, k):
    """top, bottom, centre of the head (top 15% of the height), in original pixels"""
    ys, xs = np.nonzero(alpha)
    if not len(ys):
        raise ValueError("fotogramma vuoto")
    top, bottom = ys.min(), ys.max() + 1
    head = xs[ys < top + max(k, (bottom - top) * .15)]
    return top / k, bottom / k, (head.min() + head.max() + 1) / 2 / k


def pack(spec_path, out_dir):
    base = os.path.dirname(os.path.abspath(spec_path))
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    at = lambda p: p if os.path.isabs(p) else os.path.join(base, p)  # noqa: E731
    os.makedirs(out_dir, exist_ok=True)
    index = os.path.join(out_dir, "index.dat")
    old = rawframe.read_index(index) if os.path.exists(index) else {"scale": spec.get("scale", 3), "palettes": [], "entries": []}
    pals, entries = list(old["palettes"]), {e[0]: e for e in old["entries"]}
    flags = {"freeform": spec.get("freeform", True), "roomlight": spec.get("roomlight", False)}
    report, keys = [], []
    for g in spec["groups"]:
        dx, dy = g.get("dx", 0), g.get("dy", 0)
        feet, heads, cut = [], [], []
        for fr in g["frames"]:
            raw = rawframe.read_raw(at(fr["raw"]))
            im = Image.open(at(fr["image"])).convert("RGBA")
            k = im.width // raw.w
            if k < old["scale"] or im.size != (raw.w * k, raw.h * k):
                raise ValueError(f"{fr['image']}: {im.width}x{im.height}, serve un multiplo intero di {raw.w}x{raw.h}, almeno {old['scale']}x")
            before = np.asarray(im.getchannel("A")) > 127
            im = im.transform(im.size, Image.AFFINE, (1, 0, -round(dx * k), 0, 1, -round(dy * k)))
            a = np.asarray(im.getchannel("A")) > 127
            if a.sum() < before.sum() * .998:
                cut.append(raw.key)
            _t0, b0, h0 = _marks(raw.pixels != raw.transparent, 1)
            _t1, b1, h1 = _marks(a, k)
            feet.append(b0 - b1)
            heads.append(h0 - h1)
            im.save(os.path.join(out_dir, raw.key + ".png"))
            for ext in (".jpg",):       # a deterministic upscale it replaces
                if os.path.exists(os.path.join(out_dir, raw.key + ext)):
                    os.remove(os.path.join(out_dir, raw.key + ext))
            if raw.palette not in pals:
                pals.append(raw.palette)
            entries[raw.key] = (raw.key, pals.index(raw.palette), raw.w, raw.h)
            keys.append(raw.key)
        report.append({"group": g.get("name", ""), "frames": len(g["frames"]), "cut_at_the_border": cut,
                       # what to add to dx / dy to match the original, on the whole group
                       "head_off": round(float(np.median(heads)), 1), "feet_off": round(float(np.median(feet)), 1)})
    if len(set(keys)) != len(keys):
        raise ValueError("lo stesso fotogramma originale compare due volte")
    rawframe.write_index(index, old["scale"], [entries[k] for k in sorted(entries)], pals)
    for name, on in flags.items():
        path = os.path.join(out_dir, name + ".tsv")
        have = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                have = [ln.strip() for ln in f if ln.strip()]
        new = [ln for ln in have if ln[:8] not in keys] + (sorted(keys) if on else [])
        if new or have:
            with open(path, "w", encoding="utf-8") as f:
                f.write("".join(ln + "\n" for ln in new))
    return {"packed": len(keys), "indexed": len(entries), "groups": report}


def fill(raw_dir, hd_dir, out_dir, scale=3):
    """every frame still missing from the package, from a folder of enlarged ones <key>.png beside the originals <key>.raw.
    The pictures already there (redrawn, approved) are never touched. All the frames of the package follow the light of the scene:
    the same drawing appears in rooms with slightly different palettes, and without it the original pixels would come back."""
    os.makedirs(out_dir, exist_ok=True)
    index = os.path.join(out_dir, "index.dat")
    old = rawframe.read_index(index) if os.path.exists(index) else {"scale": scale, "palettes": [], "entries": []}
    pals, entries = [bytes(p) for p in old["palettes"]], {e[0]: e for e in old["entries"]}
    added, missing, wrong = [], [], []
    for name in sorted(os.listdir(raw_dir)):
        key, ext = os.path.splitext(name)
        if ext != ".raw" or key in entries:
            continue
        src = os.path.join(hd_dir, key + ".png")
        if not os.path.exists(src):
            missing.append(key)
            continue
        raw = rawframe.read_raw(os.path.join(raw_dir, name))
        with Image.open(src) as im:
            if raw.key != key or im.size != (raw.w * old["scale"], raw.h * old["scale"]):
                wrong.append(key)
                continue
        pal = bytes(raw.palette)
        if pal not in pals:
            pals.append(pal)
        shutil.copyfile(src, os.path.join(out_dir, key + ".png"))
        entries[key] = (key, pals.index(pal), raw.w, raw.h)
        added.append(key)
    rawframe.write_index(index, old["scale"], [entries[k] for k in sorted(entries)], pals)
    path, have = os.path.join(out_dir, "roomlight.tsv"), []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            have = [ln.strip() for ln in f if ln.strip()]
    seen = {ln[:8] for ln in have}
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(ln + "\n" for ln in have + [k for k in sorted(entries) if k not in seen]))
    return {"added": len(added), "indexed": len(entries), "without_picture": missing, "wrong_size_or_key": wrong}
