"""Listening page and pronunciation across words; all data invented."""
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import phrase, review  # noqa: E402


@pytest.mark.parametrize("text, want", [
    ("È più grande", "È ppiù ggrande"), ("vado a casa", "vado a ccasa"), ("Ho fatto tardi", "Ho ffatto tardi"),
    ("che storia", "che storia"), ("lo zio", "lo zio"), ("è gnocco", "è gnocco"), ("città vecchia", "città vvecchia"),
    ("sì, certo", "sì, certo"), ("è Marco", "è Marco"), ("e allora", "e allora"), ("la casa", "la casa"), ("ha chiesto", "ha cchiesto")])
def test_italian_lengthening(text, want):
    assert phrase.join_words(text)[0] == want


def test_skip_and_unknown_language():
    assert phrase.join_words("a boston", skip=["Boston"])[0] == "a boston"
    with pytest.raises(ValueError):
        phrase.join_words("hi", lang="xx")


def test_listen_page(tmp_path):
    f = tmp_path / "un file.mp3"
    f.write_bytes(b"x")
    v = {"id": "a", "label": "</script><b>", "file": str(f)}
    spec = {"title": "Prova & <ascolto>", "round": "r1", "groups": [{"id": "g", "title": "G", "versions": [v]}]}
    r = review.listen_page(spec, str(tmp_path / "o"))
    page = open(r["written"], encoding="utf-8").read()
    data = re.search(r'type="application/json">(.*?)</script>', page, re.S).group(1)
    assert json.loads(data)["groups"][0]["versions"][0] == {**v, "file": "audio/g-a.mp3"}
    assert "Prova &amp; &lt;ascolto&gt;" in page and "@@" not in page and (tmp_path / "o/audio/g-a.mp3").exists()
    spec["groups"][0]["versions"].append(v)
    with pytest.raises(ValueError):
        review.listen_page(spec, str(tmp_path / "o"))
