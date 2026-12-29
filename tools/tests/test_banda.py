"""Band rendering: beats, swing, ranges, drums. Invented data, no sampler needed."""
import os
import random
import shutil
import sys
import wave

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import audio_band as b, audio_midi as m  # noqa: E402


def test_beats_follow_a_loose_performance():
    r, t, on = random.Random(3), 0.0, []
    for k in range(60):
        on += [t, t + .3]
        t += .45 * (1 + .02 * (k > 30)) + r.gauss(0, .006)
    g = b.beats(on, .465, 0)
    assert all(abs(b.to_beats(x, g) - round(b.to_beats(x, g))) < .08 for x in on[::2][:58])


def test_snap_to_shuffle():
    assert b.snap(3.6, (0, 2 / 3), 1) == pytest.approx(3 + 2 / 3)
    assert b.snap(3.96, (0, 2 / 3), 1) == pytest.approx(4)
    assert b.snap(3.6, (0, 2 / 3), 0) == 3.6


def test_a_phrase_moves_whole_and_wide_ones_fold():
    ns = [[0, .2, 70], [.3, .2, 84], [2, .2, 70]]
    assert [n[2] for n in b.fit_range(ns, 50, 80)] == [58, 72, 70]
    assert [n[2] for n in b.fit_range([[0, .2, 50], [.2, .2, 90]], 50, 80)] == [50, 78]


def test_drums_and_midi_file(tmp_path):
    hits = b.drums(3, {"order": ["a", "f"], "patterns": {"a": [[0, 36, 100]], "f": [[3, 38, 100]]}, "every": {"3": [[0, 49, 90]]}}, random.Random(1))
    assert [(h[0], h[2]) for h in hits] == [(0, 36), (0, 49), (7, 38), (8, 36)]
    f = str(tmp_path / "a.mid")
    b.write_part(f, [(1.0, 2, (0x90, 60, 90)), (1.5, 1, (0x80, 60, 0))], 2)
    (t, a, e, k), = m.note_list(f)
    assert (round(a, 3), round(e, 3), k) == (1.0, 1.5, 60)


def test_damaged_samples_are_found(tmp_path):
    good = b"RIFF" + (28).to_bytes(4, "little") + b"WAVE" + b"\n" * 24
    (tmp_path / "ok.wav").write_bytes(good)
    (tmp_path / "crlf.wav").write_bytes(good.replace(b"\n", b"\r\n"))
    assert [os.path.basename(f) for f in b.damaged(str(tmp_path))] == ["crlf.wav"]


def test_second_pass_follows_a_player_who_speeds_up():
    t, on, p = 0.0, [], .313
    for k in range(200):
        on += [t, t + p / 2]
        t += p
        p -= .035 / 200
    g = b.refine(b.beats(on, .313, 0), on, (0, .5))
    x = [b.to_beats(o, g) for o in on[:390]]
    assert max(abs(q - b.snap(q, (0, .5), 1)) for q in x) < .1
    assert round(x[380]) == 190


def test_one_high_note_does_not_drag_a_long_phrase():
    ns = [[i * .25, .2, 70 + i % 3] for i in range(30)]
    ns[15][2] = 88
    out = [n[2] for n in b.fit_range(ns, 40, 86)]
    assert out[15] == 76 and [k for i, k in enumerate(out) if i != 15] == [70 + i % 3 for i in range(30) if i != 15]


def test_only_the_samples_in_use_are_checked(tmp_path):
    (tmp_path / "bad.wav").write_bytes(b"RIFF" + bytes(40))
    sfz = tmp_path / "a.sfz"
    sfz.write_text("<region> sample=sub/Good One.wav key=60\n")
    assert b._sample_names(str(sfz)) == {"good one.wav"} and b.damaged(str(tmp_path), {"good one.wav"}) == []
    sfz.write_text('#include "x.sfz"\n<region> sample=a.wav\n')
    assert b._sample_names(str(sfz)) is None


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg assente")
def test_sfz_from_recordings_fixes_octave_and_tuning(tmp_path):
    np = pytest.importorskip("numpy")
    for name, f in (("A2", 220 * 2 ** (10 / 1200)), ("E3", 329.63)):       # one octave above what the names say
        t = np.arange(b.RATE) / b.RATE
        x = sum(np.sin(2 * np.pi * f * h * t) / h for h in (1, 2, 3)) * np.exp(-2 * t) * .3
        with wave.open(str(tmp_path / f"{name}_mf_1.wav"), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(b.RATE), w.writeframes((x * 32767).astype("<i2").tobytes())
    r = b.sfz_from_recordings(str(tmp_path), str(tmp_path / "o.sfz"))
    assert r["octave_shift"] == 12 and r["keys"] == [57, 64] 
    cents = int((tmp_path / "o.sfz").read_text().split("tune=")[1].split()[0])
    assert abs(cents + 10) <= 2       # the spectrum bins are 1-2 cents wide


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg assente")
@pytest.mark.parametrize("period, silence", [(4.0, 0), (9.0, 4.0)])
def test_loop_file_has_two_identical_moments(tmp_path, period, silence):
    np = pytest.importorskip("numpy")
    t = np.arange(int(5 * b.RATE)) / b.RATE
    x = (np.sin(2 * np.pi * (200 + 40 * t) * t) * .4 * 32767).astype("<i2")
    src = str(tmp_path / "a.wav")
    with wave.open(src, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(b.RATE), w.writeframes(x.tobytes())
    r = b.loop_file(src, str(tmp_path / "Theme.ogg"), period, 2.0, str(tmp_path / "loops.tsv"))
    first, last = r["loop_ms"]
    assert (last - first) / 1000 == period and abs(r["silence_s"] - silence) < .1
    assert (tmp_path / "loops.tsv").read_text() == f"theme\t{first}\t{last}\n"
    y = b._read(r["written"], np)[:, 0]
    i, j = first * b.RATE // 1000, last * b.RATE // 1000
    assert len(y) >= j and np.corrcoef(y[i - 4800:i], y[j - 4800:j])[0, 1] > .98


def test_a_grace_note_follows_its_main_note():
    grid = [k * .5 for k in range(20)]
    # an ornament of 40 ms, one semitone under a note played a little late, and a lone short note
    notes = [[1.10, 1.14, 71], [1.14, 1.60, 72], [3.05, 3.09, 60]]
    grace, main, lone = b.place(notes, grid, [0, .5], 1.0)
    assert main[0] == 2.5 or main[0] == 2.0
    assert abs((main[0] - grace[0]) - .08) < 1e-6      # still 40 ms before it
    assert abs(lone[0] - 6.1) < 1e-6                   # nothing to follow: left where it was played


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg assente")
def test_chain_joins_takes_on_the_bar(tmp_path):
    np = pytest.importorskip("numpy")
    for name, amp in (("a", .4), ("b", .2)):
        x = np.zeros(3 * b.RATE)
        x[:2 * b.RATE] = amp * np.sin(np.arange(2 * b.RATE) * .05)
        with wave.open(str(tmp_path / (name + ".wav")), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(b.RATE), w.writeframes((x * 32767).astype("<i2").tobytes())
    r = b.chain([str(tmp_path / "a.wav"), str(tmp_path / "b.wav")], str(tmp_path / "o.wav"), 2.0)
    y = b._read(r["written"], np)[:, 0]
    assert r["period"] == 4.0 and len(y) == 5 * b.RATE
    assert abs(np.abs(y[:b.RATE]).max() - np.abs(y[2 * b.RATE:3 * b.RATE]).max()) < .01
