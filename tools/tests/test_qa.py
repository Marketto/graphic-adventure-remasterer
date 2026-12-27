"""Register of the proofs and magic numbers (invented data)."""
import datetime as dt
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from remaster_tools import qa  # noqa: E402


def _repo(tmp_path):
    r = str(tmp_path / "engine")
    os.makedirs(r)
    g = lambda *a: subprocess.run(["git", "-C", r, "-c", "user.name=t", "-c", "user.email=t@example.com", *a],  # noqa: E731
                                  check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q")
    for i, title in enumerate(["base", "Fix door", "Fix lamp"]):
        with open(os.path.join(r, "a.cpp"), "a") as f:
            f.write(f"line {i}\n")
        g("add", "-A")
        g("commit", "-q", "-m", title)
    return r, g


def test_coverage_shows_what_is_not_proven(tmp_path):
    r, g = _repo(tmp_path)
    reg = str(tmp_path / "qa" / "proofs.tsv")
    door = g("rev-parse", "HEAD~1")
    qa.record(reg, r, door, "door", "dos-it", "failed", "failed", now=dt.datetime(2020, 1, 1))
    qa.record(reg, r, door, "door", "dos-it", "failed", "ok", now=dt.datetime(2020, 1, 2))
    assert len(qa.load(reg)) == 1
    res = qa.coverage(reg, r, "HEAD~2..HEAD", ["dos-it", "amiga-en"])
    assert res["commits"][0]["versions"]["dos-it"][0]["state"] == "corretto"
    assert [(x["title"], x["version"]) for x in res["not_proven"]] == [
        ("Fix door", "amiga-en"), ("Fix lamp", "dos-it"), ("Fix lamp", "amiga-en")]
    assert qa.NOT_PROVEN in qa.coverage_markdown(res, ["dos-it", "amiga-en"])


def test_proof_survives_a_new_message(tmp_path):
    r, g = _repo(tmp_path)
    reg = str(tmp_path / "p.tsv")
    qa.record(reg, r, "HEAD", "lamp", "dos-it", "failed", "ok")
    g("commit", "--amend", "-q", "-m", "Another title")
    assert not qa.coverage(reg, r, "HEAD~1..HEAD", ["dos-it"])["not_proven"]


def test_failed_proof_is_a_gap(tmp_path):
    r, _ = _repo(tmp_path)
    reg = str(tmp_path / "p.tsv")
    qa.record(reg, r, "HEAD", "lamp", "dos-it", "ok", "failed")
    assert len(qa.coverage(reg, r, "HEAD~1..HEAD", ["dos-it"])["not_proven"]) == 1
    with pytest.raises(ValueError):
        qa.record(reg, r, "HEAD", "lamp", "dos-it", "ok", "maybe")


CHILD = "import sys; sys.path.insert(0, sys.argv[1]); from remaster_tools import qa; "


def _child(code, *args):
    return subprocess.Popen([sys.executable, "-c", CHILD + code, os.path.dirname(os.path.dirname(os.path.abspath(qa.__file__))), *args])


def test_parallel_writers_lose_nothing(tmp_path):
    r, _ = _repo(tmp_path)
    reg = str(tmp_path / "qa" / "proofs.tsv")
    code = "[qa.record(sys.argv[2], sys.argv[3], 'HEAD', f'{sys.argv[4]}-{i}', 'dos-it', 'failed', 'ok') for i in range(6)]"
    children = [_child(code, reg, r, str(n)) for n in range(8)]
    assert [c.wait(60) for c in children] == [0] * 8
    assert {x["case"] for x in qa.load(reg)} == {f"{n}-{i}" for n in range(8) for i in range(6)}
    assert os.listdir(tmp_path / "qa") == ["proofs.tsv"]


def test_abandoned_lock_and_limited_wait(tmp_path):
    r, _ = _repo(tmp_path)
    reg = str(tmp_path / "p.tsv")
    dead = _child("import os; lock = qa._locked(sys.argv[2]); lock.__enter__(); os._exit(3)", reg)
    assert dead.wait(60) == 3 and os.path.exists(reg + ".lock")
    qa.record(reg, r, "HEAD", "lamp", "dos-it", "failed", "ok")
    with qa._locked(reg):
        with pytest.raises(RuntimeError, match="sta scrivendo"):
            with qa._locked(reg, wait=0.2):
                pass
    assert not os.path.exists(reg + ".lock")


def test_magic_numbers():
    diff = """--- a/x.cpp
+++ b/x.cpp
@@ -10,3 +10,7 @@
 int a;
-	wait(85);
+	pause(85);
+	pause(42);
+	const int kPause = 77;	// 99
+	kOther = 12,
+	log("50"); x = 0; y += 1; z = 0x1F;
--- a/doc.md
+++ b/doc.md
@@ -1 +1 @@
+Uses 640 pixels
"""
    found = qa.magic_numbers(diff)
    assert [(f["line"], f["numbers"]) for f in found] == [(12, ["42"]), (15, ["0x1F"])]
