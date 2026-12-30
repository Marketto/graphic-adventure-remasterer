"""Cinematic light for a background, computed from the masks the game already has, and colours put back in place.

The game knows where the floor is (walkable area) and what stands in front (depth mask): with those, wet-floor
reflections, contact shadows, lamps and glow need no image model, change no drawing and can be repeated exactly.
`tone` puts the slow colours of the original back on a redrawn picture; `regions` does it per colour on a figure."""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def _blur(a, s):
    return ndi.gaussian_filter(a, (s, s, 0) if a.ndim == 3 else s, mode="nearest")


def _rgb(path, size=None):
    im = Image.open(path).convert("RGB")
    return np.asarray(im.resize(size, Image.LANCZOS) if size and im.size != size else im).astype(np.float32)


def relight(img, spec, floor=None, near=None, mid=None):
    """img: HxWx3 0..255; masks HxW 0..1; lamps in fractions of the picture height, so a spec fits any scale"""
    h, w = img.shape[:2]
    zero = np.zeros((h, w), np.float32)
    floor, near, mid = (zero if m is None else m.astype(np.float32) for m in (floor, near, mid))
    f = img.astype(np.float32) / 255
    k = h / 600                                                           # the constants were tuned at 600 lines
    wet = spec.get("wet", 0)
    if wet and floor.any():
        top = int(np.where(floor.max(1) > .5)[0].min())
        r = np.zeros_like(f)
        for y in range(top, h):
            r[y] = f[max(0, top - int((y - top) * 1.15) - 1)]
        r = _blur(ndi.uniform_filter1d(r, max(1, int(41 * k)), axis=0), 2.5 * k)
        a = np.clip(_blur(floor, 5 * k) - near, 0, 1) * wet * np.clip(1 - (np.arange(h) - top) / (.7 * h), .25, 1)[:, None]
        f = f * (1 - a[..., None] * .35) + r * a[..., None] * 1.5
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / h
    light = np.ones((h, w, 3), np.float32) * np.array(spec.get("ambient", [1, 1, 1]), np.float32)
    for q in spec.get("lamps", []):
        d = np.hypot(xx - q["x"], (yy - q["y"]) * 1.1) / q["radius"]
        light += np.array(q["color"], np.float32) / 255 * (q["strength"] * 1.35 * np.exp(-d * d * 1.4))[..., None]
    for m, off, amount in ((near, 16, .42), (mid, 12, .30)):                # contact shadows of what stands in front
        if m.any():
            sh = _blur(ndi.shift(m, (off * k, off * k / 2), order=1), 13 * k)
            light *= 1 - (np.clip(sh - m, 0, 1) * amount)[..., None]
    f = f * light * (1 - .22 * near)[..., None]
    haze = spec.get("haze")                                               # distance: {strength, color, to: height where it ends}
    if haze:
        if haze.get("to", .5) <= 0:
            raise ValueError("haze: to deve essere maggiore di 0")
        far = np.clip(1 - yy / haze.get("to", .5), 0, 1)[..., None] * haze["strength"]
        f = f * (1 - far) + np.array(haze.get("color", [184, 214, 242]), np.float32) / 255 * far
    for b in spec.get("beams", []):                                       # a shaft of light: from (x, y, half width) to (x, y, half width)
        (x0, y0, r0), (x1, y1, r1) = b["from"], b["to"]
        n = (x1 - x0) ** 2 + (y1 - y0) ** 2
        if not n:
            raise ValueError("beams: from e to sono lo stesso punto")
        t = ((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / n
        off = np.abs((xx - x0) * (y1 - y0) - (yy - y0) * (x1 - x0)) / n ** .5
        m = ((t > 0) & (t < 1) & (off < r0 + (r1 - r0) * t)) * (1 - .6 * t.clip(0, 1))
        f = f + _blur(m.astype(np.float32), 12 * k)[..., None] * np.array(b["color"], np.float32) / 255 * b["strength"]
    knee = spec.get("knee")                                               # pale walls: lamps brighten them without burning the drawing
    roll = lambda v: np.where(v > knee, knee + (1 - knee) * (1 - np.exp(-(np.maximum(v, knee) - knee) / (1 - knee))), v)  # noqa: E731
    if knee:
        top = f.max(2, keepdims=True)
        f = f * roll(top) / np.maximum(top, 1e-4)
    glow = np.clip(f.max(2) - .72, 0, 1)[..., None] * f * 2.2
    f = f + (_blur(glow, 9 * k) * .35 + _blur(glow, 34 * k) * .55) * spec.get("glow", 1)
    if knee:
        top = f.max(2, keepdims=True)
        f = f * roll(top) / np.maximum(top, 1e-4)
    d = np.hypot((xx * h - w / 2) / (w / 2), (yy - .5) * 2)
    f = np.clip(f * (1 - spec.get("vignette", .2) * np.clip(d - .55, 0, 1))[..., None], 0, None)
    return (f * (1 + f * .12) / (1 + f * .28) * 1.08).clip(0, 1) * 255


def apply(src, spec, out):
    with open(spec, encoding="utf-8") as f:
        s = json.load(f)
    base = os.path.dirname(os.path.abspath(spec))
    img = _rgb(src)
    size = (img.shape[1], img.shape[0])
    masks = {}
    for k in ("floor", "near", "mid"):
        if s.get("masks", {}).get(k):
            m = Image.open(os.path.join(base, s["masks"][k])).convert("L").resize(size, Image.BILINEAR)
            masks[k] = np.asarray(m).astype(np.float32) / 255
    r = relight(img, s, **masks)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    Image.fromarray(r.round().astype(np.uint8)).save(out)
    return {"out": out, "masks": sorted(masks), "lamps": len(s.get("lamps", []))}


def tone(new, ref, out, strength=.7, sigma=.023):
    """slow colours of `ref` (the upscaled original) on the redrawn `new`; lines and details stay those of `new`"""
    a = _rgb(new)
    b = _rgb(ref, (a.shape[1], a.shape[0]))
    s = sigma * a.shape[0]
    r = a + (_blur(b, s) - _blur(a, s)) * strength
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    Image.fromarray(r.clip(0, 255).round().astype(np.uint8)).save(out)
    return {"out": out, "shift": round(float(np.abs(r - a).mean()), 2)}


def regions(new, ref, colors, out, reach=60):
    """bring the materials of a pose (skin, jeans, hair...) to the colour they have in the approved pose.
    colors: approximate colours, one per material. Added, not multiplied: a gain on a channel near 0 turns lines purple."""
    im = Image.open(new)
    alpha = im.convert("RGBA").getchannel("A")
    a, b = _rgb(new), _rgb(ref)
    seeds = np.array([[int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)] for c in colors], np.float32)
    lum = np.array([.3, .59, .11], np.float32)
    def label(x):
        d = np.linalg.norm(x[:, :, None] - seeds, axis=3)
        return np.where(d.min(2) < reach, d.argmin(2), -1)
    la, lb = label(a), label(b)
    add, weight, moved = np.zeros_like(a), np.zeros(a.shape[:2], np.float32), {}
    for i, c in enumerate(colors):
        if (la == i).sum() < 20 or (lb == i).sum() < 20:
            continue
        p, q = np.median(a[la == i], 0), np.median(b[lb == i], 0)
        g = _blur((la == i).astype(np.float32), 1.2)
        add += (g * np.clip(a @ lum / max(float(p @ lum), 1), 0, 1.2))[..., None] * (q - p)
        weight += g
        moved[c] = [round(float(v), 1) for v in q - p]
    r = Image.fromarray((a + add / np.maximum(1, weight)[..., None]).clip(0, 255).round().astype(np.uint8))
    if im.mode == "RGBA":
        r.putalpha(alpha)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    r.save(out)
    return {"out": out, "moved": moved}


def boxes(v, w, h, name):
    """fractions -> pixel slices. A box outside the picture, or in pixels, would silently do nothing"""
    res = []
    for q in v:
        if len(q) != 4 or not (0 <= q[0] < q[2] <= 1 and 0 <= q[1] < q[3] <= 1):
            raise ValueError(f"{name}: riquadro non valido {list(q)} (x0, y0, x1, y1 da 0 a 1, x0 < x1 e y0 < y1)")
        res.append((slice(int(q[1] * h), max(int(q[1] * h) + 1, round(q[3] * h))), slice(int(q[0] * w), max(int(q[0] * w) + 1, round(q[2] * w)))))
    return res


def faithful(new, ref, out, low=.09, high=.15, sigma=.0075, restore=()):
    """A redraw that changes nothing: colours and content of the enlarged original, strokes and texture of the redraw only
    where the shapes agree. Models repaint signs, faces on posters, small objects, and add people in dark doorways.
    `restore`: boxes (x0, y0, x1, y1 as fractions) that go back to the original whatever they hold, for what the eye finds.
    Lower limits keep almost only the original and leave the new strokes in patches."""
    r = _rgb(ref) / 255
    h, w = r.shape[:2]
    n, s = _rgb(new, (w, h)) / 255, sigma * w
    t = n + _blur(r, s) - _blur(n, s)                                   # slow tones of the original
    luma = np.array([.3, .59, .11], np.float32)
    ty, ry = t @ luma, r @ luma
    chroma_t, chroma_r = t - ty[..., None], _blur(r - ry[..., None], w / 640)
    t = ty[..., None] + .35 * chroma_t + .65 * chroma_r
    # what changed: compared at the size of the shapes, not of the strokes
    d = np.abs(_blur(t, w / 440) - _blur(r, w / 440))
    e = _blur(d @ luma + .35 * d.max(2), w / 320)
    k = max(3, round(w / 107) | 1)
    m = ((_blur(ndi.maximum_filter(e, k), w / 240) - low) / (high - low)).clip(0, 1)
    m = m * m * (3 - 2 * m)
    # flat black around a vignette stays black: the model hatches over it
    black = ndi.binary_opening(r.max(2) < .035, iterations=max(2, w // 160))
    m = np.maximum(m, _blur(black.astype(np.float32), w / 960))
    if restore:
        z = np.zeros((h, w), np.float32)
        for q in boxes(restore, w, h, "restore"):
            z[q] = 1
        m = np.maximum(m, _blur(z, w / 320))
    m = m[..., None]
    o = t * (1 - m) + r * m
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    Image.fromarray((o.clip(0, 1) * 255 + .5).astype(np.uint8)).save(out)
    return {"written": out, "from_original": round(float(m.mean()), 3)}


def settle(sprite, flat, lit, out, at, scale, trim=None, bottom=None, feather=6):
    """A still thing that is part of the scene (a hedge, a counter, a fountain): the light the new background has there, and no cut ends.
    sprite: the HD drawing before any light. flat, lit: pictures of the scene before and after the light (lists: the scenes it is seen in).
    at: place in the original picture, in original pixels, from the first column of the pictures. trim: [x0, x1], outside the ends fade and
    the background, which goes on with the same thing, shows. bottom: the row where it ends in the same way."""
    s = np.asarray(Image.open(sprite).convert("RGBA")).astype(np.float32).copy()
    h, w = s.shape[:2]
    x0, y0 = at[0] * scale, at[1] * scale
    ys, xs = np.arange(y0, y0 + h), np.arange(x0, x0 + w)
    q = 0
    for f, l in zip(flat, lit):
        a, b = _rgb(f), _rgb(l)
        if a.shape != b.shape:
            raise ValueError(f"{f} e {l}: misure diverse")
        r = (np.stack([_blur(b[..., c], 14) for c in range(3)], -1) + 4) / (np.stack([_blur(a[..., c], 14) for c in range(3)], -1) + 4)
        q = q + r[np.clip(ys, 0, a.shape[0] - 1)][:, np.clip(xs, 0, a.shape[1] - 1)] / len(flat)
    s[..., :3] = np.clip(s[..., :3] * q, 0, 255)
    if trim:
        s[..., 3] *= np.clip(np.minimum(xs - trim[0] * scale, trim[1] * scale - 1 - xs) / feather, 0, 1)[None]
    if bottom is not None:
        s[..., 3] *= np.clip((bottom * scale - ys) / feather, 0, 1)[:, None]
    Image.fromarray(s.round().astype(np.uint8), "RGBA").save(out)
    return {"out": out, "light": [round(float(v), 2) for v in np.asarray(q).reshape(-1, 3).mean(0)]}
