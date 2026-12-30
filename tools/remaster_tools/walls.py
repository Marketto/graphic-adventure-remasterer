"""Side areas that go on with what is there: how well the joints hold, where the lines of a wall meet, and the wall drawn on from there."""
import os

import numpy as np
from PIL import Image, ImageDraw


def _grey(img):
    return np.asarray(img.convert("L"), dtype=float)


def content(src, dark=20):
    """First and last column really drawn (a scene can be a narrow strip on black: the joint is there, not at the border of the screen)."""
    k = (np.asarray(src.convert("RGB")).max(2) > dark).mean(0) > .5
    x = np.where(k)[0]
    return (int(x[0]), int(x[-1]) + 1) if len(x) else (0, src.width)


def joints(wide, src, side, warn=2.0):
    """How much the picture changes across each joint, compared with how much it changes around it (1: as everywhere).
    Over `warn` it has to be looked at, enlarged: another street, another wall, another colour."""
    with Image.open(wide) as w, Image.open(src) as s:
        im = np.asarray(w.convert("RGB")).astype(float)
        k = im.shape[0] / s.height
        s = s.convert("RGB").resize((round(s.width * k), im.shape[0]))
    a, b = content(s)
    res = {"file": os.path.basename(wide), "drawn": [a, b]}

    def jump(x):
        return float(np.abs(im[:, x + 4:x + 7].mean(1) - im[:, x - 7:x - 4].mean(1)).mean())
    for name, x in (("left", side + a), ("right", side + b)):
        if x < 80 or x > im.shape[1] - 80:
            res[name] = None
            continue
        near = [jump(q) for q in (*range(x - 60, x - 15, 5), *range(x + 15, x + 60, 5))]
        res[name] = round(max(jump(x + q) for q in (-4, 0, 4)) / (float(np.median(near)) + 2), 2)
    res["look"] = max(res["left"] or 0, res["right"] or 0) >= warn
    return res


def vanishing(img, box, strong=40, steep=.75):
    """Where the courses of a wall meet, from the slope of its lines inside box (x0, y0, x1, y1). Robust: windows and doors weigh little."""
    from scipy import ndimage as nd
    x0, y0, x1, y1 = box
    g = nd.gaussian_filter(_grey(img), 1.1)
    gx, gy = nd.sobel(g, 1)[y0:y1, x0:x1], nd.sobel(g, 0)[y0:y1, x0:x1]
    m = np.hypot(gx, gy)
    ny_ = np.abs(gy) / (m + 1e-6)
    k = (m > strong) & (ny_ > steep)
    if k.sum() < 200:
        raise ValueError("poche linee nel riquadro: scegliere un pezzo di parete con assi, mattoni o fughe")
    Y, X = np.mgrid[y0:y1, x0:x1]
    nx, ny, X, Y = (gx / (m + 1e-6))[k], (gy / (m + 1e-6))[k], X[k], Y[k]
    w = np.ones(k.sum())
    for _ in range(80):
        A = np.stack([nx, ny], 1) * w[:, None]
        p = np.linalg.lstsq(A, (nx * X + ny * Y) * w, rcond=None)[0]
        r = np.abs(nx * p[0] + ny * p[1] - nx * X - ny * Y)
        w = 1 / (1 + (r / 8) ** 2)
    return {"point": [round(float(p[0]), 1), round(float(p[1]), 1)], "off": round(float(np.median(r)), 1), "edges": int(k.sum())}


def wall(size, edge, point, course, start, colour, joint=None, ink=(30, 14, 14), top=None, foot=None, seed=7, fade=.62):
    """A wall that comes towards whoever looks, from column `edge` out to column 0 (mirror the picture for the right side).
    point: where its lines meet. course: rows between two lines at the column `edge`; start: row of one line there. top, foot: rows at `edge`
    where it begins and ends. joint: how much of the wall a brick takes at `edge`, in columns (None: long planks).
    Returns an RGBA picture, transparent outside the wall: to be put on the side area, under the original."""
    w, h = size
    k, (vx, vy) = 3, point
    if vx <= edge:
        raise ValueError("il punto di fuga deve stare oltre il bordo: per il lato destro si specchia l'immagine")
    rng = np.random.default_rng(seed)
    step, q0, d0 = course / (vx - edge), (start - vy) / (vx - edge), float(vx - edge)
    big = Image.new("RGB", (w * k, h * k), tuple(int(c) for c in colour))
    d = ImageDraw.Draw(big)

    def y(x, q):
        return vy + q * (vx - x)

    def line(pts, width, col):
        d.line([(a * k, b * k) for a, b in pts], fill=tuple(int(np.clip(c, 0, 255)) for c in col), width=max(1, round(width * k)), joint="curve")
    lo, hi = int(np.floor((min(0, -vy) / d0 - q0) / step)) - 1, int(np.ceil(((h - vy) / d0 - q0) / step)) + 1
    inv = (1 / (d0 - joint) - 1 / d0) if joint and joint < d0 else None      # equal bricks: equal steps of 1/distance
    for n in range(lo, hi + 1):
        a, b = q0 + n * step, q0 + (n + 1) * step
        xs, j = [], .5 * (n % 2)
        if inv:
            while 1 / d0 - inv * j > 1 / (vx + w):
                xs.append(vx - 1 / (1 / d0 - inv * j))
                j += 1
        else:
            x = edge - rng.uniform(20, 160)
            while x > -5:
                xs.append(x)
                x -= rng.uniform(90, 280)
        right = float(edge)
        for x in [*[x for x in xs if x < edge], -5.0]:
            v = rng.uniform(.93, 1.05)
            d.polygon([(x * k, y(x, a) * k), (right * k, y(right, a) * k), (right * k, y(right, b) * k), (x * k, y(x, b) * k)], fill=tuple(int(min(255, c * v)) for c in colour))
            line([(x + 3, y(x + 3, a) + 2.4), (right - 2, y(right - 2, a) + 2.4)], 1.2, [c * 1.12 + 6 for c in colour])
            line([(x, y(x, a)), (x, y(x, b))], 1.4 * (vx - x) / d0, ink)
            right = x
        line([(z, y(z, a) + rng.normal(0, .35)) for z in np.linspace(-5, edge, 24)], 1.9, ink)
    im = np.asarray(big.resize((w, h), Image.LANCZOS)).astype(float)
    X, Y = np.arange(w), np.arange(h)[:, None]
    im *= np.interp(X, [0, edge * .5, edge], [fade, .5 + fade / 2, 1])[None, :, None]
    al = np.broadcast_to((X < edge).astype(float), (h, w)).copy()
    if top is not None:
        al *= np.clip((Y - y(X, (top - vy) / d0)[None]) / 1.5 + .5, 0, 1)
    if foot is not None:
        al *= np.clip((y(X, (foot - vy) / d0)[None] - Y) / 1.5 + .5, 0, 1)
    return Image.fromarray(np.dstack([im, al * 255]).clip(0, 255).round().astype(np.uint8), "RGBA")
