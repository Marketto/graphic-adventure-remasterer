"""Puts redrawn character frames into the pack, frame for frame, in place of the original ones.

The redrawn picture does not follow the original pixels, so it goes in with its own outline
(freeform.tsv) and, for games with a palette per scene, with the light of the scene (roomlight.tsv).
Frames are placed by group (a direction, a pose), never one by one: aligning each frame to the
feet of the original makes the character jump at every step."""
import filecmp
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


def _reduce(im, size):
    """area average that does not let the colour of the transparent pixels in"""
    p = np.asarray(im).astype(np.float32)
    p[..., :3] *= p[..., 3:] / 255
    q = np.asarray(Image.fromarray(p.round().astype(np.uint8), "RGBA").resize(size, Image.BOX)).astype(np.float32)
    q[..., :3] = (q[..., :3] / np.maximum(q[..., 3:], 1) * 255).clip(0, 255)
    return Image.fromarray(q.round().astype(np.uint8), "RGBA")


def _fluid(g, at, raws, move, scale, out_dir):
    """the poses in between of a group: {"name", "images": [the whole turn, in order], "at": [which of them each frame of the group is, null for one
    that does not belong to the movement (standing still)]}. Same size and position as the frames; returns the lines for fluid.tsv"""
    f, folder = g["fluid"], os.path.join(out_dir, "fluid")
    n, name = len(f["images"]), f["name"]
    if len(f["at"]) != len(raws) or n < 2 or not name.replace("-", "").replace("_", "").isalnum():
        raise ValueError(f"fluid {name}: 'at' vuole un valore per fotogramma, 'images' almeno due disegni, il nome solo lettere, cifre, - e _")
    moving = [(r, a) for r, a in zip(raws, f["at"]) if a is not None]
    sizes = {(r.w, r.h) for r, _ in moving}
    if len(sizes) != 1 or any(not 0 <= a < n for _, a in moving):
        raise ValueError(f"fluid {name}: fotogrammi di misure diverse, o 'at' fuori da 0..{n - 1}")
    w, h = sizes.pop()
    os.makedirs(folder, exist_ok=True)
    cut = []
    for i, src in enumerate(f["images"]):
        im = Image.open(at(src)).convert("RGBA")
        k = im.width // w
        if k < scale or im.size != (w * k, h * k):
            raise ValueError(f"{src}: {im.width}x{im.height}, serve un multiplo intero di {w}x{h}, almeno {scale}x")
        before = (np.asarray(im.getchannel("A")) > 127).sum()
        im = move(im, k)
        if (np.asarray(im.getchannel("A")) > 127).sum() < before * .998:
            cut.append(i)
        _reduce(im, (w * scale, h * scale)).save(os.path.join(folder, f"{name}-{i:02d}.png"), optimize=True)
    return {r.key: f"{r.key}\t{name}\t{n}\t{a:g}" for r, a in moving}, cut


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
    report, keys, fluid = [], [], {}
    for g in spec["groups"]:
        dx, dy = g.get("dx", 0), g.get("dy", 0)
        feet, heads, cut, raws = [], [], [], []
        move = lambda im, k: im.transform(im.size, Image.AFFINE, (1, 0, -round(dx * k), 0, 1, -round(dy * k)))  # noqa: E731, B023
        for fr in g["frames"]:
            raw = rawframe.read_raw(at(fr["raw"]))
            raws.append(raw)
            im = Image.open(at(fr["image"])).convert("RGBA")
            k = im.width // raw.w
            if k < old["scale"] or im.size != (raw.w * k, raw.h * k):
                raise ValueError(f"{fr['image']}: {im.width}x{im.height}, serve un multiplo intero di {raw.w}x{raw.h}, almeno {old['scale']}x")
            before = np.asarray(im.getchannel("A")) > 127
            im = move(im, k)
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
        if g.get("fluid"):
            lines, off = _fluid(g, at, raws, move, old["scale"], out_dir)
            fluid.update(lines)
            report[-1]["in_between"] = {"pictures": len(g["fluid"]["images"]), "cut_at_the_border": off}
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
    path, have = os.path.join(out_dir, "fluid.tsv"), {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            have = {ln[:8]: ln.rstrip("\n") for ln in f if ln.strip()}
    have = {**{k: v for k, v in have.items() if k not in keys}, **fluid}
    if have or os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("".join(have[k] + "\n" for k in sorted(have, key=lambda q: have[q].split("\t")[1:2] + [q])))
    return {"packed": len(keys), "indexed": len(entries), "groups": report}


def _same(a, b, tolerance=4):
    """the same picture, also when saved again or as JPEG; a redrawn one is far beyond"""
    with Image.open(a) as x, Image.open(b) as y:
        if x.size != y.size:
            return False
        x, y = np.asarray(x.convert("RGB")).astype(int), np.asarray(y.convert("RGBA")).astype(int)
    solid = y[..., 3] > 200
    return not solid.any() or np.abs(x - y[..., :3])[solid].mean() < tolerance


def fill(raw_dir, hd_dir, out_dir, scale=3, replace=None):
    """every frame still missing from the package, from a folder of enlarged ones <key>.png beside the originals <key>.raw.
    The pictures already there (redrawn, approved) are never touched. All the frames of the package follow the light of the scene:
    the same drawing appears in rooms with slightly different palettes, and without it the original pixels would come back.
    replace: folder of the previous enlarged ones; the pictures of the package that are still exactly those give way to the new ones"""
    os.makedirs(out_dir, exist_ok=True)
    index = os.path.join(out_dir, "index.dat")
    old = rawframe.read_index(index) if os.path.exists(index) else {"scale": scale, "palettes": [], "entries": []}
    pals, entries = [bytes(p) for p in old["palettes"]], {e[0]: e for e in old["entries"]}
    added, missing, wrong, replaced = [], [], [], []
    for name in sorted(os.listdir(raw_dir)):
        key, ext = os.path.splitext(name)
        if replace and key in entries:
            now = next((f for f in (os.path.join(out_dir, key + e) for e in (".png", ".jpg")) if os.path.exists(f)), None)
            was, new = (os.path.join(d, key + ".png") for d in (replace, hd_dir))
            if now and os.path.exists(was) and os.path.exists(new) and not filecmp.cmp(was, new, False) and _same(now, was):
                with Image.open(new) as im:
                    im.save(now) if now.endswith(".png") else im.convert("RGB").save(now, quality=96, subsampling=0)
                replaced.append(key)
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
    return {"added": len(added), "replaced": len(replaced), "indexed": len(entries), "without_picture": missing, "wrong_size_or_key": wrong}


def _closest(raw, names, at):
    ims = [Image.open(at(n)).convert("RGBA") for n in names]
    if len(ims) == 1:
        return ims[0]
    from .posecard import _fit
    o = raw.rgba().convert("RGBA")
    return max(ims, key=lambda i: _fit(o, i, None)[0])


def small(spec_path, folder, out_dir, k=3):
    """the far-away version of a character, taken frame for frame from the big approved drawings: enlarging a figure thirty
    pixels high only gives blots. spec: {groups: [{name, frames: [{raw, big}]}]}, the same pose in both.
    One size and one position per group, so the figure does not jump. With "each": true every frame has its own (somebody who walks away and
    shrinks at every step). `big` may be a list: the drawing whose silhouette agrees best is taken (which foot is in front). Writes the pictures in `folder`, then packs them."""
    base = os.path.dirname(os.path.abspath(spec_path))
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    at = lambda p: p if os.path.isabs(p) else os.path.join(base, p)  # noqa: E731
    os.makedirs(folder, exist_ok=True)
    done, moving, kept = [], set(), []
    path = os.path.join(out_dir, "fluid.tsv")
    if os.path.exists(path):                        # an animation that is already whole is never given back its few frames: an introduction may use the same ones
        with open(path, encoding="utf-8") as f:
            moving = {ln[:8] for ln in f if ln.strip()}
    for g in spec["groups"]:
        raws = [rawframe.read_raw(at(fr["raw"])) for fr in g["frames"]]
        kept += [r.key for r in raws if r.key in moving]
        g = dict(g, frames=[fr for fr, r in zip(g["frames"], raws) if r.key not in moving])
        raws = [r for r in raws if r.key not in moving]
        if not raws:
            continue
        bigs = [_closest(r, fr["big"] if isinstance(fr["big"], list) else [fr["big"]], at) for fr, r in zip(g["frames"], raws)]
        a = np.array([_marks(r.pixels != r.transparent, 1) for r in raws])
        b = np.array([_marks(np.asarray(i.getchannel("A")) > 127, 1) for i in bigs])
        s = float(np.median(a[:, 1] - a[:, 0]) / np.median(b[:, 1] - b[:, 0])) * k * g.get("scale", 1)
        tx = float(np.median(a[:, 2] * k - b[:, 2] * s))
        ty = float(np.median(a[:, 1] * k - b[:, 1] * s))
        frames = []
        for i, (fr, r, im) in enumerate(zip(g["frames"], raws, bigs)):
            if g.get("each"):
                s = float((a[i, 1] - a[i, 0]) / (b[i, 1] - b[i, 0])) * k * g.get("scale", 1)
                tx, ty = float(a[i, 2] * k - b[i, 2] * s), float(a[i, 1] * k - b[i, 1] * s)
            z = 4                                   # drawn four times larger, then averaged: thin lines stay even
            p = np.asarray(im).astype(np.float32)
            p[..., :3] *= p[..., 3:] / 255
            pre = Image.fromarray(p.round().astype(np.uint8), "RGBA")
            pre = pre.resize((max(1, round(im.width * s * z)), max(1, round(im.height * s * z))), Image.LANCZOS if s * z > 1 else Image.BOX)
            page = Image.new("RGBA", (r.w * k * z, r.h * k * z))
            page.paste(pre, (round(tx * z), round(ty * z)))
            q = np.asarray(page.resize((r.w * k, r.h * k), Image.BOX)).astype(np.float32)
            q = np.dstack([(q[..., :3] / np.maximum(q[..., 3:], 1) * 255).clip(0, 255), q[..., 3:]])
            path = os.path.abspath(os.path.join(folder, r.key + ".png"))
            Image.fromarray(q.round().astype(np.uint8), "RGBA").save(path)
            frames.append({"raw": os.path.abspath(at(fr["raw"])), "image": path})
        done.append({"name": g.get("name", ""), "frames": frames})
    tmp = os.path.join(folder, "pack.json")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"freeform": True, "roomlight": True, "groups": done}, f)
    try:
        return {**pack(tmp, out_dir), **({"already_animated": kept} if kept else {})}
    finally:
        os.remove(tmp)
