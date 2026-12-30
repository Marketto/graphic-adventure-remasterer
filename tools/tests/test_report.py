"""Report of a remaster: sections, revisions, marks of the user, page. Pictures made here."""
import json
import os
import subprocess
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from remaster_tools import report as r  # noqa: E402

RSTOOL = os.path.join(os.path.dirname(__file__), "..", "rstool.py")


def pic(path, color, size=(30, 20)):
    Image.new("RGB", size, color).save(path)
    return str(path)


@pytest.fixture
def data(tmp_path):
    p = str(tmp_path / "report.json")
    r.init(p, "Prova & <gioco>")
    return p


def test_sections_follow_the_choices(tmp_path):
    p = str(tmp_path / "a.json")
    got = r.init(p, "X", {"graphics": {"enabled": True, "parts": ["backgrounds"]}, "audio": {"enabled": True}, "voice": {"enabled": False}})
    assert got["sections"] == ["ambientazioni", "musiche", "sfx", "motore"]
    with pytest.raises(ValueError):
        r.init(p, "X")


def test_theme_is_readable(tmp_path):
    im = Image.new("RGB", (100, 100), (110, 63, 95))
    im.paste((47, 97, 48), (0, 0, 100, 30))
    im.paste((200, 48, 32), (60, 60, 80, 80))
    im.paste((250, 245, 230), (10, 60, 40, 70))
    im.save(tmp_path / "s.png")
    c = r.colors([str(tmp_path / "s.png")])
    assert len({c["ground"], c["board"], c["accent"]}) == 3
    r.check_theme({**r.THEME, **c})
    with pytest.raises(ValueError):
        r.check_theme({**r.THEME, "paper": r.THEME["ink"]})


def test_revisions_answer_the_marks(data, tmp_path):
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    assert r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}, {"id": "door", "name": "Porta", "after": a}]) == ["lamp", "door"]
    mark = {"id": "oggetti--lamp", "data": {"bad": True, "tags": ["Colori sbagliati"], "text": "blu", "rev": 1}}
    got = r.notes(d, [mark, {"id": "review", "data": {"round": 1, "seen": {"oggetti--lamp": 1, "oggetti--door": 1}}}])
    lamp, door = r.section(d, "oggetti")["items"]
    assert got["to_fix"][0]["asked"] == "Colori sbagliati · blu" and got["review_closed"]
    assert (lamp["state"], door["state"], d["round"]) == ("fix", "approved", 2)
    assert r.merge(d, "oggetti", [{"id": "door", "name": "Porta", "after": a, "state": "ready"}]) == []
    assert [i["id"] for i in r.section(d, "oggetti")["items"]] == ["door", "lamp"]
    assert r.section(d, "oggetti")["items"][0]["state"] == "approved"
    pic(tmp_path / "a.png", "blue")
    assert r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}]) == ["lamp"]
    assert r.section(d, "oggetti")["items"][0]["state"] == "ready"
    assert r.notes(d, [mark])["to_fix"] == []


def test_build_publishes_only_what_changes(data, tmp_path):
    d = r.load(data)
    items = [{"id": f"o{k}", "name": f"O {k} </script>", "after": pic(tmp_path / f"{k}.png", (k * 20, 9, 9)), "before": pic(tmp_path / f"b{k}.png", (9, k * 20, 9), (10, 7))} for k in range(9)]
    r.merge(d, "oggetti", items)
    r.set_section(d, "secondari", counts={"todo": 30, "approved": 10})
    r.save(d, data)
    out = str(tmp_path / "pagina")
    first = r.build(data, out)
    assert {"index.html", "data.json"} < set(first["publish"]) and len(first["publish"]) == 4
    page = open(os.path.join(out, "index.html"), encoding="utf-8").read()
    assert "@@" not in page and "Prova &amp; &lt;gioco&gt;" in page
    j = json.load(open(os.path.join(out, "data.json"), encoding="utf-8"))
    sec = {s["id"]: s for s in j["sections"]}
    assert sec["secondari"]["percent"] == 25 and sec["oggetti"]["counts"] == {"ready": 9}
    f, w, h, x, y, cw, ch = sec["oggetti"]["items"][4]["before"]
    assert (cw, ch) == (10, 7) and Image.open(os.path.join(out, f)).convert("RGB").getpixel((x + 3, y + 3)) == (9, 80, 9)
    r.published(out)
    assert r.build(data, out)["publish"] == []
    r.set_section(d, "secondari", counts={"todo": 20, "approved": 20})
    r.save(d, data)
    assert r.build(data, out)["publish"] == ["data.json"]


def test_command_line(tmp_path):
    run = lambda *a: subprocess.run([sys.executable, RSTOOL, "report", *a], cwd=tmp_path, capture_output=True, text=True)  # noqa: E731
    assert run("init", "--title", "Prova").returncode == 0
    pic(tmp_path / "x.png", "green")
    (tmp_path / "i.json").write_text(json.dumps([{"id": "x", "name": "X", "after": "x.png"}]))
    q = run("items", "oggetti", "i.json")
    assert q.returncode == 0, q.stderr
    assert run("set", "musiche", "--goal", "Sei brani", "--count", "approved=5", "ready=1").returncode == 0
    assert "| Musiche | 98% | 1 da guardare, 5 approvati |" in run("table").stdout
    assert run("build").returncode == 0 and (tmp_path / "report/pagina/data.json").exists()


def test_an_item_that_skipped_a_step_is_not_finished(data, tmp_path):
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    r.merge(d, "ambientazioni", [{"id": "hall", "name": "Atrio", "after": a}])
    r.notes(d, [{"id": "review", "data": {"round": 1, "seen": {"ambientazioni--hall": 1}}}])
    hall = r.section(d, "ambientazioni")["items"][0]
    assert hall["state"] == "approved"
    r.set_section(d, "ambientazioni", steps=["ridisegno", "luci"])
    assert hall["state"] == "doing"                                     # approved before the recipe was complete: open again
    r.merge(d, "ambientazioni", [{"id": "hall", "name": "Atrio", "after": a, "done": ["ridisegno"]}])
    r.notes(d, [{"id": "review", "data": {"round": 2, "seen": {"ambientazioni--hall": 1}}}])
    assert r.section(d, "ambientazioni")["items"][0]["state"] == "doing"
    pic(tmp_path / "a.png", "blue")
    r.merge(d, "ambientazioni", [{"id": "hall", "name": "Atrio", "after": a, "done": ["ridisegno", "luci"]}])
    assert r.section(d, "ambientazioni")["items"][0]["state"] == "ready"
    with pytest.raises(ValueError):
        r.merge(d, "ambientazioni", [{"id": "hall", "name": "Atrio", "after": a, "done": ["magia"]}])


def test_only_what_the_page_has_shown_is_approved(data, tmp_path):
    d = r.load(data)
    a, b = pic(tmp_path / "a.png", "red"), pic(tmp_path / "b.png", "green")
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}, {"id": "door", "name": "Porta", "after": b}, {"id": "box", "name": "Scatola", "after": b}])
    pic(tmp_path / "a.png", "blue")                                     # changed after the user has closed the review
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}])
    got = r.notes(d, [{"id": "review", "data": {"round": 1, "seen": {"oggetti--lamp": 1, "oggetti--door": 1}}}])
    assert {i["id"]: i["state"] for i in r.section(d, "oggetti")["items"]} == {"lamp": "ready", "door": "approved", "box": "ready"}
    assert sorted(got["still_to_look_at"]) == ["oggetti--box", "oggetti--lamp"]


def test_a_mark_can_be_taken_back_and_a_new_picture_forgets_it(data, tmp_path):
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}])
    mark = lambda bad, rev: [{"id": "oggetti--lamp", "data": {"bad": bad, "text": "blu", "rev": rev}}]  # noqa: E731
    lamp = lambda: r.section(d, "oggetti")["items"][0]  # noqa: E731
    r.notes(d, mark(True, 1))
    assert lamp()["state"] == "fix"
    r.notes(d, mark(False, 1))
    assert lamp()["state"] == "ready" and "asked" not in lamp()
    r.notes(d, mark(True, 1))
    pic(tmp_path / "a.png", "blue")
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}])
    assert "asked" not in lamp()
    r.remove(d, "oggetti", ["lamp"])
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}])
    assert lamp()["rev"] == 3                                           # an old mark cannot fit it again


def test_steps_follow_the_picture(data, tmp_path):
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    r.set_section(d, "ambientazioni", steps=["ridisegno", "luci"])
    hall = lambda **k: (r.merge(d, "ambientazioni", [{"id": "hall", "name": "Atrio", "after": a, **k}]), r.section(d, "ambientazioni")["items"][0])[1]  # noqa: E731
    assert hall(done=["ridisegno"])["state"] == "doing"
    assert r.load(r.build((r.save(d, data), data)[1], str(tmp_path / "out"))["folder"] + "/data.json")["sections"][2]["items"][0]["missing"] == ["luci"]
    assert hall(done=["ridisegno", "luci"])["state"] == "ready"         # the last step, on the same picture
    pic(tmp_path / "a.png", "blue")
    assert hall()["state"] == "doing"                                   # another picture: every step again
    r.set_section(d, "ambientazioni", steps=["disegno"])
    assert hall(name="Sala")["state"] == "doing"
    r.set_section(d, "ambientazioni", steps=[])
    assert r.section(d, "ambientazioni")["items"][0]["state"] == "ready"


def test_one_hundred_means_everything():
    assert r.percent({"approved": 299, "ready": 1}) == 99 and r.percent({"approved": 300}) == 100


def test_menu_and_summary(tmp_path):
    p = str(tmp_path / "report.json")
    r.init(p, "X")
    d = r.load(p)
    d["sections"].append({"id": "extra", "title": "Extra", "glyph": "", "goal": "", "unit": "cose", "counts": {}, "items": []})
    r.section(d, "protagonisti")["counts"] = {"ready": 3, "todo": 1}
    r.section(d, "secondari")["counts"] = {"approved": 2, "doing": 4}
    pages = r.pages([{**s, "counts": r.totals(s)} for s in d["sections"]])
    assert [q["id"] for q in pages][:4] == ["scenari", "personaggi", "oggetti", "ui"] and pages[-1]["id"] == "extra"
    who = pages[1]
    assert who["sections"] == ["protagonisti", "secondari"] and (who["finished"], who["total"]) == (5, 10)


def test_items_move_with_their_judgement(tmp_path):
    p = str(tmp_path / "report.json")
    r.init(p, "X")
    d = r.load(p)
    d["sections"] = [s for s in d["sections"] if s["id"] != "ui"]
    r.add_section(d, "ui")
    ids = [s["id"] for s in d["sections"]]
    assert ids.index("ui") == ids.index("oggetti") + 1
    r.merge(d, "oggetti", [{"id": "a", "name": "A", "group": "Borsa"}, {"id": "b", "name": "B", "group": "Porte"}, {"id": "c", "name": "C"}])
    r.section(d, "oggetti")["items"][0]["state"] = "approved"
    assert r.move(d, "oggetti", "ui", "Borsa") == 1 and r.move(d, "oggetti", "ui", ids=["c"]) == 1
    assert [i["id"] for i in r.section(d, "oggetti")["items"]] == ["b"]
    assert r.section(d, "ui")["items"][0]["state"] == "approved"
    with pytest.raises(ValueError):
        r.move(d, "oggetti", "ui", ids=["zz"])
    with pytest.raises(ValueError):
        r.add_section(d, "ui")


def test_a_note_alone_is_read_and_not_approved_in_silence(data, tmp_path):
    d = r.load(data)
    r.merge(d, "oggetti", [{"id": n, "name": n, "after": pic(tmp_path / f"{n}.png", "red")} for n in ("lamp", "door")])
    got = r.notes(d, [{"id": "oggetti--lamp", "data": {"bad": False, "tags": [], "text": " più scura? ", "rev": 1}},
                      {"id": "review", "data": {"round": 1, "seen": {"oggetti--lamp": 1, "oggetti--door": 1}}}])
    assert got["comments"] == [{"id": "oggetti--lamp", "name": "lamp", "note": "più scura?"}] and not got["to_fix"]
    assert {i["id"]: i["state"] for i in r.section(d, "oggetti")["items"]} == {"lamp": "ready", "door": "approved"}
