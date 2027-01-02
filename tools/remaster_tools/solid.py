"""The body in real 3D under the drawing. Every part of the approved drawing becomes a closed solid, walks on real bones, and gives three things that
separate drawings of the same walk never have: where every part is, the same shadow from one frame to the next, the same face.

  guide   one picture per frame: flat colours, two tones, ink. It is never shown: the redraw model draws EVERY frame over it
  shade   the drawings of the model, with the shadows of the solid: lines and shapes stay drawn, light flows
  face    the approved face carried on the solid head: it turns, the eyes stay on the way

spec.json (pixels of the drawings, all on the same canvas):
  size [w, h]  floor  y of the soles   view "front" | "back" | "side" (walks to the right)   frames 24
  materials {"skin": {"flat": [r,g,b], "shade": [r,g,b]}, ...}; "folds": true, the lines inside come from the solid; "paint": true, all of it does
            (a letter on a shirt: the model writes it differently every time, and in a mirrored view it would be back to front)
  parts     [{"name", "image", "chain": [["chest"], ["pelvis", y, blend]], "z": 0, "thick": .9, "tone": 1, "inside": true, "clip": [[x,y], ...],
             "hem": {"from": y, "to": y, "share": .35}}]
            chain: the bones from top to bottom; each one after the first starts at y and takes over in `blend` pixels
            only: names of the materials that part has. Without it a white shoe takes the grey of a letter, a hand the brown of the belt
            inside: keep the ink lines inside the shape (folds); tone: .86 for the far arm and leg; clip: only what is inside the polygon,
            or inside any of a list of polygons; without: polygons to take away (the arms, from a drawing of the whole figure)
            caps: [[x, y, r]] round ends to add, such as a shoulder cut straight; z: forward (+) or back (-), the thigh goes behind the skirt with -20
            raw: true keeps the picture as it is (a face); the others are painted with the flat colour of the nearest material
  bones     {"pelvis": [x, y], "chest": ..., "head": ..., "thigh_l", "shin_l", "foot_l", "upper_l", "fore_l", and the same with _r}
            _l is on the left of the picture; from the side _l is the near one. Bones that are missing are not used
            back: depth behind against depth in front (.8; .3 for a raw head, or its ears come out twice)
            soft: [{"at": [x, y], "size": [rx, ry], "most": 10, "late": .12}]: a belly, a bust that comes after the step
  motion    the motion of `gfx walk` (references/passo.example.json, or its path): the same walk, limb by limb. Without it, the walk of `move`
  drawn     {"thigh_l": degrees, ...}: side only, how the limb is bent in the drawing (0 = straight down, positive = forward)
  move      changes to the walk: {"hips": 9, "chest": 9, "step": 25, "knee": 40, "arms": 18, "track": 15, "pass": 20, "sway": 15}
  merge     [{"bone": "upper_l", "radius": 50}]: a bare shoulder is one body with the chest. Around that joint no line and no shade between the parts;
            the outline of the figure stays. The chest must go on under the arm as far as the shoulder, or the arm looks like a prosthesis stuck on
  still     true: the figure stands, both feet on the floor. With "frames": 1 the same steps make the pose it stops in
  hold      {"l": [x, y], "r": [x, y]}: the hand stays there on the hip and the elbow follows
  far       {"thigh_r": [x, y, z], "upper_r": [x, y, z]}: side only, where the far limbs are hung
  out       {"upper_l": 15, "upper_r": -9}: side only, degrees the arm opens away from the body: it starts at the shoulder and still passes over the hip
  face      {"image", "region": [[x,y], ...], "eyes": [[x,y], ...]}; "look": the `head` of a view of `gfx walk`: eyes that jump and lids that drop

`from_walk` writes this file from the one of `gfx walk`: same drawings, same motion."""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from . import walk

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
        many = lambda c: c if isinstance(c[0][0], (list, tuple)) else [c]  # noqa: E731
        if p.get("clip"):
            inside &= np.any([polygon(c, (w, h)) > .5 for c in many(p["clip"])], axis=0)
        for c in many(p["without"]) if p.get("without") else []:
            inside &= polygon(c, (w, h)) < .5
        solid_ = inside.copy()
        for x, y, r in p.get("caps", []):
            inside |= (X - x) ** 2 + (Y - y) ** 2 < r * r
        inside = ndi.gaussian_filter(inside.astype(np.float32), 2) > .5
        if not inside.any():
            raise ValueError(f"{p['name']}: il disegno e' vuoto dentro alla sua zona")
        self.name, self.id, self.raw = p["name"], ident, bool(p.get("raw"))
        rgb, tone = a[..., :3], p.get("tone", 1)
        mats = {k: m for k, m in spec["materials"].items() if k in p.get("only", spec["materials"])}
        if not mats:
            raise ValueError(f"{p['name']}: only non nomina nessun materiale della scheda")
        self.colour, what, self.ink = flatten(rgb, solid_, mats, p.get("inside", True))
        self.kind = np.array([0] + [1 + list(spec["materials"]).index(k) for k in mats])[what]
        self.what = self.kind
        if self.raw:                                                                      # its colours are matched, its light stays the drawn one
            self.kind = self.kind * (np.min([belongs(rgb, m) for m in mats.values()], axis=0) < 1)          # lenses, lips, a cap: not listed, not touched
            self.colour, self.what, self.ink = rgb, np.zeros((h, w), int), np.zeros((h, w), np.float32)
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
        behind = front * (1, 1, -p.get("back", .3 if self.raw else .8))                 # behind a face there is no second ear to show
        self.points, self.normals = np.r_[front, behind], np.r_[m, m * (1, 1, -1)]
        self.faces, self.uv = np.r_[f, f + len(front)], np.r_[front[:, :2], front[:, :2]]
        self.edge = np.r_[pick(edge), pick(edge)]
        self.soft = []
        for q in p.get("soft", []):
            k = np.exp(-((front[:, 0] - q["at"][0]) / q["size"][0]) ** 2 - ((front[:, 1] - q["at"][1]) / q["size"][1]) ** 2)
            self.soft.append((np.r_[k, k * 0], q.get("most", 8), q.get("late", .12)))
        self.weights = weights(p, front[:, 0], front[:, 1])
        unknown = [b for b, _ in self.weights if b not in spec["bones"]]
        if unknown:
            raise ValueError(f"{p['name']}: ossa senza posizione in bones: {', '.join(unknown)}")
        self.weights = [(b, np.r_[k, k]) for b, k in self.weights]

    def move(self, pose, lift, t=0.):
        v, m = np.zeros_like(self.points), np.zeros_like(self.points)
        for b, k in self.weights:
            r, at, to = pose[b]
            v += k[:, None] * ((self.points - at) @ r.T + to)
            m += k[:, None] * (self.normals @ r.T)
        v[:, 1] += lift
        for k, most, late in () if t is None else self.soft:                                                  # two steps in a cycle: it falls late and comes back
            v[:, 1] += k * most * np.cos(4 * np.pi * (t - late))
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
    h, s, v = hue(rgb)
    ref = [hue(np.array(m[k], float)) for k in ("flat", "shade")]
    d = np.min([np.abs((h - r[0] + 180) % 360 - 180) for r in ref], axis=0)
    dark = np.maximum(.8 * min(r[2] for r in ref) - v, v - 1.12 * max(r[2] for r in ref)).clip(0) / 60      # two blues are told apart by their light
    base = ref[0][1]
    return np.maximum.reduce([d / wide, dark, np.abs(s - np.clip(s, min(r[1] for r in ref) - .06, max(r[1] for r in ref) + .06)) / .22]) if base > .15 else np.maximum(
        np.abs(s - base) / .15, np.maximum(ref[1][2] - v - 12, v - ref[0][2] - 12).clip(0) / 40)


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
        mo = s.get("motion")
        if isinstance(mo, str):
            with open(os.path.join(self.folder, mo), encoding="utf-8") as f:
                mo = json.load(f)
        self.walk = walk.Motion(mo) if mo else None
        self.still = bool(s.get("still"))
        self.m = {**MOVE[self.view], **s.get("move", {})}
        if self.still:
            self.m.update(dict.fromkeys(("hips", "chest", "step", "knee", "arms", "pass", "sway", "tilt"), 0))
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
        if self.walk:
            return self._bend_walk(t)
        m, o, f, side, B = self.m, self.bones, 2 * np.pi * t, self.view == "side", {}
        at = lambda b, p: B[b][0] @ (p - B[b][1]) + B[b][2]  # noqa: E731
        up = np.sin(f)
        B["pelvis"] = (turn(0, m["hips"] * np.cos(f), m["tilt"] * up), o["pelvis"], o["pelvis"] + (-m["sway"] * up, 0, 0))
        lean = (-1.2 + 1.4 * np.sin(2 * f - .6)) if side else -.76 * m["tilt"] * np.sin(f - .2)
        B["chest"] = (turn(0 if side else 1.5 * np.cos(2 * f), -m["chest"] * np.cos(f - .25), lean), o["chest"], at("pelvis", o["chest"]))
        if "head" in o:
            B["head"] = (turn(0 if side else 1.2 * np.cos(2 * f - .5), -3 * np.cos(f - .45), 1.6 * np.sin(f - .5) if not side else 1.3 * np.sin(2 * f - 1.1)), o["head"], at("chest", o["head"]))
        far, aside = self.spec.get("far", {}) if side else {}, self._aside()
        for k, q in (("l", 1), ("r", -1)):
            h = (f if k == "l" else f + np.pi) % (2 * np.pi)
            U, F = f"upper_{k}", f"fore_{k}"
            if U in o:
                shoulder = np.array(far.get(U, o[U]), float)
                hold = self.spec.get("hold", {}).get(k)
                if side:
                    B[U] = (turn(0, 0, -m["arms"] * np.cos(h + np.pi - .12)) @ aside[k], o[U], at("chest", shoulder))
                else:
                    B[U] = (B["chest"][0] @ turn(0 if hold else m["arms"] * np.cos(h + np.pi), q * 2 * np.cos(f - .7), q * 1.5 * np.sin(2 * f - .6)), o[U], at("chest", shoulder))
                if F in o:
                    elbow = at(U, o[F])
                    if hold:
                        w0 = np.array([*hold, 35.][:3], float)
                        B[F] = (carry(w0 - o[F], .35 * at("chest", w0) + .65 * at("pelvis", w0) - elbow), o[F], elbow)
                    elif side:
                        B[F] = (turn(0, 0, -(1.06 * m["arms"] * np.cos(h + np.pi - .45) + 4)) @ aside[k], o[F], elbow)
                    else:
                        B[F] = (B["chest"][0] @ turn(1.2 * m["arms"] * np.cos(h + np.pi - .35) + .4 * m["arms"]), o[F], elbow)
            if k not in self.legs:
                continue
            T, S_, G = f"thigh_{k}", f"shin_{k}", f"foot_{k}"
            th = 0 if self.still else m["step"] * np.cos(h) + 3
            kn = 0 if self.still else 6 + m["knee"] * np.exp(-((h - 1.42 * np.pi) / .78) ** 2) + 7 * np.exp(-((h - .25 * np.pi) / .5) ** 2)
            toe = 0 if self.still else np.interp(h, [0, .35, 2.2, 3.3, 4.6, 5.6, 2 * np.pi], [9, 0, 0, -34, -38, 2, 9])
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

    def _aside(self):
        return {k: turn(self.spec.get("out", {}).get(f"upper_{k}", 0)) for k in "lr"}

    def _bend_walk(self, t):
        """the motion of `gfx walk` on these bones: angles from straight down, positive forward"""
        m, o, side, B, s = self.walk, self.bones, self.view == "side", {}, self.spec
        at = lambda b, p: B[b][0] @ (p - B[b][1]) + B[b][2]  # noqa: E731
        u, far, drawn, aside = s.get("height", self.size[1]) / walk.REF, s.get("far", {}) if side else {}, s.get("drawn", {}), self._aside()
        go = 0 if self.still else 1
        pitch, (roll, tip) = [m.lean["pelvis"], m.lean["chest"], m.lean["head"]] if self.still else m.spine(t), np.array(m.tilts(t)) * go
        cam = np.radians(s.get("angle", 90))
        lean = [pitch[0] * np.sin(cam) + tip * np.cos(cam), pitch[1] * np.sin(cam) + roll * np.cos(cam), pitch[2] * np.sin(cam)] if side else [tip, roll, .45 * roll]
        sway = 0 if side else -go * m.tilt["sway"] * u * np.cos(walk.TAU * (t - .35))
        B["pelvis"] = (turn(0, go * m.pelvis(t), lean[0]), o["pelvis"], o["pelvis"] + (sway, 0, 0))
        B["chest"] = (turn(0 if side else pitch[1] - m.lean["chest"], -go * m.shoulders(t), lean[1]), o["chest"], at("pelvis", o["chest"]))
        if "head" in o:
            yaw = 0 if self.still else m.glance(t)[1] if s.get("face", {}).get("look") or s.get("look") else -.15 * m.shoulders(t)
            B["head"] = (turn(0, yaw, lean[2]), o["head"], at("chest", o["head"]))
        for k, q, ph in (("l", 1, t), ("r", -1, t + .5)):
            U, F, T, S_, G = (f"{b}_{k}" for b in ("upper", "fore", "thigh", "shin", "foot"))
            if U in o:
                a = (m.arm["upper"][0], .5 * m.arm["fore"][0]) if self.still else m.arm_angles(ph)
                hold = s.get("hold", {}).get(k)
                shoulder = at("chest", np.array(far.get(U, o[U]), float))
                B[U] = (turn(0, 0, -(a[0] - drawn.get(U, 0))) @ aside[k] if side else B["chest"][0] if hold else turn(a[0]), o[U], shoulder)
                if F in o:
                    elbow = at(U, o[F])
                    if hold:
                        w0 = np.array([*hold, 35.][:3], float)
                        B[F] = (carry(w0 - o[F], .35 * at("chest", w0) + .65 * at("pelvis", w0) - elbow), o[F], elbow)
                    else:
                        B[F] = (turn(0, 0, -(a[1] - drawn.get(F, 0))) @ aside[k] if side else turn(a[1]), o[F], elbow)
            if k not in self.legs:
                continue
            th, sh, toe = (0, 0, 0) if self.still else m.leg(ph)
            hip = at("pelvis", np.array(far.get(T, o[T]), float))
            if side:
                R = [turn(0, 0, -(th - drawn.get(T, 0))), turn(0, 0, -(sh - drawn.get(S_, 0))), turn(0, 0, -(toe - drawn.get(G, 0)))]
            else:
                goal = self.axis - q * s.get("track", 27 * u) - q * go * self.m["pass"] * np.exp(-((ph % 1 - .71) / .2) ** 4)
                rz = -np.degrees(np.arctan2(goal - hip[0] - (o[G][0] - o[T][0]), o[G][1] - o[T][1]))
                R = [turn(th, 0, rz), turn(sh, 0, rz), turn(toe, 0, rz * .3)]
            B[T] = (R[0], o[T], hip)
            B[S_] = (R[1], o[S_], at(T, o[S_]))
            B[G] = (R[2], o[G], at(S_, o[G]))
        low = [at(f"foot_{k}", p)[1] for k in self.legs for p in self._soles[k]]
        if self.view == "back":
            flip = np.diag((1., 1., -1.))
            B = {k: (flip @ r @ flip, a * (1, 1, -1), b * (1, 1, -1)) for k, (r, a, b) in B.items()}
        return B, (s["floor"] - max(low)) if low else 0.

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
        lean = 0 if self.view == "side" else self.spec.get("down", .17 if self.walk else .10)          # the camera looks slightly down
        return np.c_[self.axis + (v[:, 0] - self.axis) * k, mid + (v[:, 1] - mid) * k + v[:, 2] * lean, v[:, 2]]

    def look(self, t):
        """everything a frame needs: which part, where on its drawing, how much in the shade (0..1, soft)"""
        w, h = self.size
        Y_, X_ = np.mgrid[:h, :w].astype(np.float32)
        B, lift = self.pose(t)
        depth, data, ids = np.full((h, w), FAR, np.float32), np.zeros((h, w, 9), np.float32), np.zeros((h, w), int)
        ex = np.cross((0, 1., 0), LIGHT)
        ex /= np.linalg.norm(ex)
        ey, n = np.cross(LIGHT, ex), int(max(w, h) * .8)
        lamp, ld, li = np.full((n, n), FAR, np.float32), np.zeros((n, n, 1), np.float32), np.zeros((n, n), int)
        moved, mid = [], np.array((self.axis, h * .55, 0))
        for p in self.parts:
            v, m = p.move(B, lift, None if self.still else t)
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
        own = ndi.map_coordinates(li, [data[..., 6], data[..., 5]], order=0, mode="nearest") == ids
        cast = np.where(own & (lit > .12), 0, cast)                                        # a round part does not shade itself on its lit side: it came out in steps
        shade = np.zeros((h, w), np.float32)
        for p in self.parts:
            M = ids == p.id
            if not M.any():
                continue
            g = np.maximum(ndi.gaussian_filter(M.astype(np.float32), 3.5), 1e-3)
            soft = lambda a: ndi.gaussian_filter(np.where(M, a, 0).astype(np.float32), 3.5) / g  # noqa: B023,E731
            tone, core = 1 - ease(.27, .53, soft(lit)) * (1 - ease(.15, .85, soft(cast))), ndi.binary_erosion(M, iterations=5)
            if core.any():                                                                 # the rim of a solid made of small faces is notched: it takes the shade just inside
                tone = ndi.gaussian_filter(tone[tuple(ndi.distance_transform_edt(~core, return_distances=False, return_indices=True))], 1.5)
            shade = np.where(M, tone, shade)
        joints = self._joints(B, lift)
        for x, y, near in joints:
            shade = shade * (1 - ease(1.32 * near, .72 * near, np.hypot(X_ - x, Y_ - y)))
        return {"joints": joints, "body": body, "ids": ids, "uv": data[..., :2], "depth": depth, "shade": shade, "pose": B, "lift": lift}

    def _joints(self, B, lift):
        return [(*self.screen((B[q["bone"]][2] + (0, lift, 0))[None])[0, :2], q.get("radius", 50)) for q in self.spec.get("merge", []) if q["bone"] in B]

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

    def _gaze(self, t):
        """the eyes of a face without pupils are drawn at every frame (`face.look`)"""
        eyes = self.spec.get("face", {}).get("look")
        if not (eyes and self.walk):
            return
        for p in self.parts:
            if p.raw:
                p.plain = getattr(p, "plain", p.colour)
                gaze, _, lid = self.walk.glance(t)
                p.colour = walk.look(np.dstack([p.plain, np.ones(p.plain.shape[:2])]).astype(np.float32), {k: v for k, v in eyes.items() if k in ("eyes", "skin")}, (gaze, 0, lid))[..., :3]

    def draw(self, t):
        """the guide: two tones with a clean edge, and the outline"""
        k = self.look(t)
        self._gaze(t)
        colour, ink, what = self.carry(k, "colour"), self.carry(k, "ink"), self.carry(k, "what", 0).round().astype(int)
        mats = list(self.spec["materials"].values())
        ratio = np.array([(1, 1, 1.)] + [np.array(m["shade"], float) / np.maximum(m["flat"], 1) for m in mats])[what]
        s = ease(.4, .6, k["shade"])[..., None]
        out = colour * (1 - s + ratio * s)
        z = np.where(k["body"], k["depth"], -1e4)
        top = ndi.maximum_filter(z, 3)
        e = (top - z > 22) & (top > -5e3) | ~k["body"] & ndi.binary_dilation(k["body"])
        inner = ndi.distance_transform_edt(k["body"]) > 4
        Y, X = np.mgrid[:self.size[1], :self.size[0]]
        for x, y, near in k["joints"]:
            e &= ~(inner & (np.hypot(X - x, Y - y) < near))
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
            "next": "si guarda ingrandita, poi gfx solid job: si ridisegna OGNI fotogramma"}


GROUNDS = {"white": (255, 255, 255), "pale green": (150, 215, 150), "pale pink": (240, 170, 205), "pale blue": (165, 205, 240)}
ASK = ("Hand-drawn key animation frame from a high-end 2D animated film: redraw the figure of image 1 over the 3D guide, keeping exactly the same pose, the same "
       "position and size of head, hands, hips, knees and feet. {face}{who}. Confident black ink lines of varying thickness, natural anatomy and hands, real folds in "
       "the clothes, clean flat cel shading in two tones without hatching. Remove every computer graphics look. Plain flat {ground} background.")
FACE = "Image 2 is only a close-up of the face, for identity and style, not for the pose. "


def _ground(materials):
    """white, unless the character wears white: then the first tint far from everything"""
    far = lambda c: min(np.abs(np.array(m[k], float) - c).max() for m in materials.values() for k in ("flat", "shade"))  # noqa: E731
    return max(GROUNDS, key=lambda n: min(far(np.array(GROUNDS[n], float)), 60) + (5 if n == "white" else 0))


def job(path, guides, out, who, portrait=None, character=None, height=1056, notes=None):
    """the work for `gfx redraw`: every frame over its guide. notes {frame: words added to the request}, for what is hidden in some frames only"""
    s = Solid(path)
    files, missing = _files(guides, s.frames)
    if missing:
        raise ValueError(f"mancano le guide dei fotogrammi {missing}: gfx solid guide")
    here = os.path.dirname(os.path.abspath(out))
    os.makedirs(os.path.join(here, "in"), exist_ok=True)
    ims = {i: Image.open(f).convert("RGBA") for i, f in files.items()}
    box = np.array([im.getbbox() for im in ims.values()])
    x0, y0, x1, y1 = box[:, 0].min(), box[:, 1].min(), box[:, 2].max(), box[:, 3].max()
    pad = .03 * (y1 - y0)
    y0, y1 = y0 - pad, y1 + pad
    wide = max((x1 - x0 + 2 * pad) / (y1 - y0) * height, 256)                             # one frame for all: nothing moves from a frame to the next
    wide = int(np.ceil(wide / 16) * 16)
    half = wide / height * (y1 - y0) / 2
    mid = (x0 + x1) / 2
    box = [float(mid - half), float(y0), float(mid + half), float(y1)]
    ground = _ground(s.spec["materials"])
    images = []
    for i, im in ims.items():
        a = np.asarray(im).astype(np.float32)
        a[..., :3] = a[..., :3] * (a[..., 3:] / 255) + np.array(GROUNDS[ground]) * (1 - a[..., 3:] / 255)
        c = Image.new("RGB", im.size, GROUNDS[ground])
        c.paste(Image.fromarray(a[..., :3].clip(0, 255).astype(np.uint8)))
        big = Image.new("RGB", (im.width + 800, im.height + 800), GROUNDS[ground])
        big.paste(c, (400, 400))
        big.resize((wide, height), 1, box=tuple(v + 400 for v in box)).save(os.path.join(here, "in", f"{i:02d}.png"))
        more = (notes or {}).get(i, (notes or {}).get(str(i)))
        ask = ASK.format(face=FACE if portrait else "", who=who.strip().rstrip("."), ground=ground)
        row = {"prompt": ask + (" " + more if more else ""), "size": [wide, height], "seed": 7, "steps": 4, "out": f"raw/{i:02d}.png",
               "refs": [f"in/{i:02d}.png"] + ([os.path.relpath(portrait, here)] if portrait else []), "character": os.path.relpath(character, here) if character else None}
        if character and not portrait:
            row["face_hidden"] = True
        images.append(row)
    order = [i for k in (0, 1) for i in range(k, len(images), 2)]                         # half of the walk first: it can be judged earlier
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"images": [images[i] for i in order], "box": box, "ground": ground}, f, indent=1, ensure_ascii=False)
    return {"out": out, "images": len(images), "size": [wide, height], "ground": ground, "next": "gfx redraw <job> --resume, poi gfx solid bring"}


def bring(path, work, out):
    """the drawings of the model back on the canvas of the guide: no background, the colours of the game"""
    s = Solid(path)
    with open(work, encoding="utf-8") as f:
        w = json.load(f)
    files, missing = _files(os.path.join(os.path.dirname(os.path.abspath(work)), "raw"), s.frames)
    os.makedirs(out, exist_ok=True)
    x0, y0, x1, y1 = w["box"]
    ground, mats, weak = np.array(GROUNDS[w["ground"]], float), list(s.spec["materials"].values()), {}
    Y, X = np.mgrid[:s.size[1], :s.size[0]].astype(np.float32)
    for i, f in files.items():
        a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
        q = [(Y + .5 - y0) / (y1 - y0) * a.shape[0] - .5, (X + .5 - x0) / (x1 - x0) * a.shape[1] - .5]
        edge = np.median(np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)]), 0)     # the background it really used
        c = np.dstack([ndi.map_coordinates(a[..., k], q, order=3, mode="constant", cval=float(edge[k])) for k in range(3)]).clip(0, 255)
        k = s.look(i / s.frames)
        far = np.abs(c - edge).max(2)
        sure = ndi.binary_erosion(k["body"], iterations=5)
        tinted = w["ground"] != "white"                                                    # a tint that nobody wears is background wherever it is
        empty = (far < 26) & ~sure | tinted & (far < 10)
        l, n = ndi.label(empty)
        if n:
            touch = np.unique(np.r_[l[0], l[-1], l[:, 0], l[:, -1]])
            hole = tinted | (ndi.mean(~k["body"], l, range(1, n + 1)) > .5)                           # a gap between arm and body is empty, a white shirt is not
            keep = np.isin(l, touch[touch > 0]) | np.r_[False, hole & (ndi.sum(empty, l, range(1, n + 1)) > 12)][l]
        else:
            keep = empty
        rim = ndi.binary_dilation(keep, iterations=2)
        alpha = np.where(rim, np.clip((far - 8) / 90, 0, 1), 1)
        c = np.where(rim[..., None] & (alpha[..., None] > .05), (c - edge * (1 - alpha[..., None])) / np.maximum(alpha[..., None], .05), c).clip(0, 255)
        what, tone = s.carry(k, "kind", 0).round().astype(int), {}
        light = c.max(2)
        for n, m in enumerate(mats, 1):
            zone = ndi.binary_erosion(what == n, iterations=2) & (alpha > .9) & (light > 60)
            if zone.sum() < 80:
                continue
            h, e = np.histogram(light[zone], 32)                                           # the flat tone: the widest one, never the shade of the ink
            h = ndi.gaussian_filter1d(h.astype(float), 1.2)
            top = np.nonzero(h > .45 * h.max())[0].max()
            tone[n] = np.median(c[zone & (np.abs(light - e[top]) < 10)], 0) if (zone & (np.abs(light - e[top]) < 10)).any() else np.median(c[zone], 0)
        cost, fix = np.full(what.shape, 9., np.float32), np.ones((*what.shape, 3), np.float32)
        for n, t in tone.items():
            away = ndi.distance_transform_edt(what != n)                                   # an arm drawn a little aside uncovers the shirt: near counts more, far still counts
            d = belongs(c, {"flat": t, "shade": t * .7}, 20) + np.clip(away / 40, 0, 1) * .6
            pick = (away < 45) & (d < cost)
            cost[pick], fix[pick] = d[pick], np.array(mats[n - 1]["flat"], float) / np.maximum(t, 20)
        fix = np.where((cost < 1.6)[..., None], fix, 1)
        fix = ndi.gaussian_filter(fix, (.8, .8, 0))
        o = np.dstack([c * fix, alpha * 255]).clip(0, 255)
        Image.fromarray(clean(o).round().astype(np.uint8)).save(os.path.join(out, f"{i:02d}.png"))
        got = np.asarray(o[..., 3] > 128)
        over = (got & k["body"]).sum() / max((got | k["body"]).sum(), 1)
        if over < .8:
            weak[i] = round(float(over), 2)
    return {"out": out, "frames": len(files), "missing": missing, "off_the_guide": weak, "ok": not missing and not weak}


def finish(path, work, out):
    """bring, shade and, when the body has a face with a region, face"""
    s = Solid(path)
    steps = [bring(path, work, os.path.join(out, "1-tela")), shade(path, os.path.join(out, "1-tela"), os.path.join(out, "2-ombre"))]
    last = "2-ombre"
    if s.spec.get("face", {}).get("region"):
        steps.append(face(path, os.path.join(out, last), os.path.join(out, "3-volto")))
        last = "3-volto"
    jump = [steady(os.path.join(out, n), s.frames)["jump"] for n in ("1-tela", last)] if len(_files(os.path.join(out, last), s.frames)[0]) > 2 else None
    return {"out": os.path.join(out, last), "ok": all(x["ok"] for x in steps), "off_the_guide": steps[0]["off_the_guide"], "weak": steps[1]["weak"],
            "missing": steps[0]["missing"], "jump": jump}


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
        far = np.stack([ndi.distance_transform_edt(cloth != n) if (cloth == n).any() else np.full(cloth.shape, 1e6) for n in range(1, len(mats) + 1)])
        cost = np.stack([belongs(c, m) for m in mats.values()]) + np.clip(far / 40, 0, 1) * .6 + (far > 45) * 9
        mine = cost.argmin(0) + 1                                                          # one pixel, one material: the one of its colour that the solid has there
        for n, m in enumerate(mats.values(), 1):
            flat, low = np.array(m["flat"], float), np.array(m["shade"], float)
            floor = low.max() * .92
            own = free & (mine == n) & (belongs(c, m) < 1) & (light > low.max() * .72)
            own = ndi.binary_opening(own) | own & (ndi.uniform_filter(own.astype(np.float32), 5) > .5)
            if own.sum() < 60:
                continue
            used += int(own.sum())
            zone = ndi.binary_dilation(own, iterations=2) & free & ((belongs(c, m, 24) < 1.3) & (mine == n) | (light < 60))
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
        for n, m in enumerate(mats.values(), 1):                                          # a letter, a badge: always from the solid, colour and ink
            if m.get("paint"):
                own = ndi.binary_dilation((cloth == n) & drawn_, iterations=5) & free & (gap == 0)
                line = folds[..., None]
                w = ndi.gaussian_filter(own.astype(np.float32), .6)[..., None]
                seen = s.carry(k, "colour") * (1 - dark[..., None] * (1 - np.array(m["shade"], float) / np.maximum(m["flat"], 1)))
                new = new * (1 - w) + (seen * (1 - line) + INK * line) * w
        a[..., :3] = new
        Image.fromarray(clean(a).clip(0, 255).round().astype(np.uint8)).save(os.path.join(out, f"{i:02d}.png"))
        done[i] = round(used / max(int(free.sum()), 1), 3)
    return {"out": out, "frames": len(done), "missing": missing, "covered": round(float(np.mean(list(done.values()))), 3),
            "ok": not missing and min(done.values()) > .35, "weak": [i for i, v in done.items() if v <= .35]}


def face(path, drawn, out, alive=1.):
    """the approved face on every frame. alive 0 = a mask that only follows the head"""
    s = Solid(path)
    spec = s.spec.get("face")
    if not spec or "head" not in s.bones or len(spec.get("region", [])) < 3:
        raise ValueError("servono face (image e region, almeno tre punti) e l'osso head nella scheda")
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
    eyes = spec.get("look")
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
        now = src
        if eyes and s.walk:
            gaze, _, lid = s.walk.glance(i / s.frames)
            now = walk.look(np.dstack([src, np.ones(src.shape[:2])]).astype(np.float32), {k: v for k, v in eyes.items() if k in ("eyes", "skin")}, (gaze, 0, lid))[..., :3]
        new = np.dstack([ndi.map_coordinates(now[..., c], q, order=3, mode="nearest") for c in range(3)]).clip(0, 255)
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


SIDES = (("l", "left"), ("r", "right"))


def palette(images, least=.004):
    """a first list of materials: the flat colours of the drawings, each with its own shade when the drawing has one"""
    px = []
    for f in images:
        a = np.asarray(Image.open(f).convert("RGBA")).astype(float)
        px.append(a[(a[..., 3] > 250) & (a[..., :3].max(2) > 45)][:, :3])
    px = np.concatenate(px)
    q = np.asarray(Image.fromarray(px[None].astype(np.uint8)).quantize(48, 0).convert("RGB"))[0].astype(float)
    tones, n = np.unique(q, axis=0, return_counts=True)
    out, order = [], np.argsort(-n)
    for i in order:
        if n[i] < least * len(px):
            break
        c = tones[i]
        for m in out:
            same = {"flat": m["flat"], "shade": m["shade"] or (np.array(m["flat"]) * .5).tolist()}
            if belongs(c[None], same, 18)[0] < 1:
                if m["shade"] is None and .55 * max(m["flat"]) < c.max() < .88 * max(m["flat"]):
                    m["shade"] = c.round().tolist()
                break
        else:
            out.append({"flat": c.round().tolist(), "shade": None})
    for m in out:
        m["shade"] = m["shade"] or (np.array(m["flat"]) * (.74, .70, .78)).round().tolist()
    return {f"m{i + 1}": m for i, m in enumerate(out)}


def from_walk(path, view, out, materials=None):
    """the body of one view, from the file of `gfx walk`: same drawings, masks, joints and motion. What is left to write: `materials`, `face`"""
    with open(path, encoding="utf-8") as f:
        w = json.load(f)
    if view not in w["views"]:
        raise ValueError(f"vista {view} assente: {', '.join(w['views'])}")
    v = w["views"][view]
    if "mirror" in v:
        raise ValueError(f"{view} e' lo specchio di {v['mirror']}: si fa quella e si specchiano i fotogrammi")
    base, here = os.path.dirname(os.path.abspath(path)), os.path.dirname(os.path.abspath(out))
    rel = lambda n: os.path.relpath(os.path.join(base, n), here)  # noqa: E731
    with Image.open(os.path.join(base, v.get("image", v.get("body")))) as im:
        size = im.size
    u = v["height"] / walk.REF
    mo = w["motion"] if not isinstance(w["motion"], str) else rel(w["motion"])
    s = {"size": list(size), "height": v["height"], "floor": v["ground"], "frames": 24, "motion": mo, "materials": materials or {}, "bones": {}, "parts": []}
    b, parts = s["bones"], s["parts"]
    limb = lambda names, j, blend: [[names[0]]] + [[n, round(q[1]), round(blend * u)] for n, q in zip(names[1:], j[1:])]  # noqa: E731
    if "body" in v:
        sp = v["spine"]
        s.update(view="side", angle=v.get("angle", 90), drawn={}, far={})
        b.update(pelvis=[sp["x"], sp["hip"]], chest=[sp["x"], sp["shoulder"] + .62 * (sp["waist"] - sp["shoulder"])], head=[sp["x"], sp["neck"]])
        body, neck, waist, less = rel(v["body"]), sp["neck"], sp["waist"], []
        for kind, names in (("leg", ("thigh", "shin", "foot")), ("arm", ("upper", "fore"))):
            for k, own, tone, z in (("l", kind, 1, 1), ("r", "far_" + kind, v.get("far_shade", .84), -1)):
                q = v.get(own, v[kind])
                j = q["joints"]
                n = [f"{a}_{k}" for a in names]
                b.update({a: list(p[:2]) for a, p in zip(n, j)})
                turn_ = [round(float(a), 1) for a in walk._angles(j)[1]]
                s["drawn"].update(dict(zip(n, [*turn_[:2], q.get("foot_angle", v["leg"].get("foot_angle", 0))] if kind == "leg" else turn_)))
                p = {"name": own if k == "l" else "far_" + kind, "image": rel(q.get("image", v.get("image", v["body"]))), "chain": limb(n, j, 26), "tone": tone}
                if "mask" in q:
                    p["clip"] = q["mask"] if "image" not in q else None
                    if p["clip"] is None:
                        p.pop("clip")
                parts.append(p)
                hang = v.get("far_shoulder", j[0]) if kind == "arm" and k == "r" else v.get("far_hip", j[0]) if k == "r" else q.get("pivot", j[0])
                s["far"][n[0]] = [*hang[:2], round(z * (46 if kind == "arm" else 13) * u)]
    else:
        c = lambda y: [v["axis"], y]  # noqa: E731
        s.update(view=v["facing"])
        if "track" in v:
            s["track"] = v["track"]
        b.update(pelvis=c((v["waist"] + v["crotch"]) / 2), chest=c((v["chest"] + v["waist"]) / 2), head=c(v["neck"]))
        img, cut, arms = rel(v["image"]), v["crotch"], [v[f"arm_{n}"]["mask"] for _, n in SIDES if f"arm_{n}" in v]
        body, neck, waist, less = img, v["neck"], v["waist"], arms
        for k, n in SIDES:
            q = v[f"leg_{n}"]
            j, names = q["joints"], [f"thigh_{k}", f"shin_{k}", f"foot_{k}"]
            b.update({a: list(p[:2]) for a, p in zip(names, j)})
            xs = [p[0] for p in q["mask"] if p[1] < cut + 30 * u]
            lo, hi, up = min(xs), max(xs), cut - 34 * u                                       # the thigh goes on behind the pelvis, or a gap opens at every step
            lap = [[lo + 10 * u, up], [hi - 4 * u, up], [hi, cut + 4 * u], [lo, cut + 4 * u]]
            leg = {"name": f"leg_{n}", "image": img, "clip": [q["mask"], q["shoe"], [[round(x), round(y)] for x, y in lap]], "chain": limb(names, j, 26), "z": round(-9 * u)}
            if arms:
                leg["without"] = arms
            parts.append(leg)
            if f"arm_{n}" in v:
                q = v[f"arm_{n}"]
                names = [f"upper_{k}", f"fore_{k}"]
                b.update({a: list(p[:2]) for a, p in zip(names, q["joints"])})
                parts.append({"name": f"arm_{n}", "image": img, "clip": q["mask"], "chain": limb(names, q["joints"], 26), "z": round(6 * u)})
    join, low = round(neck - 6 * u), v.get("crotch", size[1]) + 2 * u                          # the head stays the approved drawing, face and hair
    box = lambda y0, y1: [[0, round(y0)], [size[0], round(y0)], [size[0], round(y1)], [0, round(y1)]]  # noqa: E731
    face_ = v.get("head", {}).get("shape")
    if face_ and s["view"] != "side":                                                     # broad shoulders come up beside the chin: the head is cut along its own shape
        ears, ax = v["head"].get("ears", [0, 0]), v["head"]["axis"]
        edge = [(y, k + (30 if ears[0] - 20 < y < ears[1] + 20 else 8) * u) for y, k in face_]
        top, end = [0, edge[0][1] + 20 * u], [edge[-1][0] + 5 * u, edge[-1][1]]
        ring = [[ax - k, y] for y, k in [top, *edge, end]] + [[ax + k, y] for y, k in [end, *edge[::-1], top]]
        face_ = [[round(x), round(y)] for x, y in ring]
    else:
        face_ = None
    chin = [[b["pelvis"][0] + 12 * u, join], [size[0], join], [size[0], join + 48 * u], [b["pelvis"][0] + 12 * u, join + 48 * u]] if s["view"] == "side" else None
    parts[:0] = [{"name": "body", "image": body, "clip": box(join - 10 * u, low), "chain": [["chest"], ["pelvis", waist, round(60 * u)]]},
                 {"name": "head", "image": body, "clip": box(0, join + 6 * u), "chain": [["head"], ["chest", neck, round(44 * u)]], "raw": True, "z": round(3 * u)}]
    if chin:                                                                             # facing right, the chin comes lower than the nape
        parts[1]["clip"] = [parts[1]["clip"], [[round(x), round(y)] for x, y in chin]]
        less = [[[round(x), round(y)] for x, y in chin]]
        parts[0]["without"] = less
    elif face_:
        parts[0].update(clip=box(0, low), without=[*less, face_])
        parts[1]["clip"] = face_
    elif less:
        parts[0]["without"], parts[1]["without"] = less, less
    if not materials:
        s["materials"] = palette(sorted({os.path.join(here, p["image"]) for p in parts}))
    s["bones"] = {k: [round(x, 1) for x in q] for k, q in b.items()}
    if v.get("head"):
        s["face"] = {"image": parts[0]["image"], "region": [], "look": v["head"]}
    os.makedirs(here, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1, ensure_ascii=False)
    return {"out": out, "view": s["view"], "parts": [p["name"] for p in parts], "materials": s["materials"],
            "next": "si ricontrollano i materiali (nomi, ombra, folds) e si guarda la guida; per il volto si scrive face.region"}
