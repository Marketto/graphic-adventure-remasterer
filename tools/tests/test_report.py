"""Report of a remaster: sections, revisions, marks of the user, page. Pictures made here."""
import json
import os
import shutil
import subprocess
import sys
import time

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


ASK = {"question": "Quale lampada?", "options": [{"id": "ok", "label": "Questa", "then": "ok"}, {"id": "no", "label": "Da rifare", "then": "fix"}, {"id": "b", "label": "Prova la rossa"}]}


def test_a_decision_is_taken_on_the_page(data, tmp_path):
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a, "ask": ASK}])
    lamp = lambda: r.section(d, "oggetti")["items"][0]  # noqa: E731
    say = lambda c, rev=1, **k: r.notes(d, [{"id": "oggetti--lamp", "data": {"choice": c, "rev": rev, **k}}])  # noqa: E731
    assert [q["id"] for q in r.questions(d)] == ["oggetti--lamp"] and "Quale lampada?" in r.table(d)
    got = r.notes(d, [{"id": "review", "data": {"round": 1, "seen": {"oggetti--lamp": 1}}}])
    assert got["still_to_look_at"] == ["oggetti--lamp"] and lamp()["state"] == "ready"      # silence is not an answer
    got = say("no", text="più alta")
    assert lamp()["state"] == "fix" and got["to_fix"][0]["asked"] == "Da rifare · più alta" and got["answers"][0]["choice"] == "no"
    say("ok")
    assert lamp()["state"] == "approved" and r.questions(d) == []
    say("b")
    assert lamp()["state"] == "ready" and lamp()["answer"]["label"] == "Prova la rossa"
    say("")
    assert "answer" not in lamp() and say("", text="boh")["comments"][0]["note"] == "boh"
    r.set_ask(d, "oggetti", "lamp", {**ASK, "question": "E adesso?"})
    say("ok")                                                           # given to the question before
    assert r.questions(d) and lamp()["state"] == "ready"
    say("ok", rev=2)
    assert lamp()["state"] == "approved"
    pic(tmp_path / "a.png", "blue")
    r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": a}])
    assert "ask" not in lamp() and "answer" not in lamp() and lamp()["state"] == "ready"


@pytest.mark.parametrize("ask", [{"question": "", "options": ASK["options"]}, {"question": "X", "options": ASK["options"][:1]},
                                 {"question": "X", "options": [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}]},
                                 {"question": "X", "options": [{"id": "a", "label": "A", "then": "boh"}, {"id": "b", "label": "B"}]}])
def test_a_question_without_real_answers_is_refused(data, tmp_path, ask):
    d = r.load(data)
    with pytest.raises(ValueError):
        r.merge(d, "oggetti", [{"id": "lamp", "name": "Lampada", "after": pic(tmp_path / "a.png", "red"), "ask": ask}])


def test_an_animation_moves_beside_the_original(data, tmp_path):
    d = r.load(data)
    new = [pic(tmp_path / f"n{k}.png", (k * 50, 0, 0), (60, 90)) for k in range(4)]
    old = [pic(tmp_path / f"o{k}.png", (0, k * 90, 0), (12, 18)) for k in range(2)]
    item = {"id": "walk", "name": "Camminata", "anim": {"after": new, "before": old, "ms": 800}, "ask": ASK}
    r.merge(d, "protagonisti", [item])
    r.save(d, data)
    out = str(tmp_path / "pagina")
    assert r.build(data, out)["questions"][0]["name"] == "Camminata"
    j = json.load(open(os.path.join(out, "data.json"), encoding="utf-8"))
    it = next(s for s in j["sections"] if s["id"] == "protagonisti")["items"][0]
    assert (len(it["anim"]["after"]), len(it["anim"]["before"]), it["ms"]) == (4, 2, 800)
    assert it["after"] == it["anim"]["after"][0] and it["before"] == it["anim"]["before"][0]
    f, _, _, x, y, w, h = it["anim"]["before"][1]
    assert Image.open(os.path.join(out, f)).convert("RGB").getpixel((x + 3, y + 3)) == (0, 90, 0)
    pic(tmp_path / "n3.png", "white", (60, 90))
    assert r.merge(d, "protagonisti", [item]) == ["walk"]               # one frame changed: a new revision
    pic(tmp_path / "n3.png", "white", (61, 90))
    r.save(d, data)
    with pytest.raises(ValueError):
        r.build(data, out)


def test_ask_from_the_command_line(tmp_path):
    run = lambda *a: subprocess.run([sys.executable, RSTOOL, "report", *a], cwd=tmp_path, capture_output=True, text=True)  # noqa: E731
    run("init", "--title", "Prova")
    pic(tmp_path / "x.png", "green")
    (tmp_path / "i.json").write_text(json.dumps([{"id": "x", "name": "X", "anim": {"after": ["x.png", "x.png"]}}]))
    assert run("items", "oggetti", "i.json").returncode == 0
    q = run("ask", "oggetti", "x", "--question", "Va bene?", "--option", "si|Sì|ok", "--option", "no|No|fix|dimmi che cosa cambiare")
    assert q.returncode == 0, q.stderr
    assert "Va bene?" in run("questions").stdout and run("build").returncode == 0
    assert run("ask", "oggetti", "x", "--question", "Va bene?", "--option", "si|Sì").returncode != 0
    assert run("ask", "oggetti", "x", "--clear").returncode == 0 and "Va bene?" not in run("questions").stdout


@pytest.mark.skipif(not shutil.which("node"), reason="serve node")
def test_the_script_of_the_page_can_be_read(data, tmp_path):
    r.build(data, str(tmp_path / "pagina"))
    page = (tmp_path / "pagina" / "index.html").read_text(encoding="utf-8")
    (tmp_path / "p.mjs").write_text(page.rsplit("<script>", 1)[1].split("</script>")[0], encoding="utf-8")
    q = subprocess.run(["node", "--check", str(tmp_path / "p.mjs")], capture_output=True, text=True)
    assert q.returncode == 0, q.stderr


def test_a_cut_out_figure_gets_a_light_ground(data, tmp_path):
    d = r.load(data)
    Image.new("RGBA", (30, 40), (0, 0, 0, 0)).save(tmp_path / "f.png")
    r.merge(d, "oggetti", [{"id": "fig", "name": "Figura", "after": str(tmp_path / "f.png")}, {"id": "box", "name": "Scatola", "after": pic(tmp_path / "b.png", "red")}])
    r.save(d, data)
    r.build(data, str(tmp_path / "pagina"))
    j = json.load(open(tmp_path / "pagina" / "data.json", encoding="utf-8"))
    fig, box = next(s for s in j["sections"] if s["id"] == "oggetti")["items"]
    assert fig["cut"] and "cut" not in box and len(fig["after"]) == 7


def test_many_equal_decisions_are_taken_one_after_the_other(data, tmp_path):
    """in a browser: the section offers them one at a time, a yes brings the next, a no waits for the note"""
    play = pytest.importorskip("playwright.sync_api")
    chrome = next((c for c in (shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser")) if c), None)
    if not chrome:
        pytest.skip("serve un browser")
    d = r.load(data)
    assert "volti" not in [s["id"] for s in d["sections"]]
    r.add_section(d, "volti")
    ask = {"question": "Va bene?", "options": [{"id": "si", "label": "Sì", "then": "ok"}, {"id": "no", "label": "Da rifare", "then": "fix"}]}
    r.merge(d, "volti", [{"id": f"v{k}", "name": f"Volto {k}", "after": pic(tmp_path / f"v{k}.png", c), "ask": ask} for k, c in enumerate(("red", "blue", "green", "gold", "pink", "gray"))])
    r.save(d, data)
    r.build(data, str(tmp_path / "pagina"))
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--bind", "127.0.0.1", "-d", str(tmp_path / "pagina")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        with play.sync_playwright() as p:
            b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
            g = b.new_page(viewport={"width": 390, "height": 800})
            g.goto("http://127.0.0.1:8765/index.html", wait_until="domcontentloaded")
            assert "6 da decidere" in g.locator("#asks a").first.inner_text()          # one line, not six
            g.locator("#asks a").first.click()
            g.locator("button.one").click()
            assert g.locator("#vn").inner_text() == "Volto 0 · 1 di 6"
            g.locator("#vm .ask button").first.click()
            g.wait_for_function("document.querySelector('#vn').textContent.startsWith('Volto 1')")
            g.locator("#vm .ask button").nth(1).click()
            g.wait_for_timeout(700)
            assert g.locator("#vn").inner_text().startswith("Volto 1")                  # stays, for the note
            g.locator("#vm textarea").fill("occhi")
            g.locator("#nx").click()
            for k in range(2, 6):
                g.wait_for_function(f"document.querySelector('#vn').textContent.startsWith('Volto {k}')")
                g.locator("#vm .ask button").first.click()
            g.wait_for_function("!document.querySelector('#v').open")
            assert "Rivedi" in g.locator("button.one").inner_text()
            b.close()
    finally:
        srv.terminate()


def test_a_decision_in_the_summary_leads_to_its_own_item(data, tmp_path):
    """in a browser: the link shows the question itself, even beyond "Mostra altri" and with a tall picture"""
    play = pytest.importorskip("playwright.sync_api")
    chrome = next((c for c in (shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser")) if c), None)
    if not chrome:
        pytest.skip("serve un browser")
    d = r.load(data)
    a = pic(tmp_path / "a.png", "red")
    r.merge(d, "oggetti", [{"id": f"o{k}", "name": f"Oggetto {k}", "after": a, **({"ask": ASK} if k in (0, 20, 60) else {})} for k in range(70)])
    r.save(d, data)
    r.build(data, str(tmp_path / "pagina"))
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8766", "--bind", "127.0.0.1", "-d", str(tmp_path / "pagina")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    inside = """k=>{const a=document.querySelector(`[data-ask="${k}"]`);if(!a)return false;const q=a.getBoundingClientRect();
      return q.top>=document.querySelector("#menu").getBoundingClientRect().bottom&&q.bottom<=document.querySelector("#end").getBoundingClientRect().top}"""
    try:
        time.sleep(1)
        with play.sync_playwright() as p:
            b = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
            g = b.new_page(viewport={"width": 390, "height": 800})
            g.goto("http://127.0.0.1:8766/index.html", wait_until="domcontentloaded")
            for k in (60, 0, 20):
                g.locator("#asks a", has_text=f"Oggetto {k}:").click()
                g.wait_for_timeout(200)
                assert g.evaluate(inside, f"oggetti--o{k}"), k
                assert g.locator(".here b").first.inner_text() == f"Oggetto {k}"
                g.locator("#nav a").first.click()
                g.wait_for_timeout(100)
            g.goto("http://127.0.0.1:8766/index.html?x#oggetti--o60", wait_until="domcontentloaded")     # the address alone is enough
            g.wait_for_timeout(300)
            assert g.evaluate(inside, "oggetti--o60")
            b.close()
    finally:
        srv.terminate()
