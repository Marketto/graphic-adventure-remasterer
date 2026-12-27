"""Whole playthrough with an invented game that lives in memory."""
import os
import subprocess
import sys
import wave

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from remaster_tools import inputs, playthrough as pt, qa  # noqa: E402

ADAPTER = '''
class Game:
    verbs = {"start": 0, "take": 1, "go": 1}
    def __init__(self, o):
        self.o, self.room, self.items, self.n, self.saved = o, "menu", set(), 0, []
    def do(self, s):
        if s.verb == "start": self.room = "cellar"
        if s.verb == "take": self.items.add(s.args[0]); self.n += 1
        if s.verb == "go" and not (s.args[0] == "roof" and "ladder" not in self.items): self.room = s.args[0]
    def state(self):
        return {"ROOM": self.room, "ITEM": self.items, "COUNT": {"taken": self.n}, "SPEED": self.o.get("speed", 1)}
    def save(self, n): self.saved.append(n)
    def resume(self, n): self.room = "cellar"; self.items = {"ladder"}
    def close(self): pass
def create(options): return Game(options)
'''
LINEAR = """== Cellar
start => ROOM:cellar
take ladder : seller=2? => ITEM:ladder COUNT:taken>0 !ITEM:rope   # comment
== Roof
go roof => ROOM:roof/terrace
go cellar => ROOM:cellar
"""


@pytest.fixture
def game(tmp_path):
    (tmp_path / "adapter.py").write_text(ADAPTER)
    (tmp_path / "linear.txt").write_text(LINEAR)
    (tmp_path / "variant.txt").write_text("#@ base linear.txt\n#@ after start\ntake lamp => ITEM:lamp\n"
                                          "#@ linear take ladder : seller=2? -> go roof\ngo attic => ROOM:attic\n")
    return tmp_path


def _play(game, name, out, **kw):
    opts = kw.pop("opts", {})
    a = pt.load_adapter(str(game / "adapter.py")).create(opts)
    return a, pt.play([str(game / name)], a, str(game / out), timeout=0, log=lambda *_: None, **kw)


def test_whole_game_and_chapter_saves(game):
    a, r = _play(game, "linear.txt", "o")
    assert r["ok"] and r["steps"] == r["total"] == 4 and a.saved == [2]


def test_stops_at_the_first_failure(game):
    (game / "wrong.txt").write_text("start\ngo roof => ROOM:roof\ntake ladder\n")
    _, r = _play(game, "wrong.txt", "o")
    assert not r["ok"] and r["steps"] == 1 and "ROOM:roof" in r["failed"]["why"]


def test_resume_is_declared(game):
    _, r = _play(game, "linear.txt", "o", resume=2)
    assert r["ok"] and r["resumed_from"] == 2 and r["total"] == 2


def test_variant_mixes_own_and_linear_steps(game):
    moves = [s.move for s in pt.load(str(game / "variant.txt"))]
    assert moves == ["start", "take lamp", "take ladder : seller=2?", "go roof", "go attic"]


@pytest.mark.parametrize("line", ["fly", "take", "start => cellar", "take ladder : seller=x"])
def test_bad_lines_are_refused(game, line):
    (game / "bad.txt").write_text(line + "\n")
    with pytest.raises(ValueError, match="bad.txt:1"):
        pt.load(str(game / "bad.txt"), {"start": 0, "take": 1})


def test_compare_original_and_remaster(game):
    _play(game, "linear.txt", "orig")
    _play(game, "linear.txt", "hd", opts={"speed": 2})
    d = pt.compare(str(game / "orig"), str(game / "hd"))
    assert not d["ok"] and set(d["differences"][0]["state"]) == {"SPEED"}
    assert pt.compare(str(game / "orig"), str(game / "hd"), ["ROOM", "ITEM"])["ok"]


def test_command_line(game):
    tool = os.path.join(HERE, "..", "rstool.py")
    run = lambda *a: subprocess.run([sys.executable, tool, "play", *a], capture_output=True, text=True, cwd=game)  # noqa: E731
    r = run("run", "linear.txt", "--adapter", "adapter.py", "--out", "o", "--option", "speed=3")
    assert r.returncode == 0, r.stderr
    r = run("variants", "variant.txt", "--adapter", "adapter.py", "--out", "v", "--timeout", "0")
    assert r.returncode == 0, r.stdout + r.stderr
    (game / "variant.txt").write_text("#@ base linear.txt\n#@ after start\ngo roof => ROOM:roof\n")
    r = run("variants", "variant.txt", "--adapter", "adapter.py", "--out", "v2", "--timeout", "0")
    assert r.returncode == 1
    assert run("check", "variant.txt", "--adapter", "adapter.py").returncode == 0


def test_mouse_and_finger_reach_the_same_point():
    calls = []
    x = inputs.X11Input(":9", (320, 200), (100, 50, 640, 400), run=lambda c: calls.append(c), sleep=lambda s: None)
    x.click(10, 10)
    assert calls[0][-2:] == ["121", "71"] and "mousedown" in calls[1]
    calls.clear()
    a = inputs.AdbInput((320, 200), (100, 50, 640, 400), adb="adb", run=lambda c: calls.append(c))
    a.click(10, 10)
    a.secondary(10, 10)
    assert calls[0][-2:] == ["121", "71"] and calls[1][-5:] == ["121", "71", "121", "71", "900"]


def test_audio_level_and_band(tmp_path):
    p = str(tmp_path / "a.wav")
    t = np.arange(44100) / 44100
    with wave.open(p, "wb") as w:
        w.setparams((1, 2, 44100, 0, "NONE", ""))
        w.writeframes((10000 * np.sin(2 * np.pi * 440 * t)).astype("<i2").tobytes())
    assert abs(qa.audio_level(p)["rms"] - 7071) < 20
    assert qa.audio_level(p, band=(400, 500), minimum=7000)["ok"]
    assert not qa.audio_level(p, band=(2000, 3000), minimum=100)["ok"]


def test_leaks():
    log = "    #0 0x1 in operator new(unsigned long) x\n    #1 0x2 in load() engine/disk.cpp:40\n"
    log += "SUMMARY: LeakSanitizer: 120 byte(s) leaked in 3 allocation(s).\n"
    r = qa.leaks(log)
    assert not r["ok"] and r["bytes"] == 120 and r["seen_in"] == ["engine/disk.cpp:40"]
    assert qa.leaks("bye")["ok"]


def _memcheck(*body, end="ERROR SUMMARY: 1 errors from 1 contexts (suppressed: 0 from 0)", lost=(0, 0, 0)):
    lines = ["Memcheck, a memory error detector", *body, "LEAK SUMMARY:",
             *(f"   {k} lost: {n:,} bytes in {min(n, 2)} blocks" for k, n in zip(("definitely", "indirectly", "  possibly"), lost)), end]
    return "".join(f"==77== {x}\n" for x in lines)


FRAMES = ["   at 0x4850858: malloc (vg_replace_malloc.c:447)", "   by 0x40011: load(int) (disk.cpp:40)", "   by 0x40012: main (main.cpp:9)"]


def test_valgrind_clean_and_false_alarms():
    r = qa.leaks(_memcheck("Mismatched free() / delete / delete []", *FRAMES, lost=(0, 0, 80)))
    assert r["ok"] and r["possibly_lost"] == 80 and r["mismatched_free"] == 1 and r["seen_in"] == []


@pytest.mark.parametrize("what,key", [
    ("Invalid read of size 4", "invalid"), ("Invalid free() / delete / delete[] / realloc()", "invalid"),
    ("Syscall param write(buf) points to unaddressable byte(s)", "invalid"),
    ("Conditional jump or move depends on uninitialised value(s)", "uninitialised"),
    ("Syscall param write(buf) points to uninitialised byte(s)", "uninitialised")])
def test_valgrind_errors(what, key):
    r = qa.leaks(_memcheck(what, *FRAMES) + _memcheck(what, *FRAMES))       # printed again after the summary
    assert not r["ok"] and r[key] == 1 and r["seen_in"] == ["disk.cpp:40"]


def test_valgrind_lost_memory():
    r = qa.leaks(_memcheck("1,048 (8 direct, 1,040 indirect) bytes in 1 blocks are definitely lost in loss record 1 of 2", *FRAMES, lost=(8, 1040, 0)))
    assert not r["ok"] and (r["bytes"], r["allocations"], r["seen_in"]) == (1048, 4, ["disk.cpp:40"])


def test_valgrind_killed_process_is_not_clean():
    with pytest.raises(ValueError, match="riepilogo"):
        qa.leaks(_memcheck(end=""))
    r = qa.leaks(_memcheck("Process terminating with default action of signal 15 (SIGTERM)"))
    assert not r["ok"] and r["killed_by"] == ["SIGTERM"]
    with pytest.raises(ValueError, match="leak-check"):
        qa.leaks("==7== Memcheck, a memory error detector\n==7== ERROR SUMMARY: 0 errors from 0 contexts\n")
