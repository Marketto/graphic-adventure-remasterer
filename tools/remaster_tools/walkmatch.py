"""Which phase of the skeleton walk each original frame is. The cycle drawn by `gfx walk` has as many phases as wanted, the game only a
few, not always evenly spaced nor starting from the same foot: taking them at regular steps puts feet together where they were apart.
Every phase is laid on every original frame and compared by silhouette; the best sequence that goes round the cycle once is kept."""
import os
import shutil

import numpy as np
from PIL import Image

from .posecard import _fit
from .rawframe import read_raw


EVEN = .02                  # agreement given up for every phase of distance from an even step: a walk must first of all be regular
BACK = .03                  # and to believe that the frames are listed backwards the gain per frame must be at least this


def _order(score):
    """best strictly increasing sequence of phases, starting anywhere, once round, with steps as even as possible. score: frames x phases"""
    n, m = score.shape
    step = m / n
    best = None
    for start in range(m):
        s = np.roll(score, -start, 1)
        t = np.full((n, m), -1e9)
        back = np.zeros((n, m), int)
        t[0, 0] = s[0, 0]
        for i in range(1, n):
            for j in range(i, m):
                v = [t[i - 1, k] - EVEN * abs(j - k - step) for k in range(j)]
                back[i, j] = int(np.argmax(v))
                t[i, j] = v[back[i, j]] + s[i, j]
        t[-1] -= EVEN * np.abs(m - np.arange(m) - step)              # and back to the first
        j = int(np.argmax(t[-1]))
        if best is None or t[-1, j] > best[0]:
            path, k = [j], j
            for i in range(n - 1, 0, -1):
                k = back[i, k]
                path.append(k)
            best = (float(t[-1, j]), [(p + start) % m for p in reversed(path)])
    return best[1]


def match(originals, phases, out=None, scale=None):
    """originals: .raw files in the order of the walk; phases: folder of `gfx walk`, or the list of its images.
    A sequence drawn backwards (the game may list the frames so) is tried too. out: folder where the chosen ones are copied"""
    files = sorted(os.path.join(phases, f) for f in os.listdir(phases) if f.endswith(".png")) if isinstance(phases, (str, os.PathLike)) else list(phases)
    if len(files) < len(originals) or len(originals) < 2:
        raise ValueError(f"servono almeno due originali e tante fasi quanti sono ({len(originals)}): ci sono {len(files)} fasi")
    ims = [Image.open(f).convert("RGBA") for f in files]
    score = np.array([[_fit(o, p, scale)[0] for p in ims] for o in (read_raw(f).rgba().convert("RGBA") for f in originals)])
    a, b = _order(score), [score.shape[1] - 1 - j for j in _order(score[:, ::-1])]
    total = [sum(score[i, j] for i, j in enumerate(w)) for w in (a, b)]
    backwards = bool(total[1] - total[0] > BACK * len(originals))
    way = b if backwards else a
    even = [round(i * len(files) / len(originals)) for i in range(len(originals))]
    if out:
        os.makedirs(out, exist_ok=True)
        for i, j in enumerate(way):
            shutil.copyfile(files[j], os.path.join(out, f"{i + 1:02d}.png"))
    return {"phases": [int(j) for j in way], "agree": [round(float(score[i, j]), 3) for i, j in enumerate(way)], "at_regular_steps": [round(float(score[i, j]), 3) for i, j in enumerate(even)],
            "files": [os.path.basename(files[j]) for j in way], "backwards": backwards, "gain_backwards": round(float(total[1] - total[0]), 3)}

