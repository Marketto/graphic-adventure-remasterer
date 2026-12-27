"""Whatever is printed, sewn or tattooed on a body or on clothes, seen from another angle: 3D parts measured on the drawings.

Every part (torso, arm, thigh, head, hat, shoe, sleeve...) is a stack of superellipses: half widths from the front view,
half depths from the side view. The approved drawing is its texture; projected at the yaw of the pose it gives the mark
the right foreshortening and makes it follow the shape. Two ways to place a part in the pose: `edge`, the outline it must
touch (torso), or `bone`, its axis from joint to joint, at any angle (limbs, neck, head).
Specs: references/decal.example.json and references/decal-arto.example.json."""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi


def section(a, b, yaw, n=2.3, steps=801):
    """front half of a cross-section: u on the cloth, x on the picture, up to the edge the viewer can see"""
    u = np.linspace(-a, a, steps)
    z = b * (1 - np.abs(u / a) ** n) ** (1 / n)
    x = u * np.cos(yaw) + z * np.sin(yaw)
    k = int(np.argmax(x))
    return u[:k + 1], x[:k + 1]


def yaw_from_mark(a, b, half_width, offset, n=2.3):
    """angle of the pose, in degrees, from a mark that sits on the axis in front (a buckle, a zip): `offset` is its
    distance from the centre of the torso in the pose, `half_width` the visible half width there"""
    best = min(np.arange(5, 89, .5), key=lambda g: abs(section(a, b, np.radians(g), n)[1][-1] - half_width)
               + abs(b * np.sin(np.radians(g)) - offset))
    return float(best)


def project(front, mask, axis, rows, edge, yaw, target, dy=0, slant=0, n=2.3, ss=3):
    """front: HxWx3; mask: HxW 0..1 of what is printed; rows: (y, half width, half depth) on the front drawing;
    edge: (y, x) of the chest outline in the pose; target: HxWx4"""
    h, w = target.shape[:2]
    ry, ra, rb = np.array(rows, float).T
    ey, ex = np.array(edge, float).T
    yy = np.arange(h * ss) / ss
    line = ndi.uniform_filter1d(np.interp(yy, ey, ex), 17 * ss)          # no corners in the outline
    mx, my = np.full((h * ss, w * ss), -9.), np.full((h * ss, w * ss), -9.)
    xs = np.arange(w * ss) / ss
    for i, y in enumerate(yy):
        v = y - dy
        if ry[0] - 8 <= v <= ry[-1] + 8:
            u, x = section(np.interp(v, ry, ra), np.interp(v, ry, rb), yaw, n)
            d = xs - (line[i] - x[-1])
            q = np.interp(d, x, u, left=np.nan, right=np.nan)
            mx[i] = np.where(np.isnan(q), -9, q + axis)
            my[i] = v - slant * (d - x[-1] * .6)
    def take(c):
        return ndi.map_coordinates(c.astype(float), [my, mx], order=1, cval=0).reshape(h, ss, w, ss).mean((1, 3))
    a = take(mask)
    rgb = np.dstack([take(front[..., c] * mask) for c in range(3)])       # premultiplied: no dark rim
    out = target.astype(float).copy()
    out[..., :3] = out[..., :3] * (1 - a[..., None]) + rgb
    return out, a


def wrap(front, mask, bone_front, bone_pose, rows, yaw, target, n=2.0, ss=3):
    """a mark on a part that turns around its own bone. bone: joint to joint, in each drawing; rows: (0..1 along the bone,
    half width, half depth) in pixels of the front drawing; yaw: turn between the two views, either sign"""
    h, w = target.shape[:2]
    f0, f1, p0, p1 = (np.asarray(q, float) for q in (*bone_front, *bone_pose))
    lf, lp = np.hypot(*(f1 - f0)), np.hypot(*(p1 - p0))
    df, dp = (f1 - f0) / lf, (p1 - p0) / lp
    y, x = np.mgrid[0:h * ss, 0:w * ss] / ss
    rx, ry = x - p0[0], y - p0[1]
    v = (rx * dp[0] + ry * dp[1]) / lp                                     # along the bone, 0..1
    d = (rx * dp[1] - ry * dp[0]) * np.sign(yaw or 1) * lf / lp             # across it, at the scale of the front view
    rv, ra, rb = np.array(rows, float).T
    a, b = np.interp(v, rv, ra), np.interp(v, rv, rb)
    # the shape is the same at every height up to its size: one table of the section per ratio depth / width
    t = np.linspace(-1, 1, 2001)
    z = (1 - np.abs(t) ** n) ** (1 / n)
    u = np.full(d.shape, np.nan)
    ratio = np.round(b / a, 2)
    c, s = np.cos(abs(yaw)), np.sin(abs(yaw))
    for q in np.unique(ratio):
        e = t * c + q * z * s
        k = int(np.argmax(e))
        m = ratio == q
        u[m] = np.interp(d[m] / a[m], e[:k + 1], t[:k + 1], left=np.nan, right=np.nan) * a[m]
    u *= np.sign(yaw or 1)
    ok = ~np.isnan(u) & (v >= rv[0]) & (v <= rv[-1])
    u, v = np.where(ok, u, 0), np.where(ok, v, 0) * lf
    mx = np.where(ok, f0[0] + v * df[0] + u * df[1], -9)
    my = np.where(ok, f0[1] + v * df[1] - u * df[0], -9)

    def take(g):
        return ndi.map_coordinates(g.astype(float), [my, mx], order=1, cval=0).reshape(h, ss, w, ss).mean((1, 3))
    al = take(mask)
    rgb = np.dstack([take(front[..., i] * mask) for i in range(3)])
    r = target.astype(float).copy()
    r[..., :3] = r[..., :3] * (1 - al[..., None]) + rgb
    return r, al


def apply(spec, out):
    with open(spec, encoding="utf-8") as f:
        s = json.load(f)
    base = os.path.dirname(os.path.abspath(spec))
    front = np.asarray(Image.open(os.path.join(base, s["front"]["image"])).convert("RGB"))
    m = Image.new("L", (front.shape[1], front.shape[0]))
    ImageDraw.Draw(m).polygon([tuple(p) for p in s["front"]["mark"]], fill=255)
    p = s["pose"]
    target = np.asarray(Image.open(os.path.join(base, p["image"])).convert("RGBA"))
    if "bone" in p:
        yaw = p["yaw"]
        img, a = wrap(front, np.asarray(m) / 255, s["front"]["bone"], p["bone"], s["front"]["rows"], np.radians(yaw), target,
                      s.get("roundness", 2.0))
        return _write(img, a, yaw, out)
    n = s.get("roundness", 2.3)
    yaw = p.get("yaw")
    if yaw is None:
        if "mark_offset" not in p:
            raise ValueError("serve l'angolo della posa (yaw) oppure mark_offset (fibbia o altro segno sull'asse)")
        q = p["mark_offset"]
        yaw = yaw_from_mark(q["half_width_front"], q["half_depth"], q["half_width"], q["offset"], n)
    img, a = project(front, np.asarray(m) / 255, s["front"]["axis"], s["front"]["rows"], p["edge"], np.radians(yaw),
                     target, p.get("dy", 0), p.get("slant", 0), n)
    return _write(img, a, yaw, out)


def _write(img, a, yaw, out):
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    Image.fromarray(img.clip(0, 255).round().astype(np.uint8), "RGBA").save(out)
    ys, xs = np.where(a > .5)
    if not len(xs):
        raise ValueError("il segno non si vede da questo angolo: controlla yaw, rows ed edge")
    return {"out": out, "yaw": yaw, "box": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]}
