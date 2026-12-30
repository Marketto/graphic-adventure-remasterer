"""The scene goes on beyond its edges, painted by a local image model; the approved picture stays pixel for pixel.

canvas(): what the model receives, the picture in place on a wider page with flat grey where it has to paint. A room drawn
as a vignette on black keeps only the vignette: the black around it is painted too.
merge(): from the answer only the new part is taken. The model shifts the picture a little and changes its colours: both
are measured on the part the two pictures share, and corrected on the part they do not."""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from .lighting import boxes

GREY = (128, 128, 128)


def _open(p):
    im = Image.open(p)
    if im.mode in ("RGBA", "LA", "P"):          # what is transparent is nothing, not the colour hidden under it
        im = im.convert("RGBA")
        im = Image.alpha_composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im)
    return im.convert("RGB")


def area(img, vignette=False, black=14):
    """bool mask of what is picture; with `vignette`, the flat black around the room is left out. `black`: a dark drawing
    keeps some levels of noise. A black part of the room that touches the outside cannot be told from it: look at the page"""
    a = np.asarray(img).max(2)
    if not vignette:
        return np.ones(a.shape, bool)
    n = max(4, a.shape[1] // 80)
    k = np.pad(a > black, 4 * n)
    k = ndi.binary_fill_holes(ndi.binary_closing(k, iterations=n))[4 * n:-4 * n, 4 * n:-4 * n]
    lab, m = ndi.label(k)
    if not m:
        raise ValueError("immagine tutta nera")
    n_px = np.bincount(lab.ravel())
    n_px[0] = 0
    k = np.isin(lab, np.flatnonzero(n_px >= n_px.max() * .05))      # every panel of the picture, not the specks
    return ndi.binary_erosion(k, iterations=max(1, n // 3), border_value=1)


def canvas(src, out, side, size=None, vignette=False):
    """side: pixels to add on each side, at the scale of the picture. size: (w, h) the model works at"""
    img = _open(src)
    k = area(img, vignette)
    page = Image.new("RGB", (img.width + 2 * side, img.height), GREY)
    page.paste(img, (side, 0), Image.fromarray((k * 255).astype(np.uint8)))
    if size:
        page = page.resize(tuple(size), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    page.save(out)
    return {"written": out, "size": page.size, "to_paint": round(1 - float(k.sum()) / ((img.width + 2 * side) * img.height), 3)}


def _shift(a, b, k, reach):
    """whole-pixel shift of b that best covers a, on the shared part, edges only: (dy, dx, still at the end of the search)"""
    a, b = (ndi.gaussian_gradient_magnitude(x, 1.2) for x in (a, b))
    at = np.flatnonzero(ndi.binary_erosion(k, iterations=reach + 2))
    at = at[:: max(1, len(at) // 200000)]
    a, b, w = a.ravel()[at], b.ravel(), k.shape[1]
    if not len(at) or a.max() < 1e-3:
        return 0, 0, False                      # nothing to hold on to: better still than somewhere at random
    best = (0., 0, 0)
    for dy, dx in sorted(((y, x) for y in range(-reach, reach + 1) for x in range(-reach, reach + 1)), key=lambda q: q[0] ** 2 + q[1] ** 2):
        c = b[at - dy * w - dx]
        v = float((a * c).sum() / max(float((c * c).sum()) ** .5, 1e-6))
        if v > best[0] * 1.0001:                # equal scores: the smallest shift
            best = (v, dy, dx)
    return best[1], best[2], max(abs(best[1]), abs(best[2])) == reach


def _fill(g, z):
    """what is under the mask, from the pixels around it: wide averages first, then finer ones up to the edge"""
    o, known = g.copy(), (~z).astype(np.float32)
    o[z] = g[~z].mean(0)
    s = max(2., z.sum() ** .5 / 2)
    while s >= .7:
        q = ndi.gaussian_filter(known, s)
        v = np.stack([ndi.gaussian_filter(g[..., c] * known, s) for c in range(g.shape[2])], 2) / np.maximum(q, 1e-6)[..., None]
        a = (q / .2).clip(0, 1)[..., None]              # where enough of the picture is within reach
        o[z] = (o * (1 - a) + v * a)[z]
        s /= 1.6
    return o


def _same(a, b, k):
    """1: the shapes of the shared part are the same; about 0: another scene. None without shapes to compare.
    Shapes, not colours: a dark scene differs little from any other dark one"""
    s = a.shape[1] / 428
    a, b = (ndi.gaussian_gradient_magnitude(x, s) for x in (a, b))
    q = ndi.binary_erosion(k, iterations=max(2, int(4 * s)))
    if q.sum() < 200 or a[q].std() < .05:
        return None
    return float(np.corrcoef(a[q], b[q])[0, 1]) if b[q].std() > 1e-6 else 0.


# measured on the first seven rooms: the answer for the right scene gives .64-.95, the one for another scene -.05-.08
SAME = .5


def merge(src, painted, out, side, vignette=False, blend=.008, reach=None, erase=(), original=None):
    """`painted`: the answer of the model on the page of `canvas`. Out: the whole wide scene.
    erase: boxes (x0, y0, x1, y1, fractions of the wide scene) of small invented things to paint out of the new part.
    reach: how far the shift is searched, in pixels; one hundred and sixtieth of the width when not given.
    original: the enlarged original; <out>.ref.png is then the same wide scene with it in the middle, the reference
    `gfx faithful` needs (a reference without the new sides would squeeze the scene).
    The widths of the seam and of the correction (w / 70, w / 14, .25) are chosen by eye on wide scenes of 1284 pixels."""
    img = _open(src)
    h, w = img.height, img.width + 2 * side
    k = np.zeros((h, w), bool)
    k[:, side:side + img.width] = area(img, vignette)
    o = np.zeros((h, w, 3), np.float32)
    o[:, side:side + img.width] = np.asarray(img)
    g = np.asarray(_open(painted).resize((w, h), Image.LANCZOS)).astype(np.float32)
    if erase:
        z = np.zeros((h, w), bool)
        for q in boxes(erase, w, h, "erase"):
            z[q] = True
        g = _fill(g, z)
    if k.sum() < 400 or min(h, img.width) < 32:
        raise ValueError("immagine troppo piccola per confrontare i colori")
    dy, dx, far = _shift(o.mean(2) * k, g.mean(2), k, reach or max(4, -(-w // 160)))
    g = ndi.shift(g, (dy, dx, 0), order=1, mode="nearest")
    # colours: how the model changed those of the shared part, applied to what it painted
    s = max(1., w / 640)
    inner = ndi.binary_erosion(k, iterations=int(3 * s))
    terms = lambda c: np.stack([np.ones(len(c)), *c.T, *(c.T ** 2), c[:, 0] * c[:, 1], c[:, 1] * c[:, 2], c[:, 0] * c[:, 2]], 1)  # noqa: E731
    gb, ob = (ndi.gaussian_filter(x, (s, s, 0)) for x in (g, o))
    pick = np.flatnonzero(inner)
    if len(pick) < 100:
        raise ValueError("la parte in comune è troppo piccola per confrontare i colori")
    pick = pick[:: max(1, len(pick) // 40000)]
    x, y = terms(gb.reshape(-1, 3)[pick] / 255), ob.reshape(-1, 3)[pick] / 255
    m = np.linalg.solve(x.T @ x + np.eye(x.shape[1]) * len(x) * 1e-3, x.T @ (y - gb.reshape(-1, 3)[pick] / 255))
    t = g / 255 + (terms((gb / 255).reshape(-1, 3)) @ m).reshape(h, w, 3)
    # what is still off along the seam fades away from it
    rim = inner & ~ndi.binary_erosion(inner, iterations=max(3, w // 60))
    d = np.where(rim[..., None], ob / 255 - ndi.gaussian_filter(t, (s, s, 0)), 0)
    r = w / 70
    q = ndi.gaussian_filter(rim.astype(np.float32), r)
    near = np.stack([ndi.gaussian_filter(d[..., c], r) for c in range(3)], 2) / np.maximum(q, 1e-4)[..., None]
    at = ndi.distance_transform_edt(~rim, return_distances=False, return_indices=True)      # each pixel asks the nearest seam
    fix = ndi.gaussian_filter(near[at[0], at[1]], (r, r, 0)).clip(-.25, .25)
    dist = ndi.distance_transform_edt(~k)
    t = t + fix * np.exp(-dist / (w / 14))[..., None]
    b = max(2., blend * w)
    z = (ndi.distance_transform_edt(k) / b).clip(0, 1)[..., None]
    if not vignette:
        z[0], z[-1] = z[1], z[-2]
    z = z * z * (3 - 2 * z)
    res = (o / 255 * z + t * (1 - z)).clip(0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    Image.fromarray((res * 255 + .5).astype(np.uint8)).save(out)
    if original:
        ref = Image.fromarray((res * 255 + .5).astype(np.uint8))
        u = _open(original).resize(img.size, Image.LANCZOS)
        ref.paste(u, (side, 0), Image.fromarray((k[:, side:side + img.width] * 255).astype(np.uint8)))
        ref.save(os.path.splitext(out)[0] + ".ref.png")
    seen = ndi.binary_erosion(k, iterations=int(b) + 1)
    err = float(np.abs(ob / 255 - ndi.gaussian_filter(t, (s, s, 0)))[seen].mean()) if seen.any() else 0.
    same = _same(o.mean(2), g.mean(2), k)
    # a model that has redrawn the shared part has understood another scene: say less, and try again
    why = [q for q, bad in (("altra scena", same is not None and same < SAME), ("spostamento oltre il limite", far), ("colori lontani", err > .08)) if bad]
    return {"written": out, "shift": [dx, dy], "colour_error": round(err, 3), "same_scene": None if same is None else round(same, 2),
            "try_again": bool(why), "why": why}


# ------------------------------------------------------------------ scenes that repeat
def period(strip, lo=16, hi=None):
    """How many columns apart a strip repeats, and how well (1: identical). A road, a fence, a row of columns."""
    g = np.asarray(strip, dtype=float).mean(-1) if np.asarray(strip).ndim == 3 else np.asarray(strip, dtype=float)
    s = g - g.mean(1, keepdims=True)
    w, best = s.shape[1], (0.0, 0)
    for d in range(lo, min(hi or w // 2, w - 8) + 1):
        a, b = s[:, :w - d], s[:, d:]
        q = float((a * b).sum() / (np.sqrt((a * a).sum() * (b * b).sum()) + 1e-9))
        if q > best[0] + .01:           # among equals, the shortest
            best = (q, d)
    return best[1], round(best[0], 3)


def repeat(src, out, side, bands, sky=None, seam=10):
    """Goes on with what the scene already repeats, row by row: straight, no invention, same drawing.
    bands: [{"rows": [y0, y1], "inside": [x0, x1], "period": n or None (measured), "from": x (where the copied piece starts)}].
    inside: the columns that are really drawn in those rows (a scene cut in a shape on black has different ones for every band).
    sky: [[r,g,b] at the top, [r,g,b] at the bottom of the rows with "sky": true]: replaces the black behind the drawing there."""
    from scipy import ndimage as nd
    a = np.asarray(Image.open(src).convert("RGB")).astype(float)
    h, w, _ = a.shape
    res = np.zeros((h, w + 2 * side, 3))
    X = np.arange(w + 2 * side) - side
    ink = None
    if sky:
        ink = np.pad(a.max(2) > 14, 30)
        ink = nd.binary_fill_holes(nd.binary_closing(ink, iterations=4))[30:-30, 30:-30]
    alpha, rows_sky, info = np.ones(res.shape[:2]), [], []
    for b in bands:
        (y0, y1), (x0, x1) = b["rows"], b["inside"]
        p, q = (b["period"], None) if b.get("period") else period(a[y0:y1, x0:x1])
        if not p or p > x1 - x0:
            raise ValueError(f"righe {y0}-{y1}: niente che si ripeta dentro {x0}-{x1}")
        base = b.get("from", (x0 + x1 - p) // 2)
        if base < x0 or base + p > x1:
            raise ValueError(f"righe {y0}-{y1}: il pezzo da copiare ({base}-{base + p}) esce da {x0}-{x1}")
        f = np.clip(np.minimum(X - x0, x1 - 1 - X) / float(seam), 0, 1)
        i, s = np.clip(X, 0, w - 1), base + (X - base) % p
        res[y0:y1] = a[y0:y1][:, i] * f[None, :, None] + a[y0:y1][:, s] * (1 - f[None, :, None])
        if ink is not None and b.get("sky"):
            alpha[y0:y1] = ink[y0:y1][:, i] * f + ink[y0:y1][:, s] * (1 - f)
            rows_sky += [y0, y1]
        info.append({"rows": [y0, y1], "period": p, "likeness": q})
    if rows_sky:
        top, end = min(rows_sky), max(rows_sky)
        t = np.clip((np.arange(h) - top) / max(1, end - top), 0, 1)[:, None, None]
        back = np.array(sky[0], float) * (1 - t) + np.array(sky[1], float) * t
        k = np.clip((nd.gaussian_filter(alpha, .8) - .35) / .5, 0, 1)[..., None]
        res = res * k + back * (1 - k)
    Image.fromarray(np.clip(res, 0, 255).round().astype(np.uint8)).save(out)
    return {"out": out, "size": [w + 2 * side, h], "bands": info}


# ------------------------------------------------------------------ water and signs that move by turning colours
def turn_map(index, turning, wide, side, out, near=70, boxes=None, period=None):
    """The game animates water by turning a few entries of its palette, so what was drawn on at its sides stands still. For every pixel of the
    wide picture, at the size of the original, the entry it moves with (0: none), written raw for the engine (<scene>.wide.turn).
    index: 2D array of the 8-bit picture. turning: the entries that turn. wide: the wide picture BEFORE the light, any whole scale.
    Only what has the colours of the water that is already there moves (`near`: how far in RGB), and it repeats the original pattern.
    boxes: [[x0, y0, x1, y1]] on the wide picture, in original pixels; without, the rows where the original already moves.
    period: for things in a row (light bulbs), how many columns apart the pattern repeats."""
    from scipy import ndimage as nd
    ix = np.asarray(index)
    h, w = ix.shape
    W = w + 2 * side
    img = np.asarray(Image.open(wide).convert("RGB").resize((W, h), Image.BOX)).astype(float)
    live = np.isin(ix, list(turning))
    if not live.any():
        raise ValueError("nessun pixel di questa scena usa i colori che ruotano")
    inside = np.zeros((h, W), bool)
    inside[:, side:side + w] = live
    soft = nd.uniform_filter(img, (3, 5, 0))
    body = soft[nd.binary_erosion(inside, iterations=1)] if nd.binary_erosion(inside, iterations=1).any() else soft[inside]
    # a handful of colours stands for the water: light, middle and dark
    lum = body.sum(1)
    refs = [np.median(body[(lum >= np.quantile(lum, a)) & (lum <= np.quantile(lum, b))], 0) for a, b in ((0, .33), (.33, .66), (.66, 1))]
    like = np.min([np.abs(soft - r).max(-1) for r in refs], 0) < near
    hue = np.median(body, 0)
    top = int(np.argmax(hue))                       # and the same strongest colour, or a grey wall would do
    low = int(np.argmin(hue))
    like &= soft[..., top] - soft[..., low] > .45 * (hue[top] - hue[low])
    res = np.zeros((h, W), np.uint8)
    res[:, side:side + w][live] = ix[live]
    rows = np.where(live.sum(1) > 8)[0]
    if not len(rows):
        rows = np.where(live.any(1))[0]
    zone = np.zeros((h, W), bool)
    for x0, y0, x1, y1 in boxes or [[0, max(0, rows[0] - 2), W, rows[-1] + 3]]:
        zone[y0:y1, x0:x1] = True
    like &= zone
    if period:
        gap, (ny, nx) = nd.distance_transform_edt(~live, return_indices=True)
        first = int(np.where(live.any(0))[0][0])
    lab, n = nd.label(nd.binary_opening(like & ~inside, iterations=1))
    size = np.bincount(lab.ravel(), minlength=n + 1)
    for y in range(h):
        x = np.where((lab[y] > 0) & (size[lab[y]] > 40) & ~inside[y])[0]
        if not len(x):
            continue
        if period:
            c = first + period + (x - side - first) % period
            c = np.clip(c, 0, w - 1)
            ok = gap[y, c] <= 3
            res[y, x[ok]] = ix[ny[y, c[ok]], nx[y, c[ok]]]
            continue
        s = rows[(y - rows[0]) % len(rows)]
        q = np.where(live[s])[0]
        res[y, x] = ix[s, q[(x - side - q[0]) % len(q)]]
    res.tofile(out)
    return {"out": out, "size": [W, h], "moving": int((res > 0).sum()), "added": int(((res > 0) & ~inside).sum())}
