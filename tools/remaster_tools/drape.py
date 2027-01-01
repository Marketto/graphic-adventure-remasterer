"""A few drawings, the whole walk. The complete 3D model (body, hands, clothes) knows where every point of the cloth is in every pose: what is drawn in one
pose is carried to all the others along the cloth. So the model draws two poses per view instead of 24, and folds, seams and ink never flicker.

  plan    which poses are worth drawing, before drawing them (two per view usually cover all that eight would)
  guide   the inked guide of a pose: exact contours, flat colours, two tones. A smooth 3D render as a guide makes the redraw model change pose
  job     the work for `gfx redraw`: guide + approved drawing + frame of the game
  check   the drawings that did not keep the pose (an arm that hangs instead of bending): redo them, with another seed
  finish  every pose of the cycle, part by part, from the drawings that show that part best; contours from the model, head from the approved drawing
  steady  how much the same point of cloth changes from a pose to the next: peaks are seen as jumps

spec.json:
  passes   folder of `tools/blender/passes.py`: <view>-<NN>.npz (piece, position at rest, normal, depth for every pixel, at twice the size)
  frames   24
  views    {"front": {"mirror": true}, "side": {}, "threequarter": {"from": ["side", "front"]}}   from: a view in between (turns), with no drawings of
           its own or few: the cloth comes from the drawings of these views too. mirror: the body is symmetric and seen along its axis, so a drawing also serves flipped
  cloths   {"wool": {"flat": [r,g,b], "shade": [r,g,b], "line": 1, "step": 13}}   colours approved; line: thickness of the inner lines (.6 for laces and
           fingers); step: how deep a fold of the shape must be to get a line; "ink": true, dark lines are part of it (laces, hands)
  parts    [{"name": "sleeve_l", "pieces": ["jersey"], "cloth": "wool", "where": [axis, "above" | "below", value]}, ...]
           the first that matches wins. _l and _r at the end are swapped when a drawing is flipped. axis 0 forward, 1 left, 2 up (position at rest)
           "head": true: put by `head` below, never taken from the drawings
           "plain": true (or a list of views): taken from the guide, for small parts that the model never draws twice alike (ribbed cuffs)
           "keys": {"front": ["3", "3m"]}: which drawings, best first ("m" = flipped). Without it the order is worked out from what each one shows
  free     [{"part": "chest", "box": [[x,y,z],[x,y,z]]}]   letters and marks: any colour is good there, and never flipped
  head     {"front": {"image": "head-front.png", "points": [[x,y],[x,y]], "rest": [[x,y,z],[x,y,z]]}}   approved head, cut at the base of the neck, and two of
           its points (neck, crown) on the drawing and on the model at rest: the face is the same in every frame.
           "over": ["collar"]: parts of the body that stay in front of it, for a head cut at the neck, without a collar of its own
  drawings folder with <view>-<NN>.png (any suffix after a dash)"""
import functools
import glob
import hashlib
import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

INK = np.array((18, 12, 12), np.float32)
LIGHT = np.array((.5, .55, .67)) / np.linalg.norm((.5, .55, .67))
PAPER, NEAR, TALL = 226, 3.2, 1040.                                                     # NEAR: units of the model within which two points are the same


def _half(a):
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w].astype(np.float32)
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4


def _swap(name):
    return name[:-1] + {"l": "r", "r": "l"}[name[-1]] if name[-2:] in ("_l", "_r") else name


class Drape:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.spec = json.load(f)
        self.path, self.here = os.path.abspath(path), os.path.dirname(os.path.abspath(path))
        self.frames, self.parts = self.spec.get("frames", 24), self.spec["parts"]
        self.names = [p["name"] for p in self.parts]
        self.cloths = {n: {k: np.array(v, np.float32) if k in ("flat", "shade") else v for k, v in c.items()} for n, c in self.spec["cloths"].items()}
        for p in self.parts:
            if not p.get("head") and p.get("cloth") not in self.cloths:
                raise ValueError(f"{p['name']}: cloth {p.get('cloth')!r} non è in cloths")
            if p["name"][-2:] in ("_l", "_r") and _swap(p["name"]) not in self.names:
                raise ValueError(f"{p['name']}: manca {_swap(p['name'])}")
        self.flip = np.array([0] + [self.names.index(_swap(n)) + 1 for n in self.names])
        self.pose, self.key = functools.lru_cache(40)(self._pose), functools.lru_cache(40)(self._key)

    def file(self, *a):
        return os.path.join(self.here, *a)

    def _pose(self, view, frame):
        """at the size of the drawings: part, position at rest, facing, contours, outline, flat colours. Worked out once, then read from <passes>/ready"""
        f = self.file(self.spec["passes"], f"{view}-{frame:02d}.npz")
        if not os.path.exists(f):
            raise ValueError(f"manca {f}: tools/blender/passes.py")
        st = os.stat(f)
        what = json.dumps([[{k: v for k, v in p.items() if k in ("name", "pieces", "where", "cloth", "head")} for p in self.parts], self.spec["cloths"], st.st_mtime_ns, st.st_size, 1], sort_keys=True)
        ready = self.file(self.spec["passes"], "ready", f"{view}-{frame:02d}-{hashlib.sha1(what.encode()).hexdigest()[:10]}.npz")
        if not os.path.exists(ready):
            os.makedirs(os.path.dirname(ready), exist_ok=True)
            for old in glob.glob(self.file(self.spec["passes"], "ready", f"{view}-{frame:02d}-*.npz")):
                os.remove(old)
            tmp = f"{ready}.{os.getpid()}.tmp.npz"
            np.savez(tmp, **self._work(f))
            os.replace(tmp, ready)
        q = np.load(ready)
        p = {k: q[k].astype(np.float32) / 255 for k in ("facing", "edge", "alpha", "inside")}
        return {**p, "part": q["part"].astype(np.int32), "flat": q["flat"].astype(np.float32), "rest": q["rest"].astype(np.float32) / 65535 * (q["hi"] - q["lo"]) + q["lo"]}

    def _work(self, f):
        q = np.load(f)
        piece, rest = q["piece"].astype(np.int32), q["rest"].astype(np.float32) / 65535 * (q["hi"] - q["lo"]).astype(np.float32) + q["lo"].astype(np.float32)
        normal, depth, pieces = q["normal"].astype(np.float32) / 127, q["depth"].astype(np.float32), [str(x) for x in q["pieces"]]
        part = np.zeros(piece.shape, np.int32)
        for n, p in enumerate(self.parts, 1):
            z = (part == 0) & np.isin(piece, [i + 1 for i, x in enumerate(pieces) if x in p["pieces"]])
            if "where" in p:
                axis, side, v = p["where"]
                z &= rest[..., axis] > v if side == "above" else rest[..., axis] < v
            part[z] = n
        if ((part == 0) & (piece > 0)).any():
            lost = [pieces[i - 1] for i in np.unique(piece[(part == 0) & (piece > 0)])]
            raise ValueError(f"pezzi del modello senza parte: {', '.join(lost)}")
        edge, body = self._lines(piece, part, depth)
        out = ndi.distance_transform_edt(~body)
        line = np.clip(7 * piece.shape[0] / 2080 - out + .5, 0, 1) * ~body
        byte = lambda x: (x * 255).round().clip(0, 255).astype(np.uint8)  # noqa: E731
        return {"part": part[::2, ::2].astype(np.uint8), "rest": q["rest"][::2, ::2], "lo": q["lo"].astype(np.float32), "hi": q["hi"].astype(np.float32), "facing": byte(np.abs(normal[::2, ::2, 2])), "edge": byte(_half(edge)),
                "alpha": byte(_half(np.maximum(body, line))), "inside": byte(_half(body)), "flat": self._flat(part, normal, edge).round().clip(0, 255).astype(np.uint8)}

    def _lines(self, piece, part, depth):
        """ink where a piece ends, or passes in front of itself"""
        body, k = piece > 0, piece.shape[0] / 2080
        wide = np.array([0] + [self.cloths[p["cloth"]].get("line", 1) if "cloth" in p else 1 for p in self.parts])
        step = np.array([1e9] + [self.cloths[p["cloth"]].get("step", 13) if "cloth" in p else 13 for p in self.parts])
        e = np.zeros(piece.shape, np.float32)
        away = np.zeros(piece.shape, bool)
        for ax in (0, 1):
            other = np.roll(body, 1, ax) & body
            away |= other & ((np.roll(piece, 1, ax) != piece) | (np.abs(np.roll(depth, 1, ax) - depth) > step[part]))
        for w in np.unique(wide[1:]):
            z = away & (wide[part] == w)
            if z.any():
                e = np.maximum(e, np.clip(2.7 * w * k - ndi.distance_transform_edt(~z) + .5, 0, 1))
        return e * body, body

    def _flat(self, part, normal, edge):
        """the guide without contours and paper"""
        k, light = part.shape[0] / 2080, ndi.gaussian_filter(normal @ LIGHT, 1.2)
        soft = ndi.gaussian_filter(light, 5 * k)
        dark = .55 * np.clip((.42 - soft) / .47, 0, 1) + .45 * np.clip((.18 - light) / .16, 0, 1)
        c = np.full((*part.shape, 3), PAPER, np.float32)
        for n, p in enumerate(self.parts, 1):
            z = part == n
            if z.any():
                m = self.cloths.get(p.get("cloth"), {"flat": np.array((200, 200, 200.)), "shade": np.array((150, 150, 150.))})
                c[z] = m["flat"] + (m["shade"] - m["flat"]) * dark[z][:, None]
        nx, ny = (ndi.gaussian_filter(normal[..., i], 1.3) for i in (0, 1))                                # furrows: fingers, ribs of wool
        crease = np.clip((-(np.gradient(nx, axis=1) - np.gradient(ny, axis=0)) - .04) / .05, 0, 1) * ndi.binary_erosion(part > 0, iterations=5)
        crease[ndi.binary_dilation(edge > .5, iterations=3)] = 0
        c = c * (1 - .9 * crease[..., None]) + INK * .9 * crease[..., None]
        return np.dstack([_half(c[..., i]) for i in range(3)])

    def drawing(self, view, frame):
        f = sorted(x for x in glob.glob(self.file(self.spec["drawings"], f"{view}-{frame:02d}*.png")) if os.path.basename(x)[len(view) + 3] in ".-")
        return f[0] if f else None

    def drawn(self, view):
        return [i for i in range(self.frames) if self.drawing(view, i)]

    def tone(self, rgb, part, free):
        """colours of the drawing -> approved ones, cloth by cloth: only the lit tone is matched, light and dark stay as drawn"""
        c, light, mark = rgb.copy(), rgb.mean(2), np.zeros(part.shape, np.float32)
        for name, m in self.cloths.items():
            z = np.isin(part, [n for n, p in enumerate(self.parts, 1) if p.get("cloth") == name])
            y = z & ~free
            if y.sum() < 60:
                continue
            a, b = np.percentile(light[y], [50, 88])
            lit = rgb[y & (light >= a) & (light <= b)].mean(0)
            mark += np.clip((light / max(lit.mean(), 40) - 1.2) / .25, 0, 1) * (z & free)            # a white letter keeps its own colour, the wool around it does not
            if lit.mean() > 40:
                c[z] = rgb[z] * np.clip(m["flat"] / np.maximum(lit, 3), .5, 1.7)
            if np.ptp(m["flat"]) < .06 * m["flat"].max():                                   # grey, black and white drift to brown and green across a drawing: only the light stays
                c[z] = c[z].mean(1)[:, None] * (m["flat"] / m["flat"].mean())
        return (c + (rgb - c) * mark[..., None]).clip(0, 255)

    def fits(self, raw, rgb, part):
        """True where the colour can belong to the cloth that is there: a sleeve drawn a little aside must not carry the jeans with it.
        The tint is read on the drawing as it is (raw), before a grey cuff becomes a blue one"""
        light = rgb.mean(2)
        tint = lambda c: c / np.maximum(c.mean(-1, keepdims=True), 40)  # noqa: E731
        t, names = tint(ndi.gaussian_filter(raw, (1.2, 1.2, 0))), list(self.cloths)
        d = np.stack([np.minimum(np.abs(t - tint(self.cloths[n]["flat"])).sum(2), np.abs(t - tint(self.cloths[n]["shade"])).sum(2)) for n in names], -1)
        own = np.array([0] + [names.index(p["cloth"]) if "cloth" in p else 0 for p in self.parts])[part]
        mine, best = np.take_along_axis(d, own[..., None], 2)[..., 0], d.min(2)
        top = np.array([self.cloths[n]["flat"].mean() for n in names])[own]
        return ((light < 60) | (mine < best + .15)) & (light < np.maximum(top * 1.3, 60))

    def free(self, part, rest):
        z = np.zeros(part.shape, bool)
        for b in self.spec.get("free", []):
            lo, hi = np.array(b["box"], np.float32)
            z |= (part == self.names.index(b["part"]) + 1) & ((rest >= lo) & (rest <= hi)).all(2)
        return z

    def _key(self, view, name):
        """a drawing as a source: (colours, part, position at rest, pixels that can be trusted)"""
        view = name.rpartition(":")[0] or view
        flipped, frame = name[-1] == "m", int(name.rpartition(":")[2].strip("m"))
        p = self.pose(view, frame)
        im = np.asarray(Image.open(self.drawing(view, frame)).convert("RGBA").resize(p["part"].shape[::-1], 1)).astype(np.float32)
        rgb, part, rest = im[..., :3], p["part"], p["rest"]
        k = part.shape[0] / TALL
        line, free, raw = ndi.distance_transform_edt(p["edge"] < .15), self.free(part, rest), rgb
        rgb = self.tone(raw, part, free)
        fit, lit = self.fits(raw, rgb, part) | free, (rgb.mean(2) > 60) & (line > 2.2 * k)
        white = np.isin(part, [n for n, q in enumerate(self.parts, 1) if "cloth" in q and self.cloths[q["cloth"]]["flat"].min() > 215])
        there = fit & ((_far(raw) >= 26) | white | free)                                     # bare paper can pass for skin
        for n in np.unique(part[part > 0]):                                                  # a part of another colour is not that part: its ink alone would be crumbs
            z = (part == n) & lit
            if z.any() and there[z].mean() < .45:
                fit[part == n] = False
        inked = np.isin(part, [n for n, q in enumerate(self.parts, 1) if self.cloths.get(q.get("cloth"), {}).get("ink")])
        ok = (part > 0) & (line > 2.2 * k) & (ndi.distance_transform_edt(part > 0) > 3 * k) & (p["facing"] > .22) & fit
        ok &= inked | free | (rgb.mean(2) > 62) | (line > 9 * k)                            # the ink of a contour drawn a little aside stays out
        if (im[..., 3] < 250).any():
            ok &= ndi.distance_transform_edt(im[..., 3] > 200) > 4.5 * k
        if flipped:
            ok &= ~free
            rgb, part, ok, rest = rgb[:, ::-1], self.flip[part[:, ::-1]], ok[:, ::-1], rest[:, ::-1] * np.array((1, -1, 1), np.float32)
        return rgb, part, rest, ok

    def sources(self, view, keys):
        return self._own(view, keys) + [f"{v}:{n}" for v in self.spec["views"][view].get("from", []) for n in self._own(v, self.drawn(v))]

    def _own(self, view, keys):
        return [f"{k}{m}" for k in keys for m in (("", "m") if self.spec["views"][view].get("mirror") else ("",))]


def _far(rgb):
    """how far each pixel is from the paper around the figure"""
    return np.abs(rgb - np.median(np.concatenate([rgb[:6].reshape(-1, 3), rgb[:, :6].reshape(-1, 3), rgb[:, -6:].reshape(-1, 3)]), 0)).max(2)


@functools.lru_cache(2)
def _open(path, _):
    return Drape(path)


def _again(path):
    """the same body for all the poses a worker does"""
    return _open(path, os.stat(path).st_mtime_ns)


# ---- which poses to draw

def _shows(a):
    """for the pose `key`, which of the visible points of the cycle it shows"""
    path, view, key, every = a
    d = _again(path)
    trees, rows = {}, []
    for name in d.sources(view, [key]):
        p = d.pose(view, key)
        part, rest = p["part"], p["rest"]
        ok = (part > 0) & (p["facing"] > .22) & (ndi.distance_transform_edt(p["edge"] < .15) > 2.2 * part.shape[0] / TALL)
        if name[-1] == "m":
            part, rest, ok = d.flip[part], rest * np.array((1, -1, 1), np.float32), ok & ~d.free(part, rest)
        for n in np.unique(part[ok]):
            trees.setdefault(n, []).append(cKDTree(rest[ok & (part == n)]))
    head = [n for n, q in enumerate(d.parts, 1) if q.get("head")]
    for f in range(0, d.frames, every):
        p = d.pose(view, f)
        z = (p["part"] > 0) & ~np.isin(p["part"], head)
        part, rest = p["part"][z][::7], p["rest"][z][::7]
        seen = np.zeros(len(part), bool)
        for n in np.unique(part):
            q = part == n
            for t in trees.get(n, []):
                seen[q] |= t.query(rest[q], distance_upper_bound=NEAR)[0] < NEAR
        rows.append(seen)
    return np.concatenate(rows)


def plan(path, gain=.02, most=4, workers=None, avoid=None):
    """greedy: first the pose that shows most, then the one that adds most, until the next adds less than `gain`.
    avoid: ["front:12", ...] poses that the redraw model does not keep, whatever the seed (a sole towards the viewer)"""
    d, res = Drape(path), {}
    skip = set(_wanted(d, avoid)) if avoid else set()
    step = max(1, d.frames // 8)
    cand = list(range(0, d.frames, step))
    with ProcessPoolExecutor(workers) as ex:
        todo = {(v, c): ex.submit(_shows, (d.path, v, c, max(1, d.frames // 12))) for v in d.spec["views"] for c in cand}
        for v in d.spec["views"]:
            z = np.array([todo[v, c].result() for c in cand])
            done, keys, cover = np.zeros(z.shape[1], bool), [], []
            bar = np.array([(v, c) in skip for c in cand])
            if bar.all():
                raise ValueError(f"{v}: nessuna posa rimasta")
            while len(keys) < min(most, int((~bar).sum())):
                add = np.where(bar, -1, (z & ~done).mean(1))
                b = int(add.argmax())
                if keys and add[b] < gain:
                    break
                done |= z[b]
                keys.append(cand[b])
                cover.append(round(float(done.mean()), 3))
            res[v] = {"draw": keys, "covers": cover, "with_all": round(float(z.any(0).mean()), 3)}
    n = sum(len(r["draw"]) for r in res.values())
    return {"views": res, "drawings": n, "instead_of": d.frames * len(res), "next": "gfx drape guide, poi job"}


# ---- guides and work for the redraw model

def _wanted(d, only):
    """["front:3", ...] or what the spec has already drawn"""
    if only:
        return [(o.split(":")[0], int(o.split(":")[1])) for o in only]
    return [(v, i) for v in d.spec["views"] for i in range(d.frames)]


def _guide(a):
    path, view, frame, out = a
    d = _again(path)
    p = d.pose(view, frame)
    c = p["flat"]
    ink = lambda x, w: x * (1 - w[..., None]) + INK * w[..., None]  # noqa: E731
    c = ink(ink(np.where(p["inside"][..., None] > 0, c, INK), p["edge"]), np.clip(p["alpha"] - p["inside"], 0, 1))
    c = c * p["alpha"][..., None] + PAPER * (1 - p["alpha"][..., None])
    f = os.path.join(out, f"{view}-{frame:02d}.png")
    Image.fromarray(c.clip(0, 255).astype(np.uint8)).save(f)
    return f


def guide(path, out, only=None, workers=None):
    d = Drape(path)
    os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor(workers) as ex:
        return {"out": out, "guides": len(list(ex.map(_guide, [(d.path, v, i, out) for v, i in _wanted(d, only)])))}


ASK = ("Finish image 1 as a clean, richly detailed hand-inked cartoon illustration. Trace image 1 exactly: same outline, same pose, same bent arms, same hands with every finger, "
       "same legs and shoes, all in the same places. {who}. Image 2 is the same character by the same artist: copy its ink line, face, hair, cloth and hatching, but not its pose.{old} "
       "Bold clean black outlines, soft shading, fine hatching in the shadows, exactly the colours of image 1. One single figure alone on an empty plain light grey background: "
       "no second head, no shadow on the ground, no text.")
OLD = " Image 3 is the old tiny drawing of the same step: dark shadows and folds fall on the clothes as there."


def job(path, guides, out, only, who, approved, old=None, seed=3, character=None):
    """who, approved, old: {view: words | picture | {frame: picture}}. Never more than three pictures: with four a small video card runs out of memory"""
    d, rows, here = Drape(path), [], os.path.dirname(os.path.abspath(out))
    rel = lambda f: os.path.relpath(os.path.abspath(f), here)  # noqa: E731
    for v, i in _wanted(d, only):
        g = os.path.join(guides, f"{v}-{i:02d}.png")
        with Image.open(g) as im:
            w, h = im.size
        if w % 16 or h % 16:
            raise ValueError(f"{g}: {w}x{h}, i lati devono essere multipli di 16 (size in passes.py)")
        o = (old or {}).get(v)
        o = o.get(str(i)) if isinstance(o, dict) else o
        rows.append({"prompt": ASK.format(who=who[v].strip().rstrip("."), old=OLD if o else ""), "size": [w, h], "seed": seed, "steps": 4, "out": rel(d.file(d.spec["drawings"], f"{v}-{i:02d}-s{seed}.png")),
                     "refs": [rel(g), rel(approved[v])] + ([rel(o)] if o else []), "character": rel(character) if character else None, **({"face_hidden": True} if character else {})})
    os.makedirs(here, exist_ok=True)
    os.makedirs(d.file(d.spec["drawings"]), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"images": rows}, f, indent=1, ensure_ascii=False)
    return {"out": out, "images": len(rows), "next": "gfx redraw <job> --resume, poi gfx drape check"}


# ---- did the drawing keep the pose?

def _agree(a):
    path, view, frame, least = a
    d = _again(path)
    p, f = d.pose(view, frame), d.drawing(view, frame)
    part = p["part"]
    rgb = np.asarray(Image.open(f).convert("RGB").resize(part.shape[::-1], 1)).astype(np.float32)
    free, row = d.free(part, p["rest"]), {}
    good = d.fits(rgb, d.tone(rgb, part, free), part) | free
    empty = _far(rgb) < 26
    pale = ~empty                                                 # something drawn outside the model: a limb elsewhere
    k = part.shape[0] / TALL
    solid = ndi.binary_erosion(part > 0, iterations=max(1, round(3 * k)))
    for n, q in enumerate(d.parts, 1):
        z = (part == n) & solid
        if q.get("head") or z.sum() < 250 * k * k:
            continue
        white = d.cloths[q["cloth"]]["flat"].min() > 215
        v = float((good & (~empty | white))[z].mean())
        if v < least:
            row[q["name"]] = round(v, 2)
    out = ndi.binary_opening(pale & (ndi.distance_transform_edt(part == 0) > 9 * k), iterations=max(1, round(3 * k)))
    head = np.isin(part, [n for n, q in enumerate(d.parts, 1) if q.get("head")])
    out &= ndi.distance_transform_edt(~head) > 60 * k if head.any() else True
    if out.sum() > .012 * (part > 0).sum():
        row["outside"] = round(float(out.sum() / (part > 0).sum()), 3)
    return f"{view}:{frame}", row


def check(path, least=.6, workers=None):
    """parts of each drawing that are not where the model has them. The hands say it first: they are small and move most"""
    d = Drape(path)
    rows = [(d.path, v, i, least) for v in d.spec["views"] for i in d.drawn(v)]
    if not rows:
        raise ValueError(f"nessun disegno in {d.file(d.spec['drawings'])}")
    with ProcessPoolExecutor(workers) as ex:
        bad = {n: r for n, r in ex.map(_agree, rows) if r}
    return {"drawings": len(rows), "off_the_pose": bad, "ok": not bad, "next": "altro seme per quelli segnati; le parti buone di un disegno sbagliato servono comunque (keys)" if bad else "gfx drape finish"}


# ---- every pose from the few that are drawn

def _order(d, view, keys):
    """per part, the drawings from the one that shows most of it. The same order for the whole cycle: changing it on the way is a jump"""
    seen = {}
    for name in d.sources(view, keys):
        _, part, _, ok = d.key(view, name)
        n = np.bincount(part[ok], minlength=len(d.parts) + 1)
        n = n * n / np.maximum(np.bincount(part.ravel(), minlength=len(d.parts) + 1), 1)       # a part drawn elsewhere counts little, however big
        for i, q in enumerate(d.parts, 1):
            seen.setdefault(q["name"], []).append((-int(n[i]), name))
    return {q["name"]: q.get("keys", {}).get(view) or [k for n, k in sorted(seen[q["name"]]) if n < -12] for q in d.parts}


def _carry(d, view, frame, order):
    p = d.pose(view, frame)
    part, rest = p["part"], p["rest"]
    out, done, bare = p["flat"].copy(), np.zeros(part.shape, bool), {}
    for n in np.unique(part[part > 0]):
        q, z = d.parts[n - 1], part == n
        if q.get("head") or q.get("plain") is True or view in (q.get("plain") or []):
            continue
        for name in order[q["name"]]:
            rgb, kp, kr, ok = d.key(view, name)
            left, src = z & ~done, ok & (kp == n)
            if not left.any() or src.sum() < 12:
                continue
            far, j = cKDTree(kr[src]).query(rest[left], k=4, distance_upper_bound=NEAR * 3)
            good = far[:, 0] < NEAR
            if not good.any():
                continue
            far, j = far[good], j[good]
            w = np.where(np.isfinite(far), 1 / (far + .3) ** 2, 0)
            yx = np.argwhere(src)[np.where(np.isfinite(far), j, 0)]
            at = (yx * w[..., None]).sum(1) / w.sum(1)[:, None]
            where = tuple(np.argwhere(left)[good].T)
            out[where] = np.stack([ndi.map_coordinates(rgb[..., c], at.T, order=1) for c in range(3)], 1)
            done[where] = True
        if z.sum() > 200:
            bare[q["name"]] = round(1 - float(done[z].mean()), 2)
    near = ndi.distance_transform_edt(part == 0, return_distances=False, return_indices=True)
    c = out[near[0], near[1]]
    c = c * p["inside"][..., None] + INK * (1 - p["inside"][..., None])
    c = c * (1 - p["edge"][..., None]) + INK * p["edge"][..., None]
    return np.dstack([c, p["alpha"] * 255]).clip(0, 255), bare


def _head(d, view, frame, body):
    """the approved head over the drawn body, turned and moved as the head of the model"""
    h, p = d.spec["head"][view], d.pose(view, frame)
    part, rest = p["part"], p["rest"]
    mine = np.isin(part, [n for n, q in enumerate(d.parts, 1) if q.get("head")])
    yx = np.argwhere(mine)[::5]
    a = np.c_[rest[mine][::5], np.ones(len(yx))]
    look = np.linalg.lstsq(a.T @ a + np.eye(4) * 1e-3, a.T @ yx[:, ::-1], rcond=None)[0]           # a head is rigid and the camera has no perspective: a plain linear map
    to = np.c_[np.array(h["rest"], float), np.ones(2)] @ look
    im = Image.open(d.file(h["image"])).convert("RGBA")
    c = [complex(*x) for x in (*h["points"], *to)]
    turn = (c[3] - c[2]) / (c[1] - c[0])
    shift, size = c[2] - turn * c[0], part.shape[::-1]
    back = 1 / turn
    o = -back * shift
    g = np.asarray(im).astype(np.float32) / 255
    g = np.dstack([g[..., :3] * g[..., 3:], g[..., 3]])
    blur = max(0, .35 * (abs(back) - 1))
    m = np.array([[back.real, back.imag], [-back.imag, back.real]])                                 # (y, x) of the drawing for each (y, x) of the canvas
    g = np.dstack([ndi.affine_transform(ndi.gaussian_filter(g[..., k], blur), m, offset=(o.imag, o.real), output_shape=size[::-1], order=1) for k in range(4)])
    gone = ndi.gaussian_filter(((ndi.distance_transform_edt(~mine) < 8 * part.shape[0] / TALL) & ~(ndi.binary_erosion(part > 0, iterations=1) & ~mine)).astype(np.float32), .6)[..., None]
    b = np.dstack([body[..., :3] / 255 * body[..., 3:] / 255, body[..., 3] / 255]) * (1 - gone)
    front = np.isin(part, [n for n, q in enumerate(d.parts, 1) if q["name"] in h.get("over", [])])
    if front.any():
        front = ndi.gaussian_filter(ndi.binary_dilation(front, iterations=2).astype(np.float32), .6)[..., None]      # with its outline
        g, b = g * (1 - front), b + (np.dstack([body[..., :3] / 255 * body[..., 3:] / 255, body[..., 3] / 255]) - b) * front
    r = g + b * (1 - g[..., 3:])
    return np.dstack([r[..., :3] / np.maximum(r[..., 3:], 1e-3), r[..., 3]]).clip(0, 1) * 255, round(float(np.degrees(np.angle(turn))), 1)


def _finish(a):
    path, view, frames, out, order = a
    d, rows = _again(path), {}
    for i in frames:
        im, bare = _carry(d, view, i, order)
        if view in d.spec.get("head", {}):
            im, _ = _head(d, view, i, im)
        Image.fromarray(im.round().astype(np.uint8)).save(os.path.join(out, f"{view}-{i:02d}.png"))
        rows[i] = bare
    return view, rows


def finish(path, out, only=None, workers=None):
    d = Drape(path)
    os.makedirs(out, exist_ok=True)
    want, workers = _wanted(d, only), workers or os.cpu_count() or 1
    missing = [v for v in {v for v, _ in want} if not d.sources(v, d.drawn(v))]
    if missing:
        raise ValueError(f"viste senza disegni: {', '.join(missing)}")
    with ProcessPoolExecutor(workers) as ex:
        views = list(dict.fromkeys(v for v, _ in want))
        order = dict(zip(views, ex.map(_order_of, [(d.path, v) for v in views])))
        per = max(1, round(workers / len(views)))
        jobs = [(d.path, v, [i for w, i in want if w == v][k::per], out, order[v]) for v in views for k in range(per)]
        bare = {}
        for v, rows in ex.map(_finish, [j for j in jobs if j[2]]):
            for r in rows.values():
                for n, x in r.items():
                    bare.setdefault(v, {}).setdefault(n, []).append(x)
    guide_ = {v: {n: round(float(np.mean(x)), 2) for n, x in r.items() if np.mean(x) > .25} for v, r in bare.items()}
    return {"out": out, "frames": len(want), "order": order, "from_the_guide": {v: r for v, r in guide_.items() if r}, "next": "gfx drape steady, poi si guarda in movimento"}


def _order_of(a):
    d = _again(a[0])
    return _order(d, a[1], d.drawn(a[1]))


def _jump(a):
    path, view, i, folder = a
    d, row = _again(path), {}
    k = (i + 1) % d.frames
    p = [d.pose(view, x) for x in (i, k)]
    im = [ndi.gaussian_filter(np.asarray(Image.open(os.path.join(folder, f"{view}-{x:02d}.png")).convert("L")).astype(np.float32), 2) for x in (i, k)]
    for n, q in enumerate(d.parts, 1):
        if q.get("head"):
            continue
        z = [x["part"] == n for x in p]
        if min(z[0].sum(), z[1].sum()) < 300:
            continue
        far, j = cKDTree(p[0]["rest"][z[0]][::2]).query(p[1]["rest"][z[1]][::3])
        ok = far < NEAR + 1
        if ok.sum() > 50:
            row[q["name"]] = float(np.abs(im[0][z[0]][::2][j[ok]] - im[1][z[1]][::3][ok]).mean())
    return view, i, row


def steady(path, folder, workers=None):
    """light change of the same point of cloth between neighbours; peaks: much more than the usual of that part"""
    d, t = Drape(path), {}
    with ProcessPoolExecutor(workers) as ex:
        for v, i, row in ex.map(_jump, [(d.path, v, i, folder) for v in d.spec["views"] for i in range(d.frames)]):
            for n, x in row.items():
                t.setdefault(v, {}).setdefault(n, {})[i] = x
    peaks, usual = {}, {}
    for v, r in t.items():
        usual[v] = round(float(np.median([x for q in r.values() for x in q.values()])), 1)
        for n, q in r.items():
            m = float(np.median(list(q.values())))
            hi = {i: round(x, 1) for i, x in q.items() if x > max(2.2 * m, m + 12)}
            if hi:
                peaks.setdefault(v, {})[n] = hi
    return {"usual": usual, "peaks": peaks, "ok": not peaks}
