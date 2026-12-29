"""Cross references between assets of the same game.

Backgrounds: the same place is often drawn twice, whole (the "pan", panoramic) and closer or cropped
(the "detail"). `find` looks for these pairs; `widen` fills the side bands of the detail with what the
pan shows there; `enrich` brings the fine detail of the close drawing into the pan.

A relation is {"pan", "detail", "scale", "dx", "dy"}, in original (1x) pixels:
    x_pan = dx + scale * x_detail        y_pan = dy + scale * y_detail      (edges, not pixel centres)
scale < 1: the detail is a zoom of the pan; scale = 1: another portion at the same size. The file can
be written or corrected by hand (redrawn scenes escape the automatic search).
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

from .gfx import gaussian

EXT = (".png", ".jpg", ".jpeg", ".webp")
SCALES = (1.0, .87, .75, .67, .58, .5, .43, .37, .32, .25)
LUM = np.array([.299, .587, .114], np.float32)


def _images(d):
    return {os.path.splitext(f)[0]: os.path.join(d, f) for f in sorted(os.listdir(d)) if f.lower().endswith(EXT)}


def _rgb(path):
    return np.asarray(Image.open(path).convert("RGB"), np.float32)


def _structure(gray, sigma=6.0):
    """luminance without its slow part: a different light or palette counts less than the drawing"""
    return gray - gaussian(gray, sigma)


def _resize(a, w, h, how=Image.BOX):
    return np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((max(1, w), max(1, h)), how), np.float32)


def _window_std(a, ph, pw):
    """standard deviation * sqrt(n) of every ph x pw window"""
    a = a.astype(np.float64)

    def s(v):
        c = np.pad(v, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        return c[ph:, pw:] - c[:-ph, pw:] - c[ph:, :-pw] + c[:-ph, :-pw]
    return np.sqrt(np.maximum(s(a * a) - s(a) ** 2 / (ph * pw), 0))


class Searcher:
    """a pan ready to be searched many times: its spectrum and the energy of its windows are computed once"""

    def __init__(self, a, max_h, max_w):
        self.a = a
        self.shape = (_fast(a.shape[0] + max_h), _fast(a.shape[1] + max_w))
        self.f = np.fft.rfft2(a, self.shape).astype(np.complex64)
        self.den = {}

    def ncc(self, spectra, norms, ph, pw):
        """normalized correlation maps of a stack of zero-mean patches of the same size"""
        H, W = self.a.shape
        if (ph, pw) not in self.den:
            d = _window_std(self.a, ph, pw)
            self.den[ph, pw] = np.where(d > .4 * np.sqrt(ph * pw), 1 / np.maximum(d, 1e-6), 0).astype(np.float32)
        c = np.fft.irfft2(self.f * spectra, self.shape)[:, :H - ph + 1, :W - pw + 1]
        return c * self.den[ph, pw] / norms[:, None, None]


def _fast(n):
    """next size that the FFT handles quickly"""
    while True:
        m = n
        for q in (2, 3, 5):
            while m % q == 0:
                m //= q
        if m == 1:
            return n
        n += 1


def _patches(h, w, rows=3, cols=3):
    ph, pw = h * 2 // 5, w * 3 // 10
    for r in range(rows):
        for c in range(cols):
            yield round(r * (h - ph) / (rows - 1)), round(c * (w - pw) / (cols - 1)), ph, pw


def overlap_ncc(pan, det, s, dx, dy):
    """correlation over the whole common area, and the share of the detail that lies inside the pan"""
    h, w = det.shape
    sw, sh = round(w * s), round(h * s)
    d = _resize(det, sw, sh)
    x0, y0 = int(round(dx)), int(round(dy))
    ax0, ay0, ax1, ay1 = max(0, x0), max(0, y0), min(pan.shape[1], x0 + sw), min(pan.shape[0], y0 + sh)
    if ax1 - ax0 < 8 or ay1 - ay0 < 8:
        return 0.0, 0.0
    p, q = pan[ay0:ay1, ax0:ax1], d[ay0 - y0:ay1 - y0, ax0 - x0:ax1 - x0]
    p, q = p - p.mean(), q - q.mean()
    den = np.sqrt((p * p).sum() * (q * q).sum())
    return (float((p * q).sum() / den) if den > 1e-6 else 0.0), (ax1 - ax0) * (ay1 - ay0) / max(1, sw * sh)


def templates(det, shape, scales=SCALES):
    """patches of the detail at every scale, as spectra of the given size"""
    h, w = det.shape
    strong = np.abs(det).mean()
    res = []
    for s in scales:
        d = _resize(det, round(w * s), round(h * s))
        pos, pat = [], []
        for y, x, ph, pw in _patches(*d.shape):
            t = d[y:y + ph, x:x + pw]
            if ph < 9 or pw < 9 or np.abs(t).mean() < .4 * strong:
                continue  # flat patch (black border, plain sky): it fits anywhere
            pos.append((x, y))
            pat.append(t - t.mean())
        if len(pat) >= 3:
            pat = np.stack(pat)
            res.append((s, pos, np.conj(np.fft.rfft2(pat, shape)).astype(np.complex64),
                        np.sqrt((pat * pat).sum((1, 2))), pat.shape[1], pat.shape[2]))
    return res


def match(pan, tpl, min_patch=.55, min_votes=3, tol=3.0):
    """best placement of the detail (its `templates`) in the pan (a Searcher) or None: the patches are
    searched one by one and must agree on scale and position"""
    best = None
    for s, pos, spec, norms, ph, pw in tpl:
        if ph > pan.a.shape[0] or pw > pan.a.shape[1]:
            continue
        m = pan.ncc(spec, norms, ph, pw)
        flat = m.reshape(len(pos), -1)
        top = flat.argmax(1)
        found = [(int(t) % m.shape[2] - x, int(t) // m.shape[2] - y, float(flat[i, t]))
                 for i, (t, (x, y)) in enumerate(zip(top, pos)) if flat[i, t] >= min_patch]
        for ox, oy, _ in found:
            near = [f for f in found if abs(f[0] - ox) <= tol and abs(f[1] - oy) <= tol]
            v = sum(f[2] for f in near)
            if len(near) >= min_votes and (best is None or v > best["v"]):
                best = {"v": v, "scale": s, "dx": float(np.median([f[0] for f in near])),
                        "dy": float(np.median([f[1] for f in near])), "votes": len(near)}
    return best


def _refine(pan, det, m):
    """scale and position refined on the whole common area"""
    s, dx, dy = m["scale"], m["dx"], m["dy"]
    cx, cy = dx + s * det.shape[1] / 2, dy + s * det.shape[0] / 2
    best = (overlap_ncc(pan, det, s, dx, dy)[0], s, dx, dy)
    for step, r in ((.02, 2), (.01, 1)):
        _, s0, dx0, dy0 = best
        cx, cy = dx0 + s0 * det.shape[1] / 2, dy0 + s0 * det.shape[0] / 2
        for k in range(-3, 4):
            s1 = s0 + k * step
            if not .15 < s1 <= 1.05:
                continue
            for oy in range(-r, r + 1):
                for ox in range(-r, r + 1):
                    x1, y1 = cx - s1 * det.shape[1] / 2 + ox, cy - s1 * det.shape[0] / 2 + oy
                    v = overlap_ncc(pan, det, s1, x1, y1)[0]
                    if v > best[0] + 1e-4:
                        best = (v, s1, x1, y1)
    return best


def _pairs_of(args):
    """every pan for one detail (a worker process)"""
    det, im, r, min_ncc, min_votes = args
    b = im[det]
    mh, mw = max(v.shape[0] for v in im.values()), max(v.shape[1] for v in im.values())
    global _PANS
    if _PANS is None or _PANS[0] != (len(im), mh, mw):
        _PANS = ((len(im), mh, mw), {n: Searcher(v, mh * 2 // 5 + 1, mw * 3 // 10 + 1) for n, v in im.items()})
    tpl, rel = {}, []
    for pan, a in im.items():
        if pan == det:
            continue
        S = _PANS[1][pan]
        if S.shape not in tpl:
            tpl[S.shape] = templates(b, S.shape)
        m = match(S, tpl[S.shape])
        if not m:
            continue
        v, s, dx, dy = _refine(a, b, m)
        same = abs(s - 1) < .03
        if same and pan > det:   # same size: one direction is enough, `widen` works both ways
            continue
        if v < min_ncc or (m["votes"] < min_votes and not same):
            continue
        kind = "variante" if same and abs(dx) < 3 and abs(dy) < 3 else "porzione" if same else "zoom"
        rel.append({"pan": pan, "detail": det, "scale": round(s, 4), "dx": round(dx / r, 1),
                    "dy": round(dy / r, 1), "ncc": round(v, 3), "inside": round(overlap_ncc(a, b, s, dx, dy)[1], 2),
                    "votes": m["votes"], "kind": kind, "status": "da verificare"})
    return rel


_PANS = None


def find(src, out, work_w=128, min_ncc=.6, min_votes=5, sheet=None, workers=None):
    """pairs of backgrounds that show the same area, best first -> JSON for `widen` and `enrich`"""
    paths = _images(src)
    gray = {n: _rgb(p) @ LUM for n, p in paths.items()}
    # one reduction for all, or the scale between two images would mean nothing
    r = min(1.0, work_w / float(np.median([g.shape[1] for g in gray.values()]))) if gray else 1.0
    im = {n: _structure(_resize(g, round(g.shape[1] * r), round(g.shape[0] * r))) for n, g in gray.items()}
    im = {n: v for n, v in im.items() if np.abs(v).mean() > .5}
    jobs = [(n, im, r, min_ncc, min_votes) for n in im]
    n = workers or min(os.cpu_count() or 1, 8)
    if n > 1 and len(im) > 12:
        with ProcessPoolExecutor(n) as ex:
            rel = [x for part in ex.map(_pairs_of, jobs) for x in part]
    else:
        rel = [x for j in jobs for x in _pairs_of(j)]
    rel.sort(key=lambda x: -x["ncc"])
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"source": src, "relations": rel}, f, ensure_ascii=False, indent=2)
    if sheet and rel:
        check_sheet(paths, rel, sheet)
    return {"images": len(paths), "relations": len(rel), "out": out, "sheet": sheet if rel else None,
            "by_kind": {k: sum(1 for x in rel if x["kind"] == k) for k in ("zoom", "porzione", "variante")}}


def _sample(img, xs, ys):
    """bilinear sampling at pixel centres; the second result is False outside the image"""
    h, w = img.shape[:2]
    ok = (xs >= -.5) & (xs <= w - .5) & (ys >= -.5) & (ys <= h - .5)
    x, y = np.clip(xs, 0, w - 1), np.clip(ys, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]
    return ((img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy)
            + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy), ok


def _grid(w, h, k, left=0):
    """1x coordinates of the pixel centres of a canvas k times larger, `left` 1x pixels added on the left"""
    x = (np.arange(round(w * k)) + .5) / k - .5 - left
    y = (np.arange(round(h * k)) + .5) / k - .5
    return np.meshgrid(x, y)


def _blur(rgb, s):
    return np.dstack([gaussian(rgb[..., c], s) for c in range(3)])


def _invert(r):
    s = r["scale"]
    return {"pan": r["detail"], "detail": r["pan"], "scale": 1 / s, "dx": -r["dx"] / s, "dy": -r["dy"] / s}


def widen_one(pan1, det1, r, extend, pan_hd=None, det_hd=None):
    """(image, mask of what is still missing, data): the detail with `extend` 1x pixels per side taken from
    the pan. The centre is the detail, untouched; colours are matched on the common area."""
    det_hd = det1 if det_hd is None else det_hd
    pan_hd = pan1 if pan_hd is None else pan_hd
    h, w = det1.shape[:2]
    k, kp = det_hd.shape[1] / w, pan_hd.shape[1] / pan1.shape[1]
    X, Y = _grid(w + 2 * extend, h, k, extend)
    band = (X < -.5) | (X > w - .5)

    def from_pan(x, y):
        return _sample(pan_hd, (r["dx"] + r["scale"] * (x + .5)) * kp - .5, (r["dy"] + r["scale"] * (y + .5)) * kp - .5)
    col, ok = from_pan(X, Y)
    CX, CY = _grid(w, h, 1)
    ref, common = from_pan(CX, CY)
    if common.sum() > 50:
        p, d = ref[common], det1[common]
        gain = np.clip(d.std(0) / np.maximum(p.std(0), 1), .7, 1.4)
        col = (col - p.mean(0)) * gain + d.mean(0)
    canvas = np.where((band & ok)[..., None], col, 0)
    e = round(extend * k)
    canvas[:, e:e + det_hd.shape[1]] = det_hd
    need = band & ~ok
    need[:, e:e + det_hd.shape[1]] = False
    data = {"extend": extend, "covered": round(float((band & ok).sum() / max(1, band.sum())), 3),
            "covered_left": round(float(ok[:, :e].mean()), 3) if e else 0,
            "covered_right": round(float(ok[:, -e:].mean()), 3) if e else 0,
            "magnification": round(1 / r["scale"], 2)}
    return canvas.clip(0, 255).astype(np.uint8), need, data


def enrich_one(pan1, det1, r, pan_hd, det_hd=None, feather=6):
    """the pan with its common area redrawn from the close drawing: the slow tones stay those of the pan,
    lines and textures are those of the detail. The area is replaced whole (blending only the fine detail
    doubles the outlines, because two drawings never coincide to the pixel) with a soft edge."""
    det_hd = det1 if det_hd is None else det_hd
    h, w = pan1.shape[:2]
    k, kd = pan_hd.shape[1] / w, det_hd.shape[1] / det1.shape[1]
    s = r["scale"]
    step = kd / (s * k)                    # detail pixels per output pixel: reduce first, no aliasing
    src = det_hd
    if step > 1.2:
        src = np.asarray(Image.fromarray(det_hd.clip(0, 255).astype(np.uint8)).resize(
            (max(1, round(det_hd.shape[1] / step)), max(1, round(det_hd.shape[0] / step))), Image.LANCZOS), np.float32)
        kd = src.shape[1] / det1.shape[1]
    X, Y = _grid(w, h, k)
    DX, DY = (X + .5 - r["dx"]) / s - .5, (Y + .5 - r["dy"]) / s - .5
    col, ok = _sample(src, (DX + .5) * kd - .5, (DY + .5) * kd - .5)
    if not ok.any():
        return pan_hd.clip(0, 255).astype(np.uint8), {"enriched": 0.0}
    base = np.where(ok[..., None], col, pan_hd)
    sig = 12 * k
    tone = np.clip(_blur(pan_hd, sig) - _blur(base, sig), -40, 40)
    # distance from the edge of the detail, in 1x pixels; an edge that is also the edge of the pan is not a seam
    dh, dw = det1.shape[:2]
    inf = 1e6
    far = np.minimum.reduce([
        np.where(r["dx"] > 1, DX * s, inf), np.where(r["dx"] + s * dw < w - 1, (dw - 1 - DX) * s, inf),
        np.where(r["dy"] > 1, DY * s, inf), np.where(r["dy"] + s * dh < h - 1, (dh - 1 - DY) * s, inf)])
    wgt = np.clip(far / feather, 0, 1) * ok
    res = pan_hd * (1 - wgt[..., None]) + (base + tone) * wgt[..., None]
    return res.clip(0, 255).astype(np.uint8), {"enriched": round(float((wgt > .5).mean()), 3),
                                               "detail_gain": round(1 / s, 2)}


def _hd(hd, name, like):
    p = _images(hd).get(name) if hd else None
    return _rgb(p) if p else like


def apply(relations, orig, out, mode, extend=0, hd=None, only=None, include_unchecked=False):
    """`widen` or `enrich` on the relations with status "ok" (`include_unchecked`: also the others)"""
    with open(relations, encoding="utf-8") as f:
        rels = json.load(f)["relations"]
    todo = []
    for r in rels:
        if r.get("status") == "scartata" or (r.get("status") != "ok" and not include_unchecked):
            continue
        if mode == "widen" and extend <= 0:
            raise ValueError("widen: serve --extend (pixel originali per lato)")
        todo.append(r)
        if mode == "widen" and r.get("kind") == "porzione":
            todo.append(dict(_invert(r), kind="porzione"))
    paths = _images(orig)
    os.makedirs(out, exist_ok=True)
    best = {}
    for r in todo:
        target = r["detail"] if mode == "widen" else r["pan"]
        if (only and target not in only) or r.get("kind") == "variante":
            continue
        p1, d1 = _rgb(paths[r["pan"]]), _rgb(paths[r["detail"]])
        ph, dh = _hd(hd, r["pan"], p1), _hd(hd, r["detail"], d1)
        src = r["pan"] if mode == "widen" else r["detail"]
        name = f"{target}.{mode}-{src}"
        if mode == "widen":
            im, need, data = widen_one(p1, d1, r, extend, ph, dh)
            if data["covered"] <= 0:
                continue
            Image.fromarray((need * 255).astype(np.uint8), "L").save(os.path.join(out, name + ".manca.png"))
        else:
            im, data = enrich_one(p1, d1, r, ph, dh)
            if data["enriched"] <= 0:
                continue
        Image.fromarray(im, "RGB").save(os.path.join(out, name + ".png"))
        best.setdefault(target, []).append(dict(data, file=name + ".png", source=src))
    with open(os.path.join(out, f"{mode}.json"), "w", encoding="utf-8") as f:
        json.dump(best, f, ensure_ascii=False, indent=2)
    return {"mode": mode, "scenes": len(best), "images": sum(map(len, best.values())), "out": out, "results": best}


def check_sheet(paths, rels, out, cell=320, limit=24):
    """numbered rows: pan with the frame of the detail, detail, detail as the pan shows it"""
    from PIL import ImageDraw
    rows = rels[:limit]
    H = cell * 5 // 8
    S = Image.new("RGB", (cell * 3 + 20, len(rows) * (H + 26)), (24, 24, 24))
    d = ImageDraw.Draw(S)
    for n, r in enumerate(rows):
        y = n * (H + 26)
        a, b = Image.open(paths[r["pan"]]).convert("RGB"), Image.open(paths[r["detail"]]).convert("RGB")
        box = (r["dx"], r["dy"], r["dx"] + r["scale"] * b.width, r["dy"] + r["scale"] * b.height)
        crop = a.crop(tuple(round(v) for v in box))
        d.text((4, y + 6), f"{n + 1}. {r['pan']} <- {r['detail']}  {r['kind']}  scala {r['scale']}  ncc {r['ncc']}",
               fill=(230, 230, 230))
        f = min(cell / a.width, H / a.height)
        S.paste(a.resize((round(a.width * f), round(a.height * f))), (0, y + 24))
        ImageDraw.Draw(S).rectangle([box[0] * f, y + 24 + box[1] * f, box[2] * f, y + 24 + box[3] * f],
                                    outline=(255, 0, 255), width=2)
        for i, im in enumerate((b, crop)):
            f2 = min(cell / im.width, H / im.height)
            S.paste(im.resize((max(1, round(im.width * f2)), max(1, round(im.height * f2)))),
                    ((i + 1) * (cell + 10), y + 24))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    S.save(out)
    return out
