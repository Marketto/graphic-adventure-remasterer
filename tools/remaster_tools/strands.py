"""Hair, manes, fringes, tentacles, ribbons: things made of LOCKS. Bending the whole drawing as one sheet looks like jelly, because the lines inside it
wobble and its width changes. A real lock keeps its length and its width: it turns around its root, and the tip arrives after the middle.

In `follow`, beside the other regions:
{"name": "hair", "kind": "strands", "mask": [[x, y], ...] or "image": "hair.png", "strands": [[[x, y], ...], ...]}
  strands  the centre line of every lock, from where it is attached to its tip, 3-8 points that follow the drawn lock (curls included). The borders
           between the locks are found by themselves: they run along the ink lines. What is above the first point never moves
           A lock may also be {"line": [...], "most": 30, "late": .3}: values of its own
  most     how far the tip goes from its place, in pixels (default: 6% of the length)
  late     part of a cycle the tip arrives after the root (.2)
  bend     1 the lock turns all together, 2 (default) more and more towards the tip
  shade    colour of what shows between two locks that move apart, in parts of the hair colour (.5)
  behind   true (default "body"): as in the other regions. The hair never covers the body, it goes under it. false: in front (a fringe)
  swing, damping, gain, tones   as in the other regions
  guide    "hair", "cloth", "heavy", "ribbon" or a dictionary: the locks follow a guide in 3D instead of turning by themselves (masses.py). It is the
           way for long hair, skirts, coats and cloaks: the masses go together, only the tips part"""
import os

import numpy as np
from scipy import ndimage as ndi

KEYS = {"name", "kind", "mask", "image", "strands", "most", "late", "bend", "shade", "behind", "swing", "damping", "gain", "tones", "guide"}


def _curve(points, n=48):
    """n points at equal distances on a smooth line through the given ones"""
    p = np.asarray(points, float)
    k = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T) ** .5)]                     # centripetal: no loops where the points are close
    if len(p) > 2:
        from scipy.interpolate import CubicSpline
        q = CubicSpline(k, p)(np.linspace(0, k[-1], 400))
    else:
        q = p[0] + (p[-1] - p[0]) * np.linspace(0, 1, 400)[:, None]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, q[:, i]) for i in (0, 1)], 1), float(s[-1])


def owners(img, mask, lines, step=2):
    """which lock every pixel belongs to: the one reached first by somebody who crosses ink only with great effort"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    small = mask[::step, ::step] > .3
    light = ndi.minimum_filter(img[..., :3].max(2), step)[::step, ::step]
    cost = 1 + 30 * ((95 - light) / 60).clip(0, 1)
    h, w = small.shape
    num = np.full((h, w), -1)
    num[small] = np.arange(small.sum())
    a, b, c = [], [], []
    for dy, dx, k in ((0, 1, 1), (1, 0, 1), (1, 1, 1.414), (1, -1, 1.414)):
        p = np.s_[:h - dy, max(0, -dx):w - max(0, dx)]
        q = np.s_[dy:, max(0, dx):w + min(0, dx)]
        ok = small[p] & small[q]
        a.append(num[p][ok]), b.append(num[q][ok]), c.append((cost[p] + cost[q])[ok] * k / 2)
    n = int(small.sum())
    g = coo_matrix((np.concatenate(c), (np.concatenate(a), np.concatenate(b))), shape=(n, n)).tocsr()
    start, who = [], {}
    near = ndi.distance_transform_edt(~small, return_distances=False, return_indices=True)
    for j, line in enumerate(lines):
        for x, y in line:
            iy, ix = min(max(int(y / step), 0), h - 1), min(max(int(x / step), 0), w - 1)
            k = int(num[near[0][iy, ix], near[1][iy, ix]])
            who.setdefault(k, j)
    start = np.array(list(who))
    _, _, src = dijkstra(g, directed=False, indices=start, min_only=True, return_predecessors=True)
    lab = np.full((h, w), -1)
    lab[small] = [who.get(int(v), -1) for v in src]
    at = ndi.distance_transform_edt(lab < 0, return_distances=False, return_indices=True)
    lab = lab[tuple(at)]
    return np.repeat(np.repeat(lab, step, 0), step, 1)[:mask.shape[0], :mask.shape[1]]


class Lock:
    def __init__(self, line, own):
        self.p, self.length = _curve(line)
        self.own, self.u = own, np.linspace(0, 1, len(self.p))
        self.angle, self.guided, self.open = np.zeros(96), None, (0., 0.)

    def place(self, full, area, pad, below=None):
        """cuts its own piece of the drawing and learns, for every pixel, which point of the centre line carries it"""
        ys, xs = np.nonzero(area)
        if not len(ys):
            raise ValueError("una ciocca non ha niente del disegno: la sua linea esce dalla maschera")
        h, w = area.shape
        self.box = np.s_[max(0, ys.min() - pad):min(h, ys.max() + pad + 1), max(0, xs.min() - pad):min(w, xs.max() + pad + 1)]
        a = ndi.gaussian_filter(ndi.binary_dilation(area[self.box], iterations=2).astype(np.float32), .7)[..., None]
        self.img = full[self.box] * a
        self.more = None
        if below is not None:                                                          # below the body the lock goes on: when it moves away from an arm no gap opens
            paint, body = below
            core = ndi.distance_transform_edt(area[self.box])
            core = core > min(5, .6 * core.max())
            at = ndi.distance_transform_edt(~(core & (paint[self.box][..., :3].max(2) > 60)), return_distances=False, return_indices=True)
            near = ndi.distance_transform_edt(~area[self.box]) < pad
            self.more = paint[self.box][tuple(at)] * (near & body[self.box]).astype(np.float32)[..., None]
        oy, ox = self.box[0].start, self.box[1].start
        self.y, self.x = np.mgrid[0:self.img.shape[0], 0:self.img.shape[1]].astype(np.float32)
        g = np.s_[::4, ::4]                                                            # smooth: a coarse grid is enough
        d = (self.x[g][..., None] + ox - self.p[:, 0]) ** 2 + (self.y[g][..., None] + oy - self.p[:, 1]) ** 2
        k = d.argmin(-1).astype(np.float32) / (len(self.p) - 1)
        k = ndi.gaussian_filter(k, 2.5)                                                  # no tears inside a curl
        self.s = ndi.zoom(k, 4, order=1, mode="nearest", grid_mode=True)[:self.img.shape[0], :self.img.shape[1]]
        self.s = np.pad(self.s, [(0, max(0, self.img.shape[i] - self.s.shape[i])) for i in (0, 1)], mode="edge")

    def swing(self, z, most, late, bend):
        """z: where the tip would go (N, 2). It becomes an angle: across the lock it swings, along it nothing can stretch"""
        d = self.p[-1] - self.p[0]
        across = z @ (np.array([-d[1], d[0]]) / max(np.hypot(*d), 1))
        top = np.abs(across).max()
        self.angle = across * (min(most / top, 1) if top > 1e-6 else 0) * bend / max(self.length, 1)
        self.late, self.bend = late, bend

    def field(self, t):
        """displacement of every pixel of the box"""
        if self.guided is not None:
            from .masses import field
            return field(self, t, self.open[0] * (1 - self.side) + self.open[1] * self.side)
        n = len(self.angle)
        a = np.interp(np.mod((t - self.late * self.u) * n, n), np.arange(n + 1), np.r_[self.angle, self.angle[:1]]) * self.u ** (self.bend - 1)
        c, s = np.cos(a), np.sin(a)
        step = np.diff(self.p, axis=0)
        m = slice(None, -1)
        q = self.p[0] + np.r_[[[0, 0]], np.cumsum(np.stack([c[m] * step[:, 0] - s[m] * step[:, 1], s[m] * step[:, 0] + c[m] * step[:, 1]], 1), 0)]
        k = self.s * (len(self.p) - 1)
        at = lambda v: np.interp(k, np.arange(len(v)), v).astype(np.float32)  # noqa: E731
        oy, ox = self.box[0].start, self.box[1].start
        rx, ry = self.x + ox - at(self.p[:, 0]), self.y + oy - at(self.p[:, 1])
        c, s = at(c), at(s)
        return at(q[:, 0]) + c * rx - s * ry - self.x - ox, at(q[:, 1]) + s * rx + c * ry - self.y - oy

    def at(self, t):
        """the lock, and what goes on of it below the body"""
        from .walk import _sample
        dx, dy = self.field(t)
        px, py = self.x - dx, self.y - dy                                              # which pixel lands here: a few steps are enough, it is smooth
        for _ in range(4):
            v = [ndi.map_coordinates(d, [py, px], order=1, mode="nearest") for d in (dx, dy)]
            px, py = self.x - v[0], self.y - v[1]
        return _sample(self.img, px, py), None if self.more is None else _sample(self.more, px, py)


class Strands:
    kind = "strands"

    def __init__(self, spec, img, base="."):
        from .follow import _by_tone
        from .walk import _mask, _open
        self.s, self.name = spec, spec.get("name", "?")
        no = lambda why: ValueError(f"{self.name}: {why}")  # noqa: E731
        if set(spec) - KEYS:
            raise no(f"voci sconosciute: {', '.join(sorted(set(spec) - KEYS))}")
        if not spec.get("strands") or not (spec.get("mask") or spec.get("image")):
            raise no("servono strands e mask (oppure image)")
        self.back = spec.get("behind", True if spec.get("image") else "body")
        rows = [q if isinstance(q, dict) else {"line": q} for q in spec["strands"]]
        if any(len(q["line"]) < 2 or set(q) - {"line", "most", "late", "bend"} for q in rows):
            raise no("ogni ciocca vuole almeno due punti; di suo può avere most, late, bend")
        self.rows = rows
        self.src = _open(os.path.join(base, spec["image"])) if spec.get("image") else None
        m = _mask(img.shape[:2], spec["mask"], .8) if self.src is None else self.src[..., 3]
        if self.src is None and spec.get("tones"):
            m = _by_tone(img, m, spec["tones"])
            k = max(2, img.shape[0] // 256)                                            # a lone line is not hair: it is the outline of an arm
            body = ndi.binary_opening((m > .5) & (img[..., :3].max(2) > 70), iterations=k - 1)
            m = m * ndi.gaussian_filter((ndi.distance_transform_edt(~body) < 5 * k).astype(np.float32), .7)
            if self.back:                                                              # hair behind an arm: the outline between them belongs to the arm
                light = img[..., :3].max(2)
                other = ndi.binary_opening((m < .3) & (light > 70) & (img[..., 3] > .5), iterations=k - 1)
                line = (light <= 70) & (ndi.distance_transform_edt(~other) < 3 * k)
                m = m * (1 - ndi.gaussian_filter(line.astype(np.float32), .7))
        self.m, full = m, img if self.src is None else self.src
        if not (m * full[..., 3] > .5).any():
            raise no("la maschera non copre niente del disegno")
        self.locks = [Lock(q["line"], q) for q in rows]
        self.guide = None
        if spec.get("guide"):
            from .masses import settings
            self.guide = settings(spec["guide"], self.name)                              # says at once what is wrong
        for q in self.locks:
            lo, hi = min(v.p[-1, 0] for v in self.locks), max(v.p[-1, 0] for v in self.locks)
            q.side = (q.p[-1, 0] - lo) / max(hi - lo, 1)
        self.shape = img.shape

    def cut(self, img, m):
        """takes the locks out of the drawing; m: what is really of this region"""
        full = img if self.src is None else self.src
        own, solid = m > .02, full[..., 3] > .5                                         # it goes on under the soft edge of the body: no seam
        piece = full if self.src is not None else np.where(solid[..., None], full, full * m[..., None]) * (own | (m > .01) & ~solid)[..., None]
        lab = owners(full, own.astype(np.float32), [q.p for q in self.locks])
        reach = max(self.most(q) for q in self.locks)
        paint = own & solid & (full[..., :3].max(2) > 60)
        at = ndi.distance_transform_edt(~paint, return_distances=False, return_indices=True)
        colour = full[tuple(at)] / np.maximum(full[tuple(at)][..., 3:], .01)
        whole = np.dstack([colour[..., :3], np.ones(self.shape[:2], np.float32)]).astype(np.float32)
        colour = ndi.gaussian_filter(colour, (6, 6, 0)) * self.s.get("shade", .5)
        colour[..., 3] = 1
        for j, q in enumerate(self.locks):
            q.place(piece, own & (lab == j), int(np.ceil(reach)) + 5, None if self.src is not None else (whole, solid))
        if self.guide:                                                                 # one cloth, led by many guides: near a border both lead, so it never cracks
            soft = max(3., .011 * self.shape[0])
            near = [np.exp(-(ndi.distance_transform_edt(~(own & (lab == j))) / soft) ** 2).astype(np.float32) for j in range(len(self.locks))]
            total = np.maximum(sum(near), 1e-3)
            for q, w in zip(self.locks, near):
                q.weight = (w / total)[q.box]
            below = None if self.src is not None else whole * ((ndi.distance_transform_edt(~own) < reach) & solid)[..., None]
            self.sheet = piece, below
        self.own, self.depth, self.colour = own & solid, ndi.distance_transform_edt(solid if self.src is None else own), colour
        ys, xs = np.nonzero(own)
        self.box = np.s_[max(0, ys.min() - 12):ys.max() + 13, max(0, xs.min() - 12):xs.max() + 13]
        self.src = self.m = None

    def most(self, q):
        return q.own.get("most", self.s.get("most", (.09 if self.guide else .06) * q.length))

    def drive(self, path):
        from .follow import spring
        far = np.zeros(self.shape[:2], np.float32)
        if self.guide:
            from .masses import Guide
            Guide(self.locks, self.s["guide"], self.back is False, self.shape[0], self.name).drive(path)
        for j, q in enumerate(self.locks):
            vary = lambda k, by: 1 + by * np.sin(j * k + 1)  # noqa: E731               repeatable, never two alike
            if not self.guide:
                z = spring(path(*q.p[0]), self.s.get("swing", 1.6) * vary(2.4, .15), self.s.get("damping", .3)) * self.s.get("gain", 2.)
                q.swing(z, self.most(q) * (1 if "most" in q.own else vary(3.1, .2)), q.own.get("late", self.s.get("late", .2) * vary(1.7, .3)),
                        q.own.get("bend", self.s.get("bend", 2.)))
            for t in np.arange(0, 1, 1 / 12):
                far[q.box] = np.maximum(far[q.box], np.hypot(*q.field(t)) * (q.img[..., 3] > .1))
        inside = np.clip((self.depth - 1.15 * far - 1) / 2, 0, 1) * self.own              # shows only where no lock will ever leave air
        self.under = self.colour * ndi.gaussian_filter(inside.astype(np.float32), .7)[..., None]
        return self

    def at(self, t, thighs=None):
        from .walk import _over
        if self.guide and self.guide["legs"] and thighs is not None:
            for q in self.locks:
                q.open = tuple(self.guide["legs"] * q.length * v for v in sorted(thighs))
        out = self.under.copy()
        if self.guide:
            return self._guided(t, out)
        now = [(q.box, *q.at(t)) for q in self.locks]
        for box, _, more in now:
            if more is not None:
                out[box] = _over(out[box], more * self.own[box][..., None])                 # only where there was hair: in the air it would be a stain
        for box, lock, _ in now:
            out[box] = _over(out[box], lock)
        a = out[self.box][..., 3] > .5                                                 # a thin crack between two locks is shadow, not air
        crack = ndi.binary_closing(a, iterations=6) & self.own[self.box]
        dark = self.colour[self.box] * crack[..., None]
        out[self.box] = _over(dark, out[self.box])
        return out

    def _guided(self, t, out):
        from .walk import _over, _sample
        k = int(np.ceil(max(self.most(q) for q in self.locks) + max(abs(v) for q in self.locks for v in q.open)))
        box = np.s_[max(0, self.box[0].start - k):min(self.shape[0], self.box[0].stop + k), max(0, self.box[1].start - k):min(self.shape[1], self.box[1].stop + k)]
        move = np.zeros((2, *self.shape[:2]), np.float32)
        for q in self.locks:
            for i, d in enumerate(q.field(t)):
                move[i][q.box] += d * q.weight
        y, x = np.mgrid[box].astype(np.float32)
        px, py = x - move[0][box], y - move[1][box]
        for _ in range(5):
            v = [ndi.map_coordinates(d, [py, px], order=1, mode="nearest") for d in move]
            px, py = x - v[0], y - v[1]
        sheet, below = self.sheet
        if below is not None:
            out[box] = _over(out[box], _sample(below, px, py) * self.own[box][..., None])
        out[box] = _over(out[box], _sample(sheet, px, py))
        return out

    def amount(self):
        f = [[q.field(t) for t in np.arange(0, 1, 1 / 12)] for q in self.locks]
        return round(max(float(np.hypot(*np.ptp(np.array(v)[..., ::7, ::7] * (q.img[::7, ::7, 3] > .5), 0)).max()) for v, q in zip(f, self.locks)), 1)
