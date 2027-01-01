"""The head between two approved views (turning, walking at an angle) without drawing it again: a redrawn face is always a little someone else.
Each part (face, glasses, nose, ear, hair) is cut from the approved drawing that shows it best and carried where the turn puts it.

How far across comes from the front, how deep from the profile. Angle 0 front, 90 profile looking right, 180 back:
  X = axis + (across - axis) * cos + (deep - depth) * sin

spec.json (paths next to it; every drawing on the same canvas, eyes and chin at the same height):
  axis, depth   the line the head turns around: x on the front drawing, x on the profile
  drawings  {"front": "front.png", "side": "side.png", "back": "back.png"}   approved, RGBA on a transparent ground; the profile looks right
  clean     {"bare": {"from": "front", "remove": ["nose", "lens"], "skin": [r,g,b]}}   a drawing without some parts, the skin goes on below them: it goes
            under everything, or the nose shows twice. Without "skin" the colour comes from around the hole
  shapes    {"nose": [[x,y], ...], "lens": {"curve": [[x,y], ...]}}   outlines on the drawing they are cut from; "curve" rounds them
  views     {"threequarter": {"angle": 30, "layers": [...]}, "threequarter-left": {"mirror": "threequarter"}}   layers from the furthest to the nearest:
            {"from": "front", "shape": "nose" | ["lens", "brow"], "points": [...]}   points: at least three, not in a line,
                [x, y, other]   other: the measure this drawing does not show (on front and back the depth read on the profile, on the side the x read on the front)
                [x, y, X, Y]    placed by hand, where the plain turn is not enough (hair, far cheek)
            {"line": [[x,y], ...], "width": 6}   ink on the finished view, thin at the ends ("blunt": true: not)
            {"fill": [[x,y], ...], "colour": [r,g,b]}   what no drawing shows; "curve": true rounds it"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator

INK = (8, 6, 8)
FINE = 3            # lines and outlines are drawn this many times larger, then reduced
GRID = 8            # the turn is worked out every so many pixels: it is smooth


def spline(points, closed=False, n=12):
    p = np.array(points, float)
    q = np.vstack([p[-1:], p, p[:2]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(q, q[1:], q[2:], q[3:])]
    return np.vstack(out + ([] if closed else [p[-1:]]))


def _area(points, size, curve=False, soft=.8):
    if curve:
        points = spline(points, True)
    im = Image.new("L", (size[0] * 2, size[1] * 2))
    ImageDraw.Draw(im).polygon([(float(x) * 2, float(y) * 2) for x, y in points], fill=255)
    return ndi.gaussian_filter(np.asarray(im.resize(size, 1)) / 255., soft)


def _over(canvas, colour, a):
    """canvas and colour are both premultiplied"""
    canvas[..., :3] = canvas[..., :3] * (1 - a[..., None]) + colour
    canvas[..., 3] = canvas[..., 3] * (1 - a) + a


class Head:
    def __init__(self, path):
        self.dir = os.path.dirname(os.path.abspath(path))
        with open(path, encoding="utf-8") as f:
            self.spec = s = json.load(f)
        for k in ("axis", "depth", "drawings", "shapes", "views"):
            if k not in s:
                raise ValueError(f"{path}: manca \"{k}\"")
        if set(s["drawings"]) - {"front", "side", "back"}:
            raise ValueError("drawings: solo front, side e back")
        self.art, self.side = {}, {}
        for n, f in s["drawings"].items():
            self.art[n] = np.asarray(Image.open(os.path.join(self.dir, f)).convert("RGBA")).astype(float) / (1, 1, 1, 255)
            self.side[n] = n
        sizes = {a.shape[1::-1] for a in self.art.values()}
        if len(sizes) != 1:
            raise ValueError(f"i disegni hanno misure diverse: {sorted(sizes)}")
        self.size = sizes.pop()
        for n, c in s.get("clean", {}).items():
            self.known(c["from"])
            self.art[n], self.side[n] = self.bare(**{k: v for k, v in c.items() if k != "from"}, im=self.art[c["from"]]), self.side[c["from"]]

    def known(self, name):
        if name not in self.art:
            raise ValueError(f"disegno sconosciuto: {name}; ci sono {', '.join(self.art)}")

    def shape(self, names, soft=.8):
        masks = []
        for n in [names] if isinstance(names, str) else names:
            if n not in self.spec["shapes"]:
                raise ValueError(f"forma sconosciuta: {n}")
            q = self.spec["shapes"][n]
            masks.append(_area(q["curve"], self.size, True, soft) if isinstance(q, dict) else _area(q, self.size, soft=soft))
        return np.max(masks, 0)

    def bare(self, im, remove, skin=None):
        im, hole = im.copy(), self.shape(remove, .1) > .5
        c = im[..., :3]
        if skin is None:
            ring = ndi.binary_dilation(hole, iterations=24) & ~hole & (im[..., 3] > .9)
            if not ring.any():
                raise ValueError(f"clean: niente pelle attorno a {remove}, serve \"skin\"")
            light = c.mean(2)
            good = ~hole & (im[..., 3] > .9) & (np.abs(c - np.median(c[ring & (light >= np.median(light[ring]))], 0)).max(2) < 40)     # skin, without ink and lips
            k = ndi.gaussian_filter(good.astype(float), 16) + 1e-6
            skin = np.dstack([ndi.gaussian_filter(np.where(good, c[..., i], 0), 16) / k for i in range(3)])
        s = ndi.gaussian_filter(hole.astype(float), 1)[..., None]
        im[..., :3] = c * (1 - s) + np.ones_like(c) * skin * s
        im[..., 3] = np.maximum(im[..., 3], hole)
        return im

    def lands(self, drawing, angle, p):
        if len(p) == 4:
            return p[2], p[3]
        x, y, other = p
        axis, depth, a = self.spec["axis"], self.spec["depth"], np.radians(angle)
        across, deep = {"front": (x, other), "back": (2 * axis - x, other), "side": (other, x)}[self.side[drawing]]
        return axis + (across - axis) * np.cos(a) + (deep - depth) * np.sin(a), y

    def carry(self, canvas, angle, layer):
        self.known(layer["from"])
        pts = layer["points"]
        if any(len(p) not in (3, 4) for p in pts):
            raise ValueError(f"{layer['shape']}: un punto è [x, y, altra misura] oppure [x, y, X, Y]")
        src, dst = np.array([p[:2] for p in pts], float), np.array([self.lands(layer["from"], angle, p) for p in pts], float)
        for q, where in ((src, "sul disegno"), (dst, "dopo il giro")):
            if len(q) < 3 or np.linalg.svd(q - q.mean(0), compute_uv=False)[1] < 1:
                raise ValueError(f"{layer['shape']}: servono almeno tre punti non in fila ({where})")
        (w, h), im = self.size, self.art[layer["from"]]
        gx, gy = np.meshgrid(np.arange(0, w + GRID, GRID), np.arange(0, h + GRID, GRID))
        back = RBFInterpolator(dst, src, smoothing=2, degree=1)(np.c_[gx.ravel(), gy.ravel()].astype(float)).reshape(gx.shape + (2,))
        y, x = np.mgrid[:h, :w] / GRID
        sx, sy = (ndi.map_coordinates(back[..., i], [y, x], order=1) for i in (0, 1))
        a = im[..., 3] * self.shape(layer["shape"])
        take = lambda v: ndi.map_coordinates(v, [sy, sx], order=1)  # noqa: E731
        _over(canvas, np.dstack([take(im[..., i] * a) for i in range(3)]), take(a))

    def line(self, canvas, points, width=6, colour=INK, blunt=False):
        q, k = spline(points), FINE
        im = Image.new("L", (self.size[0] * k, self.size[1] * k))
        d, n = ImageDraw.Draw(im), len(q)
        for i in range(n):
            r = width * k / 2 * (1 if blunt else min(1, .35 + 4 * min(i, n - 1 - i) / n))
            for t in np.linspace(0, 1, 8) if i < n - 1 else [0]:
                x, y = q[i] + (q[min(i + 1, n - 1)] - q[i]) * t
                d.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=255)
        a = np.asarray(im.resize(self.size, 1)) / 255.
        _over(canvas, np.array(colour) * a[..., None], a)

    def view(self, name):
        v = self.spec["views"][name]
        if "mirror" in v:
            if "mirror" in self.spec["views"].get(v["mirror"], {"mirror": 1}):
                raise ValueError(f"{name}: mirror vuole una vista con i suoi livelli")
            return self.view(v["mirror"])[:, ::-1]
        canvas = np.zeros(self.size[::-1] + (4,))
        for q in v["layers"]:
            if "line" in q:
                self.line(canvas, q["line"], q.get("width", 6), q.get("colour", INK), q.get("blunt", False))
            elif "fill" in q:
                a = _area(q["fill"], self.size, q.get("curve", False))
                _over(canvas, np.array(q["colour"]) * a[..., None], a)
            else:
                self.carry(canvas, v["angle"], q)
        return np.dstack([canvas[..., :3] / np.maximum(canvas[..., 3:], 1e-3), canvas[..., 3] * 255]).clip(0, 255).astype(np.uint8)


def turn(path, out, only=None):
    """writes <view>.png for each view and sheet.png: front, the new ones by angle, and the drawings they come from, to be looked at side by side"""
    h = Head(path)
    lost = set(only or []) - set(h.spec["views"])
    if lost:
        raise ValueError(f"viste sconosciute: {', '.join(sorted(lost))}")
    os.makedirs(out, exist_ok=True)
    done = {n: h.view(n) for n in only or h.spec["views"]}
    for n, a in done.items():
        Image.fromarray(a).save(os.path.join(out, n + ".png"))
    angle = {"front": 0, "side": 90, "back": 180}
    row = [(angle[n], (h.art[n] * (1, 1, 1, 255)).astype(np.uint8)) for n in h.spec["drawings"]] + [(h.spec["views"][n]["angle"], a) for n, a in done.items() if "angle" in h.spec["views"][n]]
    sheet = Image.new("RGB", (h.size[0] * len(row), h.size[1]), (170, 190, 170))
    for i, (_, a) in enumerate(sorted(row, key=lambda r: r[0])):
        a = Image.fromarray(a)
        sheet.paste(a, (i * h.size[0], 0), a)
    sheet.save(os.path.join(out, "sheet.png"))
    return {"out": out, "views": list(done), "sheet": os.path.join(out, "sheet.png"), "next": "si guarda sheet.png ingrandito accanto ai disegni approvati, poi \"head\" nella scheda di gfx drape"}
