"""Timbre pass or cover of music already rendered from its notes, by a local music model.

mode "timbre": the rendering is both source and timbre reference, so the result keeps sounding like it.
mode "cover": same source, no timbre reference: instruments and playing come from the caption. (The
engine's own "cover" task is not used: it recomposes the piece.) `strength` says how much of the source is followed. Long pieces are cut into overlapping chunks, each brought back to the time and level of
the source, joined with a crossfade, and the result is judged by `audio_midi.heard`.
Engine: ACE-Step 1.5 (MIT weights) through the `ace-synth` program of acestep.cpp."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor

RATE = 48000
MODES = ("timbre", "cover")


def plan(total, chunk=24.0, overlap=2.0):
    """[(start, length)] covering total seconds; the last chunk is never a short tail"""
    if chunk <= 2 * overlap:
        raise ValueError("il pezzo deve durare più di due sovrapposizioni")
    if total <= chunk:
        return [(0.0, float(total))]
    n = 1
    while n * chunk - (n - 1) * overlap < total - 1e-9:
        n += 1
    step = (total - chunk) / (n - 1)
    return [(round(k * step, 4), float(chunk)) for k in range(n)]


def _read(path, np):
    res = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-loglevel", "error", "-i", path, "-ac", "2", "-ar", str(RATE),
                          "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(res.stdout, "<f4").reshape(-1, 2).copy()


def _write(path, x, np):
    with wave.open(path, "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def _onsets(x, np, step=240):
    """energy rises every 5 ms: what stays the same when the timbre changes"""
    n = len(x) // step
    e = np.log(1e-4 + np.sqrt((x[:n * step].mean(1).reshape(n, step) ** 2).mean(1)))
    d = np.maximum(np.diff(e, prepend=e[:1]), 0)
    return d - d.mean()


def align(x, ref, np, limit=0.2):
    """x moved in time (up to `limit` s) and in level to match ref; same length as ref"""
    a, b, best = _onsets(x, np), _onsets(ref, np), (0.0, 0)
    n = min(len(a), len(b))
    for k in range(-int(limit * 200), int(limit * 200) + 1):
        u, v = (a[k:n], b[:n - k]) if k >= 0 else (a[:n + k], b[-k:n])
        c = float((u * v).sum())
        if c > best[0]:
            best = (c, k)
    k = best[1] * 240
    y = np.zeros_like(ref)
    src = x[max(k, 0):]
    at = max(-k, 0)
    m = min(len(src), len(y) - at)
    y[at:at + m] = src[:m]
    lvl = np.sqrt((ref ** 2).mean() / max(float((y ** 2).mean()), 1e-12))
    return y * lvl, best[1] * 5


def join(pieces, starts, total, np):
    """equal-gain crossfades: aligned pieces of the same music are correlated"""
    out = np.zeros((total, 2), np.float32)
    for k, (p, s) in enumerate(zip(pieces, starts)):
        g = np.ones(len(p), np.float32)
        if k:
            n = starts[k - 1] + len(pieces[k - 1]) - s
            g[:n] = np.linspace(0, 1, n)
        if k + 1 < len(pieces):
            n = s + len(p) - starts[k + 1]
            g[-n:] = np.linspace(1, 0, n)
        e = min(total, s + len(p))
        out[s:e] += (p * g[:, None])[:e - s]
    return out


def ace_step(program, models, src, dst, seconds, caption, strength, seed, mode="timbre", bpm=0, key=""):
    req = {"caption": caption, "lyrics": "[Instrumental]", "duration": seconds, "seed": seed, "inference_steps": 8,
           "task_type": "cover-nofsq", "audio_cover_strength": strength}
    if bpm:
        req["bpm"] = bpm
    if key:
        req["keyscale"] = key
    ref = ["--ref-audio", src] if mode == "timbre" else []
    folder = os.path.dirname(dst)
    name = os.path.splitext(os.path.basename(dst))[0]
    with open(os.path.join(folder, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(req, f)
    res = subprocess.run([os.path.abspath(program), "--models", os.path.abspath(models), "--src-audio", src, *ref,
                          "--request", name + ".json"], cwd=folder, capture_output=True, text=True)
    made = [os.path.join(folder, n) for n in os.listdir(folder)
            if n.startswith(name) and n != name + ".wav" and n.endswith((".mp3", ".wav")) and not n.endswith(".src.wav")]
    if res.returncode or not made:
        raise RuntimeError("il modello non ha prodotto audio: " + (res.stderr or res.stdout)[-400:])
    return made[0]


def restyle(src, dst, caption, program, models, strength=0.75, chunk=24.0, overlap=2.0, seed=1234, jobs=1,
            start=0.0, duration=None, work=None, run=ace_step, mode="timbre", bpm=0, key=""):
    """work: folder that keeps the finished chunks, so that hours of computing resume where they stopped"""
    import numpy as np
    if mode not in MODES:
        raise ValueError(f"modo sconosciuto: {mode} ({', '.join(MODES)})")
    x = _read(src, np)[int(start * RATE):]
    if duration:
        x = x[:int(duration * RATE)]
    if not len(x):
        raise ValueError(f"{src}: nessun audio nel tratto scelto")
    parts = plan(len(x) / RATE, chunk, overlap)
    with tempfile.TemporaryDirectory() as tmp:
        def one(k):
            s, n = parts[k]
            folder = os.path.join(tmp, str(k))
            os.makedirs(folder)
            ref = x[int(s * RATE):int(s * RATE) + int(n * RATE)]
            kept = None
            if work:
                # the name holds everything the result depends on: other settings, another file
                tag = hashlib.sha1(ref.tobytes() + repr((caption, strength, seed, mode, bpm, key)).encode()).hexdigest()[:16]
                kept = os.path.join(work, tag + ".wav")
                if os.path.exists(kept):
                    return align(_read(kept, np), ref, np)
            piece = os.path.join(folder, "in.src.wav")
            _write(piece, ref, np)
            made = run(program, models, piece, os.path.join(folder, "out.wav"), n, caption, strength, seed, mode, bpm, key)
            if kept:
                os.makedirs(work, exist_ok=True)
                _write(kept + ".part", _read(made, np), np)
                os.replace(kept + ".part", kept)
            return align(_read(made, np), ref, np)
        with ThreadPoolExecutor(max(1, jobs)) as pool:
            done = list(pool.map(one, range(len(parts))))
    y = join([d[0] for d in done], [int(s * RATE) for s, _ in parts], len(x), np)
    peak = float(np.abs(y).max())
    if peak > .98:
        y *= .98 / peak
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    wav = dst if dst.lower().endswith(".wav") else dst + ".tmp.wav"
    _write(wav, y, np)
    if wav != dst:
        subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-b:a", "256k", dst], check=True)
        os.remove(wav)
    return {"written": dst, "seconds": round(len(x) / RATE, 2), "chunks": len(parts), "moved_ms": [d[1] for d in done]}
