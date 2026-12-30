"""What the body drags along: hair, skirts, coats, ribbons, a belly. Nobody draws these movements: they are computed from the body that
drags them, as a weight on a spring would do, so they arrive late, overshoot and come back, and the cycle closes by construction.

A region of a drawing, in its own pixels:
{"name": "back hair", "mask": [[x, y], ...], "root": [[x, y], [x, y]], "length": 220, "swing": 1.6, "damping": 0.3, "gain": 1.0}
  kind     "strands": hair and anything made of locks, see strands.py. "hang" (default): fixed along the `root` line, free at `length` pixels from it. "soft": fixed all around, free in the middle
           (a belly, a cheek, a full sleeve): no `root`
  swing    how many times per cycle it would swing by itself: long and heavy < 1.5, short and light > 2.5
  damping  0.15 loose hair, 0.3 hair in curls, 0.5 cloth, 0.8 stiff cloth
  gain     1 = what physics gives. drag: pixels the tip stays behind because of the walk (negative = to the left), added to the swing
  late     part of a cycle the tip arrives after the root (0.12): the wave that runs along a lock
  most     the swing never takes the tip farther than this many pixels (default: a quarter of the length)
  bend     how the movement grows from root to tip: 1 straight, 1.5 (default) as a lock of hair, 2 only the tip
  locks    long hair is not one piece: it is cut across in that many locks (5-9), each with a weight, a delay and a swing of its own. The root
           stays still on the head and the wave goes down to the tips
  behind   true: drawn behind the whole figure, legs and far arm included. "body": behind the trunk but over legs and far arm (long loose hair)
  image    a drawing of its own, completed where the body covered it (long hair, a cloak): no `mask`, always behind unless `behind` is false, and the
           body drawing must not contain it. For anything big that goes behind the shoulders this is the clean way; a mask is for small things
  legs     for a skirt seen from the side: how much the hem opens with the thighs (0..1); `length` from the hip to the hem
  tones    {"in": ["#..."], "out": ["#..."]}: inside the mask only what looks like `in` more than like `out` (a rough mask is enough)"""
import os

import numpy as np
from scipy import ndimage as ndi

TAU = 2 * np.pi
N = 96                                                                        # instants of the cycle where the spring is solved


def spring(path, swing, damping):
    """path: positions of the root over one cycle (N, k). Returns how far the free end is from where the root would carry it.
    Solved in frequency, so there is no beginning: the cycle closes exactly."""
    p = np.asarray(path, float)
    p = p - p.mean(0)
    f = np.fft.rfft(p, axis=0)
    k = np.arange(len(f), dtype=float)[:, None]
    f *= k ** 2 / (swing ** 2 - k ** 2 + 2j * damping * swing * k + (k == 0))
    f[0] = 0
    return np.fft.irfft(f, len(p), axis=0)


def _by_tone(img, mask, tones):
    """keeps of a rough mask what looks like the wanted colours. Ink lines go with what is beside them"""
    from .posecard import _lab
    hexa = lambda v: np.array([[int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)] for c in v], np.float32)  # noqa: E731
    ys, xs = np.where(mask > .02)
    if not len(ys):
        return mask
    box = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = img[box]
    lab = _lab(a[..., :3] / np.maximum(a[..., 3:], .01))
    near = lambda v: np.min([np.linalg.norm(lab - r, axis=-1) for r in _lab(hexa(v))], 0)  # noqa: E731
    want = near(tones["in"]) < near(tones["out"])
    ink = (lab[..., 0] < 14) | (a[..., 3] < .5)
    idx = ndi.distance_transform_edt(ink, return_distances=False, return_indices=True)
    want = ndi.median_filter(want[tuple(idx)].astype(np.uint8), 5)
    out = np.zeros_like(mask)
    out[box] = mask[box] * ndi.gaussian_filter(want.astype(np.float32), .8)
    return out


KEYS = {"name", "kind", "mask", "root", "length", "swing", "damping", "gain", "drag", "late", "most", "behind", "image", "legs", "tones", "bend", "locks"}


class Region:
    """opening: the largest tangent of a thigh, None where there is no side view of the legs"""

    def __init__(self, spec, img, base=".", opening=None):
        from .walk import _mask, _open
        self.s, h, w = spec, *img.shape[:2]
        self.kind, self.name = spec.get("kind", "hang"), spec.get("name", "?")
        no = lambda why: ValueError(f"{self.name}: {why}")  # noqa: E731
        if self.kind not in ("hang", "soft"):
            raise no(f"kind sconosciuto {self.kind!r} (hang, soft)")
        if set(spec) - KEYS:
            raise no(f"voci sconosciute: {', '.join(sorted(set(spec) - KEYS))}")
        need = (*(() if spec.get("image") else ("mask",)), *(("root", "length") if self.kind == "hang" else ()))
        if any(k not in spec for k in need):
            raise no(f"mancano {', '.join(k for k in need if k not in spec)}")
        if self.kind == "soft" and (spec.get("image") or spec.get("behind") or spec.get("legs")):
            raise no("una zona soft si muove dentro il corpo: niente image, behind, legs")
        if min(spec.get("swing", 1), spec.get("damping", 1), spec.get("length", 1), spec.get("most", 1)) <= 0:
            raise no("swing, damping, length e most devono essere maggiori di zero")
        if spec.get("tones") and not (spec["tones"].get("in") and spec["tones"].get("out")):
            raise no("tones vuole sia in sia out")
        if spec.get("legs") and opening is None:
            raise no("legs vale solo di lato, dove si vede l'angolo delle cosce")
        self.own = _open(os.path.join(base, spec["image"])) if spec.get("image") else None
        if self.own is not None and self.own.shape != img.shape:
            raise no("il disegno a parte deve avere la misura del corpo")
        self.back = spec.get("behind", self.own is not None)
        if self.back not in (True, False, "body"):
            raise no('behind: true, false o "body"')
        m = _mask((h, w), spec["mask"], .8) if self.own is None else self.own[..., 3]
        if spec.get("tones") and self.own is None:
            m = _by_tone(img, m, spec["tones"])
        if not (m * (img if self.own is None else self.own)[..., 3] > .5).any():
            raise no("la maschera non copre niente del disegno")
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        ys, xs = np.nonzero(m > .5)
        if self.kind == "hang":
            (ax, ay), (bx, by) = spec["root"]
            dx, dy = bx - ax, by - ay
            if np.hypot(dx, dy) < 1:
                raise no("root: servono due punti diversi")
            cross = lambda px, py: (px - ax) * dy - (py - ay) * dx  # noqa: E731
            d = cross(x, y) * np.sign(cross(xs.mean(), ys.mean()) or 1) / np.hypot(dx, dy)     # the free side is where the drawing is
            self.free = (d / spec["length"]).clip(0, 1)
            self.root = ((ax + bx) / 2, (ay + by) / 2)
            self.most = spec.get("most", spec["length"] / 4)
        else:
            d = ndi.distance_transform_edt(m > .5)
            self.free = ndi.gaussian_filter((d / d.max()).clip(0, 1), max(1., .06 * d.max())).astype(np.float32)
            self.root = (float(xs.mean()), float(ys.mean()))
            self.most = spec.get("most", d.max() / 4)
        self.weight = self.free ** spec.get("bend", 1.5 if self.kind == "hang" else 1.)
        self.reach = self.most + abs(spec.get("drag", 0)) + spec.get("legs", 0) * spec.get("length", 0) * (opening or 0)       # it may go this far
        k = int(np.ceil(self.reach)) + 3
        ys, xs = np.nonzero(m > .01)
        self.box = np.s_[max(0, ys.min() - k):ys.max() + k + 1, max(0, xs.min() - k):xs.max() + k + 1]
        self.x, self.y, self.span = x[self.box].copy(), y[self.box].copy(), (xs.min(), xs.max())
        self.free, self.weight, self.m = self.free[self.box].copy(), self.weight[self.box].copy(), m
        self.locks = int(spec.get("locks", 1))
        if self.locks < 1 or self.locks > 1 and self.kind != "hang":
            raise no("locks: un numero di ciocche, solo per ciò che pende")
        if self.locks > 1:                                                          # which lock a pixel belongs to: whole inside, blended at the border
            v = (self.x - xs.min()) / max(xs.max() - xs.min(), 1) * self.locks - .5
            wander = .35 * np.sin(self.free * 5 + np.floor(v) * 1.7)                    # their borders are not straight lines
            v = (v + wander).clip(0, self.locks - 1.001)
            f = v - np.floor(v)
            self.lock = np.floor(v) + f * f * (3 - 2 * f)
        self.move = np.zeros((N, self.locks, 2))
        self.img = self.fill = self.under = self.home = None                       # all cut to the box

    def drive(self, path):
        """path(x, y) -> (N, 2) positions of that point of the body over the cycle"""
        s = self.s
        p, res = path(*self.root), []
        for j in range(self.locks):
            own = j if self.locks > 1 else None
            vary = lambda k, by: 1 + by * np.sin(own * k + 1) if own is not None else 1.  # noqa: E731  repeatable, never two alike
            z = spring(p, s.get("swing", 1.8) * vary(2.4, .25), s.get("damping", .3) * vary(1.7, .3)) * s.get("gain", 1.)
            size, most = np.hypot(*z.T).max(), self.most * vary(3.1, .3) / (1.3 if own is not None else 1)
            res.append(z * (most / size if size > most else 1.))                       # limited as a whole: the shape of the movement stays
        self.move = np.stack(res, 1)
        if self.locks > 1:                                                          # two locks side by side slide, they never fold over each other
            step, room = np.abs(np.diff(self.move, axis=1)).max(), .15 * (self.span[1] - self.span[0]) / self.locks
            if step > room:
                mean = self.move.mean(1, keepdims=True)
                self.move = mean + (self.move - mean) * room / step
        return self

    def shift(self, t, thighs=None):
        """displacement of every pixel of the box at the instant t. thighs: tangents of the two angles from straight down"""
        late = self.s.get("late", .12) * self.free
        if self.locks > 1:
            late = late * (1 + .45 * np.sin(self.lock * 2.1))
        i = np.mod((t - late) * N, N)
        if self.locks == 1:
            d = [np.interp(i, np.arange(N + 1), np.r_[v, v[:1]]) * self.weight for v in self.move[:, 0].T]
        else:
            m = np.concatenate([self.move, self.move[:1]])
            d = [ndi.map_coordinates(m[..., k], [i, self.lock], order=1, mode="nearest") * self.weight for k in (0, 1)]
        d[0] = d[0] + self.s.get("drag", 0) * self.weight
        if thighs is not None and self.s.get("legs"):
            lo, hi = sorted(thighs)
            u = ((self.x - self.span[0]) / max(self.span[1] - self.span[0], 1)).clip(0, 1)
            d[0] = d[0] + self.s["legs"] * self.s["length"] * self.weight * (lo * (1 - u) + hi * u)
        return d

    def pull(self, layer, d):
        """a layer of the box seen after the displacement"""
        from .walk import _sample
        oy, ox = self.box[0].start, self.box[1].start
        px, py = self.x - ox - d[0], self.y - oy - d[1]
        if self.kind == "soft":                                                    # inside the body there is no outside to read from
            px, py = px.clip(0, layer.shape[1] - 1), py.clip(0, layer.shape[0] - 1)
        return _sample(layer, px, py)


class Follow:
    """the regions of one drawing, taken out of it once and put back moved at every instant"""

    def __init__(self, img, specs, base=".", opening=None):
        from .strands import Strands
        self.r = [Region(s, img, base, opening) for s in specs if s.get("kind") != "strands"]
        self.st = [Strands(s, img, base) for s in specs if s.get("kind") == "strands"]
        names = [r.name for r in self.r + self.st]
        if len(set(names)) != len(names):
            raise ValueError(f"follow: ogni zona vuole un nome suo ({', '.join(names)})")
        self.r.sort(key=lambda r: not r.back)                                    # what goes behind is taken out first: no hole where two regions overlap
        solid, taken, keep = img[..., 3] > .5, np.zeros(img.shape[:2], np.float32), np.ones(img.shape[:2], np.float32)
        depth = ndi.distance_transform_edt(solid) if self.r or self.st else None
        for r in self.st:
            m = r.m
            if r.src is None:                                                      # part of this drawing: it leaves a hole, the body covers it
                m = np.minimum(np.where((m > .02) & (depth < 2), 1, m), 1 - taken)
                taken += m
                keep *= 1 - m
            r.cut(img, m)
        for r in self.r:
            if r.kind == "soft":
                continue
            if r.own is not None:
                r.img, r.own = r.own[r.box].copy(), None
                continue
            m = np.where((r.m > .02) & (depth < 2), 1, r.m)                      # a mask flush with the drawing takes its whole edge
            m = np.minimum(m, 1 - taken)
            taken += m
            # what stays still below, so that no hole opens where the region meets the body: the same drawing without its free edge
            inner = ndi.gaussian_filter((depth > max(1, int(round(r.reach)))).astype(np.float32), 1)
            if r.back:                                                         # it goes on below the body, as far as it can move
                keep *= 1 - m
                own = (m > .5) & solid
                paint = own & (img[..., :3].max(2) > 60)                          # its colour, not its ink
                idx = ndi.distance_transform_edt(~(paint if paint.any() else own), return_distances=False, return_indices=True)
                near = ndi.gaussian_filter((ndi.distance_transform_edt(~own) < r.reach + 3).astype(np.float32), 1) * solid
                colour = img[tuple(idx)] / np.maximum(img[tuple(idx)][..., 3:], .01) * .85
                colour[..., 3] = 1
                full = np.where(solid[..., None], img, img * m[..., None]) * (own | (m > .01) & ~solid)[..., None]
                r.img, r.fill, r.under = full[r.box].copy(), (colour * near[..., None])[r.box].copy(), (full * inner[..., None])[r.box].copy()
                r.home = ndi.binary_dilation(own, iterations=1)[r.box].copy()
            else:
                body = ndi.distance_transform_edt(~(solid & (m < .5))) <= r.reach + 2      # beside the body the still drawing fills the gap
                keep *= 1 - m * (1 - np.maximum(inner, body))
                r.img = (img * m[..., None])[r.box].copy()
        self.rest = img * keep[..., None]
        for r in self.r:
            if r.home is not None:
                r.home = (r.home | (self.rest[r.box][..., 3] > .5))[..., None]            # the filling shows only where the region already was
            r.m = None
        self.shape = img.shape

    def drive(self, path):
        for r in self.r + self.st:
            r.drive(path)
        return self

    def amounts(self, thighs=None):
        """how far the freest point of each region goes from one end of its swing to the other, in pixels of the drawing (skirt opening
        included, `drag` not: it does not move). thighs(t): the two tangents. Below one pixel of the finished sprite nobody sees it"""
        res = {}
        for r in self.r:
            d = np.array([[v.ravel()[::7] for v in r.shift(t, thighs(t) if thighs else None)] for t in np.arange(0, 1, 1 / 24)])
            res[r.name] = round(float(np.hypot(*np.ptp(d, 0)).max()), 1)
        res.update({r.name: r.amount() for r in self.st})
        return res

    def layers(self, t, thighs=None):
        """(behind the whole figure, behind the trunk only, the body, in front); None where there is nothing"""
        from .walk import _over
        out = {True: None, "body": None, False: None}
        body = self.rest
        for r in self.st:
            out[r.back] = r.at(t, thighs) if out[r.back] is None else _over(out[r.back], r.at(t, thighs))
        for r in self.r:
            d = r.shift(t, thighs)
            if r.kind == "soft":
                body = body.copy() if body is self.rest else body
                body[r.box] = r.pull(body[r.box], d)
                continue
            o = r.pull(r.img, d)
            if r.fill is not None:
                o = _over(r.under, _over(r.pull(r.fill, d) * r.home, o))
            if out[r.back] is None:
                out[r.back] = np.zeros(self.shape, np.float32)
            out[r.back][r.box] = _over(out[r.back][r.box], o)
        return out[True], out["body"], body, out[False]

    def at(self, t, thighs=None):
        """the whole drawing at the instant t"""
        from .walk import _over
        res = None
        for v in self.layers(t, thighs):
            if v is not None:
                res = v if res is None else _over(res, v)
        return res


def flex(rows, h, t):
    """a body that is not a stick: sideways shift of every row. rows: [[height, pixels, delay in cycles], ...], still beyond the lowest one if
    that says 0; hips, waist, chest and head at different
    instants make the S that runs up a walking body"""
    if not rows:
        return np.zeros(h)
    y, a, d = np.asarray(sorted(rows), float).T
    return np.interp(np.arange(h), y, a * np.cos(TAU * (t - d)))


def still(spec_path, out):
    """for drawings that no skeleton moves (two poses for a front walk, a figure that stands and breathes):
    {"path": {"x": [pixels, phase, times], "y": [...]}, "follow": [regions], "flex": [...], "tilt": [...], "frames": [{"image", "t", "out"}, ...]}
    `path` is how the body goes in one cycle: [pixels, instant of the peak, times per cycle]. End `flex` with [height of the feet, 0, 0]. A frame may have its own `follow`"""
    import json

    from PIL import Image

    from .walk import _open, _sample
    base = os.path.dirname(os.path.abspath(spec_path))
    with open(spec_path, encoding="utf-8") as f:
        s = json.load(f)
    os.makedirs(out, exist_ok=True)
    k = np.arange(N) / N
    wave = lambda v: v[0] * np.cos(TAU * v[2] * (k - v[1])) if v else np.zeros(N)  # noqa: E731
    p, rows, lean, done, cut = s.get("path", {}), s.get("flex"), s.get("tilt"), [], []
    if any(v and int(v[2]) != v[2] for v in p.values()):
        raise ValueError("path: quante volte per ciclo dev'essere un numero intero, o il ciclo non si chiude")
    names = [q.get("out") or os.path.basename(q["image"]) for q in s["frames"]]
    if len(set(names)) != len(names):
        raise ValueError("due fotogrammi finirebbero nello stesso file: serve out")

    def path(x, y):
        side = [flex(rows, max(int(y), 0) + 1, t)[-1] for t in k] if rows else np.zeros(N)
        return np.stack([wave(p.get("x")) + side, wave(p.get("y"))], 1)
    for q, name in zip(s["frames"], names):
        img = _open(os.path.join(base, q["image"]))
        o = Follow(img, q.get("follow", s.get("follow", [])), base).drive(path).at(q["t"])
        if rows or lean:
            y, x = np.mgrid[0:o.shape[0], 0:o.shape[1]].astype(float)
            x -= flex(rows, o.shape[0], q["t"])[:, None]
            c = np.average(np.arange(o.shape[1]), weights=o[..., 3].sum(0) + 1e-9)          # shoulders and hips lean around the axis of the figure
            o = _sample(o, x, y - np.radians(flex(lean, o.shape[0], q["t"]))[:, None] * (x - c))
        a = o[..., 3:].clip(0, 1)
        im = np.dstack([o[..., :3] / np.maximum(a, 1e-4) * (a > 0), a * 255]).clip(0, 255).round().astype(np.uint8)
        if im[:, [0, -1], 3].max() > 128 or im[[0, -1], :, 3].max() > 128:
            cut.append(name)
        Image.fromarray(im, "RGBA").save(os.path.join(out, name))
        done.append(name)
    return {"out": out, "frames": done, "cut_at_the_border": cut}
