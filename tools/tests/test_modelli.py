"""Registry of the local models and the card of the one trained on a project."""
import json
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import modelli, trainset  # noqa: E402


def test_updates_put_a_changed_licence_first():
    known = {m["repo"]: m for m in modelli.registry() if m.get("repo")}
    names = list(known)

    def ask(repo):
        if repo == names[0]:
            raise OSError("offline")
        label = known[repo]["etichetta"]
        tags = [] if repo == names[2] else ["license:" + label] if label in ("apache-2.0", "mit", "openrail", "openrail++", "creativeml-openrail-m", "cc-by-nc-4.0") else ["license:other"]
        return {"sha": "new" if repo in names[1:3] else known[repo]["revisione"], "tags": tags, "cardData": {"license_name": label}, "lastModified": "2030-01-02T00"}
    r = modelli.updates(ask)
    assert [c["repo"] for c in r["changed"]] == [names[2], names[1]] and "nessuna" in r["changed"][0]["licence_changed"]
    assert len(r["unreachable"]) == 1 and r["same"] == len(names) - 3


def test_every_judgement_has_a_reason():
    for m in modelli.registry():
        assert m.get("giudizio") in (None, "scelto", "riserva", "scartato")
        assert not m.get("giudizio") or m.get("perche"), m["nome"]
        assert bool(m.get("repo")) == bool(m.get("revisione")), m["nome"]
    assert "| FLUX.2 klein 4B | scelto |" in modelli.table()


def test_card_is_private_with_pictures_of_a_game(tmp_path):
    items = []
    for k, (verdict, rights) in enumerate((("approvata", "gioco"), ("approvata", "gioco"), ("bocciata", "gioco"))):
        Image.new("RGB", (40, 30), (k * 60, 20, 90)).save(tmp_path / f"{k}.png")
        items.append({"image": f"{k}.png", "subject": "stile", "verdict": verdict, "rights": rights, "caption": "a room", "holdout": k == 1, "reason": "luci spente"})
    (tmp_path / "s.json").write_text(json.dumps({"items": items}))
    trainset.build(str(tmp_path / "s.json"), str(tmp_path / "set"))
    r = trainset.card(str(tmp_path / "set"), "stile", str(tmp_path / "README.md"), "prova")
    assert r["private"] and not r["ready"] and r["counts"] == {"addestramento": 1, "prova": 1, "bocciate": 1}
    text = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "base_model: black-forest-labs/FLUX.2-klein-base-4B" in text and "license: other" in text and "Provato: ancora niente" in text
    with pytest.raises(ValueError):
        trainset.card(str(tmp_path / "set"), "stile", str(tmp_path / "x.md"), "prova", licence="apache-2.0")
    with pytest.raises(ValueError):
        trainset.card(str(tmp_path / "set"), "stile", str(tmp_path / "x.md"), "prova", base="FLUX.2 klein 9B")


def test_card_of_free_pictures_keeps_the_licence_of_the_base(tmp_path):
    Image.new("RGB", (40, 30), (9, 20, 90)).save(tmp_path / "a.png")
    (tmp_path / "s.json").write_text(json.dumps({"items": [{"image": "a.png", "subject": "il cane", "verdict": "approvata", "rights": "proprie", "caption": "a dog"}]}))
    trainset.build(str(tmp_path / "s.json"), str(tmp_path / "set"))
    go = lambda **k: trainset.card(str(tmp_path / "set"), "il cane", str(tmp_path / "R.md"), "prova", **k)  # noqa: E731
    assert not go(licence="mit")["private"]
    text = (tmp_path / "R.md").read_text(encoding="utf-8")
    assert "license: mit" in text and "da dichiarare" in text
    go(no_real_people=True)
    assert "Nessuna persona reale" in (tmp_path / "R.md").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        go(base="DreamShaper 8", licence="mit")
    with pytest.raises(ValueError):
        go(base="LaMa")
