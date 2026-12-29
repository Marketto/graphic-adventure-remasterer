"""The scene goes on beyond its edges, painted by a local image model; the approved picture stays pixel for pixel.

canvas(): what the model receives, the picture in place on a wider page with flat grey where it has to paint. A room drawn
as a vignette on black keeps only the vignette: the black around it is painted too.
merge(): from the answer only the new part is taken. The model shifts the picture a little and changes its colours: both
are measured on the part the two pictures share, and corrected on the part they do not."""
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

GREY = (128, 128, 128)


def _open(p):
    return Image.open(p).convert("RGB")


def area(img, vignette=False, black=14):
    """bool mask of what is picture; with `vignette`, the flat black around the room is left out"""
    a = np.asarray(img).max(2)
    if not vignette:
        return np.ones(a.shape, bool)
    n = max(4, a.shape[1] // 80)
    k = np.pad(a > black, 4 * n)
    k = ndi.binary_fill_holes(ndi.binary_closing(k, iterations=n))[4 * n:-4 * n, 4 * n:-4 * n]
    lab, m = ndi.label(k)
    if not m:
        raise ValueError("immagine tutta nera")
    k = lab == np.argmax(np.bincount(lab.ravel())[1:]) + 1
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
    """whole-pixel shift of b that best covers a, on the shared part, edges only"""
    e = lambda x: ndi.gaussian_gradient_magnitude(x, 1.2)  # noqa: E731
    a, b = e(a), e(b)
    inner = ndi.binary_erosion(k, iterations=reach + 2)
    best = max((float((a[inner] * ndi.shift(b, (dy, dx), order=0, mode="nearest")[inner]).sum()), dy, dx)
               for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1))
    return best[1], best[2]


def merge(src, painted, out, side, vignette=False, blend=.008, reach=4, erase=()):
    """`painted`: the answer of the model on the page of `canvas`. Out: the whole wide scene.
    erase: boxes (x0, y0, x1, y1, fractions of the wide scene) of small invented things to paint out of the new part."""
    img = _open(src)
    h, w = img.height, img.width + 2 * side
    k = np.zeros((h, w), bool)
    k[:, side:side + img.width] = area(img, vignette)
    o = np.zeros((h, w, 3), np.float32)
    o[:, side:side + img.width] = np.asarray(img)
    g = np.asarray(_open(painted).resize((w, h), Image.LANCZOS)).astype(np.float32)
    if erase:
        import cv2
        z = np.zeros((h, w), np.uint8)
        for x0, y0, x1, y1 in erase:
            z[round(y0 * h):round(y1 * h), round(x0 * w):round(x1 * w)] = 255
        g = cv2.inpaint(g.round().clip(0, 255).astype(np.uint8), z, 5, cv2.INPAINT_TELEA).astype(np.float32)
    dy, dx = _shift(o.mean(2) * k, g.mean(2), k, reach)
    g = ndi.shift(g, (dy, dx, 0), order=1, mode="nearest")
    # colours: how the model changed those of the shared part, applied to what it painted
    s = max(1., w / 640)
    inner = ndi.binary_erosion(k, iterations=int(3 * s))
    terms = lambda c: np.stack([np.ones(len(c)), *c.T, *(c.T ** 2), c[:, 0] * c[:, 1], c[:, 1] * c[:, 2], c[:, 0] * c[:, 2]], 1)  # noqa: E731
    gb, ob = (ndi.gaussian_filter(x, (s, s, 0)) for x in (g, o))
    pick = np.flatnonzero(inner)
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
    seen = ndi.binary_erosion(k, iterations=int(b) + 1)
    err = np.abs(ob / 255 - ndi.gaussian_filter(t, (s, s, 0)))[seen].mean()
    return {"written": out, "shift": [dx, dy], "colour_error": round(float(err), 3),
            # a model that has redrawn the shared part has understood another scene: say less, and try again
            "try_again": bool(err > .08)}
