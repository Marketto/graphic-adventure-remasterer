"""Hair and clothes led by a 3D guide. The 3D is never seen: it only says where every mass goes, the drawing is the approved one.

Not one line per hair. A head of hair, a skirt or a cloak is 3-10 masses, the ones the drawing already separates with its ink; each has one guide
curve in space, hung from the body that walks. What keeps it from looking like jelly:
  * firm at the root, loose at the tip: every point is called back to its place in the drawing, strongly near the root;
  * neighbours pull each other: the whole moves as one volume and only the tips part;
  * nothing gets longer or wider: a guide keeps its length, a mass keeps its width and its lines;
  * bends tighter than the mass is wide are refused: they would tear the drawing.

In a region of `follow` with "kind": "strands" (strands.py: `strands`, `image`/`mask`, `behind`) add "guide": "hair" | "cloth" | "heavy" | "ribbon", or a
dictionary {"matter": "hair", ...} with values of its own:
  swing     swings per cycle of the tip by itself; `firm`: how many times faster the root answers
  damping   [root, tip]   together   [middle, tip], 0..1: how much a mass goes with its neighbours
  curl      how much the weight opens and closes the waves (0 = none)
  drag      pixels the tip stays behind because of the walk (negative = to the left)
  legs      only from the side: how much the hem opens with the thighs (0..1)
  turn      degrees the body turns left and right (6)   seconds   how long the cycle is (1.05)
A single lock may have "most": its tip never goes farther than that (18% of its length). "late", "bend", "gain" belong to the locks without a guide."""
import json
import os

import numpy as np
from scipy import ndimage as ndi

TAU = 2 * np.pi
MATTER = {"hair": {"swing": 1.07, "firm": 3.1, "damping": [.75, .2], "together": [.85, .3], "curl": .35},
          "cloth": {"swing": 1.7, "firm": 2.4, "damping": [.8, .45], "together": [.92, .7], "curl": 0},
          "heavy": {"swing": 1.25, "firm": 2.8, "damping": [.9, .6], "together": [.95, .85], "curl": 0},
          "ribbon": {"swing": 1.4, "firm": 1.6, "damping": [.4, .15], "together": [0, 0], "curl": .15}}
KEYS = {"matter", "swing", "firm", "damping", "together", "curl", "drag", "legs", "turn", "seconds"}
POINTS, FRAMES, STEPS, CYCLES = 16, 24, 24, 9


def settings(guide, name="?"):
    own = {"matter": guide} if isinstance(guide, str) else dict(guide)
    if own.get("matter", "hair") not in MATTER or set(own) - KEYS:
        raise ValueError(f"{name}: guide vuole matter tra {', '.join(MATTER)} e solo le voci {', '.join(sorted(KEYS))}")
    s = {"drag": 0, "legs": 0, "turn": 6, "seconds": 1.05, **MATTER[own.get("matter", "hair")], **own}
    if min(s["swing"], s["firm"], s["seconds"], *s["damping"]) <= 0 or not all(0 <= v <= 1 for v in s["together"]):
        raise ValueError(f"{name}: swing, firm, seconds e damping maggiori di zero, together tra 0 e 1")
    return s


def _ease(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def simulate(rest, body, s, scale=1.):
    """rest (masses, points, 3): the guides in the drawing. body (N, 2): where the root goes in one cycle. Returns (24, masses, points, 3), movement of
    the root included; the last frame leads to the first. scale: pixels of the figure against one 1250 high"""
    from scipy.interpolate import CubicSpline
    n, m = rest.shape[1], len(rest)
    u = np.linspace(0, 1, n)[None, :, None]
    seg = np.diff(rest, axis=1)
    size = np.linalg.norm(seg, axis=2)
    dt = s["seconds"] / (FRAMES * STEPS)
    vary = 1 + .13 * np.sin(np.arange(m) * 2.4 + 1)[:, None, None]                    # repeatable, never two alike
    w = TAU * s["swing"] / s["seconds"] * s["firm"] ** (1 - u ** .7) * vary
    z = s["damping"][0] * (s["damping"][1] / s["damping"][0]) ** u
    stiff, brake = w * w, 2 * z * w
    tie = s["together"][0] + (s["together"][1] - s["together"][0]) * u ** 1.5
    if m == 1:
        tie = tie * 0
    middle = rest[:, n // 2:].mean(1)
    gap = np.linalg.norm(middle[:, None] - middle[None], axis=2)
    near = np.exp(-(gap / max(.18 * np.ptp(rest[..., 0]), 1)) ** 2)
    near /= near.sum(1, keepdims=True)
    part = (size.sum(1) / size.sum(1).max())[:, None, None]                          # a short lock beside a long one goes with it, but as far as it can
    share = lambda q: np.einsum("ij,jkl->ikl", near, q / part) * part  # noqa: E731
    f = np.fft.rfft(np.asarray(body, float), axis=0)
    f[4:] = 0                                                                        # the steps of the frames are not pushes
    f[0] = 0
    p = np.fft.irfft(f, len(body), axis=0)
    p = np.c_[p, np.zeros(len(p))]
    path = CubicSpline(np.linspace(0, 1, len(p) + 1), np.r_[p, p[:1]], bc_type="periodic")
    k = np.arange((CYCLES * FRAMES + 1) * STEPS) % (FRAMES * STEPS) / (FRAMES * STEPS)
    where, speed, push = path(k), path(k, 1) / s["seconds"], path(k, 2)[:, 1] / s["seconds"] ** 2
    yaw = np.radians(s["turn"]) * speed[:, 0] / max(np.abs(speed[:, 0]).max(), 1e-6)
    way = seg / np.maximum(size, 1e-6)[..., None]
    plain = ndi.uniform_filter1d(way, 9, axis=1, mode="nearest")                         # the same guide without its waves
    plain /= np.maximum(np.linalg.norm(plain, axis=2, keepdims=True), 1e-6)
    waves = _ease(np.linspace(0, 1, n - 1))[None, :, None]
    centre, wind = rest[:, 0].mean(0), s["drag"] * stiff[:, -1:, :] * u ** 1.5 * part
    x, v, c, cv, out = rest + where[0], np.zeros_like(rest), 0., 0., []
    for i in range(1, (CYCLES * FRAMES) * STEPS + 1):
        cv += (-(TAU * 2.3) ** 2 * c - 2 * .28 * TAU * 2.3 * cv - push[i] * s["curl"] * .012 / scale) * dt
        c += cv * dt
        d = way - (plain - way) * np.clip(c, -.5, .5) * waves
        d /= np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-6)
        goal = np.concatenate([rest[:, :1], rest[:, :1] + np.cumsum(d * size[..., None], 1)], 1)
        a, b = np.cos(yaw[i]), np.sin(yaw[i])
        goal = (goal - centre) @ np.array([[a, 0, -b], [0, 1, 0], [b, 0, a]]) + centre + where[i]
        off = x - goal
        pull = -stiff * (off * (1 - tie) + share(off) * tie) - brake * (v - speed[i])
        pull[..., 0] += wind[..., 0]
        v = v + pull * dt
        q = x + v * dt
        q[:, :2] = goal[:, :2]
        back = np.zeros_like(q)
        for j in range(2, n):                                                          # nothing gets longer; the correction goes back to the point before, or the tip whips
            e = q[:, j] - q[:, j - 1]
            e = q[:, j - 1] + e * (size[:, j - 1:j] / np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-6))
            back[:, j] = e - q[:, j]
            q[:, j] = e
        v = (q - x) / dt
        v[:, 1:-1] -= .9 * back[:, 2:] / dt
        x = q
        v = v + (share(v - speed[i]) + speed[i] - v) * (1 - np.exp(-dt * 7 * tie))
        if i >= (CYCLES - 1) * FRAMES * STEPS and i % STEPS == 0:
            out.append(x.copy())
    res = np.array(out)
    return res[:-1] - np.linspace(0, 1, FRAMES, endpoint=False)[:, None, None, None] * (res[-1] - res[0]), where[:FRAMES * STEPS:STEPS]


class Guide:
    """the guides of one region: takes the locks of the drawing, gives back where each one is"""

    def __init__(self, locks, guide, front, height, name="?"):
        self.s, self.locks, self.scale = settings(guide, name), locks, height / 1250
        lines = np.array([q.p for q in locks])
        lo, hi = lines[..., 0].min(), lines[..., 0].max()
        mid, half = (lo + hi) / 2, max((hi - lo) / 2, 1)
        deep = np.sqrt(np.clip(half ** 2 - (lines[..., 0] - mid) ** 2, (.28 * half) ** 2, None)) * .5 * np.linspace(.6, 1, lines.shape[1])
        self.lines = np.dstack([lines, deep if front else -deep])
        self.pick = np.linspace(0, lines.shape[1] - 1, POINTS).round().astype(int)
        for q in locks:
            q.wide = self._width(q)

    @staticmethod
    def _width(q):
        k, i = q.s * (len(q.p) - 1), np.arange(len(q.p))
        far = np.hypot(q.x + q.box[1].start - np.interp(k, i, q.p[:, 0]), q.y + q.box[0].start - np.interp(k, i, q.p[:, 1]))
        return max(float(np.percentile(far[q.img[..., 3] > .5], 92)), 4.)

    def drive(self, path):
        from scipy.interpolate import CubicSpline
        x, y = self.lines[:, 0, :2].mean(0)
        full, body = simulate(self.lines[:, self.pick], path(x, y), self.s, self.scale)
        flat = full[..., :2] - body[:, None, None, :2]                                       # the walk moves the layer: here only what is added to it
        all_ = CubicSpline(self.pick, flat, axis=2)(np.arange(self.lines.shape[1]))
        for j, q in enumerate(self.locks):
            move = ndi.gaussian_filter1d(all_[:, j] - q.p, 4, axis=1, mode="nearest") * _ease(np.linspace(0, 6, len(q.p)))[None, :, None]
            far = np.linalg.norm(move, axis=2).max()
            most = q.own.get("most", .18 * q.length)                                        # a short curl does not fly away
            if far > most:
                move *= most / far
            self._place(q, move)
        return self

    @staticmethod
    def _place(q, move):
        from scipy.interpolate import CubicSpline
        p = np.gradient(q.p, axis=0)
        r = np.gradient(q.p + move, axis=1)
        a = np.arctan2(p[:, 0] * r[..., 1] - p[:, 1] * r[..., 0], (p * r).sum(-1))
        a = ndi.gaussian_filter1d(np.unwrap(a, axis=1), 4, axis=1, mode="nearest")
        most = .55 * q.length / (len(q.p) - 1) / q.wide                                     # tighter than this the inner edge would fold on itself
        a = np.concatenate([np.zeros((len(a), 1)), np.cumsum(np.clip(np.diff(a, axis=1), -most, most), 1)], 1)
        both = np.dstack([move, a])
        q.guided = CubicSpline(np.arange(FRAMES + 1) / FRAMES, np.concatenate([both, both[:1]]), bc_type="periodic")


def field(q, t, open_=0.):
    """displacement of every pixel of a guided lock. open_: pixels the hem goes sideways because of the legs"""
    now = q.guided(t % 1)
    line, a = q.p + now[:, :2], now[:, 2]
    k, i = q.s * (len(q.p) - 1), np.arange(len(q.p))
    at = lambda v: np.interp(k, i, v).astype(np.float32)  # noqa: E731
    oy, ox = q.box[0].start, q.box[1].start
    rx, ry = q.x + ox - at(q.p[:, 0]), q.y + oy - at(q.p[:, 1])
    c, s = at(np.cos(a)), at(np.sin(a))
    return at(line[:, 0]) + c * rx - s * ry - q.x - ox + open_ * q.s ** 1.5, at(line[:, 1]) + s * rx + c * ry - q.y - oy


# ---- the loose part as a drawing of its own, whole also where the body covered it

def _rgba(path):
    from PIL import Image
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)


def _save(a, path):
    from PIL import Image
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray(a.clip(0, 255).round().astype(np.uint8)).save(path)


def _square(box, shape):
    y0, x0, y1, x1 = box
    side = int(max(y1 - y0, x1 - x0) * 1.12)
    cy, cx = (y0 + y1) // 2, (x0 + x1) // 2
    y, x = max(0, min(cy - side // 2, shape[0] - side)), max(0, min(cx - side // 2, shape[1] - side))
    return y, x, min(side, shape[0] - y, shape[1] - x)


def blank(drawing, covered, out, size=704, what="long loose hair", parts="wavy locks"):
    """first step: the loose part cut from the approved drawing, with one flat dark colour where the body covered it. The image model redraws only that"""
    from PIL import Image
    a, m = _rgba(drawing), _rgba(covered)
    hole = (m[..., 3] > 128) & (m[..., :3].max(2) > 128)
    if hole.shape != a.shape[:2]:
        raise ValueError("il disegno e la maschera delle parti coperte devono avere la stessa misura")
    own = (a[..., 3] > 128) & ~hole
    if not own.any() or not hole.any():
        raise ValueError("servono sia una parte disegnata sia una parte coperta (bianca nella maschera)")
    paint = a[own][:, :3]
    paint = np.median(paint[paint.max(1) >= np.percentile(paint.max(1), 40)], 0)
    rgb = np.full((*hole.shape, 3), 255., np.float32)
    rgb[hole] = paint * .55
    k = a[..., 3:] / 255 * own[..., None]
    rgb = rgb * (1 - k) + a[..., :3] * k
    ys, xs = np.nonzero(own | hole)
    y, x, side = _square((ys.min(), xs.min(), ys.max(), xs.max()), hole.shape)
    pic = Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).crop((x, y, x + side, y + side)).resize((size, size), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    pic.save(out)
    job = {"drawing": os.path.abspath(drawing), "covered": os.path.abspath(covered), "crop": [int(v) for v in (x, y, side)], "colour": [round(float(v)) for v in paint],
           "prompt": f"Comic book illustration, only {what} on a pure white background, no face, no body, no person. Keep exactly the same outline, "
                     f"position and outer tips. Fill the flat dark middle part with long flowing {parts}, darker in the shade, few clean black ink lines that "
                     "follow them from the top down to rounded pointed tips, flat cel colours, thick black outline."}
    with open(out + ".json", "w", encoding="utf-8") as f:
        json.dump(job, f, indent=1, ensure_ascii=False)
    return job


def join(job, new, out, shade=.9, feather=7):
    """last step: the redrawn part takes the colours of the approved one and goes only where that was covered"""
    from PIL import Image
    with open(job, encoding="utf-8") as f:
        j = json.load(f)
    a, m = _rgba(j["drawing"]), _rgba(j["covered"])
    x, y, side = j["crop"]
    g = np.asarray(Image.open(new).convert("RGB").resize((side, side), Image.LANCZOS)).astype(np.float32)
    clear = g.min(2) > 200
    lab, n = ndi.label(clear)
    edge = np.unique(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]])                       # white seen through a gap inside is a gap, a shine is not
    big = 1 + np.nonzero(ndi.sum(clear, lab, range(1, n + 1)) > side * side * 1e-3)[0] if n else []
    air = np.isin(lab, np.union1d(edge[edge > 0], big))
    alpha = np.where(ndi.binary_dilation(air, iterations=2), np.clip((245 - g.min(2)) / 60, 0, 1), 1)
    light = g.max(2)
    body = light[(alpha > .9) & (light > 60)]
    if not body.size:
        raise ValueError("il disegno nuovo è vuoto")
    ink = np.interp(light, [18, 60], [0, 1]) * light / np.median(body)
    colour = (ink.clip(0, 1.7) * shade)[..., None] * np.array(j["colour"], np.float32)
    big_ = np.zeros_like(a)
    big_[y:y + side, x:x + side] = np.dstack([colour, alpha * 255])
    hole = (m[..., 3] > 128) & (m[..., :3].max(2) > 128)
    own = (a[..., 3] > 128) & ~hole
    al = np.maximum(big_[..., 3], a[..., 3] * own)
    k = np.clip(ndi.distance_transform_edt(own) / feather, 0, 1)
    k = np.where((ndi.distance_transform_edt(al > 128) < feather) & own, 1, k)[..., None]        # its own outline stays
    _save(np.dstack([a[..., :3] * k + big_[..., :3] * (1 - k), al]), out)
    return {"out": out, "covered_pixels": int(hole.sum()), "filled": round(float((al[hole] > 128).mean()), 3)}


def check(spec, out=None, frames=12):
    """what an eye would call jelly or tearing, in numbers, for every guided region of a walk; and a sheet to look at. A figure out of range is in `bad`"""
    from . import walk
    views, _ = walk.load(spec)
    rows, sheets = {}, []
    for name, fn in views.items():
        see = getattr(getattr(fn, "func", fn), "__self__", None)
        for r in [q for q in see.follow.st if q.guide] if see is not None else []:
            tips, roots, stretch, pieces = [], [], 0., []
            for i in range(frames):
                t = i / frames
                tips.append([q.guided(t)[-1, :2] for q in r.locks])
                roots.append([q.guided(t)[0, :2] for q in r.locks])
                for q in r.locks:
                    w = np.hypot(*np.diff(q.p + q.guided(t)[:, :2], axis=0).T).sum() / q.length
                    stretch = max(stretch, w - 1)
                a = r.at(t)[..., 3] > .5
                lab, n = ndi.label(a)
                s = ndi.sum(a, lab, range(1, n + 1))
                pieces.append(int(((s > 4) & (s < .02 * a.sum())).sum()))
            calm = ndi.label(r.own)[1]
            tips = np.array(tips)
            row = {"tip_moves": np.ptp(tips, 0).max(1).round(1).tolist(), "root_moves": round(float(np.abs(roots).max()), 2), "longer": round(float(stretch), 3),
                   "loose_bits": max(0, max(pieces) - calm)}
            each, whole = np.ptp(tips - tips.mean(1, keepdims=True), 0).max(), np.ptp(tips.mean(1), 0).max()
            row["apart"] = round(float(each / max(whole, 1e-3)), 2)
            row["bad"] = [k for k, no in (("root_moves", row["root_moves"] > 1), ("longer", stretch > .06), ("loose_bits", row["loose_bits"] > 2),
                                          ("tip_moves", max(row["tip_moves"]) < 3 * see.shape[0] / 1250)) if no]
            rows[f"{name}/{r.name}"] = row
        if out:
            pic = [fn(i / 6) for i in range(6)]
            sheets.append(np.hstack([np.dstack([p[..., :3] + (1 - p[..., 3:]) * np.array((146, 158, 170)), np.full(p.shape[:2], 255.)]) for p in pic])[::2, ::2])
    if out and sheets:
        w = max(s.shape[1] for s in sheets)
        _save(np.vstack([np.pad(s, ((0, 0), (0, w - s.shape[1]), (0, 0)), mode="edge") for s in sheets]), out)
    if not rows:
        raise ValueError('nessuna zona con "guide": aggiungila a una zona strands di follow')
    return {"regions": rows, "ok": not any(r["bad"] for r in rows.values()), "look": out}
