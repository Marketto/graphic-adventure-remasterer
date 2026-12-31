"""A real walk from motion capture, reduced to one mean cycle that closes. It gives the weight, the lag and the opposition of hips and shoulders that a
walk written by hand never has; the character of the walk still comes from the frames of the game.

Reads .bvh files (the CMU archive is free for any use; check and write down the licence of any other). Axes given back: x forward, y left, z up;
phase 0 = the right heel touches the ground. Rotations are in the world, against the T pose of the file."""
import os

import numpy as np

AXES = np.array([[0, 0, 1.], [1, 0, 0], [0, 1, 0]])                                          # bvh: x left, y up, z forward
NAMES = {"hips": "Hips", "foot": "RightFoot", "leg": ("RightLeg", "RightFoot"), "chain": {"thigh": ("RightUpLeg", "RightLeg"), "shin": ("RightLeg", "RightFoot"),
         "upper arm": ("RightArm", "RightForeArm"), "forearm": ("RightForeArm", "RightHand")}}


def _rot(axis, degrees):
    g = np.radians(degrees)
    c, s, o, i = np.cos(g), np.sin(g), np.zeros_like(g), np.ones_like(g)
    return np.stack({"X": [i, o, o, o, c, -s, o, s, c], "Y": [c, o, s, o, i, o, -s, o, c], "Z": [c, -s, o, s, c, o, o, o, i]}[axis], -1).reshape(g.shape + (3, 3))


def straight(r):
    """the nearest true rotation"""
    u, _, v = np.linalg.svd(r)
    u[..., :, 2] *= np.linalg.det(u @ v)[..., None]
    return u @ v


def read(path):
    """joints, rotations and positions of each one in the world, frame by frame, seconds per frame"""
    with open(path, encoding="utf-8", errors="replace") as f:
        t = f.read().split()
    if "MOTION" not in t:
        raise ValueError(f"{path}: non è un file .bvh")
    joints, stack, i, cur = [], [], 0, -9
    while t[i] != "MOTION":
        if t[i] in ("ROOT", "JOINT"):
            joints.append({"name": t[i + 1], "up": stack[-1] if stack else -1, "ch": [], "at": np.zeros(3)})
            cur, i = len(joints) - 1, i + 2
        elif t[i] == "End":
            cur, i = -9, i + 2
        elif t[i] == "{":
            stack.append(cur)
            i += 1
        elif t[i] == "}":
            stack.pop()
            i += 1
        elif t[i] == "OFFSET":
            if stack[-1] >= 0:
                joints[stack[-1]]["at"] = np.array(t[i + 1:i + 4], float)
            i += 4
        elif t[i] == "CHANNELS":
            n = int(t[i + 1])
            joints[stack[-1]]["ch"] = t[i + 2:i + 2 + n]
            i += 2 + n
        else:
            i += 1
    n = int(t[i + 2])
    d, c, rot, pos = np.array(t[i + 6:], float).reshape(n, -1), 0, {}, {}
    for j in joints:
        r, move = np.tile(np.eye(3), (n, 1, 1)), np.tile(j["at"] if j["up"] >= 0 else np.zeros(3), (n, 1))
        for h in j["ch"]:
            if h.endswith("position"):
                move[:, "XYZ".index(h[0])] += d[:, c]
            else:
                r = r @ _rot(h[0], d[:, c])
            c += 1
        if j["up"] < 0:
            rot[j["name"]], pos[j["name"]] = r, move
        else:
            up = joints[j["up"]]["name"]
            rot[j["name"]], pos[j["name"]] = rot[up] @ r, pos[up] + np.einsum("nij,nj->ni", rot[up], move)
    return joints, rot, pos, float(t[i + 5])


def _close(x, n, waves=9):
    """no step between the last frame and the first, no tremble"""
    e = np.linspace(0, 1, n, endpoint=False).reshape((n,) + (1,) * (x.ndim - 1))
    x = x - (x[-1] + (x[-1] - x[-2]) - x[0]) * (e - .5)
    f = np.fft.rfft(x, axis=0)
    f[waves:] = 0
    return np.fft.irfft(f, n, axis=0)


def cycle(path, n=96, names=NAMES):
    joints, rot, pos, dt = read(path)
    miss = [x for x in (names["hips"], names["foot"]) if x not in rot]
    if miss:
        raise ValueError(f"{path}: mancano le ossa {', '.join(miss)}; ci sono {', '.join(list(rot)[:30])}")
    rot, pos = {k: AXES @ v[5:] @ AXES.T for k, v in rot.items()}, {k: v[5:] @ AXES.T for k, v in pos.items()}
    go = pos[names["hips"]][-1] - pos[names["hips"]][0]
    turn = _rot("Z", np.degrees(-np.arctan2(go[1], go[0])))                                  # it walks along x
    rot, pos = {k: turn @ v for k, v in rot.items()}, {k: v @ turn.T for k, v in pos.items()}
    k = np.hanning(15) / np.hanning(15).sum()
    ahead = np.convolve(np.pad((pos[names["foot"]] - pos[names["hips"]])[:, 0], 7, "edge"), k, "valid")
    top = [i for i in range(8, len(ahead) - 8) if ahead[i] == ahead[i - 8:i + 9].max() and ahead[i] > ahead.mean() + .5 * ahead.std()]
    if len(top) < 2:
        raise ValueError(f"{path}: non c'è un ciclo intero di camminata")
    turns, hips, steps = {k: [] for k in rot}, [], []
    for a, b in zip(top[:-1], top[1:]):
        t = np.linspace(a, b, n, endpoint=False)
        i, f = t.astype(int), (t % 1)[:, None]
        for k in rot:
            turns[k].append(straight(rot[k][i] * (1 - f[..., None]) + rot[k][i + 1] * f[..., None]))
        h, run = pos[names["hips"]], pos[names["hips"]][b] - pos[names["hips"]][a]
        hips.append(h[i] * (1 - f) + h[i + 1] * f - h[a] - run * np.linspace(0, 1, n, endpoint=False)[:, None])
        steps.append(run[0])
    return {"turns": {k: straight(_close(np.mean(v, 0), n)) for k, v in turns.items()}, "hips": _close(np.mean(hips, 0), n), "stride": float(np.mean(steps)), "cycles": len(steps),
            "seconds": float(np.mean(np.diff(top)) * dt), "bones": {j["name"]: AXES @ j["at"] for j in joints}}


def measure(files, save=None, names=NAMES):
    """what tells one walk from another: length of the step against the leg, swing of arms and legs, turn of hips and shoulders (degrees)"""
    res = {}
    for f in files:
        c = cycle(f, names=names)
        r, b = c["turns"], c["bones"]
        leg = sum(np.linalg.norm(b[k]) for k in names["leg"])
        way = {k: np.einsum("nij,j->ni", r[x], b[y] / np.linalg.norm(b[y])) for k, (x, y) in names["chain"].items() if x in r and y in b}
        row = {"cycles": c["cycles"], "seconds": round(c["seconds"], 2), "stride_to_leg": round(c["stride"] / leg, 2), "bounce_to_leg": round(float(np.ptp(c["hips"][:, 2]) / leg), 3)}
        for k, v in way.items():
            a = np.degrees(np.arctan2(v[:, 0], -v[:, 2]))
            row[k] = [round(float(a.min())), round(float(a.max()))]
        for k in ("Hips", "Spine1", "Neck"):
            if k in r:
                a = np.degrees(np.arctan2(r[k][:, 1, 0], r[k][:, 0, 0]))
                row[f"turn {k.lower()}"] = round(float(np.ptp(a)))
        res[os.path.basename(f)] = row
        if save:
            os.makedirs(save, exist_ok=True)
            np.savez(os.path.join(save, os.path.splitext(os.path.basename(f))[0] + ".npz"), hips=c["hips"], stride=c["stride"], names=np.array(list(r)), turns=np.stack(list(r.values()), 1), bones=np.stack([b[k] for k in r]))
    return res
