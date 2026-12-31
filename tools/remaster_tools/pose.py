"""Constant body proportions between poses: bones measured joint to joint, never by total height.

A figure in mid-stride or with bent arms is naturally shorter than the same figure standing, so two poses are
compared segment by segment. `check` measures, `fit` rescales the segments that are off along their own axis
(what lies past the segment, a hand or a shoe, moves rigidly), `heights` takes the ratio between characters
from the original frames. The spec is described in references/pose.example.json."""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from . import refpack


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _lengths(points):
    p = np.asarray(points, float)
    return np.hypot(*(p[1:] - p[:-1]).T)


def check(spec, out=None):
    """length of every segment in every pose against the reference pose; `factor` is what `fit` would apply"""
    s = _load(spec) if isinstance(spec, str) else spec
    ref, tol, rows = s["reference"], s.get("tolerance", .06), []
    base = s["poses"][ref]["limbs"]
    for name, pose in s["poses"].items():
        if name == ref:
            continue
        for limb, pts in pose["limbs"].items():
            of = limb.split("@")[0]                       # "arm@far" is measured against "arm"
            if of not in base:
                raise ValueError(f"{name}: l'arto {of} non è nella posa di riferimento {ref}")
            a, b = _lengths(base[of]), _lengths(pts)
            if len(a) != len(b):
                raise ValueError(f"{name}/{limb}: {len(pts)} articolazioni, nel riferimento {len(base[of])}")
            for i, (x, y) in enumerate(zip(a, b)):
                rows.append({"pose": name, "limb": limb, "segment": i, "reference": round(float(x), 1),
                             "length": round(float(y), 1), "factor": round(float(x / y), 3), "ok": bool(abs(y / x - 1) <= tol)})
            rows.append({"pose": name, "limb": limb, "segment": "intero", "reference": round(float(a.sum()), 1),
                         "length": round(float(b.sum()), 1), "factor": round(float(a.sum() / b.sum()), 3),
                         "ok": bool(abs(b.sum() / a.sum() - 1) <= tol)})
    res = {"reference": ref, "tolerance": tol, "ok": all(r["ok"] for r in rows), "segments": rows}
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
    return res


def _mask(size, poly, grow=0):
    m = Image.new("L", size)
    ImageDraw.Draw(m).polygon([tuple(p) for p in poly], fill=255)
    a = np.asarray(m) > 0
    return ndi.binary_dilation(a, iterations=grow) if grow else a


def stretch(src, dst, poly, start, end, factor):
    """rescale along start->end the part of `src` (RGBA float) inside `poly` and put it on `dst`; past `end` it only moves"""
    h, w = src.shape[:2]
    e = np.asarray(start, float)
    d = np.asarray(end, float) - e
    n = float(np.hypot(*d))
    d /= n
    solid = src[..., 3] > 0
    dst = dst.copy()
    dst[ndi.binary_dilation(_mask((w, h), poly) & solid)] = 0
    part = src * (_mask((w, h), poly, 3) & solid)[..., None]             # 3 px before the joint, where the map is identity
    y, x = np.mgrid[0:h, 0:w].astype(float)
    t = (x - e[0]) * d[0] + (y - e[1]) * d[1]
    m = n * factor
    s = np.where(t < 0, t, np.where(t < m, t / factor, t + n - m)) - t
    part[..., :3] *= part[..., 3:] / 255
    p = np.dstack([ndi.map_coordinates(part[..., c], [y + s * d[1], x + s * d[0]], order=1) for c in range(4)])
    a = p[..., 3:] / 255
    da = dst[..., 3:] / 255
    oa = a + da * (1 - a)
    rgb = (p[..., :3] + dst[..., :3] * da * (1 - a)) / np.maximum(oa, 1e-6)
    return np.dstack([rgb, oa * 255])


def fit(spec, pose, out):
    """bring the segments of a pose that are out of tolerance to the length of the reference pose.
    Joints move along the chain; the result still has to be cleaned up at the joints by a redraw."""
    s = _load(spec)
    base = os.path.dirname(os.path.abspath(spec))
    p = s["poses"][pose]
    img = np.asarray(Image.open(os.path.join(base, p["image"])).convert("RGBA")).astype(float)
    bad = [r for r in check(s)["segments"] if r["pose"] == pose and r["segment"] != "intero" and not r["ok"]]
    done, todo = [], []
    for r in sorted(bad, key=lambda r: -r["segment"]):                    # from the extremity up: earlier joints stay valid
        poly = p.get("masks", {}).get(r["limb"], {}).get(str(r["segment"]))
        if not poly:
            todo.append(f"{r['limb']}/{r['segment']}")
            continue
        pts = p["limbs"][r["limb"]]
        img = stretch(img, img, poly, pts[r["segment"]], pts[r["segment"] + 1], r["factor"])
        done.append({"limb": r["limb"], "segment": r["segment"], "factor": r["factor"]})
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    Image.fromarray(img.clip(0, 255).round().astype(np.uint8), "RGBA").save(out)
    return {"out": out, "fitted": done, "without_mask": todo}


def heights(frames, reference=None):
    """height of the original frames (same pose, standing) and ratio to the reference character: the HD keeps it"""
    rows = {}
    for f in frames:
        im, name = refpack.load_frame(f)
        box = im.getchannel("A").getbbox()
        if box:
            rows[name] = box[3] - box[1]
    if not rows:
        raise ValueError("nessun fotogramma con pixel visibili")
    ref = reference or next(iter(rows))
    if ref not in rows:
        raise ValueError(f"riferimento {ref} assente: {', '.join(rows)}")
    return {"reference": ref, "precision": round(1 / rows[ref], 4),
            "frames": {k: {"height": v, "ratio": round(v / rows[ref], 4)} for k, v in rows.items()}}


def _head(path, part, rows=300):
    """silhouette of the top of a figure, every figure brought to the same total height"""
    a = np.asarray(Image.open(path).convert("RGBA"))[..., 3] > 127
    ys, xs = np.where(a)
    if not len(ys):
        raise ValueError(f"{path}: nessuna figura (serve lo sfondo trasparente)")
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = a[:max(2, round(a.shape[0] * part))]
    w = max(2, round(a.shape[1] * rows / a.shape[0]))
    return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, rows), Image.BILINEAR)) > 127


def _overlap(a, b):
    """best agreement (intersection over union) sliding b sideways over a, and the two on the same canvas"""
    w = max(a.shape[1], b.shape[1]) * 2
    ca, x0 = np.zeros((a.shape[0], w), bool), (w - a.shape[1]) // 2
    ca[:, x0:x0 + a.shape[1]] = a
    best = (-1., None)
    mid, reach = (w - b.shape[1]) // 2, max(2, a.shape[1] // 4)
    for x in range(max(0, mid - reach), min(w - b.shape[1], mid + reach) + 1):
        cb = np.zeros_like(ca)
        cb[:, x:x + b.shape[1]] = b
        v = float((ca & cb).sum() / (ca | cb).sum())
        if v > best[0]:
            best = (v, cb)
    return best[0], ca, best[1]


def views(front, back, part=.27, least=.9, out=None):
    """the back view must have the head outline of the front view, mirrored: tuft, side locks and ears on the right side.
    `not_mirrored` is the agreement with the front as it is: when it wins, the back was drawn the wrong way round"""
    if not 0 < part <= 1:
        raise ValueError("--part va da 0 a 1 (parte alta della figura da confrontare)")
    f, b = _head(front, part), _head(back, part)
    m, canvas, placed = _overlap(f[:, ::-1], b)
    d = _overlap(f, b)[0]
    res = {"agree": round(m, 3), "not_mirrored": round(d, 3), "ok": bool(m >= least and m >= d)}
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        i = np.full(canvas.shape + (3,), 214, np.uint8)
        i[canvas & placed], i[canvas & ~placed], i[~canvas & placed] = (120, 120, 120), (40, 110, 220), (220, 60, 40)
        Image.fromarray(i).save(out)
        res["sheet"] = out
    return res
