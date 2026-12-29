"""Walk cycles from the approved drawings: one 3D motion, projected in every direction.

No frame is generated. The limbs of the approved drawings are bent along their bones, so face, sizes, colours and ink
stay the same in every frame, and the cycle can have as many frames as wanted. The motion is one for all the views:
angles in the plane of the step, turn of shoulders and pelvis, bend of the spine, weight. Side views fold the limbs in
the picture plane; front and back views project the same angles in depth (foreshortening, size, shade, overlap).
Specs: references/camminata.example.json (drawings) and references/passo.example.json (motion)."""
import functools
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as ndi
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

from . import decal, follow

REF = 630.                                                                # the constants were tuned on a figure this tall
TAU = 2 * np.pi


def _smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def _over(base, top):
    return top + base * (1 - top[..., 3:])


def _crumbs(part, cut, ink):
    """a mask around an arm also takes slivers of what is beside it (trousers behind a fist, sky under a cuff): small patches of another colour on
    the line of the cut. Away with them and with the ink further than `ink` pixels from the arm"""
    paint = (part[..., 3] > .9) & (part[..., :3].max(2) > 70)
    lab, n = ndi.label(paint)
    if n < 2:
        return part
    area = np.bincount(lab.ravel())[1:]
    tone = np.stack([ndi.mean(part[..., i], lab, range(1, n + 1)) for i in range(3)], 1)
    big = area > .03 * area.sum()
    far = np.abs(tone[:, None] - tone[big][None]).max(2).min(1) > 60
    touch = np.isin(np.arange(1, n + 1), lab[cut])
    gone = np.r_[False, far & ~big & touch][lab]
    keep = (ndi.distance_transform_edt(~(paint & ~gone)) <= ink) | (ndi.distance_transform_edt(~cut) > 2 * ink)
    return part * ndi.gaussian_filter((keep & ~ndi.binary_dilation(gone, iterations=2)).astype(np.float32), .6)[..., None]


def _whole(part):
    """without the little pieces that the mask of the arm cut off (the ink of the trousers between hand and hip)"""
    lab, n = ndi.label(part[..., 3] > .3)
    if n < 2:
        return part
    area = np.bincount(lab.ravel())
    area[0] = 0
    return part * ~ndi.binary_dilation((area < .02 * area.max())[lab] & (lab > 0), iterations=2)[..., None]


def _sample(img, x, y):
    """bilinear reading; where the layer is empty nothing is computed"""
    out = np.zeros((*np.broadcast_shapes(x.shape, y.shape), img.shape[2]), img.dtype)
    full = img.any(2)
    r, c = np.nonzero(full.any(1))[0], np.nonzero(full.any(0))[0]
    if not len(r):
        return out
    x, y = np.broadcast_to(x, out.shape[:2]), np.broadcast_to(y, out.shape[:2])
    k = (x > c[0] - 1) & (x < c[-1] + 1) & (y > r[0] - 1) & (y < r[-1] + 1)
    at = [y[k], x[k]]
    for i in range(img.shape[2]):
        out[..., i][k] = ndi.map_coordinates(img[..., i], at, order=1, mode="constant")
    return out


class Motion:
    """t in turns: 0 = open step, this leg in front. Angles in degrees from straight down, positive forward."""

    def __init__(self, spec):
        odd = {"follow", "flex"} & set(spec)
        if odd:
            raise ValueError(f"{', '.join(sorted(odd))}: va in ogni vista, non nel movimento (sono pixel di quel disegno)")
        self.k = np.asarray(spec["legs"], float)                          # thigh, shin, foot at equal intervals from t = 0
        n = len(self.k)
        self.leg_at = CubicSpline(np.arange(n + 1) / n, np.vstack([self.k, self.k[:1]]), bc_type="periodic")
        self.arm = {"upper": [-5, 30], "fore": [27, 27], "delay": .08, "hand_drag": 15, **spec.get("arms", {})}
        self.turn = {"shoulders": 16, "pelvis": 9, "delay": .04, **spec.get("turn", {})}
        self.tilt = {"shoulders": 2.4, "pelvis": 2.6, "sway": 7.5, **spec.get("weight", {})}
        self.look = {"phase": .667, "head": 11, "gaze": 1, "hold": 3, "delay": .07, "lid": .25, "blink": .5, **spec.get("look", {})}
        self.lean = {"pelvis": 3., "chest": 4.2, "head": -.5, "bounce": 2.4, **spec.get("spine", {})}

    def leg(self, t):
        return self.leg_at(t % 1)

    def arm_angles(self, t):
        """upper arm, forearm, hand of the arm on the side of the leg at phase t; each one follows late the one that drags it"""
        f, a = TAU * t, self.arm
        fore = a["fore"][0] - a["fore"][1] * np.cos(f - TAU * a["delay"])
        return a["upper"][0] - a["upper"][1] * np.cos(f), fore, fore - a["hand_drag"] * np.sin(f - TAU * a["delay"] * 1.5)

    def shoulders(self, t):
        return self.turn["shoulders"] * np.cos(TAU * (t - self.turn["delay"]))

    def pelvis(self, t):
        return self.turn["pelvis"] * np.cos(TAU * t)

    def spine(self, t):
        """pelvis, chest, head: two swings per cycle, the head makes up for the chest and arrives last"""
        f, s = 2 * TAU * t, self.lean
        b = s["bounce"]
        return s["pelvis"] + .67 * b * np.cos(f - .5), s["chest"] + b * np.cos(f - 1.1), s["head"] + 1.08 * b * np.cos(f - 2.2)

    def tilts(self, t):
        """shoulders and pelvis lean opposite ways, towards and away from the leg that carries the weight"""
        return -self.tilt["shoulders"] * np.cos(TAU * (t - .4)), self.tilt["pelvis"] * np.cos(TAU * (t - .333))

    def glance(self, t):
        """eyes (-1..1, right of the picture positive), head (degrees), lids (0 open, 1 closed). The eyes jump and stay, the
        head follows late, the lids drop while the eyes cross"""
        k = self.look
        side = lambda v: np.tanh(k["hold"] * np.cos(TAU * (v - k["phase"]))) / np.tanh(k["hold"])  # noqa: E731
        cross = min(abs((t - k["phase"] - q + .5) % 1 - .5) for q in (.25, .75))
        return k["gaze"] * side(t), k["head"] * side(t - k["delay"]), k["lid"] + k["blink"] * np.exp(-(cross / .045) ** 2)


def look(img, head, glance):
    """draw the eyes and turn the head of a drawing. The outline of the head stays, what is inside slides on a rounded solid"""
    gaze, yaw, lid = glance
    h, w = img.shape[:2]
    for e in head.get("eyes", []):
        q = np.asarray(e["shape"], float)
        x0, y0 = np.maximum(np.floor(q.min(0)) - 6, 0).astype(int)
        x1, y1 = np.minimum(np.ceil(q.max(0)) + 7, [w, h]).astype(int)
        k, size = 4, ((x1 - x0) * 4, (y1 - y0) * 4)
        px = lambda p: [((x - x0) * k, (y - y0) * k) for x, y in p]  # noqa: E731
        hole = Image.new("L", size)
        ImageDraw.Draw(hole).polygon(px(q), fill=255)
        eye = Image.new("RGB", size, tuple(e.get("white", (250, 250, 250))))
        d = ImageDraw.Draw(eye)
        cx, cy, r = e["pupil"]
        cx += abs(gaze) * e["travel"][int(gaze > 0)]
        d.ellipse(px([(cx - r, cy - r), (cx + r, cy + r)])[0] + px([(cx + r, cy + r)])[0], fill=(8, 6, 6))
        d.ellipse(px([(cx - r * .45, cy - r * .7)])[0] + px([(cx + r * .1, cy - r * .3)])[0], fill=(235, 225, 220))
        top, low = q[:, 1].min(), q[:, 1].max()
        y, tilt = top + lid * (low - top), e.get("lid_tilt", 0)
        line = [(x0 - 9, y - tilt * (x1 - x0) / 2), (x1 + 9, y + tilt * (x1 - x0) / 2)]
        d.polygon(px([(x0 - 9, y0 - 30), (x1 + 9, y0 - 30), line[1], line[0]]), fill=tuple(head["skin"]))
        d.line(px(line), fill=(12, 8, 8), width=int(k * e.get("ink", 3)))
        s = ((x1 - x0), (y1 - y0))
        a = np.asarray(hole.resize(s, Image.BOX)).astype(np.float32)[..., None] / 255
        img = img.copy()
        box = img[y0:y1, x0:x1]
        box[..., :3] = box[..., :3] * (1 - a) + np.asarray(eye.resize(s, Image.BOX)) * a
    if not head.get("shape") or not yaw:
        return img
    sh = np.asarray(head["shape"], float)                                     # (height, half width) of the head
    top, low = int(sh[0, 0]), min(h, int(sh[-1, 0]))
    y, x = np.mgrid[top:low, 0:w].astype(float)
    a = np.interp(y[:, 0], sh[:, 0], sh[:, 1])[:, None]
    u, turn = x - head["axis"], np.sin(np.radians(yaw))
    move = head["half_depth"] * turn * np.clip(1 - (u / a) ** 2, 0, 1) ** 1.2     # flat at the edge: the ink there keeps its thickness
    if head.get("nose"):                                                       # it sticks out: it slides more than the cheeks
        nx, ny, nr = head["nose"]
        move += .32 * head["half_depth"] * turn * np.exp(-((u - move + head["axis"] - nx) ** 2 + (y - ny) ** 2) / (2 * nr ** 2)) * (np.abs(u) < a)
    if head.get("ears"):                                                       # the ear on the side we turn to hides, the other comes round
        e0, e1 = head["ears"]
        band = _smooth((y - e0 + 6) / 12) * _smooth((e1 + 6 - y) / 12)
        k = 1 - np.sign(u) * turn * head.get("ear_turn", 1.6) * band
        out = np.abs(u) >= a
        move = np.where(out, (np.abs(u) - a) * (1 - 1 / k) * np.sign(u), move)
    fade = np.minimum(1, (low - y) / max(1, .12 * (low - top)))
    img = img.copy()
    img[top:low] = _sample(img, x - move * fade, y)
    return img


def axis(start, lengths, angles, before, after, soft, step=1.):
    """centre line of a limb: angles = before the first joint, one per bone, after the last joint; bends are rounded"""
    s = np.arange(-before, sum(lengths) + after, step)
    a, k = np.full(len(s), np.radians(angles[0])), 0.
    for i in range(1, len(angles)):
        a += np.radians(angles[i] - angles[i - 1]) * _smooth((s - k) / (2 * soft) + .5)
        k += lengths[i - 1] if i - 1 < len(lengths) else 0
    d = np.stack([np.sin(a), np.cos(a)], 1)
    p = np.cumsum(d, 0) * step
    return s, p - p[int(round(before / step))] + np.asarray(start, float), d


def ribbon(layer, src, dst, reach):
    """bend a layer from one centre line to another: distances along the bone and across it do not change"""
    h, w = layer.shape[:2]
    (_, p0, d0), (_, p1, d1) = src, dst
    lo = np.maximum(np.floor(p1.min(0) - reach), 0).astype(int)
    hi = np.minimum(np.ceil(p1.max(0) + reach), [w, h]).astype(int)
    out = np.zeros_like(layer)
    if (hi <= lo).any():
        return out
    x, y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]))
    q = np.stack([x.ravel(), y.ravel()], 1).astype(float)
    _, i = cKDTree(p1).query(q)
    r = q - p1[i]
    across, along = r[:, 0] * d1[i, 1] - r[:, 1] * d1[i, 0], (r * d1[i]).sum(1)
    m = p0[i] + across[:, None] * np.stack([d0[i, 1], -d0[i, 0]], 1) + along[:, None] * d0[i]
    out[lo[1]:hi[1], lo[0]:hi[0]] = _sample(layer, m[:, 0].reshape(x.shape), m[:, 1].reshape(x.shape))
    return out


def _open(path):
    a = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    a[..., 3] /= 255
    a[..., :3] *= a[..., 3:]                                               # premultiplied: layers add up without dark rims
    return a


def _mask(shape, poly, soft=.8):
    h, w = shape[:2]
    m = Image.new("L", (w * 2, h * 2))
    ImageDraw.Draw(m).polygon([(x * 2, y * 2) for x, y in poly], fill=255)
    return np.asarray(m.resize((w, h), Image.BOX).filter(ImageFilter.GaussianBlur(soft))).astype(np.float32) / 255


def _angles(pts):
    p = np.asarray(pts, float)
    d = p[1:] - p[:-1]
    return np.hypot(*d.T), np.degrees(np.arctan2(d[:, 0], d[:, 1]))


class Profile:
    """facing right, sharp profile or three quarters. image: the approved drawing; body: the same without arms and legs (belt included).
    three quarters: `far_hip` is where the other leg starts; `far_arm`, `far_leg` are drawings of their own when the two sides differ (a ring,
    a bangle, a glove, a tattoo). They fall back to the near ones.
    A trunk that is alive, all in the view: `chest` {"open": 1, "near": x, "far": x}: the shoulders turn and the chest, between its near and far
    edge, opens and closes with them; the pelvis does the opposite. `tilt` [[height, degrees, delay], ...]: shoulders and hips lean one
    against the other. `squash` [pixels, delay]: at every step the trunk gives way and comes back, the head the most.
    `life` (1 = natural, .5 = stiff and dry, 1.5 = soft and heavy) fills in the ones that are missing, sized on the figure"""

    def __init__(self, spec, base, motion):
        self.m, self.s = motion, spec
        img = _open(os.path.join(base, spec.get("image", spec["body"])))
        self.shape = img.shape
        self.u = u = spec["height"] / REF
        self.body = _open(os.path.join(base, spec["body"]))
        if spec.get("life"):
            self.s = {**self._life(spec["life"]), **spec}
        self.part = {}
        for k in ("leg", "arm", "far_leg", "far_arm"):
            if k not in spec:
                self.part[k] = self.part[k[4:]]
                continue
            ln, an = _angles(spec[k]["joints"])
            near = _open(os.path.join(base, spec[k]["image"])) if "image" in spec[k] else img * _mask(img.shape, spec[k]["mask"])[..., None]
            before = [0 if k.endswith("leg") else an[0]]                          # above the hip the pelvis does not follow the thigh
            line = axis(spec[k]["joints"][0], ln, [*before, *an, an[-1]], 70 * u, 120 * u, 17 * u)
            yy, xx = np.where(near[::4, ::4, 3] > .1)                         # how far the drawing goes from its bone
            far = cKDTree(line[1]).query(np.stack([xx, yy], 1) * 4.)[0].max() if len(xx) else 0
            self.part[k] = (near, ln, an, line, far + 6)
        self.foot = np.asarray(spec["leg"]["foot"], float)                  # heel, ball, toe: what touches the ground
        g = np.arange(0, 1, 1 / 48)
        raw = np.array([max(self._ground(self._leg(t, 1)), self._ground(self._leg(t + .5, -1))) for t in g])
        self.low = CubicSpline(np.r_[g, 1], np.r_[(q := ndi.gaussian_filter1d(raw, 2.4, mode="wrap")), q[0]], bc_type="periodic")
        open_ = max(abs(np.tan(np.radians(motion.leg(t)[0]))) for t in np.arange(follow.N) / follow.N)
        self.follow = follow.Follow(self.body, spec.get("follow", []), base, open_).drive(self._path)
        mk = spec.get("mark")
        if mk:
            f = np.asarray(Image.open(os.path.join(base, mk["image"])).convert("RGB")).astype(np.float32)
            self.mark = (f, _mask(f.shape, mk["mark"], .3))

    def _life(self, n):
        """starting values for a trunk that is not a board: seen on three very different characters"""
        sp, k = self.s["spine"], n * self.s["height"] / 1250
        x = np.nonzero(self.body[int((sp["shoulder"] + sp["waist"]) / 2), :, 3] > .5)[0]
        if not len(x):
            raise ValueError("life: the body has no trunk between shoulder and waist")
        return {"chest": {"open": n, "near": int(x[0]), "far": int(x[-1])}, "squash": [7 * k, .08],
                "tilt": [[sp["head"], -2.5 * n, .30], [sp["neck"], -1.2 * n, .27], [sp["shoulder"], 5 * n, .20], [sp["waist"], 0, .2], [sp["hip"], -3.5 * n, .17]],
                "flex": [[sp["head"], 3 * k, .12], [sp["shoulder"], -4 * k, .06], [sp["waist"], 3 * k, .03], [sp["hip"], 9 * k, 0]]}

    def _path(self, x, y):
        """where a point of the body goes during the cycle: what hangs from it is dragged along this line"""
        res = []
        for t in np.arange(follow.N) / follow.N:
            px, py = self._at(x, y, self._spine(t))
            res.append((px, py - float(self.low(t))))
        return np.array(res)

    def _thighs(self, t):
        return np.tan(np.radians([self.m.leg(t)[0], self.m.leg(t + .5)[0]]))

    def _leg(self, t, side):
        k = "leg" if side > 0 or "far_leg" not in self.s else "far_leg"
        _, ln, an, src, _ = self.part[k]
        a, b, f = self.m.leg(t)
        v = (self.m.leg(t + .008)[1] - self.m.leg(t - .008)[1]) / .096
        lag = np.clip(-v * .13, -8, 8) * self.s["leg"].get("loose", 1)      # wide hems and heavy cloth arrive late
        x, y = self.s["leg"]["joints"][0] if side > 0 else self.s.get("far_hip", self.s[k]["joints"][0])
        dx = side * self.s.get("hip_half", 34 * self.u) * np.sin(np.radians(self.m.pelvis(t if side > 0 else t - .5)))
        hip = follow.flex(self.s.get("flex"), self.shape[0], t if side > 0 else t - .5)[int(y)]
        cut = .32 * ln[1]
        s, p, d = axis((x + dx + hip, y), [ln[0], ln[1] - cut, cut], [0, a, b - .3 * lag, b + lag, an[-1] + f - self.s[k].get("foot_angle", self.s["leg"].get("foot_angle", 0))],
                       70 * self.u, 120 * self.u, 17 * self.u)
        if hip:                                                                # the hips go sideways, the foot on the ground does not
            p = p - np.outer(hip * _smooth(s / sum(ln)), [1, 0])
            d = np.gradient(p, axis=0)
            d /= np.hypot(*d.T)[:, None]
        return s, p, d

    def _ground(self, line):
        _, ln, _, src, _ = self.part["leg"]
        n = float(sum(ln))
        k0, k1 = np.searchsorted(src[0], n), np.searchsorted(line[0], n)
        far = int(60 * self.u)
        d0, d1 = src[2][k0 + far], line[2][k1 + far]
        r = self.foot - src[1][k0]
        return float((line[1][k1] + (r @ [d0[1], -d0[0]])[:, None] * [d1[1], -d1[0]] + (r @ d0)[:, None] * d1)[:, 1].max())

    def _turn(self, t):
        return self.s.get("shoulder_half", 46 * self.u) * np.sin(np.radians(self.m.shoulders(t))) * .7

    def _spine(self, t):
        """for every row: slope, sideways and vertical shift, and how far the near and the far edge of the trunk go"""
        sp, h = self.s["spine"], self.shape[0]
        p, c, q = np.radians(self.m.spine(t))
        y = np.arange(h, dtype=float)
        th = np.interp(y, [sp["head"], sp["neck"], sp["shoulder"], sp["waist"], sp["hip"]], [q, .8 * q + .2 * c, c, .6 * p, 0])
        th = ndi.uniform_filter1d(th, max(1, int(25 * self.u)))
        dx = np.cumsum(th[::-1])[::-1]                                       # the higher, the further it has moved
        dx = dx - dx[int(sp["hip"])] + follow.flex(self.s.get("flex"), h, t)
        dy = near = far = np.zeros(h)
        if self.s.get("tilt"):
            th = th + np.radians(follow.flex(self.s["tilt"], h, t))
        if self.s.get("squash"):
            n, late = self.s["squash"]
            dy = n * np.interp(y, [sp["head"], sp["hip"]], [1, 0]) * np.cos(2 * TAU * (t - late))
        k = self.s.get("chest")
        if k:
            up = np.interp(y, [sp["neck"] - 20 * self.u, sp["shoulder"], .4 * sp["shoulder"] + .6 * sp["waist"], sp["waist"]], [0, 1, .75, 0])
            low = np.interp(y, [sp["waist"], sp["hip"]], [0, 1])
            a = k.get("open", 1)
            hips = self.s.get("hip_half", 34 * self.u) * np.sin(np.radians(self.m.pelvis(t)))
            near, far = a * (-self._turn(t) * up + hips * low), a * (.7 * self._turn(t) * up - hips * low)
        return th, dx, sp["x"], dy, near, far

    def _wide(self, x, near, far):
        k = self.s.get("chest")
        if not k:
            return 0.
        u = np.clip((x - k["near"]) / (k["far"] - k["near"]), 0, 1)
        return near * (1 - u) + far * u

    def _at(self, x, y, field):
        """where a point of the trunk goes"""
        th, dx, cx, dy, near, far = field
        i = min(max(int(y), 0), len(dx) - 1)
        x = x + self._wide(x, near[i], far[i])
        return x + dx[i], y + th[i] * (x - cx) + dy[i]

    def _bent(self, img, field):
        th, dx, cx, dy, near, far = (v[:, None] if isinstance(v, np.ndarray) else v for v in field)
        y, x = np.mgrid[0:self.shape[0], 0:self.shape[1]].astype(float)
        x = x - dx
        y = y - th * (x - cx) - dy
        return _sample(img, x - self._wide(x, near, far), y)

    def frame(self, t, mirror=False):
        m, s, u = self.m, self.s, self.u
        field = self._spine(t)
        turn = 0 if s.get("chest") else self._turn(t)                             # a chest that opens carries its shoulders along
        back, loose, body, front = self.follow.layers(t, self._thighs(t))
        out = np.zeros(self.shape, np.float32) if back is None else self._bent(back, field)
        shade = np.array([s.get("far_shade", .8)] * 3 + [1], np.float32)
        lim = []
        for k, joint, dx, phase in (("arm", s["arm"].get("pivot", s["arm"]["joints"][0]), -turn, t), ("far_arm", s["far_shoulder"], turn * .7, t + .5)):
            at = self._at(joint[0] + dx, joint[1], field)
            a = m.arm_angles(phase)
            part = self.part[k]
            lim.append(ribbon(part[0], part[3], axis(at, part[1], [a[0], *a[:2], a[2]], 70 * u, 120 * u, 17 * u), part[4]))
        far, near = self.part["far_leg"], self.part["leg"]
        for layer in (lim[1] * shade, ribbon(far[0], far[3], self._leg(t + .5, -1), far[4]) * shade, ribbon(near[0], near[3], self._leg(t, 1), near[4])):
            out = _over(out, layer)
        if loose is not None:
            out = _over(out, self._bent(loose, field))
        if s.get("mark"):
            body = self._marked(body, 80 - m.shoulders(t), mirror)
        if s.get("head"):
            body = look(body, s["head"], m.glance(t))
        if front is not None:                                                    # a lock over the eyes stays over the eyes
            body = _over(body, front)
        out = _over(_over(out, self._bent(body, field)), lim[0])
        out = ndi.shift(out, (s["ground"] - float(self.low(t % 1)), 0, 0), order=1)
        return out[:, ::-1] if mirror else out

    def _marked(self, body, yaw, mirror):
        """the print turns with the shoulders; in the mirrored view it is projected again, never flipped"""
        k, (f, a) = self.s["mark"], self.mark
        ax = k["axis"]
        if mirror:
            f, a, ax = f[:, ::-1], a[:, ::-1], f.shape[1] - 1 - ax
        if yaw > 96:
            return body
        o, al = decal.project(f, a, ax, k["rows"], k["edge"], np.radians(yaw), np.zeros(self.shape), k.get("dy", 0), k.get("slant", 0), ss=2)
        al = (al * (body[..., 3] > .5)).astype(np.float32)[..., None]
        return body * (1 - al) + np.dstack([o[..., :3] * (body[..., 3:] > .5), al]).astype(np.float32)


class Facing:
    """front (depth = 1) or back (depth = -1). Every limb is read row by row, with the length and the width it has in depth"""

    def __init__(self, spec, base, motion, low, low_height):
        self.m, self.s, self.low, self.low_height = motion, spec, low, low_height
        img = _open(os.path.join(base, spec["image"]))
        self.shape, self.u = img.shape, spec["height"] / REF
        if spec.get("flex") and max(spec["flex"])[0] < spec["ground"]:               # whatever the hips do, the feet stay on the ground
            self.s = {**spec, "flex": [*spec["flex"], [spec["ground"], 0, 0]]}
        self.d = 1 if spec["facing"] == "front" else -1
        h, w = img.shape[:2]
        self.y, self.x = np.mgrid[0:h, 0:w].astype(float)
        mk = {k: _mask(img.shape, spec[k]["mask"]) for k in ("arm_left", "arm_right", "leg_left", "leg_right")}
        arms = np.maximum(mk["arm_left"], mk["arm_right"])
        solid, n = img[..., 3] > .5, max(1, int(13 * self.u))               # as wide as the shoulders may open
        cut = ndi.binary_dilation(arms > .5, iterations=3) & ndi.binary_dilation((arms <= .5) & solid, iterations=5)
        self.part = {k: _crumbs(img * mk[k][..., None], cut, 5 * self.u) for k in ("arm_left", "arm_right")}
        for k in ("leg_left", "leg_right"):
            self.part[k] = _whole(img * (mk[k] * (1 - arms))[..., None])
            self.part[k + "_shoe"] = img * (_mask(img.shape, spec[k]["shoe"]) * (1 - mk[k]))[..., None]
        self.body = _whole(img * ((1 - arms) * np.clip(spec["crotch"] + 1.5 - self.y, 0, 1))[..., None])
        edge = ndi.binary_dilation((arms > .5) & solid, iterations=n) & ndi.binary_dilation((arms <= .5) & solid, iterations=n)
        edge &= solid & (self.y < spec["waist"] - 30 * self.u)
        e = ndi.gaussian_filter(edge.astype(np.float32), .8)[..., None]
        low_mask = [q.get("name", "?") for q in spec.get("follow", []) if "mask" in q and max(v for _, v in q["mask"]) > spec["crotch"] + 2]
        if low_mask:
            raise ValueError(f"{', '.join(low_mask)}: di fronte e di spalle il corpo finisce al cavallo ({spec['crotch']}): per una gonna lunga serve un disegno a parte (image) con behind: false")
        self.follow = follow.Follow(self.body, spec.get("follow", []), base).drive(self._path)
        limb = self.part["arm_left"] + self.part["arm_right"]                       # behind the armpit goes on the arm: never a hole, nor a smear of shirt
        paint = (limb[..., 3] > .9) & (limb[..., :3].max(2) > 70)
        at = ndi.distance_transform_edt(~paint, return_distances=False, return_indices=True)
        self.under = np.dstack([ndi.gaussian_filter(limb[..., :3][tuple(at)], (3 * self.u, 3 * self.u, 0)) * .8 * e, e])

    def _limb(self, name, angles, reach, back):
        s, u = self.s[name], self.u
        j = np.asarray(s["joints"], float)
        yj, xj = j[:, 1], j[:, 0]
        ss = np.arange(yj[0], yj[-1] + 60 * u, .5)
        a = np.full(len(ss), np.radians(angles[0]))
        for i in range(1, len(angles)):
            a += np.radians(angles[i] - angles[i - 1]) * _smooth((ss - yj[i]) / (22 * u) + .5)
        dz = np.sin(a) * self.d
        dy = np.cos(a) + dz * (.17 if self.d > 0 else .07)                    # the camera looks slightly down
        z = np.cumsum(dz) * .5 + (42 * u * np.sin(np.radians(angles[0])) * self.d if "leg" in name else 0)
        ramp = _smooth((ss - yj[0]) / (70 * u))
        size = 1 + z / (620 * u) * ramp
        yt = np.maximum.accumulate(yj[0] + (np.cumsum(dy) - dy[0]) * .5 + np.arange(len(ss)) * 1e-4)
        row = np.arange(self.shape[0], dtype=float)
        src = np.where(row < yj[0], row, np.interp(row, yt, ss, left=yj[0]))
        q = np.interp(src, ss, size)[:, None]
        o = _sample(self.part[name], np.interp(src, yj, xj)[:, None] + (self.x - np.interp(src, yj, reach)[:, None]) / q,
                    np.repeat(src[:, None], self.shape[1], 1))
        lean = np.interp(src, ss, -dz * ramp)                                 # what faces the ground is darker
        o[..., :3] *= (1 - .34 * np.clip(lean, 0, 1) - .08 * back * np.interp(src, ss, ramp))[:, None, None]
        end = yj[-1]
        return o, float(np.interp(end, ss, yt)), float(np.interp(end, ss, size)), float(np.interp(end, ss, z))

    def _shoe(self, name, x1, y1, size, pitch, back):
        s, u, p = self.s[name], self.u, np.radians(pitch)
        x0, y0 = s["joints"][-1]
        if self.d > 0:
            q, nx = 1 + .75 * max(0, -np.sin(p)) - .55 * max(0, np.sin(p)), .9
            y1 -= (5 + 26 * max(0, q - 1)) * u
            y0 -= 5 * u
        else:
            q, nx = 1 + .5 * max(0, -np.sin(p)), 1.
        o = _sample(self.part[name + "_shoe"], x0 + (self.x - x1) / (size * nx), y0 + (self.y - y1) / (size * q))
        o[..., :3] *= 1 - .1 * back
        length = 84 * u * size * (np.sin(-p) - .07 * np.cos(p))
        if self.d < 0 and length > 24 * u:                                    # heel up, seen from behind: that is the sole
            o = self._sole(x1, y1, size * u, length, p, self.s.get("sole", [176, 178, 186]))
        return o

    def _sole(self, x, y, k, length, p, color):
        top = y + (4 + 18 * np.cos(p) - 26 * np.sin(-p)) * k
        length += max(0, top - y + 3 * k)
        top = min(top, y - 3 * k)
        t = np.linspace(0, 1, 40)
        w = k * np.interp(t, [0, .05, .15, .35, .5, .68, .82, .92, .975, 1], [14, 20, 23, 21, 20.5, 26, 27, 22, 12, 2])
        out = np.zeros(self.shape, np.float32)
        for inset, c in ((0, (14, 14, 14)), (3.2, (236, 236, 240)), (8, color)):
            f, g = 1 - inset / 27, 1 - inset * k / max(length / 2, inset * k * 1.7 + 1e-6)
            yy = top + length / 2 + (t - .5) * length * g
            m = _mask(self.shape, [*zip(x - w * f, yy), *zip((x + w * f)[::-1], yy[::-1])], .5)[..., None]
            out = _over(out, np.dstack([m * np.array(c, np.float32), m]).astype(np.float32))
        return out

    def _path(self, x, y):
        """where a point of the torso goes during the cycle (see `_weight`)"""
        res, row = [], min(max(int(y), 0), self.shape[0] - 1)
        for t in np.arange(follow.N) / follow.N:
            side, tilt, nod, down = self._carried(t)
            dx = float(self._twist(-self.m.shoulders(t) * self.d, -self.m.pelvis(t) * self.d, row, x)) - side[row]
            res.append((x + dx, y + down + nod[row] + tilt[row] * (x - self.s["axis"])))
        return np.array(res)

    def _head(self, body, front, t):
        if self.s.get("head"):
            gaze, yaw, lid = self.m.glance(t)
            body = look(body, self.s["head"], (gaze, yaw * self.d, lid))     # from behind, what we see slides the other way
        return body if front is None else _over(body, front)

    def _twist(self, shoulders, pelvis, y, x):
        """how far a point of the torso goes sideways when shoulders and pelvis turn"""
        s, u = self.s, self.u
        n, c, w, r = s["neck"], s["chest"], s["waist"], s["crotch"]
        phi = np.radians(np.interp(y, [n, .75 * n + .25 * c, c, w, w + (r - w) * .5, r], [.15 * shoulders, shoulders, shoulders, -pelvis, -pelvis, 0]))
        a = np.interp(y, [n, .75 * n + .25 * c, r], [34 * u, s["half_width"], s["half_width"] * 1.05])
        return s.get("half_depth", 46 * u) * np.sin(phi) * np.clip(1 - np.abs((x - s["axis"]) / a) ** 2.3, 0, 1) ** .5

    def _torso(self, body, t):
        return _sample(body, self.x - self._twist(-self.m.shoulders(t) * self.d, -self.m.pelvis(t) * self.d, self.y, self.x), self.y)

    def frame(self, t):
        m, s, u, cx = self.m, self.s, self.u, self.s["axis"]
        legs, arms = [], []
        for name, side, ph in (("left", -1, t), ("right", 1, t + .5)):
            a, b, f = m.leg(ph)
            k = "leg_" + name
            j = s[k]["joints"]
            track = cx + side * s.get("track", 27 * u)                         # walking feet land closer than standing feet
            behind = float(self.d * (1.3 * np.sin(np.radians(a)) + np.sin(np.radians(b))) < 0)
            o, y1, size, z = self._limb(k, [a, b], (j[0][0], j[1][0] + (track - j[2][0]) * .45, track), behind)
            legs.append((z, _over(self._shoe(k, track, y1, size, f, behind), o)))
            k = "arm_" + name
            a, b, h = m.arm_angles(ph)
            ahead = np.clip((np.sin(np.radians(a)) + np.sin(np.radians(b))) * .8, -1, 1)
            pull = np.array([0, 4, 20, 27] if ahead > 0 and self.d > 0 else [0, 4, 15, 20] if ahead > 0 else [0, 4, 7, 8]) * u
            arms.append((self.d * ahead, self._limb(k, [a, b, h], np.asarray(s[k]["joints"], float)[:, 0] - side * pull * ahead, float(self.d * ahead < 0))[0]))
        back, loose, body, front = self.follow.layers(t)
        out = self.under if back is None else _over(self._torso(back, t), self.under)          # under everything: it shows only where a gap opens
        for z, o in [q for q in arms if q[0] < 0] + sorted(legs, key=lambda q: q[0]):
            out = _over(out, o)
        if loose is not None:
            out = _over(out, self._torso(loose, t))
        out = _over(out, self._torso(self._head(body, front, t), t))
        for z, o in [q for q in arms if q[0] >= 0]:
            out = _over(out, o)
        return self._weight(out, t)

    def _carried(self, t):
        """for every row: sideways shift, tilt, nod; and how much the whole body goes down"""
        s, u, m, y = self.s, self.u, self.m, self.y[:, 0]
        ts, tp = m.tilts(t)
        ks = [0, s["neck"], s["chest"], s["waist"], s["crotch"], s["crotch"] + 98 * u, s["ground"] - 20 * u]
        amp = np.interp(y, ks, np.array([.47, .53, .6, 1, .93, .4, 0]) * m.tilt["sway"] * u)
        late = np.interp(y, ks, [.125, .1, .07, .01, 0, 0, 0])
        side = amp * np.cos(TAU * (t - .35 - late)) - follow.flex(s.get("flex"), len(y), t)
        tilt = np.radians(np.interp(y, ks, [-.4 * ts, .5 * ts, ts, tp, tp, 0, 0]))
        nod = np.interp(y, ks, [1, .8, .2, 0, 0, 0, 0]) * (m.spine(t)[1] - m.lean["chest"]) * .6 * u
        return side, tilt, nod, (float(self.low(1 / 3)) - float(self.low(t % 1))) * s["height"] / self.low_height

    def _weight(self, img, t):
        """the body goes over the leg that carries it, the hips first and the head last; the feet stay where they are"""
        side, tilt, nod, down = self._carried(t)
        x = self.x + side[:, None]
        return _sample(img, x, self.y - down - nod[:, None] - tilt[:, None] * (x - self.s["axis"]))


STIFF = 8                 # below this a side view reads as a board: the first versions, turned down, were at 2-6; the ones that move at 12-17


def alive(view):
    """how much the trunk changes shape during the cycle, in thousandths of the height of the figure: the points of the trunk are followed, the best
    rigid movement (shift and turn) is taken away, what is left is life. 0 = a board"""
    s = view.s
    if isinstance(view, Profile):
        sp = s["spine"]
        ys, box = (sp["neck"], sp["hip"]), view.body[..., 3] > .5
    else:
        ys, box = (s["neck"], s["crotch"]), view.body[..., 3] > .5
    pts = []
    for y in np.linspace(*ys, 9).astype(int):
        x = np.nonzero(box[y])[0]
        if len(x):
            pts += [(a, y) for a in np.linspace(x[0], x[-1], 5)]
    way = np.stack([view._path(*q) for q in pts], 1)[::follow.N // 24]                  # instants x points x 2
    rest = np.array(pts, float)
    a, left = rest - rest.mean(0), []
    for p in way:
        b = p - p.mean(0)
        u, _, v = np.linalg.svd(a.T @ b)
        left.append(b - a @ u @ np.diag([1, np.sign(np.linalg.det(u @ v))]) @ v)
    left = np.array(left)
    return round(float(np.sqrt((np.ptp(left, 0) ** 2).sum(-1)).mean() / s["height"] * 1000), 1)


def load(spec):
    with open(spec, encoding="utf-8") as f:
        s = json.load(f)
    base = os.path.dirname(os.path.abspath(spec))
    mo = s["motion"]
    if isinstance(mo, str):
        with open(os.path.join(base, mo), encoding="utf-8") as f:
            mo = json.load(f)
    m, views = Motion(mo), {}
    side = next((v for v in s["views"].values() if "body" in v), None)
    if side is None:
        raise ValueError("serve almeno una vista di profilo: da lì si ricava l'appoggio dei piedi")
    prof = Profile(side, base, m)
    for name, v in s["views"].items():
        if "mirror" in v:
            views[name] = lambda t: prof.frame(t, True)
        elif "body" in v:
            own = prof if v is side else Profile(v, base, m)
            views[name] = functools.partial(own.frame, mirror=v.get("faces") == "left")       # a drawing of its own, prepared facing right
        else:
            views[name] = Facing(v, base, m, prof.low, side["height"]).frame
    return views, s


def render(spec, out, frames=24, only=None):
    """one folder of PNG frames and one sheet per view. The cycle closes: the frame after the last is the first"""
    views, _ = load(spec)
    rows = {}
    for name, fn in views.items():
        if only and name not in only:
            continue
        d = os.path.join(out, name)
        os.makedirs(d, exist_ok=True)
        pics = []
        for i in range(frames):
            o = fn(i / frames)
            a = o[..., 3:].clip(0, 1)
            p = np.dstack([o[..., :3] / np.maximum(a, 1e-4) * (a > 0), a * 255]).clip(0, 255).round().astype(np.uint8)
            pics.append(p)
            Image.fromarray(p, "RGBA").save(os.path.join(d, f"{i:02d}.png"))
        Image.fromarray(np.hstack(pics), "RGBA").save(os.path.join(out, name + ".png"))
        cut = [i for i, p in enumerate(pics) if p[:, [0, -1], 3].max() > 128 or p[[0, -1], :, 3].max() > 128]
        rows[name] = {"frames": frames, "size": [pics[0].shape[1], pics[0].shape[0]], "cut_at_the_border": cut}
        view = getattr(fn, "func", fn)
        if getattr(view, "__self__", None) is not None:
            rows[name]["trunk"] = alive(view.__self__)
            if rows[name]["trunk"] < STIFF:
                rows[name]["stiff"] = "the trunk moves as one piece: add life, or chest, tilt, squash and flex"
        if getattr(view, "__self__", None) is not None and view.__self__.follow.r:
            rows[name]["moves"] = view.__self__.follow.amounts(getattr(view.__self__, "_thighs", None))
    return {"out": out, "views": rows}
