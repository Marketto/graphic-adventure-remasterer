"""The complete 3D model under the drawing: one free human body for every view, with real left and right hands, heels, a tight skirt, hair with volume.
It is shown as clay, matt colours under a soft light, a hair-thin edge where one limb crosses another, the far limbs darker, no hard
shadow: whoever draws over it reads the pose and has no cartoon to trace.

  fetch   the body: MakeHuman, data released as CC0. About 3 MB, kept outside the repository
  guide   one picture per frame and per view, plus a contact of the walk to be judged BEFORE anything is drawn
  cut     the raw drawings, on a plain ground, back on the canvas of the mannequin without ground and without the shadow under the shoes
  pin     every drawing back on its own mannequin: a few pixels of drift per frame are what makes a walk hop
  legs    a step is the same half a cycle later, seen in a mirror: wrong legs are taken from the right ones
  tint    the finished drawings with the colours measured on the original sprite: lines, blacks and shadows stay as drawn

spec.json
  base      folder of `fetch`     shape {"macrodetails/caucasian-female-young": 1, "measure/measure-waist-circ-decr": .7, ...}: targets and how much of each
  size [w, h]   floor y of the soles   tall  height in pixels   centre x   frames 24   head 1.13 (a little larger than life, as drawings are)
  walk      {"thigh": 25, "knee": 50, "arms": 19, "fore": 23, "pelvis": 10, "chest": 9, "hips": 4.5, "stand": false}: degrees
            "legs" and "arms" may be the ones of `gfx walk` (references/passo.example.json): a walk already approved is carried over, not invented again
  limbs     {"upperarm": [1.4, .9], "head": [1.2, 1.2]}: how thick and how long the bones with that prefix are, 1 = as they are
  posture   {"back": 0, "arms_out": .17, "fore_out": .13, "legs_in": .055, "toes_out": 4, "hands": 1, "hips": false}: a bent back (the head stays up), arms
            away from the body, feet on one line, fingers more or less closed (1 relaxed, 3 a loose fist), hands on the hips
            walk "line" 0-1: seen from the front or from behind the feet land one before the other, the hips sway, the hands swing near the thighs, fingers together
  views     {"front": {"yaw": 0, "above": 0.13, "walk": {"line": 1}}, "side": 55}: degrees, or a card: "above" looks a little from above, so the foot in front is
            lower than the one behind and the step can be read; "walk" and "posture" only for that view
  stand     true: one more picture, <frames>.png, of the figure standing still. {"posture": {"hips": true}}: its own posture, the same in every view
  heel      degrees the foot stands up (0 flat shoes, 36 high heels)
  skin      [r, g, b]
  zones     [{"colour", "bones": ["spine", "pelvis"], "from": y, "to": y or [[x, y], ...]}]: clothes that follow the body, painted by where a point is on the
            body at rest (z: [from, to] and x: [from, to] narrow it; "puff" lifts loose cloth off the body, "cloth" irons what is under it, "flare": [from, to, much]
            opens a trouser leg; "image" with "box": [x0, y0, x1, y1] paints only where the picture is not transparent, on the front: a letter is never back to front):
            0 the sole, 1 the top of the head, x from the middle in the same unit. A collar line stays sharp in every pose
  smooth    [from, to]: cloth pulled tight hides what is under it
  skirt     {"from": y, "to": y, "colour"}: a tube pulled around both thighs, level with the pelvis: the hem never opens between the legs
  shoe      true: a closed tip over the toes, for flat shoes too      rings  {"radius", "tube", "colour"}: round glasses on the eyes
  hair      {"colour", "locks": 36, "length": .3, "radius": .034, "wave": .03, "from": -84, "to": 122}: degrees around the nape, 0 = behind; leave the face free"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from .solid import raster

SOURCE = "https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/"
FILES = {"base.obj": "3dobjs/base.obj", "default.mhskel": "rigs/default.mhskel", "default_weights.mhw": "rigs/default_weights.mhw"}
WALK = dict(thigh=25, knee=50, arms=19, fore=23, pelvis=10, chest=9, hips=4.5, line=0, stand=False)
POSTURE = dict(back=0, arms_out=.17, fore_out=.13, legs_in=.055, toes_out=4, hands=1, hips=False)
TAU, X, Y, Z = 2 * np.pi, *np.eye(3)


def fetch(spec, folder):
    """the files of the body and of the targets named in the spec"""
    import urllib.request
    s = json.load(open(spec, encoding="utf-8"))
    todo = dict(FILES, **{f"targets/{t}.target": f"targets/{t}.target" for t in s["shape"]})
    for here, there in todo.items():
        p = os.path.join(folder, here)
        if not os.path.exists(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with urllib.request.urlopen(SOURCE + there, timeout=60) as r:
                data = r.read()
            open(p, "wb").write(data)
    return {"ok": True, "folder": folder, "files": len(todo), "licence": "MakeHuman base mesh, rig and targets: CC0 1.0"}


def ease(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def turn(axis, deg):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    g = np.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(g) * k + (1 - np.cos(g)) * k @ k


def onto(a, b):
    v = np.cross(a, b)
    n = np.linalg.norm(v)
    return np.eye(3) if n < 1e-9 else turn(v, np.degrees(np.arctan2(n, a @ b)))


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    o = np.zeros_like(v)
    for k in range(3):
        np.add.at(o, f[:, k], n)
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)


def grid(rows, cols):
    """triangles of a tube: `rows` rings of `cols` points"""
    r, c = np.meshgrid(np.arange(rows - 1), np.arange(cols), indexing="ij")
    a, b = (r * cols + c).ravel(), (r * cols + (c + 1) % cols).ravel()
    return np.concatenate([np.c_[a, b, a + cols], np.c_[b, b + cols, a + cols]])


class Body:
    def __init__(self, spec, folder="."):
        self.s, self.still, self.folder, self.view = spec, False, folder, {}
        s = spec
        base = s["base"] if os.path.isabs(s["base"]) else os.path.join(folder, s["base"])
        if not os.path.exists(os.path.join(base, "base.obj")):
            raise ValueError(f"manca il corpo in {base}: prima `gfx mannequin fetch`")
        v, faces, group = [], [], None
        for line in open(os.path.join(base, "base.obj")):
            q = line.split()
            if q and q[0] == "v":
                v.append([float(x) for x in q[1:4]])
            elif q and q[0] == "g":
                group = q[1]
            elif q and q[0] == "f" and group == "body":
                i = [int(x.split("/")[0]) - 1 for x in q[1:]]
                faces += [i[:3]] + ([[i[0], i[2], i[3]]] if len(i) == 4 and i[3] != i[0] else [])
        v, f = np.array(v), np.array(faces)
        for name, much in s["shape"].items():
            for line in open(os.path.join(base, "targets", name + ".target")):
                q = line.split()
                if len(q) == 4 and q[0].isdigit():
                    v[int(q[0])] += much * np.array(q[1:], float)
        rig = json.load(open(os.path.join(base, "default.mhskel")))
        joint = {k: v[i].mean(0) for k, i in rig["joints"].items()}
        self.names = []

        def add(k):
            if k and k not in self.names:
                add(rig["bones"][k]["parent"])
                self.names.append(k)
        for k in rig["bones"]:
            add(k)
        self.at = {k: i for i, k in enumerate(self.names)}
        self.parent = [self.at.get(rig["bones"][k]["parent"], -1) for k in self.names]
        self.head, self.tail = (np.array([joint[rig["bones"][k][e]] for k in self.names]) for e in ("head", "tail"))
        w = np.zeros((len(v), len(self.names)))
        for k, pairs in json.load(open(os.path.join(base, "default_weights.mhw")))["weights"].items():
            for i, x in pairs:
                w[i, self.at[k]] += x
        used = np.unique(f)
        back = np.full(len(v), -1)
        back[used] = np.arange(len(used))
        self.v, self.f, self.w = v[used], back[f], w[used] / np.maximum(w[used].sum(1, keepdims=True), 1e-9)
        if s.get("limbs"):
            self.stretch(s["limbs"])
        self.low, self.unit = self.v[:, 1].min(), np.ptp(self.v[:, 1])
        if s.get("smooth"):
            self.pull(*(self.low + y * self.unit for y in s["smooth"]))
        big = self.share(("head", "jaw", "eye", "special", "oris", "oculi", "orbic", "levator", "tempor", "risor", "tongue"))
        self.v += (self.v - self.head[self.at["neck03"]]) * ((s.get("head", 1.) - 1) * big)[:, None]
        self.skull, self.rest = big, self.v.copy()
        for z in s.get("zones", []):
            self.dress(z)

    def stretch(self, limbs):
        """thicker, thinner, longer, shorter bones: the ones after follow"""
        n = len(self.names)
        m, new = np.tile(np.eye(3), (n, 1, 1)), self.head.copy()
        for b, name in enumerate(self.names):
            thick, long_ = next((q for k, q in limbs.items() if name.startswith(k)), (1, 1))
            d = self.tail[b] - self.head[b]
            d = np.outer(d, d) / max(d @ d, 1e-9)
            m[b] = thick * (np.eye(3) - d) + long_ * d
            p = self.parent[b]
            if p >= 0:
                a = self.tail[p] - self.head[p]
                a = np.outer(a, a) / max(a @ a, 1e-9)
                step, q = self.head[b] - self.head[p], next((q for k, q in limbs.items() if self.names[p].startswith(k)), (1, 1))
                new[b] = new[p] + a @ step * q[1] + (np.eye(3) - a) @ step * (q[0] if name.startswith(("finger", "metacarpal", "toe", "eye", "oris")) else 1)
        self.v = sum(self.w[:, b, None] * ((self.v - self.head[b]) @ m[b].T + new[b]) for b in range(n))
        self.tail = np.einsum("bij,bj->bi", m, self.tail - self.head) + new
        self.head = new

    def dress(self, z):
        """loose cloth of one zone"""
        if not (z.get("puff") or z.get("cloth") or z.get("flare")):
            return
        u, y = self.unit, (self.rest[:, 1] - self.low) / self.unit
        top = z["to"] if np.isscalar(z["to"]) else np.interp(np.abs(self.rest[:, 0]) / u, *zip(*z["to"]))
        on = (self.share(z["bones"]) > .5) * ease(z["from"] - .004, z["from"] + .004, y) * ease(top + .004, top - .004, y)
        if z.get("cloth"):
            a, many = self.near()
            for _ in range(z["cloth"]):
                self.v = self.v * (1 - .6 * on[:, None]) + (a @ self.v / many) * .6 * on[:, None]
        if z.get("puff"):
            self.v += normals(self.v, self.f) * (on * z["puff"] * u)[:, None]
        if z.get("flare"):
            lo, hi, much = z["flare"]
            for k in "LR":
                m = (self.share([f"lowerleg01.{k}", f"lowerleg02.{k}", f"foot.{k}"]) > .5) * on * ease(hi, lo, y) * much * u
                a, b = self.head[self.at[f"lowerleg01.{k}"]], self.head[self.at[f"foot.{k}"]]
                r = self.v - (a + (b - a) * np.clip((self.v[:, 1:2] - a[1]) / (b[1] - a[1]), 0, 1))
                r[:, 1] = 0
                self.v += r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-6) * m[:, None]

    def near(self):
        import scipy.sparse as sp
        e, n = np.r_[self.f[:, [0, 1]], self.f[:, [1, 2]], self.f[:, [2, 0]]], len(self.v)
        a = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr()
        a = ((a + a.T) > 0).astype(float)
        return a, np.maximum(np.asarray(a.sum(1)).ravel(), 1)[:, None]

    def share(self, prefixes):
        return self.w[:, [i for i, n in enumerate(self.names) if n.startswith(tuple(prefixes))]].sum(1)

    def pull(self, lo, hi):
        a, many = self.near()
        y = self.v[:, 1]
        k = (.6 * (y > lo) * ease(hi, hi - .02 * self.unit, y) * (self.share(("spine", "pelvis", "root", "breast", "upperleg")) > .5))[:, None]
        for _ in range(14):
            self.v = self.v * (1 - k) + (a @ self.v / many) * k

    def bend(self, t):
        """the turn of every bone: each joint of the arm comes a little after the one before it, or the arm swings like cardboard"""
        g, m = {**WALK, **self.s.get("walk", {}), **self.view.get("walk", {})}, {**POSTURE, **self.s.get("posture", {}), **self.view.get("posture", {})}
        if self.still and isinstance(self.s.get("stand"), dict):
            m.update(self.s["stand"].get("posture", {}))
        f, live, r, i, line = TAU * t, 0. if g["stand"] or self.still else 1., {}, self.at, 0. if g["stand"] or self.still else g["line"]
        upper, fore_ = ([g["arms"].get("upper", [-4, 19]), g["arms"].get("fore", [11, 23])] if isinstance(g["arms"], dict) else [[-4, g["arms"]], [11, g["fore"]]])
        delay = TAU * g["arms"].get("delay", .06) if isinstance(g["arms"], dict) else .38
        steps = np.array(g["legs"], float) if g.get("legs") else None
        body = lambda yaw, roll, pitch: turn(Y, yaw) @ turn(Z, roll) @ turn(X, pitch)  # noqa: E731
        r["root"] = turn(Z, 3.5 * line * np.sin(f)) @ body(-g["pelvis"] * live * np.cos(f), g["hips"] * live * np.sin(f), 2)
        r["spine05"] = body(-.6 * g["pelvis"] * live * np.cos(f - .1), .45 * g["hips"] * live * np.sin(f), 0)
        r["spine04"] = body(0, -.2 * g["hips"] * live * np.sin(f), .5 * m["back"] - 1)
        chest = r["spine03"] = body(g["chest"] * live * np.cos(f - .25), -.6 * g["hips"] * live * np.sin(f - .2), m["back"] - 2)
        r["neck01"] = body(.45 * g["chest"] * live * np.cos(f - .3), 0, 1.15 * m["back"] + 3)
        r["head"] = body(-2 * live * np.cos(f - .4), 1.3 * live * np.sin(2 * f - 1.1), 1.5 + 1.2 * live * np.sin(2 * f - .8))
        heel = self.s.get("heel", 0)
        for k, h, side in (("R", f, -1), ("L", f + np.pi, 1)):
            h %= TAU
            c, bump = np.cos(h), lambda at, wide: np.exp(-((h - at * np.pi) / wide) ** 2)
            thigh = (g["thigh"] * c + 3) * live
            knee = (6 + g["knee"] * bump(1.42, .72) + 10 * bump(.25, .5)) * live + (0 if live else 3)
            foot = np.interp(h, [0, .35, 2.2, 3.3, 4.6, 5.6, TAU], [12, 0, 0, -34, -36, 4, 12]) * live
            shin = thigh - knee
            if steps is not None:                                                         # thigh, shin, foot at even times, round and round
                at = lambda q: float(np.interp(h / TAU * len(steps), np.linspace(-len(steps), 2 * len(steps) - 1, 48 * len(steps)), self.round(steps[:, q])))  # noqa: B023,E731
                thigh, shin, foot = (at(q) * live for q in range(3))
            out_ = turn(Y, -4 * live * c + side * (m["toes_out"] - 4))
            along = lambda a, b: self.tail[i[f"{b}.{k}"]] - self.head[i[f"{a}.{k}"]]  # noqa: E731
            r[f"upperleg01.{k}"] = out_ @ turn(X, -thigh) @ onto(along("upperleg01", "upperleg02"), np.array((-side * (m["legs_in"] + .075 * line) - .05 * line * np.sin(f), -1, 0)))
            r[f"lowerleg01.{k}"] = out_ @ turn(X, -shin) @ onto(along("lowerleg01", "lowerleg02"), np.array((-side * (m["legs_in"] / 5 + .045 * line), -1, -.02)))
            r[f"foot.{k}"] = out_ @ turn(Y, side * 4) @ turn(X, heel - foot)
            toes = out_ @ turn(Y, side * 4) @ turn(X, heel / 6 - foot + .75 * min(foot, 0))
            r.update({n: toes for n in self.names if n.startswith("toe") and n.endswith(k)})
            a = h + np.pi
            r[f"clavicle.{k}"] = chest @ turn(Z, -2 * side) @ turn(Y, -3 * side * live * np.cos(a))
            up = ((upper[1] + 5 * line) * np.cos(a - .12) + upper[0]) * live
            fore = max(((fore_[1] + 9 * line) * np.cos(a - .12 - delay) + fore_[0] + 3 * line) * live + (5 if live else 9), up + 7)
            u, v = chest @ turn(X, -up) @ np.array((side * (m["arms_out"] + .05 * line), -1, 0)), chest @ turn(X, -fore) @ np.array((side * (m["fore_out"] - line * (.03 + .1 * np.cos(a - .5))), -1, 0))
            ru = onto(along("upperarm01", "upperarm02"), u)
            rf = onto(ru @ along("lowerarm01", "lowerarm02"), v) @ ru
            r[f"upperarm01.{k}"], r[f"lowerarm01.{k}"], r[f"lowerarm02.{k}"] = turn(u, 18 * side) @ ru, turn(v, 12 * side) @ rf, turn(v, (34 + 14 * line) * side) @ rf
            wrist, first, last = (self.head[i[n]] for n in (f"wrist.{k}", f"finger2-1.{k}", f"finger5-1.{k}"))
            across = (last - first) / np.linalg.norm(last - first)
            palm = np.cross(first - wrist, last - wrist)
            palm *= -np.sign(palm[1]) or 1                                                # at rest the palms look down
            way = 1 if np.cross(across, (first + last) / 2 - wrist) @ palm > 0 else -1     # a positive angle closes the hand
            if m["hips"]:
                self.on_hip(r, k, side, chest, wrist, (first + last) / 2 - wrist, palm, across, way)
                continue
            hand = r[f"wrist.{k}"] = turn(v, (34 + 14 * line) * side) @ rf @ turn(across, way * (10 * np.sin(a - .95) * live + 4))
            late = 6 * np.sin(a - 1.5) * live
            for n in range(2, 6):
                q = hand @ self.together(n, k, palm, line) if line else hand
                for j, deg in enumerate(((10, 13, 17, 21), (17, 21, 25, 28), (9, 11, 13, 14))):
                    q = r[f"finger{n}-{j + 1}.{k}"] = q @ turn(across, way * (deg[n - 2] * m["hands"] + late * (1, 1, .5)[j]))
            q = hand
            for j, deg in enumerate((4, 9, 12)):
                q = r[f"finger1-{j + 1}.{k}"] = q @ turn(across, way * deg)
        return self.chain(r)

    def together(self, n, k, palm, much):
        """a finger turned in the plane of the palm until it runs along the middle one: seen from the front, open fingers look like a splayed hand"""
        flat = lambda q: q - palm * (q @ palm) / (palm @ palm)  # noqa: E731
        way = lambda j: flat(self.tail[self.at.get(f"finger{j}-3.{k}", self.at[f"finger{j}-1.{k}"])] - self.head[self.at[f"finger{j}-1.{k}"]])  # noqa: E731
        mine, middle = way(n), way(3)
        return onto(mine, mine + much * (middle - mine))

    @staticmethod
    def round(values):
        from scipy.interpolate import CubicSpline
        n = len(values)
        return CubicSpline(np.arange(n + 1), np.r_[values, values[:1]], bc_type="periodic")(np.linspace(-n, 2 * n - 1, 48 * n))

    def chain(self, r):
        n = len(self.names)
        rr, tt = np.zeros((n, 3, 3)), np.zeros((n, 3))
        for b, name in enumerate(self.names):
            p = self.parent[b]
            rr[b] = r.get(name, rr[p] if p >= 0 else np.eye(3))
            tt[b] = self.head[b] if p < 0 else rr[p] @ (self.head[b] - self.head[p]) + tt[p]
        return rr, tt

    def on_hip(self, r, k, side, chest, wrist, finger, palm, across, way):
        """the hand stays on the hip while the body walks: shoulder and hip decide where the elbow goes"""
        i, u = self.at, self.unit
        rr, tt = self.chain(r)
        hip, elbow, shoulder = i["root"], self.head[i[f"lowerarm01.{k}"]], self.head[i[f"upperarm01.{k}"]]
        thigh = self.head[i[f"upperleg01.{k}"]]
        wide = np.abs(self.v[(np.abs(self.v[:, 1] - thigh[1] - .07 * u) < .01 * u) & (self.share(("spine", "pelvis", "root", "upperleg")) > .5)][:, 0]).max()
        goal = rr[hip] @ (np.array((side * wide * 1.02, thigh[1] + .07 * u, self.head[hip][2] + .083 * u)) - self.head[hip]) + tt[hip]
        start = tt[i[f"upperarm01.{k}"]]
        a, b = np.linalg.norm(elbow - shoulder), np.linalg.norm(wrist - elbow)
        way_, far = (goal - start) / np.linalg.norm(goal - start), min(np.linalg.norm(goal - start), (a + b) * .995)
        along = (a * a - b * b + far * far) / (2 * far)
        pole = chest @ np.array((side, -.05, -.62))
        pole -= way_ * (pole @ way_)
        knee = start + way_ * along + pole / np.linalg.norm(pole) * np.sqrt(max(a * a - along * along, 0))
        d1, d2 = (knee - start) / a, goal - knee
        ru = onto(elbow - shoulder, d1)
        r[f"upperarm01.{k}"] = turn(d1, -25 * side) @ ru
        r[f"lowerarm01.{k}"] = r[f"lowerarm02.{k}"] = onto(ru @ (wrist - elbow), d2) @ ru

        def frame(d, p):
            d = d / np.linalg.norm(d)
            p = p - d * (p @ d)
            p = p / np.linalg.norm(p)
            return np.c_[d, p, np.cross(d, p)]
        hand = r[f"wrist.{k}"] = frame(rr[hip] @ np.array((-side * .8, -.48, .4)), rr[hip] @ np.array((-side * .42, -.1, -.9))) @ frame(finger, palm).T
        for n in range(2, 6):
            q = hand
            for j, deg in enumerate((8, 16, 10)):
                q = r[f"finger{n}-{j + 1}.{k}"] = q @ turn(across, way * deg)

    def pose(self, t):
        """points of the body, turns, joints; the lowest point of shoe or heel is on the floor"""
        rr, tt = self.bend(t)
        v = np.zeros_like(self.v)
        for b in range(len(self.names)):
            m = self.w[:, b] > 1e-4
            v[m] += self.w[m, b][:, None] * ((self.v[m] - self.head[b]) @ rr[b].T + tt[b])
        spikes = [self.spike(k, rr, tt) for k in "RL"] if self.s.get("heel", 0) > 12 else []
        spikes += [self.toe(k, rr, tt) for k in "RL"] if spikes or self.s.get("shoe") else []
        down = min([v[:, 1].min()] + [q[:, 1].min() for q in spikes])
        shift = np.array((0, down, tt[0][2]))
        return v - shift, [q - shift for q in spikes], rr, tt - shift

    def spike(self, k, rr, tt):
        """the heel of the shoe, hung on the foot"""
        b, deg, u = self.at[f"foot.{k}"], self.s["heel"], self.unit
        f = self.v[self.w[:, b] > .6]
        z = f[:, 2].min()
        top = np.array((np.median(f[f[:, 2] < z + .027 * u][:, 0]), f[:, 1].min() + .007 * u, z + .018 * u))
        lean, a, rows = turn(X, -deg), np.arange(10) * TAU / 10, []
        reach = np.sin(np.radians(deg)) * .088 * u
        for q, r in ((0, .0165), (.25, .0105), (.75, .006), (1.1, .0065), (1.12, .0003)):
            rows.append(top + lean @ np.array((0, -q * reach, 0)) + np.c_[np.cos(a), 0 * a, np.sin(a)] @ lean.T * r * u)
        return (np.concatenate(rows) - self.head[b]) @ rr[b].T + tt[b]

    def toe(self, k, rr, tt):
        """the closed tip of the shoe, over the toes"""
        b, u = self.at[f"toe3-1.{k}"], self.unit
        q = self.v[self.w[:, [i for i, n in enumerate(self.names) if n.startswith("toe") and n.endswith(k)]].sum(1) > .3]
        c, r = (q.max(0) + q.min(0)) / 2, np.ptp(q, axis=0) / 2
        a, z = np.arange(10) * TAU / 10, np.cos(np.linspace(0, np.pi, 5))[:, None] * np.ones(10)
        ring = np.sqrt(np.maximum(1 - z ** 2, 1e-6)) ** .8
        thin = 1 - .45 * np.clip(z, 0, 1) ** 2
        v = np.c_[(c[0] + ring * np.cos(a) * r[0] * 1.05 * thin).ravel(), (c[1] + .001 * u + ring * np.sin(a) * r[1] * 1.1).ravel(), (c[2] + z * r[2] * 1.5).ravel()]
        return (v - self.head[b]) @ rr[b].T + tt[b]

    def skirt(self, v, rr, tt):
        q = self.s["skirt"]
        r, k = self.at["root"], 48
        near = v[self.share(("upperleg", "pelvis", "root", "spine05", "spine04")) > .5]
        near = (near - tt[r]) @ rr[r] + self.head[r]
        a = np.arange(k) * TAU / k
        d, rows = np.c_[np.sin(a), np.cos(a)], []
        ys = np.linspace(q["from"], q["to"], 16)
        for y in ys:
            at = self.low + y * self.unit
            off = np.abs(near[:, 1] - at)
            cut = near[off <= max(.011 * self.unit, np.partition(off, 7)[7])][:, [0, 2]]
            c = (cut.max(0) + cut.min(0)) / 2
            reach = ((cut - c) @ d.T).max(0)
            cos = np.cos(a[:, None] - a[None])
            rad = np.where(cos > .05, reach[:, None] / np.maximum(cos, .05), np.inf).min(0) + .0038 * self.unit * ease(0, .25, (q["from"] - y) / (q["from"] - q["to"]))
            rad = ndi.gaussian_filter1d(rad, 1.2, mode="wrap")
            rows.append(np.c_[c[0] + d[:, 0] * rad, np.full(k, at), c[1] + d[:, 1] * rad])
        p = ndi.gaussian_filter1d(np.array(rows), 1., axis=0, mode="nearest").reshape(-1, 3)
        return (p - self.head[r]) @ rr[r].T + tt[r], grid(len(ys), k)

    def hair(self, t, rr, tt):
        """thick locks around the head that come after it: only room and movement, the fine strands are the drawing's"""
        q = dict(locks=36, length=.3, radius=.034, wave=.03, **{"from": -84, "to": 122})
        q.update(self.s["hair"])
        h, u, f, live = self.at["head"], self.unit, TAU * t, 0 if self.still or self.s.get("walk", {}).get("stand") else 1
        s = self.v[self.skull > .5]
        c = np.array((0, np.percentile(s[:, 1], 62), np.percentile(s[:, 2], 40)))
        r = np.array((np.ptp(s[:, 0]) * .47, s[:, 1].max() - c[1], np.ptp(s[:, 2]) * .47))
        rng, vv, m, k = np.random.default_rng(3), [], 26, 10
        turn_, a10 = rr[h], np.arange(k) * TAU / k
        for n in range(q["locks"]):
            a = np.radians(q["from"] + (n + .5) / q["locks"] * (q["to"] - q["from"]))
            size, long_, wide = 1.1 + .06 * (n % 3), q["length"] * rng.uniform(.88, 1.08) * u, q["radius"] * rng.uniform(.8, 1.2) * u
            d, phase = np.array((np.sin(a), 0, -np.cos(a))), rng.uniform(0, 2.2)
            pts = []
            for j in range(m):
                p = j / (m - 1)
                if p < .28:
                    e = p / .28
                    here = turn_ @ (c + r * size * (np.array((-.42 * (1 - e), 1.02 * np.cos(e * np.pi / 2), .08 * (1 - e))) + d * np.sin(e * np.pi / 2)) - self.head[h]) + tt[h]
                    end = here
                else:
                    g = (p - .28) / .72
                    late, much = .35 + 1.5 * g, live * g ** 1.4 * .026 * u
                    way = turn_ @ d
                    side = np.cross(Y, way)
                    wave = q["wave"] * u * np.sin(g * 9.5 + phase) * g ** .5
                    behind = np.array((0, 0, -.07 if a < -.6 else .025 if a > 1.2 else -.008)) * u * ease(0, .5, g)
                    here = (end + way * (.02 * u * np.sin(min(g * 2.4, 1.57)) + .025 * u * g + .75 * wave) + side * .55 * wave - Y * long_ * g + turn_ @ behind
                            + np.array((-np.sin(f - late), .24 * np.sin(2 * f - late), -.7 * np.cos(2 * f - late))) * much)
                pts.append(here)
            pts, g = np.array(pts), np.linspace(0, 1, m)
            along = np.gradient(pts, axis=0)
            along /= np.linalg.norm(along, axis=1, keepdims=True)
            side = np.cross(Y, turn_ @ d)
            e1 = side - along * (along @ side)[:, None]
            e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
            e2, rad = np.cross(along, e1), wide * np.interp(g, [0, .12, .45, .8, 1], [.55, .9, 1., .85, .05])
            vv.append((pts[:, None] + rad[:, None, None] * (np.cos(a10)[None, :, None] * e1[:, None] + .62 * np.sin(a10)[None, :, None] * e2[:, None])).reshape(-1, 3))
        one = grid(m, k)
        return np.concatenate(vv), np.concatenate([one + n * m * k for n in range(len(vv))])

    def picture(self, t, yaw):
        s, (w, h) = self.s, self.s["size"]
        depth, data, ids = np.full((h, w), -1e9), np.zeros((h, w, 7 + len(s.get("zones", [])))), np.zeros((h, w), int)
        scale, a = s["tall"] / self.unit, np.radians(yaw)
        view = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        zones = s.get("zones", [])

        def put(v, f, ident, extra=None):
            n, p = normals(v, f) @ view.T, v @ view.T * scale
            far = 1 / (1 - p[:, 2] / 4200)
            p = np.c_[s["centre"] + p[:, 0] * far, s["floor"] - p[:, 1] * far + self.view.get("above", 0) * p[:, 2], p[:, 2]]
            raster(p, np.c_[n, extra if extra is not None else np.zeros((len(v), 3 + len(zones))), np.ones(len(v))], f, 6 + len(zones), ident, depth, data, ids)
        v, spikes, rr, tt = self.pose(t)
        rest = np.c_[self.rest[:, 0] / self.unit, (self.rest[:, 1] - self.low) / self.unit, self.rest[:, 2] / self.unit]
        put(v, self.f, 1, np.c_[rest, *(self.share(z["bones"]) for z in zones)] if zones else rest)
        for q in spikes:
            put(q, grid(5, 10), 2)
        if s.get("skirt"):
            put(*self.skirt(v, rr, tt), 3)
        if s.get("hair"):
            put(*self.hair(t, rr, tt), 4)
        if s.get("rings"):
            b, q = self.at["head"], s["rings"]
            a, c = np.arange(24) * TAU / 24, np.arange(6) * TAU / 6
            for k in "LR":
                e = self.head[self.at[f"eye.{k}"]]
                front = self.v[(self.skull > .5) & (np.abs(self.v[:, 1] - e[1]) < .01 * self.unit) & (np.abs(self.v[:, 0] - e[0]) < .01 * self.unit)][:, 2].max()
                r = q["radius"] * self.unit + q["tube"] * self.unit * np.cos(c)[None]
                p = np.stack([e[0] + np.cos(a)[:, None] * r, e[1] + np.sin(a)[:, None] * r, front + .006 * self.unit + q["tube"] * self.unit * np.sin(c)[None] * np.ones((24, 1))], 2)
                f = grid(25, 6)
                put(((p.reshape(-1, 3) - self.head[b]) @ rr[b].T + tt[b]), np.where(f >= 144, f - 144, f), 5)
        colour = np.zeros((h, w, 3))
        colour[ids == 1] = s["skin"]
        if s.get("hair"):
            colour[(ids == 1) & (data[..., 4] > .95) & (data[..., 5] < data[..., 5][ids == 1].max(initial=0) * .55)] = s["hair"]["colour"]          # the crown, under the locks
        for k, z in enumerate(zones):
            top = z["to"] if np.isscalar(z["to"]) else np.interp(np.abs(data[..., 3]), *zip(*z["to"]))
            on = (ids == 1) & (data[..., 6 + k] > .5) & (data[..., 4] > z["from"]) & (data[..., 4] < top)
            for name, at in (("x", np.abs(data[..., 3])), ("z", data[..., 5])):
                if name in z:
                    on &= (at > z[name][0]) & (at < z[name][1])
            if z.get("image"):
                x0, y0, x1, y1 = z["box"]
                pic = np.asarray(Image.open(os.path.join(self.folder, z["image"])).convert("RGBA"))[..., 3]
                a, b = (data[..., 3] - x0) / (x1 - x0), (y1 - data[..., 4]) / (y1 - y0)
                on &= (a >= 0) & (a < 1) & (b >= 0) & (b < 1) & (data[..., 5] > self.head[self.at["spine02"]][2] / self.unit)
                on[on] = pic[(b[on] * pic.shape[0]).astype(int), (a[on] * pic.shape[1]).astype(int)] > 127
            colour[on] = z["colour"]
        colour[ids == 2] = s.get("heel_colour", (50, 48, 60))
        colour[ids == 3] = s.get("skirt", {}).get("colour", (0, 0, 0))
        colour[ids == 5] = s.get("rings", {}).get("colour", (0, 0, 0))
        colour[ids == 4] = s.get("hair", {}).get("colour", (0, 0, 0))
        n = data[..., :3] / np.maximum(np.linalg.norm(data[..., :3], axis=2, keepdims=True), 1e-6)
        n *= np.where(n[..., 2:] < 0, -1, 1)
        lamp = np.array((-.45, .62, .64)) / np.linalg.norm((-.45, .62, .64))
        inside = ids > 0
        z = np.where(inside, depth, -200)
        light = (.62 + .38 * np.clip(n @ lamp * .6 + .4, 0, 1)) * (1 - .35 * np.clip((ndi.gaussian_filter(z, 9) - z) / 35, 0, 1))
        light *= np.where((ids == 3) | (ids == 4), 1, .8 + .2 * ease(-35, 20, z))         # legs of one colour that cross are drawn in the wrong pose
        step = ndi.maximum_filter(z, 3) - z
        edge = (step > np.where(ids == 3, 30, 13)) & (ids != 4) | (inside & ~ndi.binary_erosion(inside, iterations=1))
        for k in (0, 1):
            edge |= np.abs(colour - np.roll(colour, 1, k)).sum(2) > 40
        light *= 1 - .6 * np.clip(ndi.gaussian_filter((edge & inside).astype(float), .5), 0, 1)
        return Image.fromarray(np.dstack([(colour * light[..., None]).clip(0, 255), inside * 255]).astype(np.uint8), "RGBA")


def guide(spec, out, views=None, only=None):
    """out/<view>/00.png ... ; views: {"front": 0, "side": 55, "back": 180}, degrees the figure turns, or a card (see above)"""
    s = json.load(open(spec, encoding="utf-8"))
    views = {k: v for k, v in s.get("views", {"front": 0, "side": 55, "back": 180}).items() if not views or k in views}
    if not views:
        raise ValueError("nessuna di queste viste e' nella scheda")
    b, n = Body(s, os.path.dirname(os.path.abspath(spec))), s.get("frames", 24)
    for name, yaw in views.items():
        b.view = yaw if isinstance(yaw, dict) else {}
        yaw = b.view.get("yaw", 0) if b.view else yaw
        os.makedirs(os.path.join(out, name), exist_ok=True)
        for f in only or range(n):
            b.picture(f / n, yaw).save(os.path.join(out, name, f"{f:02d}.png"))
        if s.get("stand"):
            b.still = True
            b.picture(0, yaw).save(os.path.join(out, name, f"{n:02d}.png"))
            b.still = False
    return {"ok": True, "views": list(views), "frames": len(only or range(n)), "out": out,
            "next": "prima si guarda il manichino che cammina, senza disegno; poi `gfx redraw` sopra a quattro passi lontani"}


def figure(im):
    """the one figure of a picture, with or without a transparent ground"""
    if im.mode == "RGBA" and np.asarray(im)[..., 3].min() < 128:
        on = np.asarray(im)[..., 3] > 128
    else:
        a = np.asarray(im.convert("RGB")).astype(float)
        ground = np.median(np.r_[a[:12].reshape(-1, 3), a[:, :6].reshape(-1, 3)], 0)
        lab, _ = ndi.label((np.abs(a - ground).max(2) < 20) & (np.ptp(a, axis=2) < np.ptp(ground) + 14))
        edge = np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])
        on = ~np.isin(lab, edge[edge > 0])
    lab, n = ndi.label(on)
    if not n:
        raise ValueError("nessuna figura nell'immagine")
    return lab == 1 + np.argmax(ndi.sum(on, lab, range(1, n + 1)))


def head(still, guide_, out, tall, outline=None):
    """still: the approved standing drawing, same view and same canvas as the guides; tall: height of its head in pixels, from the top to the chin.
    The drawn head goes on the mannequin in place of its bare one: the model keeps the same face in every frame, and has only the rest to draw.
    still may be a folder with one drawn head for each frame, same names as the guides: eyes that look around, a head that turns, eyelids.
    outline [[x, y], ...] from the middle of the head and its top: for a head sunk between the shoulders, where a band as tall as the head would take a piece of the back with it"""
    def where(m):
        y = np.nonzero(m.any(1))[0][0]
        rows = [np.nonzero(r)[0] for r in m[y + int(tall * .1):y + int(tall * .45)] if r.any()]
        if not rows:
            raise ValueError(f"tall {tall}: nessuna testa in quell'altezza")
        return y, np.mean([(r[0] + r[-1]) / 2 for r in rows])
    os.makedirs(out, exist_ok=True)
    names = sorted(n for n in os.listdir(guide_) if n.endswith(".png"))
    for name in names:
        im = Image.open(os.path.join(guide_, name))
        src = Image.open(os.path.join(still, name) if os.path.isdir(still) else still)
        on, a = figure(src), np.asarray(src.convert("RGB")).astype(float)
        y0, x0 = where(on)
        if im.size != src.size:
            raise ValueError(f"{name}: {im.size}, la posa ferma e' {src.size}")
        flat = Image.new("RGB", im.size, (205, 205, 208))
        flat.paste(im, (0, 0), im if im.mode == "RGBA" else None)
        g, m = np.asarray(flat).astype(float).copy(), figure(im)
        y1, x1 = where(m)
        by = (int(round(y1 - y0)), int(round(x1 - x0)))
        rows = np.arange(m.shape[0])[:, None]
        if outline:
            ring = Image.new("L", im.size)
            ImageDraw.Draw(ring).polygon([(v[0] + x0, v[1] + y0) for v in outline], fill=255)
            ring = np.asarray(ring) > 0
            around = ndi.shift(ndi.binary_dilation(ring, iterations=max(1, int(tall * .15))).astype(float), by, order=0) > .5
            bare, k = m & around & (rows < y1 + tall * .6), (on & ring).astype(float)
        else:
            bare, k = m & (rows < y1 + tall * .8), np.where(rows < y0 + tall, on, False).astype(float)
        g[bare] = g[2, 2]
        k = ndi.shift(ndi.gaussian_filter(k, 1.), by, order=1)[..., None]
        moved = np.dstack([ndi.shift(a[..., c], by, order=1, mode="nearest") for c in range(3)])
        Image.fromarray((g * (1 - k) + moved * k).clip(0, 255).astype(np.uint8)).save(os.path.join(out, name))
    return {"ok": bool(names), "frames": len(names), "out": out}


def cut(drawn, guide_, out, window=None):
    """window [x, y, w, h]: the piece of the mannequin's canvas that was drawn (all of it if missing). Nothing is cut by its distance from the mannequin: hair,
    cuffs and heels may well stick out. Only the ground goes, and the black strokes on the floor"""
    os.makedirs(out, exist_ok=True)
    done, odd = 0, []
    for name in sorted(n for n in os.listdir(drawn) if n.endswith(".png") and os.path.exists(os.path.join(guide_, n))):
        g = Image.open(os.path.join(guide_, name)).convert("RGBA")
        x, y, w, h = window or (0, 0, *g.size)
        raw = Image.open(os.path.join(drawn, name)).convert("RGB")
        a, m = np.asarray(raw).astype(float), np.asarray(g.crop((x, y, x + w, y + h)).resize(raw.size, 1))[..., 3] > 128
        rows, cols, k = *a.shape[:2], a.shape[0] / 1056
        ground = np.median(np.r_[a[:20].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)], 0)
        off, top, spread = np.abs(a - ground).max(2), a.max(2), np.ptp(a, axis=2)
        plain, n = ndi.label((off < 20) & (np.abs(spread - np.ptp(ground)) < 14))
        size = ndi.sum(plain > 0, plain, range(1, n + 1))
        edge = np.unique(np.r_[plain[0], plain[-1], plain[:, 0], plain[:, -1]])
        mostly_out = (ndi.mean(~m, plain, range(1, n + 1)) > .35) | (ndi.mean(off, plain, range(1, n + 1)) < 9)      # a grey letter inside the figure is not a hole
        back = np.isin(plain, np.union1d(edge[edge > 0], 1 + np.nonzero((size > 60 * k * k) & mostly_out)[0]))
        on = ~back
        low = np.arange(rows)[:, None] > rows * .86
        paint = on & (((top > 58) & (spread > 24)) | (np.abs(top - ground.max()) > 22) & (top > ground.max()))      # colour, or a white shoe
        paint |= on & ndi.binary_dilation(m, iterations=max(1, int(6 * k))) & (top > 48) & (top < ground.max() - 40)      # a grey shoe, where the mannequin has its foot
        lab, n = ndi.label(paint)
        paint = np.isin(lab, 1 + np.nonzero(ndi.sum(paint, lab, range(1, n + 1)) > 60 * k * k)[0])
        near, close = ndi.distance_transform_edt(~paint), ndi.distance_transform_edt(~m)
        reach = int(25 * k)
        sole = np.array([np.nonzero(m[:, max(0, c - reach):c + reach + 1].any(1))[0].max(initial=0) for c in range(cols)])[None]
        on &= ~low | (near < 8.5 * k + 1) | (close < 20 * k) & (np.arange(rows)[:, None] <= sole - 9 * k)
        lab, n = ndi.label(on)
        size = ndi.sum(on, lab, range(1, n + 1))
        on = np.isin(lab, 1 + np.nonzero(size > size.max() * .02)[0])
        alpha = ndi.gaussian_filter(on.astype(float), .6)
        alpha = np.where(back & (off < 6), 0, alpha)
        rim = ndi.binary_dilation(back, iterations=2) & on
        alpha = np.where(rim, np.minimum(alpha, np.clip(off / 70, 0, 1)), alpha)
        if (on & m).sum() < .8 * m.sum():
            odd.append(name)
        layers = [Image.fromarray(q.astype(np.float32)).resize((w, h), Image.LANCZOS) for q in (*np.moveaxis(a * alpha[..., None], 2, 0), alpha * 255)]
        q = np.dstack([np.asarray(z) for z in layers])
        al = q[..., 3:].clip(0, 255)
        q = np.dstack([np.where(al > 1, q[..., :3] * 255 / np.maximum(al, 1), 0).clip(0, 255), al]).round().astype(np.uint8)
        full = Image.new("RGBA", g.size)
        full.paste(Image.fromarray(q), (x, y))
        full.save(os.path.join(out, name))
        done += 1
    if not done:
        raise ValueError(f"nessun disegno di {drawn} ha il suo manichino in {guide_}")
    return {"ok": not odd, "frames": done, "draw_again": odd, "out": out}


def pin(drawn, guide_, out, most=28):
    """a smooth shift, measured zone by zone on the patches of colour, takes every drawing onto its mannequin. Says how far each one was: a drawing that is
    still away did not follow the pose and has to be drawn again"""
    import cv2
    os.makedirs(out, exist_ok=True)
    before, after, again = {}, {}, []
    for name in sorted(n for n in os.listdir(drawn) if n.endswith(".png") and os.path.exists(os.path.join(guide_, n))):
        a, g = (np.asarray(Image.open(os.path.join(d, name)).convert("RGBA")).astype(np.float32) for d in (drawn, guide_))
        if a.shape != g.shape:
            raise ValueError(f"{name}: disegno e manichino hanno misure diverse, {a.shape[1]}x{a.shape[0]} e {g.shape[1]}x{g.shape[0]}")

        def patches(q):
            """saturation and warmth, without ink and light"""
            on, top = q[..., 3] > 100, q[..., :3].max(2)
            tone = q[..., :3] / np.maximum(top, 1)[..., None]
            v = np.where(on & (top > 66), 90 + 70 * tone[..., 1] - 60 * tone[..., 2] + 50 * tone[..., 0], 0)
            near = ndi.distance_transform_edt(~(on & (top > 66)), return_distances=False, return_indices=True)
            return np.where(on, v[tuple(near)], 0).astype(np.float32), on
        (pa, ma), (pg, mg) = patches(a), patches(g)
        k = a.shape[0] / 1056
        yy, xx = np.mgrid[:a.shape[0], :a.shape[1]].astype(np.float32)
        move, soft = np.zeros(a.shape[:2] + (2,), np.float32), lambda q: cv2.GaussianBlur(q, (0, 0), 5 * k).clip(0, 255).astype(np.uint8)
        base = soft(pg)
        small = [cv2.resize(q, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA) for q in (pa, pg)]           # first the whole figure, then zone by zone
        far = max(2, int(a.shape[0] * .06 / 4))
        score = cv2.matchTemplate(cv2.copyMakeBorder(small[0], far, far, far, far, cv2.BORDER_CONSTANT), small[1], cv2.TM_SQDIFF)
        gy, gx = np.unravel_index(int(score.argmin()), score.shape)
        move[..., 0], move[..., 1] = (gx - far) * 4, (gy - far) * 4
        for window, wide in ((121, 45), (71, 28), (41, 18)):
            now = soft(cv2.remap(pa, xx + move[..., 0], yy + move[..., 1], cv2.INTER_LINEAR))
            flow = cv2.calcOpticalFlowFarneback(base, now, None, .5, 4, int(window * k) | 1, 6, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN)
            w = ((mg | ma) * ndi.gaussian_filter((np.hypot(*np.gradient(base.astype(np.float32))) > 2).astype(np.float32), 6 * k) + 1e-3).astype(np.float32)
            blur = lambda q: cv2.GaussianBlur(q, (0, 0), wide * k)  # noqa: B023,E731
            move += np.dstack([blur(flow[..., i].clip(-most * k, most * k) * w) / np.maximum(blur(w), 1e-5) for i in (0, 1)])
        a[..., :3] *= a[..., 3:] / 255
        new = np.dstack([cv2.remap(a[..., i], xx + move[..., 0], yy + move[..., 1], cv2.INTER_CUBIC) for i in range(4)]).clip(0, 255)
        new[..., :3] = np.where(new[..., 3:] > 1, new[..., :3] * 255 / np.maximum(new[..., 3:], 1), 0).clip(0, 255)
        same = lambda p, q: float((p & q).sum() / max((p | q).sum(), 1))  # noqa: E731
        low = int(a.shape[0] * .55)                                                       # below the hips: hair is free to differ, legs are not
        before[name], after[name] = same(ma[low:], mg[low:]), same(new[low:, :, 3] > 100, mg[low:])
        if after[name] < .7:
            again.append(name)
        Image.fromarray(new.round().astype(np.uint8)).save(os.path.join(out, name))
    if not after:
        raise ValueError(f"nessun disegno di {drawn} ha il suo manichino in {guide_}")
    return {"ok": not again, "frames": len(after), "overlap_before": round(float(np.mean(list(before.values()))), 3), "overlap_after": round(float(np.mean(list(after.values()))), 3),
            "draw_again": again, "out": out}


def legs(done, guide_, swap, cloth=None, cut_at=None):
    """swap {"13": "1m", "22": "10"}: the legs of frame 13 become the ones of frame 1 in a mirror, those of 22 the ones of 10 as they are. From the hem down, or from
    cut_at (0 the top of the figure, 1 the soles) for trousers. cloth: colour of the skirt on the mannequin. Written over, the first version stays in <done>/first_legs.
    Seen from the front a walker repeats itself half a cycle later in a mirror, and a model that crosses the legs wrong does it on one half only"""
    if not cloth and cut_at is None:
        raise ValueError("serve il colore della gonna sul manichino (--cloth) o l'altezza del taglio (--cut)")
    first = os.path.join(done, "first_legs")
    os.makedirs(first, exist_ok=True)

    def load(folder, name):
        return np.asarray(Image.open(os.path.join(folder, name + ".png")).convert("RGBA")).astype(float)

    def original(name):
        p = os.path.join(first, name + ".png")
        return load(first if os.path.exists(p) else done, name)

    def like(q, colour, much=.14):
        tone, c = q[..., :3] / np.maximum(q[..., :3].max(2), 1)[..., None], np.array(colour, float)
        return (q[..., 3] > 128) & (q[..., :3].max(2) > 50) & (np.abs(tone - c / c.max()).max(2) < much)

    def hem(q, g):
        """a smooth line on the lowest points of the cloth that are near the hem of the mannequin: from column a to b"""
        h, w = g.shape[:2]
        rows = np.nonzero((g[..., 3] > 128).any(1))[0]
        if not cloth:
            y = rows[0] + cut_at * (rows[-1] - rows[0])
            x = np.nonzero((g[int(y)] > 128)[:, 3])[0]
            return np.full(w, y), x[0], x[-1]
        on = like(g, cloth)
        x = np.nonzero(on.sum(0) > .03 * h)[0]
        if len(x) < 8:
            raise ValueError("sul manichino non c'e' niente di quel colore")
        low = np.array([np.nonzero(on[:, i])[0].max() for i in x])
        mid = np.median(low)
        x, low = x[low > mid - .047 * h], low[low > mid - .047 * h]
        a, b = x.min(), x.max()
        inner = ndi.binary_erosion(on, iterations=max(2, h // 200)) & (q[..., 3] > 128) & (q[..., :3].max(2) > 66)
        mine = like(q, np.median(q[inner][:, :3], 0)) if inner.sum() > 50 else on
        pts = np.array([(i, np.nonzero(mine[:, i])[0].max()) for i in range(a + 3, b - 2) if mine[:, i].any()] or list(zip(x, low)), float)
        pts = pts[np.abs(pts[:, 1] - mid) < .037 * h] if (np.abs(pts[:, 1] - mid) < .037 * h).sum() > 8 else np.c_[x, low].astype(float)
        ok = np.ones(len(pts), bool)
        for n in range(6):
            line_ = np.polyfit(pts[ok, 0], pts[ok, 1], 2)
            off = pts[:, 1] - np.polyval(line_, pts[:, 0])
            new = (off > -.0055 * h) & (off < .0094 * h) if n else off > -.012 * h
            if new.sum() < 8:
                break
            ok = new
        return np.polyval(line_, np.clip(np.arange(w), a, b)), a, b

    def middle(m, y0, y1):
        c = [(np.nonzero(r)[0].min() + np.nonzero(r)[0].max()) / 2 for r in m[int(y0):int(y1)] if r.any()]
        return float(np.median(c)) if c else m.shape[1] / 2
    new = {}
    for name, source in swap.items():
        mirror, other = source.endswith("m"), source.rstrip("m")
        turned = (lambda q: q[:, ::-1]) if mirror else (lambda q: q)
        a, ga, b, gb = original(name), load(guide_, name), turned(original(other)), turned(load(guide_, other))
        h, w = a.shape[:2]
        u, (ys, xs) = h / 1280, np.mgrid[:h, :w].astype(float)
        la, x0, x1 = hem(a, ga)
        lb, z0, z1 = hem(b, gb)
        ma, mb = np.median(la[x0:x1]), np.median(lb[z0:z1])
        on, og = b[..., 3] > 128, ga[..., 3] > 128
        fa, fb = np.nonzero(og.any(1))[0].max(), np.nonzero(on.any(1))[0].max()
        size = (fb - mb) / (fa - ma)
        thigh = middle(on & (xs > z0 - 4) & (xs < z1 + 4), mb + 12 * u, mb + 50 * u) - middle(og & (xs > x0 - 4) & (xs < x1 + 4), ma + 12 * u, ma + 50 * u)
        foot = middle(on, fb - 36 * u * size, fb) - middle(og, fa - 36 * u, fa)
        k = np.clip((ys - ma) / (fa - ma), 0, 1)
        xx = xs + thigh * (1 - k) + foot * k                                              # the thighs stay under the hem, the foot goes where the mannequin has it
        ink = 6 * u if cloth else 0
        start = np.interp(xx.ravel(), np.arange(w), lb).reshape(h, w) + 1.5 * ink
        yy = start + np.maximum(ys - la[None] - ink, 0) * (fb - start) / (fa - la[None] - ink)
        if not cloth:                                                                     # trousers go on above the cut: both edges meet the ones of this drawing, then let go
            row, near = int(round(ma)), a[..., 3] > 128
            mine, theirs = near[row], on[int(round(mb))]
            (m0, m1), (t0, t1) = ((np.nonzero(r)[0][[0, -1]] if r.any() else e) for r, e in ((mine, (x0, x1)), (theirs, (z0, z1))))
            meet = t0 + (xs - m0) * (t1 - t0) / max(m1 - m0, 1)
            hold = ease(1, 0, (ys - ma) / (.35 * (fa - ma)))
            xx = np.where(ys >= ma, meet * hold + xx * (1 - hold), xx)
        b[..., :3] *= b[..., 3:] / 255
        a = a.copy()
        a[..., :3] *= a[..., 3:] / 255
        leg = np.dstack([ndi.map_coordinates(b[..., c], (yy, xx), order=1) for c in range(4)])
        under = ((ys > la + ink) & (xs > x0 - 4) & (xs < x1 + 4)) | (ys > ma + 70 * u)
        k = ndi.gaussian_filter(under.astype(float), .7)[..., None]
        o = a * (1 - k) + leg * k
        if cloth:                                                                         # the corner of the other hem, left behind as a tooth of ink
            r = max(3, round(18 * u))
            disc = np.hypot(*np.mgrid[-r:r + 1, -r:r + 1]) <= r
            m, near = o[..., 3] > 100, (ys > la + ink + 1) & (ys < ma + 80 * u) & (xs > x0 - 30 * u) & (xs < x1 + 30 * u)
            whole = ndi.binary_opening(m, disc)
            o[ndi.binary_dilation(m & ~whole & near, iterations=2) & ~whole & near] = 0
        alpha = o[..., 3:]
        o[..., :3] /= np.maximum(alpha / 255, 1e-3)
        new[name] = Image.fromarray(o.clip(0, 255).round().astype(np.uint8), "RGBA")
    for name, im in new.items():
        keep = os.path.join(first, name + ".png")
        if not os.path.exists(keep):
            Image.open(os.path.join(done, name + ".png")).save(keep)
        im.save(os.path.join(done, name + ".png"))
    return {"ok": True, "frames": sorted(new), "first": first}


def tint(drawn, out, colours, guide_=None, strict=()):
    """colours {"skin": [[drawn r, g, b], [wanted r, g, b], [on the mannequin r, g, b]], ...}. Every pixel is multiplied, so ink and blacks stay ink and blacks.
    With the mannequin and the third colour a material is looked for near where it really is: jeans in the shade are not taken for a dark sweater.
    strict: names of materials that never appear far from their place on the mannequin, usually skin and white. What is left there (a light along the edge, copied from the reference) becomes the flat tone of the cloth it lies on"""
    c = json.load(open(colours, encoding="utf-8")) if isinstance(colours, str) else colours
    was, want = (np.array([p[k] for p in c.values()], float) for k in (0, 1))
    os.makedirs(out, exist_ok=True)
    done, missing = 0, set()
    for name in sorted(n for n in os.listdir(drawn) if n.endswith(".png")):
        a = np.asarray(Image.open(os.path.join(drawn, name)).convert("RGBA")).astype(float)
        rgb, on = a[..., :3], a[..., 3] > 40
        top = rgb.max(2)
        sure = on & (top > 66)
        if not sure.any():
            continue
        tone = rgb / np.maximum(top, 1)[..., None]
        kind = (((tone[:, :, None] - was / was.max(1, keepdims=True)) ** 2).sum(3) + 2e-4 * np.abs(top[..., None] - was.max(1)))
        if guide_ and os.path.exists(os.path.join(guide_, name)):
            g = np.asarray(Image.open(os.path.join(guide_, name)).convert("RGBA").resize(on.shape[::-1], 0)).astype(float)
            tall_ = g[..., :3] / np.maximum(g[..., :3].max(2), 1)[..., None]
            owners = {k: np.array(p[2], float) for k, p in enumerate(c.values()) if len(p) > 2}
            if len(owners) > 1:
                who = np.array(list(owners))[(((tall_[:, :, None] - np.array([v / v.max() for v in owners.values()])) ** 2).sum(3)
                                                       + .4 * ((g[..., :3].max(2)[..., None] - np.array([.8 * v.max() for v in owners.values()])) / 255) ** 2).argmin(2)]
                for k in owners:
                    here = (who == k) & (g[..., 3] > 128)
                    if here.sum() > 50:
                        kind[..., k] += (.035 if here.sum() > .08 * (g[..., 3] > 128).sum() else .1) * np.clip(ndi.distance_transform_edt(~here) / (.05 * on.shape[0]) - .5, 0, 1)
        stray, place = np.zeros(on.shape, bool), None
        if strict and guide_ and len(owners) > 1:
            solid_ = g[..., 3] > 128
            place = who[tuple(ndi.distance_transform_edt(~solid_, return_distances=False, return_indices=True))]
            first = kind.argmin(2)
            for k, label in enumerate(c):
                if label in strict and k in owners:
                    here = ndi.binary_opening((who == k) & solid_, iterations=2)
                    stray |= (first == k) & (ndi.distance_transform_edt(~here) > .014 * on.shape[0] if here.any() else True)
            stray = ndi.binary_dilation(ndi.binary_opening(stray & sure), iterations=3) & sure
        kind = kind.argmin(2)
        kind = ndi.median_filter(kind[tuple(ndi.distance_transform_edt(~sure, return_distances=False, return_indices=True))], 3)
        if place is not None:
            kind = np.where(stray, place, kind)
        new, total = np.zeros_like(rgb), np.zeros(top.shape)
        for k, label in enumerate(c):
            m = (kind == k) & on
            if m.sum() < 30:
                missing.add(label) if done == 0 else None
                continue
            keep = m & sure & ~stray
            v = rgb[keep] if keep.sum() > 30 else rgb[m]
            tall, edge = np.histogram(v.max(1), 48)
            flat = np.median(v[np.abs(v.max(1) - edge[np.argmax(ndi.gaussian_filter1d(tall.astype(float), 1.2))]) < 9], 0)       # the flat tone, not its shadow
            w = ndi.gaussian_filter(m.astype(float), .8)
            plain = want[k] * (top / max(flat.max(), 8))[..., None]                       # mostly by its light alone: a shade that leans to another hue stays the same cloth
            if stray.any():
                plain = np.where(stray[..., None], want[k], plain)
                rgb_ = np.where(stray[..., None], flat, rgb)
            else:
                rgb_ = rgb
            new += (.7 * plain + .3 * rgb_ * (want[k] / np.maximum(flat, 8))) * w[..., None]
            total += w
        a[..., :3] = np.where(on[..., None], new / np.maximum(total, 1e-3)[..., None], rgb)
        Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(os.path.join(out, name))
        done += 1
    if not done:
        raise ValueError(f"nessun disegno in {drawn}")
    return {"ok": True, "frames": done, "not_seen": sorted(missing), "out": out}
