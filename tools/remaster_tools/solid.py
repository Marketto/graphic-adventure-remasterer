"""The body in real 3D under the drawing. Every part of the approved drawing becomes a closed solid, walks on real bones, and gives three things that
separate drawings of the same walk never have: where every part is, the same shadow from one frame to the next, the same face.

  guide   one picture per frame: flat colours, two tones, ink. It is never shown: the redraw model draws EVERY frame over it
  shade   the drawings of the model, with the shadows of the solid: lines and shapes stay drawn, light flows
  face    the approved face carried on the solid head: it turns, the eyes stay on the way

spec.json (pixels of the drawings, all on the same canvas):
  size [w, h]  floor  y of the soles   view "front" | "back" | "side" (walks to the right)   frames 24
  materials {"skin": {"flat": [r,g,b], "shade": [r,g,b]}, ...}
  parts     [{"name", "image", "chain": [["chest"], ["pelvis", y, blend]], "z": 0, "thick": .9, "tone": 1, "inside": true, "clip": [[x,y], ...],
             "hem": {"from": y, "to": y, "share": .35}}]
            chain: the bones from top to bottom; each one after the first starts at y and takes over in `blend` pixels
            inside: keep the ink lines inside the shape (folds); tone: .86 for the far arm and leg; clip: only what is inside the polygon
            caps: [[x, y, r]] round ends to add, such as a shoulder cut straight; z: forward (+) or back (-), the thigh goes behind the skirt with -20
            raw: true keeps the picture as it is (a face); the others are painted with the flat colour of the nearest material
  bones     {"pelvis": [x, y], "chest": ..., "head": ..., "thigh_l", "shin_l", "foot_l", "upper_l", "fore_l", and the same with _r}
            _l is on the left of the picture; from the side _l is the near one. Bones that are missing are not used
  move      changes to the walk: {"hips": 9, "chest": 9, "step": 25, "knee": 40, "arms": 18, "track": 15, "pass": 20, "sway": 15}
  hold      {"l": [x, y], "r": [x, y]}: the hand stays there on the hip and the elbow follows
  far       {"thigh_r": [x, y, z], "upper_r": [x, y, z]}: side only, where the far limbs are hung
  face      {"image", "region": [[x,y], ...], "eyes": [[x,y], ...], "mouth": [x, y]}"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

INK = np.array((14, 8, 10.))
LIGHT = np.array((-.40, -.50, .77)) / np.linalg.norm((-.40, -.50, .77))
FAR, STEP, LENS = -1e9, 3, 4200
MOVE = {"front": {"hips": 9, "chest": 9, "step": 25, "knee": 40, "arms": 0, "track": 15, "pass": 16, "sway": 15, "tilt": 5.5},
        "back": {"hips": 9, "chest": 9, "step": 25, "knee": 50, "arms": 0, "track": 15, "pass": 24, "sway": 15, "tilt": 5.5},
        "side": {"hips": 9, "chest": 10, "step": 22, "knee": 42, "arms": 17, "track": 0, "pass": 0, "sway": 0, "tilt": 1.6}}


def ease(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def polygon(points, size):
    im = Image.new("L", (size[0] * 2, size[1] * 2))
    ImageDraw.Draw(im).polygon([(x * 2, y * 2) for x, y in points], fill=255)
    return np.asarray(im.resize(tuple(size), 1)) / 255.


def turn(px=0, py=0, pz=0):
    a, b, c = np.radians((px, py, pz))
    return (np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]]) @ np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
            @ np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]]))


def carry(a, b):
    """the turn (and stretch) that takes direction a onto b"""
    la, lb = np.linalg.norm(a), np.linalg.norm(b)
    a, b = a / la, b / lb
    v, c = np.cross(a, b), a @ b
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return (np.eye(3) + k + k @ k / (1 + c)) * (lb / la)


def inflate(mask, thick=.9, rounds=1500):
    """height of a soft solid with that outline: round at the edge, full in the middle"""
    q = 4
    small = np.pad(ndi.zoom(ndi.gaussian_filter(mask.astype(np.float32), 1.5), 1 / q, order=1) > .5, 1)
    u = (ndi.distance_transform_edt(small) ** 2).astype(np.float32)
    for _ in range(rounds):
        u = np.where(small, .25 * (np.roll(u, 1, 0) + np.roll(u, -1, 0) + np.roll(u, 1, 1) + np.roll(u, -1, 1)) + 1, 0)
    z = np.sqrt(u)[1:-1, 1:-1] * q * thick
    z = ndi.zoom(z, (mask.shape[0] / z.shape[0], mask.shape[1] / z.shape[1]), order=1)[:mask.shape[0], :mask.shape[1]]
    return ndi.gaussian_filter(z, 3)


def raster(points, values, faces, cut, ident, depth, data, ids):
    """small triangles into a depth buffer. points (n, 3) on the screen, values (n, k) carried to the pixels, cut: which value must stay above zero"""
    h, w = depth.shape
    t = points[faces]
    lo = np.floor(t[..., :2].min(1)).astype(int)
    span = np.minimum(np.ceil(t[..., :2].max(1)).astype(int) - lo + 1, 40)
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    area = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    good = np.abs(area) > 1e-6
    for dy in range(int(span[:, 1].max()) if len(span) else 0):
        for dx in range(int(span[:, 0].max())):
            k = np.nonzero(good & (span[:, 0] > dx) & (span[:, 1] > dy))[0]
            x, y = lo[k, 0] + dx, lo[k, 1] + dy
            s = (x >= 0) & (y >= 0) & (x < w) & (y < h)
            k, x, y = k[s], x[s], y[s]
            if not len(k):
                continue
            u = ((b[k, 0] - x) * (c[k, 1] - y) - (b[k, 1] - y) * (c[k, 0] - x)) / area[k]
            v = ((c[k, 0] - x) * (a[k, 1] - y) - (c[k, 1] - y) * (a[k, 0] - x)) / area[k]
            r = 1 - u - v
            s = (u >= -1e-4) & (v >= -1e-4) & (r >= -1e-4)
            k, x, y, bar = k[s], x[s], y[s], np.stack([u[s], v[s], r[s]], 1)
            z = (t[k, :, 2] * bar).sum(1)
            val = (values[faces[k]] * bar[..., None]).sum(1)
            s = (val[:, cut] > 0) & (z > depth[y, x])
            order = np.argsort(z[s], kind="stable")                                      # the nearest is written last
            y, x = y[s][order], x[s][order]
            depth[y, x], data[y, x], ids[y, x] = z[s][order], val[s][order], ident


class Part:
    def __init__(self, p, ident, spec, folder):
        w, h = spec["size"]
        Y, X = np.mgrid[:h, :w].astype(np.float32)
        a = np.asarray(Image.open(os.path.join(folder, p["image"])).convert("RGBA").resize((w, h), 1)).astype(np.float32)
        inside = a[..., 3] > 127
        if p.get("clip"):
            inside &= polygon(p["clip"], (w, h)) > .5
        solid_ = inside.copy()
        for x, y, r in p.get("caps", []):
            inside |= (X - x) ** 2 + (Y - y) ** 2 < r * r
        inside = ndi.gaussian_filter(inside.astype(np.float32), 2) > .5
        if not inside.any():
            raise ValueError(f"{p['name']}: il disegno e' vuoto dentro alla sua zona")
        self.name, self.id, self.raw = p["name"], ident, bool(p.get("raw"))
        rgb, tone = a[..., :3], p.get("tone", 1)
        if self.raw:
            self.colour, self.what, self.ink = rgb, np.zeros((h, w), int), np.zeros((h, w), np.float32)
        else:
            self.colour, self.what, self.ink = flatten(rgb, solid_, spec["materials"], p.get("inside", True))
        self.colour = (self.colour * tone).astype(np.float32)
        z = inflate(inside, p.get("thick", .9)) + p.get("z", 0)
        edge = ndi.gaussian_filter((ndi.distance_transform_edt(inside) - ndi.distance_transform_edt(~inside)).astype(np.float32), 1.8)
        near = ndi.binary_dilation(inside, iterations=6)[::STEP, ::STEP]
        n = -np.ones(near.shape, int)
        n[near] = np.arange(near.sum())
        q = [n[:-1, :-1], n[:-1, 1:], n[1:, :-1], n[1:, 1:]]
        ok = np.all([k >= 0 for k in q], axis=0)
        f = np.concatenate([np.stack([q[0][ok], q[1][ok], q[2][ok]], 1), np.stack([q[1][ok], q[3][ok], q[2][ok]], 1)])
        pick = lambda k: k[::STEP, ::STEP][near]  # noqa: E731
        front = np.c_[pick(X), pick(Y), pick(z)]
        gy, gx = np.gradient(z)
        m = np.dstack([-gx, -gy, np.full_like(z, .62)])
        m = (m / np.linalg.norm(m, axis=2, keepdims=True))[::STEP, ::STEP][near]
        behind = front * (1, 1, -.8)
        self.points, self.normals = np.r_[front, behind], np.r_[m, m * (1, 1, -1)]
        self.faces, self.uv = np.r_[f, f + len(front)], np.r_[front[:, :2], front[:, :2]]
        self.edge = np.r_[pick(edge), pick(edge)]
        self.weights = weights(p, front[:, 0], front[:, 1])
        unknown = [b for b, _ in self.weights if b not in spec["bones"]]
        if unknown:
            raise ValueError(f"{p['name']}: ossa senza posizione in bones: {', '.join(unknown)}")
        self.weights = [(b, np.r_[k, k]) for b, k in self.weights]

    def move(self, pose, lift):
        v, m = np.zeros_like(self.points), np.zeros_like(self.points)
        for b, k in self.weights:
            r, at, to = pose[b]
            v += k[:, None] * ((self.points - at) @ r.T + to)
            m += k[:, None] * (self.normals @ r.T)
        v[:, 1] += lift
        return v, m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-6)


def weights(p, x, y):
    chain = p["chain"]
    left, out = np.ones_like(y), []
    for i, c in enumerate(chain):
        nxt = chain[i + 1] if i + 1 < len(chain) else None
        gone = ease(nxt[1] - nxt[2] / 2, nxt[1] + nxt[2] / 2, y) if nxt else 0
        out.append([c[0], left * (1 - gone)])
        left = left * gone
    hem = p.get("hem")
    if hem:                                                                              # the hem opens with the thighs, each on its own side
        take = ease(hem["from"], hem["to"], y) * hem.get("share", .35) * out[-1][1]
        side = 1 - ease(np.percentile(x, 5), np.percentile(x, 95), x)
        out[-1][1] = out[-1][1] - take
        out += [["thigh_l", take * side], ["thigh_r", take * (1 - side)]]
    return out


def hue(rgb):
    a = np.asarray(rgb, float) / 255
    hi, lo = a.max(-1), a.min(-1)
    d = np.maximum(hi - lo, 1e-6)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    k = np.where(hi == r, (g - b) / d % 6, np.where(hi == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return k, (hi - lo) / np.maximum(hi, 1e-6), hi * 255


def belongs(rgb, m, wide=16):
    """how far a colour is from a material, whatever its light: 0 = the same, above 1 = another one"""
    h, s, _ = hue(rgb)
    ref = [hue(np.array(m[k], float)) for k in ("flat", "shade")]
    d = np.min([np.abs((h - r[0] + 180) % 360 - 180) for r in ref], axis=0)
    base = ref[0][1]
    return np.maximum(d / wide, np.abs(s - np.clip(s, min(r[1] for r in ref) - .06, max(r[1] for r in ref) + .06)) / .22) if base > .15 else np.abs(s - base) / .15


def flatten(rgb, solid, materials, inside=True):
    """flat colour of the nearest material, and the ink lines inside the shape"""
    light = rgb.max(2)
    names = list(materials)
    far = np.stack([belongs(rgb, materials[k], 22) for k in names])
    what = far.argmin(0) + 1
    sure = solid & (far.min(0) < 1) & (light > 70) | solid & (far.min(0) < .6) & (light > 45)
    sure = ndi.binary_opening(sure)
    if not sure.any():
        raise ValueError("nessun colore del disegno somiglia ai materiali: controlla materials")
    i = ndi.distance_transform_edt(~sure, return_distances=False, return_indices=True)
    what = what[tuple(i)]
    colour = np.array([materials[k]["flat"] for k in names], float)[what - 1]
    ink = np.zeros(light.shape, np.float32)
    if inside:
        dark = np.array([hue(np.array(materials[k]["shade"], float))[2] for k in names])[what - 1]
        ink = np.clip((dark * .62 - light) / (dark * .4), 0, 1) * (ndi.distance_transform_edt(solid) > 9)
        l, n = ndi.label(ink > .35, np.ones((3, 3)))
        big = 1 + np.nonzero(ndi.sum(ink > .35, l, range(1, n + 1)) > 60)[0]
        ink = ink * ndi.binary_dilation(np.isin(l, big), iterations=2)
    return ndi.gaussian_filter(colour, (.7, .7, 0)), what, ink.astype(np.float32)


class Solid:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.spec = s = json.load(f)
        self.folder = os.path.dirname(os.path.abspath(path))
        self.view = s.get("view", "front")
        if self.view not in MOVE or set(s.get("move", {})) - set(MOVE["front"]):
            raise ValueError(f"view tra {', '.join(MOVE)}; move solo con {', '.join(MOVE['front'])}")
        for k in ("size", "floor", "materials", "parts", "bones"):
            if k not in s:
                raise ValueError(f"manca {k} nella scheda del corpo")
        self.size, self.frames = tuple(s["size"]), s.get("frames", 24)
        self.m = {**MOVE[self.view], **s.get("move", {})}
        self.bones = {k: np.array([*v, 0.][:3], float) for k, v in s["bones"].items()}
        need = {"pelvis", "chest"} - set(self.bones)
        if need:
            raise ValueError(f"servono almeno le ossa {', '.join(sorted(need))}")
        self.axis = self.bones["pelvis"][0]
        self.parts = [Part(p, i + 1, s, self.folder) for i, p in enumerate(s["parts"])]
        self.legs = [k for k in "lr" if {f"thigh_{k}", f"shin_{k}", f"foot_{k}"} <= set(self.bones)]
        self._soles = {k: self._sole(k) for k in self.legs}
        self._lift = None

    def _sole(self, k):
        pts = [p.points[(dict(p.weights).get(f"foot_{k}", np.zeros(len(p.points))) > .9) & (p.edge > 0)] for p in self.parts]
        pts = np.concatenate(pts) if pts else np.zeros((0, 3))
        if not len(pts):
            return np.array([[*self.bones[f"foot_{k}"][:2], 0.]]) + [[0, self.spec["floor"] - self.bones[f"foot_{k}"][1], 0]]
        return pts[pts[:, 1] > pts[:, 1].max() - 14]

    def bend(self, t):
        """the bones at time t (0..1): hips and shoulders turn against each other, the head stays almost still. At 0 the left leg is ahead and lands"""
        m, o, f, side, B = self.m, self.bones, 2 * np.pi * t, self.view == "side", {}
        at = lambda b, p: B[b][0] @ (p - B[b][1]) + B[b][2]  # noqa: E731
        up = np.sin(f)
        B["pelvis"] = (turn(0, -m["hips"] * np.cos(f), m["tilt"] * up), o["pelvis"], o["pelvis"] + (-m["sway"] * up, 0, 0))
        lean = (-1.2 + 1.4 * np.sin(2 * f - .6)) if side else -.76 * m["tilt"] * np.sin(f - .2)
        B["chest"] = (turn(0 if side else 1.5 * np.cos(2 * f), m["chest"] * np.cos(f - .25), lean), o["chest"], at("pelvis", o["chest"]))
        if "head" in o:
            B["head"] = (turn(0 if side else 1.2 * np.cos(2 * f - .5), -3 * np.cos(f - .45), 1.6 * np.sin(f - .5) if not side else 1.3 * np.sin(2 * f - 1.1)), o["head"], at("chest", o["head"]))
        far = self.spec.get("far", {}) if side else {}
        for k, q in (("l", 1), ("r", -1)):
            h = (f if k == "l" else f + np.pi) % (2 * np.pi)
            U, F = f"upper_{k}", f"fore_{k}"
            if U in o:
                shoulder = np.array(far.get(U, o[U]), float)
                hold = self.spec.get("hold", {}).get(k)
                if side:
                    B[U] = (turn(0, 0, -m["arms"] * np.cos(h + np.pi - .12)), o[U], at("chest", shoulder))
                else:
                    B[U] = (B["chest"][0] @ turn(0 if hold else m["arms"] * np.cos(h + np.pi), q * 2 * np.cos(f - .7), q * 1.5 * np.sin(2 * f - .6)), o[U], at("chest", shoulder))
                if F in o:
                    elbow = at(U, o[F])
                    if hold:
                        w0 = np.array([*hold, 35.][:3], float)
                        B[F] = (carry(w0 - o[F], .35 * at("chest", w0) + .65 * at("pelvis", w0) - elbow), o[F], elbow)
                    elif side:
                        B[F] = (turn(0, 0, -(1.06 * m["arms"] * np.cos(h + np.pi - .45) + 4)), o[F], elbow)
                    else:
                        B[F] = (B["chest"][0] @ turn(1.2 * m["arms"] * np.cos(h + np.pi - .35) + .4 * m["arms"]), o[F], elbow)
            if k not in self.legs:
                continue
            T, S_, G = f"thigh_{k}", f"shin_{k}", f"foot_{k}"
            th = m["step"] * np.cos(h) + 3
            kn = 6 + m["knee"] * np.exp(-((h - 1.42 * np.pi) / .78) ** 2) + 7 * np.exp(-((h - .25 * np.pi) / .5) ** 2)
            toe = np.interp(h, [0, .35, 2.2, 3.3, 4.6, 5.6, 2 * np.pi], [9, 0, 0, -34, -38, 2, 9])
            hip = at("pelvis", np.array(far.get(T, o[T]), float))
            if side:
                R = [turn(0, 0, -th), turn(0, 0, -(th - kn)), turn(0, 0, -toe)]
            else:
                goal = self.axis - q * m["track"] - q * m["pass"] * np.exp(-((h - 1.42 * np.pi) / 1.25) ** 4)
                rz = -np.degrees(np.arctan2(goal - hip[0] - (o[G][0] - o[T][0]), o[G][1] - o[T][1]))
                R = [turn(th, -5 * np.cos(f), rz), turn(th - kn, -5 * np.cos(f), rz), turn(toe, 0, rz * .3)]
            B[T] = (R[0], o[T], hip)
            B[S_] = (R[1], o[S_], at(T, o[S_]))
            B[G] = (R[2], o[G], at(S_, o[G]))
        low = [at(f"foot_{k}", p)[1] for k in self.legs for p in self._soles[k]]
        if self.view == "back":                                                          # the same walk seen from behind
            flip = np.diag((1., 1., -1.))
            B = {k: (flip @ r @ flip, a * (1, 1, -1), b * (1, 1, -1)) for k, (r, a, b) in B.items()}
        return B, (self.spec["floor"] - max(low)) if low else 0.

    def pose(self, t):
        """the bones, and the height that keeps the lower foot on the floor: smoothed over the cycle, or the change of foot is a jolt"""
        if self._lift is None:
            q = np.fft.rfft([self.bend(i / 96)[1] for i in range(96)])
            q[5:] = 0
            self._lift = np.fft.irfft(q, 96)
        return self.bend(t)[0], float(np.interp(t % 1 * 96, np.arange(97), np.r_[self._lift, self._lift[0]]))

    def screen(self, v):
        """a long lens: almost no perspective, but what comes forward grows"""
        mid = self.size[1] * .55
        k = 1 / (1 - v[:, 2] / LENS)
        lean = 0 if self.view == "side" else .10
        return np.c_[self.axis + (v[:, 0] - self.axis) * k, mid + (v[:, 1] - mid) * k + v[:, 2] * lean, v[:, 2]]

    def look(self, t):
        """everything a frame needs: which part, where on its drawing, how much in the shade (0..1, soft)"""
        w, h = self.size
        B, lift = self.pose(t)
        depth, data, ids = np.full((h, w), FAR, np.float32), np.zeros((h, w, 9), np.float32), np.zeros((h, w), int)
        ex = np.cross((0, 1., 0), LIGHT)
        ex /= np.linalg.norm(ex)
        ey, n = np.cross(LIGHT, ex), int(max(w, h) * .8)
        lamp, ld, li = np.full((n, n), FAR, np.float32), np.zeros((n, n, 1), np.float32), np.zeros((n, n), int)
        moved, mid = [], np.array((self.axis, h * .55, 0))
        for p in self.parts:
            v, m = p.move(B, lift)
            q = (v - mid) * .62
            q = np.c_[q @ ex + n / 2, q @ ey + n / 2, q @ LIGHT]
            moved.append((v, m, q))
            raster(q, p.edge[:, None], p.faces, 0, p.id, lamp, ld, li)
        for p, (v, m, q) in zip(self.parts, moved):
            raster(self.screen(v), np.c_[p.uv, m, q, p.edge], p.faces, 8, p.id, depth, data, ids)
        body = ids > 0
        m = data[..., 2:5] / np.maximum(np.linalg.norm(data[..., 2:5], axis=2, keepdims=True), 1e-6)
        lit, cast = m @ LIGHT, np.zeros((h, w), np.float32)
        for dx, dy in ((0, 0), (-4, -2), (4, -2), (0, 5), (-2, 3), (3, 2), (0, -5)):         # a cast shadow with a soft edge
            cast += (data[..., 7] - ndi.map_coordinates(lamp, [data[..., 6] + dy, data[..., 5] + dx], order=0, mode="nearest") < -9) / 7
        shade = np.zeros((h, w), np.float32)
        for p in self.parts:
            M = ids == p.id
            if not M.any():
                continue
            g = np.maximum(ndi.gaussian_filter(M.astype(np.float32), 3.5), 1e-3)
            soft = lambda a: ndi.gaussian_filter(np.where(M, a, 0).astype(np.float32), 3.5) / g  # noqa: B023,E731
            shade = np.where(M, 1 - ease(.27, .53, soft(lit)) * (1 - ease(.15, .85, soft(cast))), shade)
        return {"body": body, "ids": ids, "uv": data[..., :2], "depth": depth, "shade": shade, "pose": B, "lift": lift}

    def carry(self, look, what, order=1):
        """a picture of the parts (attribute name) as the frame sees it"""
        first = getattr(self.parts[0], what)
        out = np.zeros(self.size[::-1] + first.shape[2:], np.float32)
        for p in self.parts:
            k = look["ids"] == p.id
            a, at = getattr(p, what), [look["uv"][..., 1][k], look["uv"][..., 0][k]]
            if a.ndim == 3:
                for c in range(a.shape[2]):
                    out[..., c][k] = ndi.map_coordinates(a[..., c], at, order=order, mode="nearest")
            else:
                out[k] = ndi.map_coordinates(a.astype(np.float32), at, order=order, mode="nearest")
        return out

    def draw(self, t):
        """the guide: two tones with a clean edge, and the outline"""
        k = self.look(t)
        colour, ink, what = self.carry(k, "colour"), self.carry(k, "ink"), self.carry(k, "what", 0).round().astype(int)
        mats = list(self.spec["materials"].values())
        ratio = np.array([(1, 1, 1.)] + [np.array(m["shade"], float) / np.maximum(m["flat"], 1) for m in mats])[what]
        s = ease(.4, .6, k["shade"])[..., None]
        out = colour * (1 - s + ratio * s)
        z = np.where(k["body"], k["depth"], -1e4)
        top = ndi.maximum_filter(z, 3)
        e = (top - z > 22) & (top > -5e3) | ~k["body"] & ndi.binary_dilation(k["body"])
        e = ndi.gaussian_filter(ndi.binary_dilation(e, iterations=1).astype(np.float32), .7)
        line = np.maximum(e, ink)[..., None]
        out = out * (1 - line) + INK * line
        return Image.fromarray(np.dstack([out, np.maximum(k["body"], e) * 255]).clip(0, 255).round().astype(np.uint8))


def guide(path, out, only=None):
    s = Solid(path)
    os.makedirs(out, exist_ok=True)
    todo = list(only) if only else list(range(s.frames))
    for i in todo:
        s.draw(i / s.frames).save(os.path.join(out, f"{i:02d}.png"))
    return {"out": out, "frames": len(todo), "parts": [p.name for p in s.parts],
            "next": "si ridisegna OGNI fotogramma sopra a questa guida; come riferimento solo il primo piano del volto"}


def _files(folder, frames):
    got = {i: os.path.join(folder, f"{i:02d}.png") for i in range(frames)}
    missing = [i for i, p in got.items() if not os.path.isfile(p)]
    if len(missing) == frames:
        raise ValueError(f"nessun disegno in {folder}: servono 00.png, 01.png ...")
    return {i: p for i, p in got.items() if i not in missing}, missing


def clean(a, floor=12):
    """only the figure: signatures and stray marks of the model go away"""
    l, n = ndi.label(a[..., 3] > floor)
    if n > 1:
        a[..., 3] *= l == 1 + int(np.argmax(ndi.sum(a[..., 3] > floor, l, range(1, n + 1))))
    return a


def shade(path, drawn, out):
    s = Solid(path)
    files, missing = _files(drawn, s.frames)
    os.makedirs(out, exist_ok=True)
    mats, done = s.spec["materials"], {}
    for i, f in files.items():
        a = np.asarray(Image.open(f).convert("RGBA")).astype(np.float32).copy()
        if a.shape[1::-1] != s.size:
            raise ValueError(f"{f}: {a.shape[1]}x{a.shape[0]}, la guida e' {s.size[0]}x{s.size[1]}")
        k = s.look(i / s.frames)
        drawn_ = np.isin(k["ids"], [p.id for p in s.parts if not p.raw])
        gap, at = ndi.distance_transform_edt(~drawn_, return_indices=True)
        dark = k["shade"][tuple(at)]
        tone = np.ones(len(s.parts) + 1)
        for p, q in zip(s.parts, s.spec["parts"]):
            tone[p.id] = q.get("tone", 1)
        tone = tone[k["ids"][tuple(at)]][..., None]
        c, light = a[..., :3], a[..., :3].max(2)
        free = (a[..., 3] > 127) & (gap < 14) & ~np.isin(k["ids"], [p.id for p in s.parts if p.raw])
        new, used = c.copy(), 0
        folds, cloth = s.carry(k, "ink"), s.carry(k, "what", 0).round().astype(int)
        for n, m in enumerate(mats.values(), 1):
            flat, low = np.array(m["flat"], float), np.array(m["shade"], float)
            floor = low.max() * .92
            own = free & (belongs(c, m) < 1) & (light > low.max() * .72)
            own = ndi.binary_opening(own) | own & (ndi.uniform_filter(own.astype(np.float32), 5) > .5)
            if own.sum() < 60:
                continue
            used += int(own.sum())
            zone = ndi.binary_dilation(own, iterations=2) & free & ((belongs(c, m, 24) < 1.3) | (light < 60))
            line = np.clip((floor - light) / (floor * .8), 0, 1)
            if m.get("folds", False):                                                    # folds that change in every drawing: those of the solid instead
                deep = (ndi.distance_transform_edt(cloth == n) > 9) & (own | (light < 75))
                other = free & ~own & (light > 90)
                deep &= ndi.distance_transform_edt(~other) > 6 if other.any() else True
                w = ndi.gaussian_filter(deep.astype(np.float32), 1.)
                line, zone = line * (1 - w) + folds * w, zone | deep
            fill = (flat * (1 - dark[..., None]) + low * dark[..., None]) * tone
            w = ndi.gaussian_filter(zone.astype(np.float32), .5)[..., None]
            new = new * (1 - w) + (fill * (1 - line[..., None]) + INK * line[..., None]) * w
        a[..., :3] = new
        Image.fromarray(clean(a).clip(0, 255).round().astype(np.uint8)).save(os.path.join(out, f"{i:02d}.png"))
        done[i] = round(used / max(int(free.sum()), 1), 3)
    return {"out": out, "frames": len(done), "missing": missing, "covered": round(float(np.mean(list(done.values()))), 3),
            "ok": not missing and min(done.values()) > .35, "weak": [i for i, v in done.items() if v <= .35]}


def face(path, drawn, out, alive=1.):
    """the approved face on every frame. alive 0 = a mask that only follows the head"""
    s = Solid(path)
    spec = s.spec.get("face")
    if not spec or "head" not in s.bones:
        raise ValueError("servono face (image, region) e l'osso head nella scheda")
    w, h = s.size
    src = np.asarray(Image.open(os.path.join(s.folder, spec["image"])).convert("RGB").resize((w, h), 1)).astype(np.float32)
    region = ndi.gaussian_filter(polygon(spec["region"], (w, h)).astype(np.float32), 2.2)
    x0, y0 = np.mean(spec["region"], 0)
    wide, tall = np.ptp(spec["region"], axis=0) / 2
    files, missing = _files(drawn, s.frames)
    os.makedirs(out, exist_ok=True)
    skin = s.spec["materials"].get("skin")
    if skin:
        own = (belongs(src, skin, 26) < 1.4) & (region > .5) & (src.max(2) > 120)
        if own.sum() > 200:
            k = ndi.gaussian_filter(own.astype(np.float32), .8)[..., None]
            src = src * (1 - k) + np.clip(src / np.median(src[own], 0), 0, 1.12) * np.array(skin["flat"], float) * k
    Y, X = np.mgrid[:h, :w].astype(np.float32)
    z0 = float(max(p.points[:, 2].max() for p in s.parts if any(b == "head" for b, _ in p.weights))) * .7 if any(b == "head" for p in s.parts for b, _ in p.weights) else 40.
    for i, f in files.items():
        a, t = np.asarray(Image.open(f).convert("RGBA")).astype(np.float32).copy(), 2 * np.pi * i / s.frames
        B, lift = s.pose(i / s.frames)
        r, at, to = B["head"]
        p = np.array([(x0, y0, z0), (x0 + 60, y0, z0), (x0, y0 + 60, z0)], float) * (1, 1, -1 if s.view == "back" else 1)
        p = s.screen((p - at) @ r.T + to + (0, lift, 0))[:, :2]
        inv = np.linalg.inv(np.array([(p[1] - p[0]) / 60, (p[2] - p[0]) / 60]).T)
        u = inv[0, 0] * (X - p[0, 0]) + inv[0, 1] * (Y - p[0, 1])
        v = inv[1, 0] * (X - p[0, 0]) + inv[1, 1] * (Y - p[0, 1])
        mask = ndi.map_coordinates(region, [v + y0, u + x0], order=1)[..., None]
        deep = np.clip(1 - (u / (wide * 1.15)) ** 2, 0, 1) * np.clip(1 - (v / (tall * 1.15)) ** 2, 0, 1) * alive
        yaw, nod = .07 * wide * np.cos(t - .5), .022 * tall * np.sin(2 * t - .6)
        uu, vv = u - yaw * deep, v - nod * deep
        for ex, ey in spec.get("eyes", []):
            ex, ey = ex - x0, ey - y0
            lid = np.exp(-((uu - ex) / (.33 * wide)) ** 2 - ((vv - ey) / (.14 * tall)) ** 2)
            vv = vv + (vv - ey - .06 * tall) * (.10 * np.cos(2 * t - .9) + .02) * lid * alive
            uu = uu + .42 * yaw * alive * np.exp(-((uu - ex) / (.16 * wide)) ** 2 - ((vv - ey) / (.1 * tall)) ** 2)       # the eyes stay on the way
        q = [vv + y0, uu + x0]
        new = np.dstack([ndi.map_coordinates(src[..., c], q, order=3, mode="nearest") for c in range(3)]).clip(0, 255)
        a[..., :3] = a[..., :3] * (1 - mask) + new * mask
        Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(os.path.join(out, f"{i:02d}.png"))
    return {"out": out, "frames": len(files), "missing": missing, "ok": not missing}


def steady(folder, frames=24):
    """how much light jumps between neighbours, against how much the figure moves: drawings with their own shadows stay above, shadows of the solid below"""
    files, missing = _files(folder, frames)
    a = [np.asarray(Image.open(files[i]).convert("RGBA")).astype(np.float32) for i in sorted(files)]
    if len(a) < 3:
        raise ValueError("servono almeno tre fotogrammi")
    tone = []
    for p, q in zip(a, a[1:] + a[:1]):
        both = (p[..., 3] > 200) & (q[..., 3] > 200)
        d = ndi.gaussian_filter(p[..., :3].max(2), 6) - ndi.gaussian_filter(q[..., :3].max(2), 6)
        tone.append(float(np.abs(d[both]).mean()) if both.any() else 0.)
    return {"jump": round(float(np.mean(tone)), 2), "worst": round(max(tone), 2), "at": int(np.argmax(tone)), "missing": missing}
