"""Speed of the machines of the time, loading times, waiting signal (invented data)."""
import json
import os
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import loading, platforms  # noqa: E402

WAIT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "remaster_tools", "templates", "launcher", "waiting.js"))


def test_cadence_finds_the_clock():
    a = platforms.cadence("amiga", 98.7)["candidates"][0]
    assert (a["clock"], a["count"], a["step_ms"]) == ("pal", 5, 100.0)
    d = platforms.cadence("dos", 42.5, "vga-320x200")["candidates"]
    assert len(d) == 1 and d[0]["count"] == 3
    assert platforms.cadence("dos", 55)["candidates"][0]["clock"] == "bios-18.2hz"
    assert platforms.cadence("sconosciuta", 55)["candidates"] == []
    for bad in ((0, None), (50, "pal")):
        with pytest.raises(ValueError):
            platforms.cadence("dos", *bad)


def _m(**steps):
    return {"segments": [{"name": k, "median_ms": v} for k, v in steps.items()]}


def test_speed_bound_to_the_machine_or_not():
    r = platforms.machine_speed({"386": _m(walk=120, talk=100), "486": _m(walk=60, talk=100)}, "486")
    assert [s["depends_on_machine"] for s in r["scenes"]] == [True, False] and "dipende dalla macchina" in r["advice"]
    r = platforms.machine_speed({"386": _m(walk=100, talk=100), "486": _m(walk=100, talk=101)}, "486")
    assert "passo fisso" in r["advice"]
    assert "una sola macchina" in platforms.machine_speed({"486": _m(walk=60)}, "486")["advice"]
    with pytest.raises(ValueError):
        platforms.machine_speed({"486": _m(walk=60)}, "386")


def _log(p, rows):
    p.write_text("".join(f"Remaster: background {s} in {ms} ms, {d} decoded\n" + (f"Remaster: scene {s} shown after {sh} ms\n" if sh else "")
                         for s, ms, d, sh in rows))
    return str(p)


def test_loading_report(tmp_path):
    old = _log(tmp_path / "a", [("hall", 900, 2, 1200), ("cave", 400, 1, 500)])
    new = _log(tmp_path / "b", [("hall", 400, 1, 700), ("cave", 390, 1, 510), ("hall", 2, 0, 90)])
    r = loading.report(new, old)
    assert r["slow"] == ["hall"] and r["background_ms"] == {"first": 395, "return": 2} and r["whole_change_measured"] == 3
    assert r["compare"]["before_ms"] == 1700 and r["compare"]["after_ms"] == 1210 and r["compare"]["slower"] == []
    assert loading.report(old)["decoded_twice"] == ["hall"]
    (tmp_path / "c").write_text("niente\n")
    with pytest.raises(ValueError):
        loading.report(str(tmp_path / "c"))


@pytest.mark.skipif(not shutil.which("node"), reason="node non installato")
def test_forecast_learns_the_device():
    js = f"""const {{createForecast, pickSignal}} = require({json.dumps(WAIT)});
const f = createForecast(), room = {{background: 4, rest: 1}};
const first = f.expected(room, false);
for (let i = 0; i < 30; i++) {{ f.measured(room, false, 4 * 200 + 50); f.measured(room, true, 50); }}
const g = createForecast(f.save());
g.measured(room, false, 1e7);
console.log(JSON.stringify({{first, fresh: f.expected(room, false), back: f.expected(room, true), spike: g.expected(room, false),
  sig: [null, 599, 600].map(v => pickSignal(v))}}));"""
    r = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    assert r["first"] is None and abs(r["fresh"] - 850) < 10 and abs(r["back"] - 50) < 1
    assert r["spike"] < 2 * r["fresh"]          # one absurd time does not spoil the forecast
    assert r["sig"] == [{"small": False, "delay": 300}, {"small": True, "delay": 800}, {"small": False, "delay": 0}]
