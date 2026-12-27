"""Code of the engine by author, on a small repository made here (invented people)."""
import json
import os
import subprocess

import pytest
from _cli import run

from remaster_tools import authors


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "clone"
    (r / "engines" / "faro").mkdir(parents=True)

    def git(*a, who="Persona A"):
        env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for k in ("AUTHOR", "COMMITTER"):
            env.update({f"GIT_{k}_NAME": who, f"GIT_{k}_EMAIL": "x@example.com"})
        return subprocess.run(["git", "-C", str(r), *a], check=True, capture_output=True, env=env, text=True).stdout.strip()

    def commit(who, title, files):
        for name, text in files.items():
            (r / name).write_bytes(text if isinstance(text, bytes) else text.encode())
        git("add", "-A")
        git("commit", "-q", "-m", title, who=who)
    git("init", "-q")
    lines = [f"int room_{i} = {i};" for i in range(6)]
    commit("persona.a", "FARO: Implement rooms", {"engines/faro/a.cpp": "\n".join(lines) + "\n", "engines/faro/b.dat": b"\0\1\n" * 9})
    commit("Persona B", "ALL: Rename a type", {"engines/faro/c.cpp": "int c;\n", "common.h": "int x;\n"})
    lines[0] = "int hall = 10;"
    commit("Persona A", "FARO: Fix the door", {"engines/faro/a.cpp": "\n".join(lines) + "\n"})
    lines[1:3] = ["int stairs = 11;", "int cellar = 12;"]
    commit("Persona à", "FARO: Tidy up", {"engines/faro/a.cpp": "\n".join(lines) + "\n"})
    return r, git, commit


def test_two_measures_and_kinds(repo):
    r, _, _ = repo
    res = authors.measure(str(r), "engines/faro/", waiting=1, aliases={"persona.a": "Persona A"})
    who = {a["name"]: a for a in res["authors"]}
    assert (res["files"], res["lines"], res["lines_merged"]) == (2, 7, 7)       # the binary file is left out
    a, b, c = who["Persona A"], who["Persona B"], who["Persona à"]
    assert (a["lines"], a["lines_merged"], a["features"], a["fixes"], a["waiting"]) == (4, 6, 1, 1, 0)
    assert (b["commits"], b["engine_commits"], b["features"]) == (1, 0, 0)
    assert (c["lines"], c["lines_merged"], c["waiting"], c["other"]) == (2, 0, 1, 1)
    alone = authors.measure(str(r), "engines/faro")
    assert {a["name"] for a in alone["authors"]} == {"persona.a", "Persona A", "Persona B", "Persona à"}
    assert all(a["lines"] == a["lines_merged"] and not a["waiting"] for a in alone["authors"])


@pytest.mark.parametrize("title,kind", [
    ("FARO: MENU: Add a button", "features"), ("fix(menu): close it", "fixes"), ("Fix support for doors", "fixes"),
    ("Implement workaround", "features"), ('Revert "Fix the door"', "other"), ("Rename variables", "other")])
def test_kind(title, kind):
    assert authors.kind(title) == kind


def test_wrong_requests(repo, tmp_path):
    r, git, _ = repo
    with pytest.raises(ValueError, match="nessun file"):
        authors.measure(str(r), "engines/altro")
    for bad in ({"tip": "boh"}, {"waiting": 40}, {"waiting": -1}):
        with pytest.raises(ValueError):
            authors.measure(str(r), "engines/faro", **bad)
    git("clone", "-q", "--depth", "1", r.as_uri(), str(tmp_path / "short"))
    with pytest.raises(ValueError, match="storia completa"):
        authors.measure(str(tmp_path / "short"), "engines/faro")


def test_command_feeds_the_page(repo, tmp_path):
    r, _, _ = repo
    data = tmp_path / "d.json"
    data.write_text(json.dumps({
        "updated": "oggi", "code": {"stats": "n/code.json", "aliases": {"persona.a": "Persona A"}},
        "games": [{"name": "Prova", "versions": ["A"], "features": [{"name": "x", "share": "before:100"}]}]}))
    before = run(["qa", "progress", data])
    assert before.returncode == 0 and "qa authors" in before.stderr
    run(["qa", "authors", r, "--dir", "engines/faro", "--waiting", "1", "--pr", "7", "--data", data], check=True)
    after = run(["qa", "progress", data, "--out", tmp_path / "p.html"], check=True)
    assert "con la PR 7" in after.stdout and "Persona à" in (tmp_path / "p.html").read_text(encoding="utf-8")
    assert run(["qa", "authors", r, "--dir", "engines/faro"]).returncode == 1
