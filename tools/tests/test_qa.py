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
