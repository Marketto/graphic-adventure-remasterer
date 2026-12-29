"""The automatic player of the Layer: whole games against a small fake engine that speaks the language of the play driver."""
import json
import os
import stat
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import playthrough as pt  # noqa: E402

RSTOOL = os.path.join(os.path.dirname(__file__), "..", "rstool.py")
# two rooms, a gate, a key to take and to use, a person with a question
ENGINE = r'''import os, sys, time
orders, pos = os.environ["REMASTER_PLAY"], 0
room, inv, flags, hand, mode, talk, opened, at = "", [], [], "-", "menu", "-", False, (0, 0)
Z = {"hall": {"key": (10, 10), "gate": (50, 50), "man": (90, 90)}, "garden": {"back": (20, 20)}}
cells = {(1, 1): "examine", (2, 2): "get", (3, 3): "speak", (4, 4): "key"}
def say(s): print(s, flush=True)
def point(p, more=""): say("PLAY ANSWER " + ("at %d,%d" % p + (" ends %d,%d" % p if more else "") if p else "none"))
say("WARNING: made for the tests")
while True:
    with open(orders) as f:
        f.seek(pos); new = f.read()
    if "\n" not in new:
        time.sleep(.002); continue
    new = new[:new.rindex("\n") + 1]; pos += len(new)
    for w in map(str.split, new.splitlines()):
        c, here = w[0], Z.get(room, {})
        if c in ("move", "rdown", "rup", "click") and len(w) > 2: at = int(w[1]), int(w[2])
        if c == "rdown": opened = True
        elif c == "rup":
            hand, opened = cells.get(at, "-") if opened else hand, False
        elif c == "click":
            z = next((n for n, p in here.items() if p == at), None)
            if mode == "menu": mode, room = "comment", "hall"
            elif mode == "comment": mode = "game"
            elif mode == "dialogue" and talk.endswith("1,3"):
                if at == (7, 2): flags.append("friend")
                mode, talk = "game", "-"
            elif mode == "dialogue": talk = "man who answering 1,3"
            elif z == "key" and hand == "get": inv.append("key"); del Z["hall"]["key"]
            elif z == "gate" and hand == "key": flags.append("open")
            elif z == "gate" and hand == "-" and "open" in flags: room = "garden"
            elif z == "back": room = "hall"
            elif z == "man" and hand == "speak": mode, talk = "dialogue", "man who asking"
            hand = "-"
        elif c == "snap":
            m = "inventory" if opened else mode
            say(f"PLAY SNAP |mode={m}|mouse=on|idle={int(m == 'game')}|loc={room}|char=me|foot=1,1|hand={hand}|flag={','.join(flags)}|local=|inv={','.join(inv)}|zone={','.join(here)}|talk={talk}")
        elif c == "find": point(here.get(w[1]))
        elif c == "route": point(here.get(w[1]), "ends")
        elif c == "findinv": point({"#1": (1, 1), "#2": (2, 2), "#3": (3, 3)}.get(w[1], (4, 4) if w[1] in inv else None))
        elif c == "findanswer": point((7, int(w[1])))
        elif c in ("save", "load"): say("PLAY ANSWER done")
        elif c == "quit": sys.exit()
'''
GAME = """from remaster_tools.layerplayer import LayerPlayer
class Game(LayerPlayer):
    CELLS = {"box": "#0", "examine": "#1", "get": "#2", "speak": "#3"}
    OWN = {"nuova-partita": 0}
    PATIENCE = 8
    def do_nuova_partita(self, step):
        self.click(1, 1)
create = Game
VERBS = {**LayerPlayer.COMMON, **Game.OWN}
"""
ROUTE = """== Atrio
nuova-partita => LOC:hall
prendi key    => INV:key !ZONA:key
parla man : who=3 => GF:friend
== Giardino
usa key gate  => GF:open
vai gate      => LOC:garden   # di fuori
vai back      => LOC:hall
"""


@pytest.fixture
def lab(tmp_path):
    e = tmp_path / "engine"
    e.write_text(f"#!{sys.executable}\n{ENGINE}")
    e.chmod(e.stat().st_mode | stat.S_IXUSR)
    (tmp_path / "adapter.py").write_text(GAME)
    (tmp_path / "r.txt").write_text(ROUTE)
    return tmp_path


def run(lab, name, route="r.txt"):
    game = pt.load_adapter(str(lab / "adapter.py")).create({"scummvm": str(lab / "engine"), "game": str(lab), "out": str(lab / name)})
    try:
        return pt.play([str(lab / route)], game, str(lab / name), timeout=.1, log=lambda *_: None)
    finally:
        game.close()


def test_a_whole_game_is_played(lab):
    r = run(lab, "a")
    assert r["ok"] and r["steps"] == 6, r["failed"]
    assert list(r["warnings"]) == ["WARNING: made for the tests"]
    assert run(lab, "b")["ok"] and pt.compare(str(lab / "a"), str(lab / "b"))["ok"]
    assert pt.coverage([str(lab / "a")], ["hall", "garden", "cellar"]) == {"seen": 2, "of": 3, "never": ["cellar"], "not_listed": []}


@pytest.mark.parametrize("old,new,why", [("who=3", "who=1", "GF:friend"), ("who=3", "who=2", "non c'è"), (" : who=3", "", "manca la risposta"),
                                         ("vai gate", "vai cellar", "cellar"), ("usa key", "usa lamp", "lamp")])
def test_a_wrong_game_is_not_called_right(lab, old, new, why):
    (lab / "x.txt").write_text(ROUTE.replace(old, new))
    r = run(lab, "x", "x.txt")
    assert not r["ok"] and why in r["failed"]["why"], r


def test_command_line(lab):
    q = subprocess.run([sys.executable, RSTOOL, "play", "run", "r.txt", "--adapter", "adapter.py", "--out", "o", "--option", f"scummvm={lab / 'engine'}", "--option", "game=."],
                       cwd=lab, capture_output=True, text=True)
    assert q.returncode == 0 and json.loads(q.stdout)["ok"], q.stdout + q.stderr
    (lab / "places.txt").write_text("hall\ngarden\n")
    q = subprocess.run([sys.executable, RSTOOL, "play", "coverage", "o", "--places", "places.txt"], cwd=lab, capture_output=True, text=True)
    assert json.loads(q.stdout)["never"] == []
