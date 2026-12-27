"""Completion of the games: shares, totals, page (invented data)."""
import copy
import json
import os
import re
import subprocess

import pytest
from _cli import run

from remaster_tools import progress

EXAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "references", "progress.example.json")


@pytest.fixture
def data():
    return copy.deepcopy(progress.load(EXAMPLE))


def _game(**share):
    return {"name": "Prova", "versions": ["A", "B"], "features": [
        {"name": "x", "weight": 3, "share": share.get("x", "before:100")},
        {"name": "y", "weight": 1, "share": share.get("y", "missing:100")}]}


def test_weights_versions_and_total():
    g = progress.compute({"games": [_game(y={"A": "missing:100", "B": "-"})]})[0]
    bars = dict(g["bars"])
    assert [progress.done(bars[k]) for k in ("A", "B", "Totale")] == [75, 100, 88]
    assert g["features"][1]["only"] == "solo A"
    one = _game()
    one["versions"] = ["A"]
    assert [b[0] for b in progress.compute({"games": [one]})[0]["bars"]] == ["A"]


@pytest.mark.parametrize("state,phase", [("merged", "merged"), ("open", "waiting"), ("closed", "doing")])
def test_state_of_the_pull_request_decides_the_phase(state, phase):
    q = progress.shares({"name": "x", "share": "before:40 7:60"}, "A", {"7": state})
    assert q["before"] == 40 and q[phase] == 60


@pytest.mark.parametrize("share", ["before:90", "before:50 9:50", "boh:100", "before:tanto", "before:-10 missing:110",
                                   "before:nan", {"A": "before:100"}])
def test_wrong_shares_are_refused(share):
    with pytest.raises(ValueError):
        progress.compute({"games": [_game(x=share)]})


def test_rounding_keeps_the_sum():
    q = progress.whole({"before": 33.4, "merged": 33.3, "waiting": 33.3, "doing": 0, "missing": 0})
    assert sum(q.values()) == 100 and sum(progress.whole(q, 20).values()) == 20


def test_page_is_one_safe_file(data):
    data["games"][0]["note"] = "<script>alert(1)</script>"
    text = progress.page(data, progress.compute(data))
    assert "<script" not in text and not re.search(r"(src|href)=|url\(|@import", text)
    assert text.count('class="scene"') == 1 and text.count('class="tip"') == 3
    data["games"][0]["color"] = "red;background:url(x)"
    with pytest.raises(ValueError):
        progress.page(data, progress.compute(data))


def test_unknown_drawing_or_color(data):
    data["games"][0]["marker"] = "drago"
    with pytest.raises(ValueError, match="drago"):
        progress.page(data, progress.compute(data))
    data["games"][0]["marker"] = "boat"
    del data["sprites"]["colors"]["n"]
    with pytest.raises(ValueError, match="«n»"):
        progress.page(data, progress.compute(data))


def test_refresh_warns_and_uses_the_real_state(data, monkeypatch):
    states = {"101": "MERGED\n", "102": "MERGED\n"}
    monkeypatch.setattr(progress.subprocess, "run", lambda c, **k: subprocess.CompletedProcess(c, 0, states[c[3]], ""))
    notes = progress.refresh(data, "tizio/motore")
    assert len(notes) == 1 and "102" in notes[0] and data["pull_requests"]["102"] == "merged"
    states["101"] = ""
    assert "non letto" in progress.refresh(data, "tizio/motore")[0] and data["pull_requests"]["101"] == "merged"


def test_command(tmp_path):
    r = run(["qa", "progress", EXAMPLE, "--out", tmp_path / "p" / "i.html"])
    assert r.returncode == 0 and "| Totale |" in r.stdout and (tmp_path / "p" / "i.html").stat().st_size > 5000
    bad = tmp_path / "b.json"
    bad.write_text(json.dumps({"updated": "oggi", "games": [_game(x="before:1")]}))
    r = run(["qa", "progress", bad])
    assert r.returncode == 1 and "sommano a 1" in r.stderr
