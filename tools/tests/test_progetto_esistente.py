import json
import os
import subprocess
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, TOOLS)
from remaster_tools import housekeeping  # noqa: E402

ROOT = os.path.dirname(TOOLS)


def _repo(tmp_path, claude, skill=None):
    (tmp_path / "CLAUDE.md").write_text(claude, encoding="utf-8")
    if skill:
        d = tmp_path / ".claude" / "skills" / "disegni"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(skill, encoding="utf-8")
    return str(tmp_path)


def test_old_rules_are_found(tmp_path):
    r = _repo(tmp_path, "- Il metodo per gli sprite è doppio + vettoriale.\n- Le bande 16:9 si fanno con fal.ai\n", "---\nname: disegni\ndescription: sprite e sfondi HD\n---\nTesto")
    c = housekeeping.conflicts(r)
    assert not c["ok"] and {q["practice"] for q in c["conflicts"]} == {"ricalco", "bande-a-pagamento"}
    assert c["own_procedures"][0]["instead_of"] == ["hd-graphics"]


def test_what_is_already_left_behind_is_fine(tmp_path):
    c = housekeeping.conflicts(_repo(tmp_path, "- Doppio + vettoriale: superato.\n- Niente fal.ai per le bande.\n- Lingua: italiano.\n"))
    assert c["ok"]


def test_work_stops_until_it_is_settled(tmp_path):
    r = _repo(tmp_path, "- Il metodo è doppio + vettoriale.\n")
    data = {}
    assert housekeeping.open_items(data, r)
    data["rules"] = {"checked": housekeeping.fingerprint(r)}
    assert housekeeping.open_items(data, r) == []
    (tmp_path / "CLAUDE.md").write_text("- Sprite con potrace.\n", encoding="utf-8")         # a new rule: it has to be looked at again
    assert housekeeping.open_items(data, r)


def test_command(tmp_path):
    r = _repo(tmp_path, "- Lingua: italiano.\n")
    p = subprocess.run([sys.executable, os.path.join(TOOLS, "rstool.py"), "start", r, "--offline"], capture_output=True, text=True)
    assert json.loads(p.stdout)["read_first"] == "references/errori-gia-risolti.md"


def test_the_suite_does_not_contradict_itself():
    """its own skills and agents must not teach what it calls superseded"""
    import re
    rules = json.load(open(os.path.join(ROOT, "references", "pratiche-superate.json"), encoding="utf-8"))["practices"]
    bad = []
    for d in ("skills", "agents"):
        for base, _, files in os.walk(os.path.join(ROOT, d)):
            for f in files:
                if f.endswith(".md"):
                    text = open(os.path.join(base, f), encoding="utf-8").read()
                    assert "solo trattamenti" not in text.replace("*", ""), f
                    bad += [(f, r["id"]) for r in rules if r["id"] in ("ricalco", "niente-ridisegno") for p in r["any"] if re.search(p, text.replace('"doppio +\nvettoriale"', ""), re.I)]
    assert not bad, bad


def test_the_table_names_real_commands():
    import re
    table = open(os.path.join(ROOT, "references", "errori-gia-risolti.md"), encoding="utf-8").read()
    tool = open(os.path.join(TOOLS, "rstool.py"), encoding="utf-8").read()
    for name in set(re.findall(r"`(?:gfx|widescreen|work|qa) ([a-z-]+)", table)):
        assert f'"{name}"' in tool, name
