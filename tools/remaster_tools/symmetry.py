"""A building cut by the border of the picture has a second half: the one that can be seen, turned over its own axis.

axis(): where the axis of a building is, measured on what is drawn (door, sign, windows). mirror(): the wide sketch in which
every cut building is completed over ITS axis and then ends, with sky and ground beyond it. The sketch keeps the colours and
the pixels of the scene: the model only has to finish it, not to decide what is there."""
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .outpaint import _fill, _open

OVER = 4                        # the polygons are drawn larger and reduced, for clean edges


def axis(img, box, least=.35, top=3):
    """candidate axes of what is inside box (x0, y0, x1, y1), best first: [{"x", "score"}]. The box may be cut by the border:
    a candidate counts if at least `least` of the box has its other half in view. Shapes, not colours: the light comes from one side"""
    x0, y0, x1, y1 = box
    g = ndi.gaussian_filter(np.asarray(img.convert("L"), float), 1.)[y0:y1, x0:x1]
    w = g.shape[1]
    if w < 16 or g.shape[0] < 8:
        raise ValueError("riquadro troppo piccolo per cercare un asse")
    e = np.dstack([ndi.gaussian_filter(np.abs(ndi.sobel(g, k)), (1.5, 1.5)) for k in (0, 1)])
    res = []
    for c2 in range(int(w * least), int(w * (2 - least))):            # twice the axis, so half pixels too
        a, b = max(0, c2 - w + 1), min(w - 1, c2)
        n = (b - a + 1) // 2
        if n < w * least / 2:
            continue
        p, q = e[:, a:a + n], e[:, b - n + 1:b + 1][:, ::-1]
        s = p.std() * q.std()
        res.append((float(((p - p.mean()) * (q - q.mean())).mean() / s) if s > 1e-6 else 0., x0 + c2 / 2))
    if not res or max(res)[0] < .2:
        raise ValueError("nessun asse chiaro nel riquadro: scegli la parte con porta, insegna o finestre")
    out = []
    for s, x in sorted(res, reverse=True):
        if all(abs(x - o["x"]) > w * .06 for o in out):
            out.append({"x": x, "score": round(s, 2)})
        if len(out) == top:
            break
    return out


def _colour(a, c):
    """[r, g, b], or [x, y]: the colour of the scene around that point"""
    if len(c) == 3:
        return tuple(int(v) for v in c)
    x, y = (int(v) for v in c)
    return tuple(int(v) for v in np.median(a[max(0, y - 2):y + 3, max(0, x - 2):x + 3].reshape(-1, 3), 0))


def _sky(a, col, h):
    """one colour per row, from a column of the scene where the sky is seen, down to its last row [x, y1]; below, the last one"""
    x, y1 = (int(v) for v in col)
    s = np.median(a[:y1, max(0, x - 3):x + 4], 1)
    s = ndi.gaussian_filter1d(s, max(1., y1 / 20), axis=0, mode="nearest")
    return np.vstack([s, np.repeat(s[-1:], h - y1, 0)])


def mirror(src, out, side, spec, size=None):
    """spec, in pixels of the scene (x below 0 or beyond the width are the new sides):
    {"sky": [x, y1], "ground": {"y", "colour"},
     "parts": in the order they are drawn, far things first
       {"area": [[x, y]...], "axis": x [, "at", "scale", "horizon", "dy", "once": [[x0, y0, x1, y1]...]]}   the scene turned over the axis
       {"area": [[x, y]...], "colour": [r, g, b] or [x, y] of the scene}                                    a plain surface
       {"line": [[x, y]...], "colour", "width"}}                                                           a line that goes on
    `once`: signs, letterboxes, people: they are not repeated, the surface around them closes over the gap."""
    img = _open(src)
    a = np.asarray(img).astype(np.float32)
    h, w = a.shape[:2]
    W = w + 2 * side
    page = np.empty((h, W, 3), np.float32)
    page[:] = _sky(a, spec["sky"], h)[:, None] if spec.get("sky") else 128
    if spec.get("ground"):
        page[int(spec["ground"]["y"]):] = _colour(a, spec["ground"]["colour"])
    reach, turned = [w, 0], np.zeros((h, W), bool)
    for i, p in enumerate(spec["parts"]):
        m = Image.new("L", (W * OVER, h * OVER))
        d, pts = ImageDraw.Draw(m), [((x + side) * OVER, y * OVER) for x, y in p.get("area") or p["line"]]
        if "line" in p:
            d.line(pts, fill=255, width=max(1, round(p.get("width", 2) * OVER)), joint="curve")
        else:
            d.polygon(pts, fill=255)
        m = np.asarray(m.resize((W, h), Image.BOX), np.float32) / 255
        if not m.any():
            raise ValueError(f"parte {i + 1}: fuori dall'immagine")
        if "axis" in p:
            s = p.get("scale", 1)
            y, x = np.mgrid[:h, :W].astype(np.float32)
            x, y = p["axis"] - (x - side - p.get("at", p["axis"])) / s, (y - p.get("dy", 0) - p.get("horizon", h / 2)) / s + p.get("horizon", h / 2)
            t = a
            if p.get("once"):
                z = np.zeros((h, w), bool)
                for x0, y0, x1, y1 in p["once"]:
                    z[max(0, y0):y1, max(0, x0):x1] = True
                t = _fill(a, z)
            lost = float(((x < -.5) | (x > w - .5))[m > .5].mean()) if (m > .5).any() else 0.
            if lost > .02:
                raise ValueError(f"parte {i + 1}: {lost:.0%} dell'area non ha una meta' visibile da ribaltare; stringi l'area o usa un colore")
            c = np.dstack([ndi.map_coordinates(t[..., k], [y, x], order=1, mode="nearest") for k in range(3)])
            turned |= m > .5
        else:
            c = np.float32(_colour(a, p["colour"]))
        page = page * (1 - m[..., None]) + c * m[..., None]
        if "area" in p:
            q = np.flatnonzero((m > .5).any(0)) - side
            if len(q):
                reach = [min(reach[0], int(q[0])), max(reach[1], int(q[-1]) + 1)]
    page[:, side:side + w] = a
    im = Image.fromarray(page.round().clip(0, 255).astype(np.uint8))
    if size:
        im = im.resize(tuple(size), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    im.save(out)
    new = np.ones(W, bool)
    new[side:side + w] = False
    return {"written": out, "size": im.size, "buildings_end": {"left": reach[0], "right": reach[1]}, "from_the_scene": round(float(turned[:, new].mean()), 2),
            "note": "guarda la bozza da sola prima di darla al modello: ogni edificio finisce, niente insegne doppie"}
