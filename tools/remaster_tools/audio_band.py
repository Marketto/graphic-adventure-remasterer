"""Old MIDI music played by recorded instruments: one SFZ sampler per part, performance shaping, drums, mix.

A General MIDI rendering sounds like MIDI for three reasons: generic sounds, equal velocities, no room.
Here the notes stay those of the piece; beats are found in the original playing, notes are moved towards
the grid, accents follow the beat and the note length, and every part gets its own place in the mix.
Engine: `sfizz_render` (BSD-2). The instruments are chosen by the project (many SFZ sets are CC0)."""
import json
import os
import random
import struct
import subprocess
import tempfile
import wave

from . import audio_midi

RATE = 48000


def beats(onsets, period, start=0.0, end=None, window=0.18):
    """Beat times followed through a human performance: each beat is pulled towards the nearest onset"""
    out, t, p = [start], start, period
    end = end if end is not None else max(onsets)
    while t < end:
        guess = t + p
        near = min(onsets, key=lambda o: abs(o - guess))
        err = near - guess if abs(near - guess) < window * p else 0.0
        t = guess + .7 * err
        p = min(max(p + .15 * err, period * .93), period * 1.07)
        out.append(t)
    return out


def refine(grid, onsets, slots, reach=4, passes=4, near=.2):
    """second pass: every beat moves by the median delay of the notes around it from their slot (tempo that drifts)"""
    for _ in range(passes):
        res = []
        for o in onsets:
            if grid[0] <= o <= grid[-1]:
                x = to_beats(o, grid)
                d = x - snap(x, slots, 1)
                if abs(d) < near:
                    res.append((x, d))
        new = []
        for i, t in enumerate(grid):
            near_d = sorted(d for x, d in res if abs(x - i) <= reach)
            step = grid[min(i + 1, len(grid) - 1)] - grid[min(i, len(grid) - 2)]
            new.append(t + (near_d[len(near_d) // 2] * step if len(near_d) > 4 else 0))
        grid = new
    return grid


def to_beats(t, grid):
    lo, hi = 0, len(grid) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if grid[mid] <= t else (lo, mid)
    return lo + (t - grid[lo]) / (grid[lo + 1] - grid[lo])


def snap(x, slots, strength):
    """position in beats moved by `strength` towards the nearest slot of the beat (e.g. 0, 1/3, 2/3: shuffle)"""
    k = int(x // 1)
    best = min((k + d + s for d in (-1, 0, 1) for s in slots), key=lambda q: abs(q - x))
    return x + strength * (best - x)


def place(notes, grid, slots, strength, grace=.07):
    """[[beat, seconds, key]] in time order, moved towards the grid. A grace note (very short, a tone or less from the next
    one, touching it) goes wherever its main note goes: moved apart it would be heard as a wrong note."""
    out = [[to_beats(a, grid), b - a, k] for a, b, k in sorted(notes)]
    gone = [snap(n[0], slots, strength) - n[0] if n[1] > grace else None for n in out]
    for i in range(len(out) - 1, -1, -1):
        if gone[i] is None:
            near = i + 1 < len(out) and abs(out[i + 1][2] - out[i][2]) <= 2 and notes_gap(out[i], out[i + 1], grid) < .06
            gone[i] = gone[i + 1] if near else 0.0
    return [[n[0] + g, n[1], n[2]] for n, g in zip(out, gone)]


def notes_gap(n, m, grid):
    """seconds of silence between two placed notes (grid: beat times)"""
    i = min(int(max(0, n[0])), len(grid) - 2)
    return (m[0] - n[0]) * (grid[i + 1] - grid[i]) - n[1]


def fit_range(notes, low, high, rest=.35, few=.15):
    """notes [[time, length, key]] in time order: a phrase that leaves the instrument moves by whole octaves,
    all of it, so that the tune keeps its shape. A sampler is silent outside its keys and says nothing."""
    out, phrase = [], []

    def close():
        ks = [n[2] for n in phrase]
        far = [i for i, k in enumerate(ks) if k < low or k > high]
        if far and len(ks) > 12 and len(far) <= few * len(ks):
            # a long phrase with a few notes outside: only the run around them moves, cut where the tune leaps or rests
            for i in far:
                n = phrase[i]
                if low <= n[2] <= high:
                    continue
                a = z = i
                while a > 0 and i - a < 4 and abs(ks[a - 1] - ks[a]) < 5 and phrase[a][0] - phrase[a - 1][0] - phrase[a - 1][1] < .12:
                    a -= 1
                while z + 1 < len(ks) and z - i < 4 and abs(ks[z + 1] - ks[z]) < 5 and phrase[z + 1][0] - phrase[z][0] - phrase[z][1] < .12:
                    z += 1
                move = -12 if n[2] > high else 12
                for q in phrase[a:z + 1]:
                    if low <= q[2] + move <= high:
                        q[2] += move
                while n[2] > high:
                    n[2] -= 12
                while n[2] < low:
                    n[2] += 12
        elif far:
            moves = [m for m in (-12, 12, -24, 24) if min(ks) + m >= low and max(ks) + m <= high]
            for n in phrase:
                if moves:
                    n[2] += moves[0]
                else:       # wider than the instrument: only the notes outside move
                    while n[2] > high:
                        n[2] -= 12
                    while n[2] < low:
                        n[2] += 12
        out.extend(phrase)
        phrase.clear()
    for n in notes:
        if phrase and n[0] - max(q[0] + q[1] for q in phrase) > rest:
            close()
        phrase.append(n)
    close()
    return out


def accent(pos, length, base, rnd, spread=5):
    """velocity from the place in the bar and the length: long and on-beat notes weigh more"""
    f = pos % 4
    v = base + (9 if f < .1 or f > 3.9 else 4 if abs(f - round(f)) < .1 else -5) + min(8, 6 * length)
    return int(min(127, max(12, v + rnd.gauss(0, spread))))


def write_part(path, events, seconds):
    """events: (time_s, order, bytes). 1 tick = 0.5 ms"""
    vlq = audio_midi._enc_vlq
    body, last = b"\x00\xff\x51\x03" + (1000000).to_bytes(3, "big"), 0
    for t, _, ev in sorted(events, key=lambda e: (e[0], e[1])):
        k = max(last, round(t * 2000))
        body += vlq(k - last) + bytes(ev)
        last = k
    body += vlq(max(0, round(seconds * 2000) - last)) + b"\xff\x2f\x00"
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, 2000) + b"MTrk" + struct.pack(">I", len(body)) + body)


def drums(bars, spec, rnd):
    """[(beat, length, key, velocity)] from patterns {name: [[beat in bar, key, velocity], ...]} and an order of names"""
    out, order, every = [], spec["order"], spec.get("every", {})
    for b in range(bars):
        name = order[b % len(order)]
        hits = list(spec["patterns"][name])
        for n, extra in every.items():
            if b % int(n) == 0:
                hits += extra
        for x, key, vel in hits:
            out.append((4 * b + x, .2, key, int(min(127, max(8, vel + rnd.gauss(0, 5))))))
    return out


def sampler(program, sfz, midi, wav, seed):
    r = subprocess.run([program, "--sfz", sfz, "--midi", midi, "--wav", wav, "-s", str(RATE), "-q", "3", "-p", "128",
                        "--float", "--seed", str(seed)], capture_output=True, text=True)
    if r.returncode or not os.path.exists(wav):
        raise RuntimeError(f"{sfz}: " + (r.stderr or r.stdout)[-300:])


def _read(path, np):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).copy()


def damaged(folder, only=None):
    """WAV files whose size is not the one they declare. Usual cause: a repository that marks every file as text and
    turns line ends into CR LF on download; the notes become noise. Cure: clone with --no-checkout, write
    `* -text` in .git/info/attributes, then check out."""
    out = []
    for base, _, names in os.walk(folder):
        for n in names:
            if n.lower().endswith(".wav") and (only is None or n.lower() in only):
                f = os.path.join(base, n)
                with open(f, "rb") as h:
                    head = h.read(12)
                if head[:4] != b"RIFF" or abs(os.path.getsize(f) - struct.unpack("<I", head[4:8])[0] - 8) > 1:
                    out.append(f)
    return sorted(out)


def _sample_names(sfz):
    """names of the recordings a program asks for (None if it builds them with variables or includes)"""
    import re
    with open(sfz, encoding="utf-8", errors="replace") as f:
        t = f.read()
    names = {re.split(r"[\\/]", x.strip())[-1].lower() for x in re.findall(r"sample=([^\n]+?\.wav)", t, re.I)}
    return names if names and "#include" not in t and "$" not in t else None


def _library(sfz):
    """folder that holds the program and its samples"""
    d = os.path.dirname(os.path.abspath(sfz))
    return os.path.dirname(d) if os.path.basename(d).lower() == "programs" else d


def playable(program, sfz, np, floor=.02):
    """set of keys that really sound: every key is played and measured (SFZ sets say nothing when a key is missing)"""
    with tempfile.TemporaryDirectory() as tmp:
        m, w, ev = os.path.join(tmp, "k.mid"), os.path.join(tmp, "k.wav"), []
        for i, k in enumerate(range(20, 109)):
            ev += [(i * .5 + .05, 2, (0x90, k, 90)), (i * .5 + .2, 1, (0x80, k, 0))]
        write_part(m, ev, 46)
        sampler(program, sfz, m, w, 1)
        x = _read(w, np)
    lvl = [float(np.abs(x[int((i * .5 + .05) * RATE):int((i * .5 + .2) * RATE)]).max(initial=0)) for i in range(89)]
    return {20 + i for i, v in enumerate(lvl) if v > floor * max(max(lvl), 1e-9)}


def _filter(x, chain, np):
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-af", chain,
                        "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"], input=x.astype("<f4").tobytes(), capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4").reshape(-1, 2).copy()


def _room(x, np, seconds=.9, seed=5):
    """small studio room: decaying noise, darker with time, different left and right"""
    g, n = np.random.default_rng(seed), int(seconds * RATE)
    t = np.arange(n) / RATE
    ir = g.standard_normal((n, 2)) * np.exp(-6.9 * t / seconds)[:, None]
    k = np.ones(9) / 9
    ir = np.stack([np.convolve(ir[:, c], k, "same") for c in (0, 1)], 1)
    ir = np.concatenate([np.zeros((int(.012 * RATE), 2)), ir])
    size = 1 << int(np.ceil(np.log2(len(x) + len(ir))))
    y = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(ir, size, axis=0), size, axis=0)[:len(x)]
    return y * (np.sqrt((x ** 2).mean() + 1e-12) / np.sqrt((y ** 2).mean() + 1e-12))


def render(mid, spec, out, program, only=None):
    """spec (path or dict): level ("active" = loudness of a part measured only where it plays), period (s per beat), slots, tighten 0-1, bpm, parts {name: {tracks, sfz, octave, range [low, high], velocity,
    gain_db, pan -1..1, room, fx (ffmpeg filters), cc {n: v}, vibrato {cc, depth, from_s}, tighten and slots (its own), hold_beats (chords sustained to the bar line), legato_s, mono, beats [[from, to]] (sections where it plays), delay_ms, strum_ms, roles}},
    drums {sfz, gain_db, patterns, order, every}, master (ffmpeg filters). Paths are relative to the spec file."""
    import numpy as np
    here = "."
    if not isinstance(spec, dict):
        here = os.path.dirname(os.path.abspath(spec))
        with open(spec, encoding="utf-8") as f:
            spec = json.load(f)
    rnd = random.Random(spec.get("seed", 7))
    notes = audio_midi.note_list(mid)
    guide = [n[1] for n in notes if n[0] in spec.get("beat_tracks", sorted({n[0] for n in notes}))]
    last = max(n[2] for n in notes)
    grid = beats(guide, spec["period"], min(guide), last + 2 * spec["period"])
    grid = refine(grid, guide, spec["slots"])
    sec = 60 / spec["bpm"] if spec.get("bpm") else spec["period"]
    end = to_beats(last, grid)
    total = end * sec + 1.5
    mix, info = None, {}
    with tempfile.TemporaryDirectory() as tmp:
        def play(name, p, events):
            nonlocal mix
            m, w = os.path.join(tmp, name + ".mid"), os.path.join(tmp, name + ".wav")
            path = os.path.join(here, os.path.expandvars(p["sfz"]))
            broken = damaged(_library(path), _sample_names(path))
            if broken:
                raise ValueError(f"{name}: {len(broken)} campioni rovinati, es. {broken[0]} (vedi audio_band.damaged)")
            ev = [(0, 0, (0xB0, int(k), v)) for k, v in p.get("cc", {}).items()] + events
            write_part(m, ev, total)
            sampler(program, os.path.join(here, os.path.expandvars(p["sfz"])), m, w, spec.get("seed", 7))
            x = _read(w, np)[:int(total * RATE)]
            x = np.pad(x, ((0, int(total * RATE) - len(x)), (0, 0)))
            rms = float(np.sqrt((x ** 2).mean()))
            if rms < 1e-5:
                raise RuntimeError(f"{name}: muto (note fuori dall'estensione dello strumento?)")
            if spec.get("level") == "active":       # a part that plays only in some sections is measured there
                f = np.sqrt((x[:len(x) // 4800 * 4800] ** 2).mean(1).reshape(-1, 4800).mean(1))
                rms = float(np.sqrt((f[f > .05 * f.max()] ** 2).mean()))
            x *= 10 ** ((-20 + p.get("gain_db", 0)) / 20) / rms
            if p.get("fx"):
                x = _filter(x, p["fx"], np)[:len(x)]
                x = np.pad(x, ((0, int(total * RATE) - len(x)), (0, 0)))
            pan = p.get("pan", 0)
            x = x * np.array([min(1, 1 - pan), min(1, 1 + pan)])
            y = x + _room(x, np) * p.get("room", .12)
            mix = y if mix is None else mix + y
            info[name] = {"notes": sum(1 for e in events if e[2][0] == 0x90), "rms": round(rms, 4)}

        for name, p in spec["parts"].items():
            if only and name not in only:
                continue
            ns = []
            for t in p["tracks"]:
                mine = [(a, b, k) for u, a, b, k in notes if u == t]
                for x, d, k in place(mine, grid, p.get("slots", spec["slots"]), p.get("tighten", spec.get("tighten", .7))):
                    if any(u <= x < v for u, v in p.get("beats", [[-9, 1e9]])):
                        ns.append([x * sec, max(.03 if d <= .07 else .05, d * (p.get("length", 1) if d > .07 else 1)), k + 12 * p.get("octave", 0), d <= .07])
            ns.sort()
            keys = playable(program, os.path.join(here, os.path.expandvars(p["sfz"])), np)
            before = [n[2] for n in ns]
            ns = fit_range(ns, *p.get("range", (min(keys), max(keys))))
            moved = sum(a != n[2] for a, n in zip(before, ns))
            mute = sorted({n[2] for n in ns} - keys)
            if mute:
                raise ValueError(f"{name}: tasti senza suono in {p['sfz']}: {mute}")
            ev, groups = [], {}
            for i, (a, d, k, grace) in enumerate(ns):
                if p.get("hold_beats"):       # sustained chords: until the next one, never over the line where the bass moves
                    line = (a / sec // p["hold_beats"] + 1) * p["hold_beats"] * sec
                    after = next((n[0] for n in ns[i + 1:] if n[0] > a + .05), total)
                    d = max(d, min(line, after) - a - .02)
                if p.get("legato_s") and not grace and i + 1 < len(ns) and 0 < ns[i + 1][0] - (a + d) < p["legato_s"]:
                    d = ns[i + 1][0] - a
                if p.get("mono") and i + 1 < len(ns):
                    d = max(.04, min(d, ns[i + 1][0] - a))    # one breath, one note: a wind part never overlaps
                if not (i and ns[i - 1][3]):    # a main note shares the hand of its grace note
                    late = p.get("delay_ms", 0) / 1000 + rnd.gauss(0, p.get("loose_ms", 5) / 1000)
                g = groups.setdefault(round(a, 1) if p.get("strum_ms") else i, [0, late])
                at = max(0, a + g[1] + g[0] * p.get("strum_ms", 0) / 1000)
                g[0] += 1
                v = accent(a / sec, d, p.get("velocity", 84), rnd)
                ev += [(at, 2, (0x90, k, v)), (at + d, 1, (0x80, k, 0))]
                w = p.get("vibrato")
                if w and d > w["from_s"]:
                    for s in range(9):      # the vibrato opens while the note is held
                        ev.append((at + w["from_s"] + (d - w["from_s"]) * s / 8, 0, (0xB0, w["cc"], int(w["depth"] * s / 8))))
                if w:
                    ev.append((max(0, at - .004), 0, (0xB0, w["cc"], 0)))
            play(name, p, ev)
            info[name]["octave_moved"] = moved      # above 5% choose another instrument or octave
        d = spec.get("drums")
        if d and not (only and "drums" not in only):
            hits = drums(int(end // 4) + 1, d, rnd)
            stop = end // 4 * 4 + .1 if end % 4 < 2 else end    # a short last bar is the closing hit only
            play("drums", d, [e for x, n, k, v in hits if x < stop for at in [max(0, x * sec + rnd.gauss(0, .004))]
                              for e in ((at, 2, (0x90, k, v)), (at + n, 1, (0x80, k, 0)))])
    mix = _filter(mix * .5, spec.get("master", "acompressor=threshold=-18dB:ratio=2.2:attack=20:release=160,loudnorm=I=-16:TP=-1.5:LRA=11"), np)
    with wave.open(out, "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(RATE)
        f.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    return {"written": out, "seconds": round(len(mix) / RATE, 2), "beats": round(end, 2), "parts": info}


NOTE = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6, "GB": 6, "G": 7, "G#": 8, "AB": 8, "A": 9,
        "A#": 10, "BB": 10, "B": 11}


def pitch_offset(x, key, np):
    """(semitones by whole octaves, cents) between the note in a file name and the sound itself"""
    on = int(np.argmax(np.abs(x) > .1 * np.abs(x).max()))
    w = x[on + 4800:on + 4800 + 32768]
    if len(w) < 9000:
        w = x[on:on + 32768]
    size = 1 << 18
    s, q = np.abs(np.fft.rfft(w * np.hanning(len(w)), size)), RATE / size

    def score(p):
        f = 440 * 2 ** ((p - 69) / 12)
        return sum(s[int(f * h * .99 / q):int(f * h * 1.01 / q) + 1].max() / h ** .3 for h in range(1, 7))
    move = max((score(key + d), d) for d in (-24, -12, 0, 12, 24))[1]
    f = 440 * 2 ** ((key + move - 69) / 12)
    a, z = int(f * .97 / q), int(f * 1.03 / q)
    return move, float(1200 * np.log2((a + int(s[a:z].argmax())) * q / f))


def sfz_from_recordings(folder, out, reach=3, release=.4, pattern=r"([A-Ga-g][#b]?)(-?\d)[_-](vl?\d|[a-z]+)"):
    """SFZ from raw recordings named by note and dynamics (C#3_mf_1.wav). Names can be an octave off and
    strings out of tune: both are measured and corrected. The common octave shift wins over single doubts."""
    import re
    import numpy as np
    order = ["ppp", "pp", "p", "mp", "mf", "f", "ff", "fff"] + [f"{v}{i}" for v in ("v", "vl") for i in range(1, 10)]
    found = []
    for n in sorted(os.listdir(folder)):
        m = re.search(pattern, n)
        if m and m.group(3) in order and m.group(1).upper() in NOTE:
            key = NOTE[m.group(1).upper()] + 12 * (int(m.group(2)) + 1)
            x = _read(os.path.join(folder, n), np).mean(1)
            found.append([n, key, m.group(3), *pitch_offset(x, key, np)])
    if not found:
        raise ValueError(f"{folder}: nessun file con nota e dinamica nel nome")
    moves = [f[3] for f in found]
    shift = max(set(moves), key=moves.count)
    good = [f for f in found if f[3] == shift and abs(f[4]) < 60]
    keys = sorted({f[1] + shift for f in good})
    rows = []
    for i, k in enumerate(keys):
        lo = keys[i - 1] + (k - keys[i - 1]) // 2 + 1 if i else k - reach
        hi = k + (keys[i + 1] - k) // 2 if i + 1 < len(keys) else k + reach
        layers = sorted({f[2] for f in good if f[1] + shift == k}, key=order.index)
        for j, d in enumerate(layers):
            same = [f for f in good if f[1] + shift == k and f[2] == d]
            for r, f in enumerate(same):
                rows.append(f"<region> sample={os.path.relpath(os.path.join(folder, f[0]), os.path.dirname(os.path.abspath(out)))} "
                            f"lokey={lo} hikey={hi} pitch_keycenter={k} tune={-round(f[4])} lovel={1 + 127 * j // len(layers)} "
                            f"hivel={127 * (j + 1) // len(layers)} seq_length={len(same)} seq_position={r + 1}")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"<global> ampeg_release={release} amp_veltrack=70\n" + "\n".join(rows) + "\n")
    return {"written": out, "octave_shift": shift, "used": len(good), "left_out": [f[0] for f in found if f not in good], "keys": [keys[0], keys[-1]]}


def chain(sources, out, period):
    """One long piece from several takes of the same arrangement: each starts exactly `period` seconds after the one before,
    over the ring of its last chord. period: the bar after the last one, on the beat (see `audio loop-file`)."""
    import numpy as np
    takes = [_read(s, np) for s in sources]
    ref = float(np.sqrt((takes[0][:round(period * RATE)] ** 2).mean()))
    y = np.zeros((round(period * (len(takes) - 1) * RATE) + max(map(len, takes)), 2), np.float32)
    for k, x in enumerate(takes):
        rms = float(np.sqrt((x[:round(period * RATE)] ** 2).mean()))
        i = round(k * period * RATE)
        y[i:i + len(x)] += x * (ref / rms if rms else 1)            # no step in volume between the takes
    peak = float(np.abs(y).max())
    if peak > .98:
        y *= .98 / peak
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", out],
                   input=y.astype("<f4").tobytes(), check=True)
    return {"written": out, "takes": len(takes), "period": round(period * len(takes), 4), "seconds": round(len(y) / RATE, 2)}


def loop_file(src, out, period, lead=3.0, loops=None, name=None, quality=6):
    """Game music that repeats without a seam. period: seconds from one start to the next (whole bars, or the length of
    the original track, silence included). Written: the piece up to `period`, then its first `lead` seconds again with the
    ring of the ending under them; the repeat goes from `lead` to `period + lead`, two identical moments.
    loops: loops.tsv of the pack, where the line of this piece is written or replaced (name, first ms, last ms)."""
    import numpy as np
    x = _read(src, np)
    a, b = round(period * 1000), round(lead * 1000)
    n, m = a * RATE // 1000, b * RATE // 1000
    k = min(len(x), int(.8 * RATE))      # the recording may stop on a sounding note
    x[-k:] *= np.linspace(1, 0, k)[:, None] ** 2
    sound = len(_trim(x, np)) / RATE
    if len(x) < n:
        x = np.pad(x, ((0, n - len(x)), (0, 0)))
    tail = x[n:n + m].copy()
    fade = np.clip((len(tail) - np.arange(len(tail))) / (.3 * RATE), 0, 1)[:, None]     # gone before the seam
    again = x[:m].copy()
    again[:len(tail)] += tail * fade
    y = np.concatenate([x[:n], again, np.zeros((RATE // 10, 2), np.float32)])
    peak = float(np.abs(y).max())
    if peak > .98:
        y *= .98 / peak
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-",
                    "-c:a", "libvorbis", "-q:a", str(quality), out], input=y.astype("<f4").tobytes(), check=True)
    if loops:
        name = (name or os.path.splitext(os.path.basename(out))[0]).lower()
        rows = {}
        if os.path.exists(loops):
            with open(loops, encoding="utf-8") as f:
                rows = {r.split("\t")[0]: r.rstrip("\n") for r in f if r.strip()}
        rows[name] = f"{name}\t{b}\t{a + b}"
        with open(loops, "w", encoding="utf-8") as f:
            f.write("\n".join(rows[k] for k in sorted(rows)) + "\n")
    return {"written": out, "loop_ms": [b, a + b], "ring_s": round(len(tail) / RATE, 2), "silence_s": round(max(0, period - sound), 1)}


def _trim(x, np):
    loud = np.nonzero(np.abs(x).max(1) > 1e-3)[0]
    return x[:loud[-1] + 1] if len(loud) else x[:0]
