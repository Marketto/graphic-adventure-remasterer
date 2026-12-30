"""Plan: estimates from the analysis counts, packages under the token budget, table, status.
All data are invented."""
import datetime as dt
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
RSTOOL = os.path.join(os.path.dirname(HERE), "rstool.py")

from remaster_tools import plan, project, report  # noqa: E402
import _cli  # noqa: E402

COUNTS = {"backgrounds": 120, "bg_pixels": 120 * 64000, "sprite_frames": 1500,
          "text_lines": 3200, "text_chars": 140000, "voice_lines": 2600, "voice_chars": 95000,
          "music_tracks": 24, "sfx": 180, "manual_pages": 24, "translate_languages": ["it"],
          "scenes_by_class": {"scroll-wide": 10, "scroll-narrow": 6, "closed-static": 70, "open-static": 34}}


def _ids(items):
    return {i["id"] for i in items}


def test_estimate_counts_costs_and_missing_fields():
    est = plan.estimate(COUNTS)
    by = {i["id"]: i for i in est["items"]}
    # upscaler ~100 µs per input pixel
    assert by["bg"]["cpu_s"] == round(120 * 64000 * 100 / 1e6)
    fal = by["ws-fal"]["quote"]
    assert fal["scenes"] == 40 and fal["max_images"] == 80 and fal["max_usd"] == 4.0
    dub = by["dub"]["quote"]
    # translation planned: the dub is counted at the length of the target language (+12%)
    assert dub["credits"] == round(95000 * 1.12 * 0.43 * 1.15) and dub["expand"] == 1.12
    assert by["dub"]["paid"] == "voice" and by["ws-fal"]["paid"] == "fal"
    assert "translate-it" in by and "translate-it" in by["dub"]["depends"]
    # empty analysis: only the fixed packages, no paid ones, no crash
    small = plan.estimate({})
    assert not any(i["paid"] for i in small["items"]) and "qa" in _ids(small["items"])
    # dub already existing in the user's language: no ElevenLabs
    assert "dub" not in _ids(plan.estimate({**COUNTS, "dub_exists": True})["items"])


def test_coefficients_override(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"fal_price_usd": 0.1}))
    c = plan.load_coeffs(str(f))
    assert plan.estimate(COUNTS, c)["items"][-1]  # still works
    assert {i["id"]: i for i in plan.estimate(COUNTS, c)["items"]}["ws-fal"]["quote"]["max_usd"] == 8.0
    f.write_text(json.dumps({"inventato": 1}))
    with pytest.raises(ValueError):
        plan.load_coeffs(str(f))


def test_packages_fit_the_budget_and_have_groups():
    est = plan.estimate(COUNTS)
    pk = plan.packages(est, paid={"voice"}, budget=200000)
    assert not pk["over_budget"]
    assert all(p["tokens"] <= 200000 for p in pk["packages"])
    ids = _ids(pk["packages"])
    assert "ws-fal" not in ids and any(i.startswith("dub-") for i in ids)
    dubs = [p for p in pk["packages"] if p["item"] == "dub"]
    assert sum(p["units"] for p in dubs) == 2600 and sum(p["credits"] for p in dubs) == pytest.approx(
        round(95000 * 1.12 * 0.43 * 1.15), abs=len(dubs))
    g = {p["id"]: p["group"] for p in pk["packages"]}
    # the Layer is not hooked into this engine yet: hook first, then the Layer features
    assert g["engine-port"] == 1 and g["bg-1"] == 1 and g["engine-hook"] == 2 and g["engine-layer"] == 3
    assert all(g[d] < g[p["id"]] for p in pk["packages"] for d in p["depends"])
    assert g["release"] == max(g.values())
    # a smaller budget means more, smaller packages
    assert len(plan.packages(est, budget=100000)["packages"]) > len(plan.packages(est)["packages"])


def test_table_separates_free_and_paid():
    pk = plan.packages(plan.estimate(COUNTS), paid={"fal", "voice"})
    t = plan.table(pk, parallel=3)
    assert "**Gratuito (incluso di default)**" in t and "**A pagamento" in t
    assert "🖼️" in t and "💸" in t and "crediti" in t and "**Totale**" in t
    assert "4,00 $" in t
    free_only = plan.table(plan.packages(plan.estimate(COUNTS)))
    assert "A pagamento" not in free_only
    assert plan.wall_minutes(pk, 1) >= plan.wall_minutes(pk, 4)


def test_registry_and_status(tmp_path):
    data = project.init("Avventura di prova", str(tmp_path))
    pk = plan.packages(plan.estimate({"backgrounds": 10, "text_lines": 50}))
    project.register_packages(data, pk["packages"])
    t0 = dt.datetime(2026, 1, 1, 10, 0, 0)
    project.update_package(data, "engine-port", "running", now=t0.isoformat())
    project.update_package(data, "bg", "running", tokens_used=260000, now=t0.isoformat())
    project.update_package(data, "text", "failed", now=t0.isoformat())
    st = plan.status(data, stale_min=30, now=t0 + dt.timedelta(minutes=45))
    assert "engine-port" in st["stale"] and {"id": "engine-port", "why": "fermo", "attempts": 1} in st["to_restart"]
    assert "bg" in st["over_budget"] and any(x["id"] == "bg" for x in st["to_stop"])
    assert any(x["id"] == "text" for x in st["to_restart"])
    assert "fonts-ui" in st["ready"] and "engine-layer" in st["pending"]
    # a restart counts a new attempt; after max attempts the package is stopped
    for _ in range(3):
        project.update_package(data, "text", "running", now=t0.isoformat())
        project.update_package(data, "text", "failed", now=t0.isoformat())
    st = plan.status(data, max_attempts=3, now=t0)
    assert any(x["id"] == "text" for x in st["to_stop"])
    # registering again keeps the state
    project.register_packages(data, pk["packages"])
    assert next(p for p in data["work_packages"] if p["id"] == "text")["attempts"] == 3
    with pytest.raises(ValueError):
        project.update_package(data, "text", "boh")


def test_language_default_and_phase0_questions(tmp_path):
    data = project.init("Avventura di prova", str(tmp_path))
    assert project.missing_answers(data) == ["cosa creare o aggiornare", "file di gioco", "lingua dell'utente"]
    project.set_key(data, "goal.kind", "nuovo")
    project.set_key(data, "goal.areas", ["tutto"])
    assert project.missing_answers(data) == ["file di gioco", "lingua dell'utente"]
    project.set_key(data, "game.languages_original", ["en", "de"])
    project.set_key(data, "languages.user", "it")
    project.apply_defaults(data)
    assert data["languages"]["translate"] == ["it"] and data["languages"]["requested"] == ["it"]
    other = project.init("Altra", str(tmp_path / "b"))
    project.set_key(other, "game.languages_original", ["it"])
    project.set_key(other, "languages.user", "it")
    assert project.apply_defaults(other)["languages"]["translate"] == []
    # dub already existing in the user's language: no ElevenLabs question
    for d, k in ((data, False), (other, True)):
        project.set_key(d, "goal.kind", "nuovo")
        project.set_key(d, "goal.areas", ["tutto"])
        project.set_key(d, "paths.game_files", "/giochi/x")
        project.set_key(d, "analysis.done", True)
        project.set_key(d, "analysis.counts", "c.json")
        project.set_key(d, "graphics.widescreen.fal_ai", False)
        project.set_key(d, "voice.existing", {"it": k})
    assert "doppiaggio ElevenLabs (con preventivo)" in project.missing_answers(data)
    assert project.missing_answers(other) == ["prove da mostrare e far approvare"]
    project.set_key(other, "trial.status", "da cambiare")
    assert project.missing_answers(other) == ["prove da mostrare e far approvare"]
    project.set_key(other, "trial.status", "approvate")
    assert project.missing_answers(other) == ["approvazione del piano"]


def test_goal_limits_the_plan_and_the_questions(tmp_path):
    data = project.init("Avventura di prova", str(tmp_path))
    everything = _ids(plan.estimate(COUNTS, project=data)["items"])
    assert {"engine-port", "bg", "sprites", "audio", "hints"} <= set(everything)
    project.set_key(data, "goal.kind", "aggiornamento")
    project.set_key(data, "goal.areas", ["sfondi", "formato"])
    items = plan.estimate(COUNTS, project=data)["items"]
    ids = set(_ids(items))
    assert {"bg", "ws-local", "ws-fal", "qa", "release"} <= ids
    assert not ids & {"engine-port", "engine-layer", "sprites", "fonts-ui", "text", "audio", "mix", "manual", "hints"}
    assert not any(i.startswith(("dub", "translate-")) for i in ids)
    assert all(d in ids for i in items for d in i["depends"])
    for k, v in (("paths.game_files", "/giochi/x"), ("languages.user", "it"), ("analysis.done", True), ("analysis.counts", "c.json"),
                 ("game.languages_original", ["en"])):
        project.set_key(data, k, v)
    ask = "partire dall'originale o dal remaster attuale per: "
    assert project.missing_answers(data) == [ask + "sfondi, formato"]
    project.set_key(data, "goal.sources", {"sfondi": "originale"})
    assert project.missing_answers(data) == [ask + "formato"]
    project.set_key(data, "goal.sources.formato", "assente")  # never remastered: nothing to ask
    assert not any(ask in q for q in project.missing_answers(data))
    assert not any("doppiaggio" in q for q in project.missing_answers(data))
    for key, wrong in (("goal.areas", ["sfondo"]), ("goal.areas", []), ("goal.kind", "x"), ("goal.sources.sfondi", "hd"), ("goal.sources", {"sfondo": "originale"}), ("trial.status", "ok")):
        with pytest.raises(ValueError):
            project.set_key(data, key, wrong)
    old = {k: v for k, v in data.items() if k not in ("goal", "trial")}  # born before this question
    assert not project.goal_missing(old) and not project.trial_missing(old)
    assert set(_ids(plan.estimate(COUNTS, project=old)["items"])) == set(everything)


def test_cli_plan(tmp_path):
    def run(*args):
        r = _cli.run(["--workdir", str(tmp_path), *args],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout
    c = tmp_path / "conti.json"
    c.write_text(json.dumps(COUNTS))
    run("project", "init", "Gioco di prova")
    run("plan", "estimate", str(c), "--record")
    assert project.load(str(tmp_path))["analysis"]["done"]
    assert "A pagamento" in run("plan", "table", str(c), "--paid", "all")
    assert "A pagamento" not in run("plan", "table", str(c))  # auto: nothing paid chosen yet
    refused = _cli.run(["--workdir", str(tmp_path), "plan", "packages", str(c), "--register"], capture_output=True, text=True)
    assert refused.returncode != 0 and "prove" in refused.stderr
    run("project", "set", "trial.status", "approvate")
    run("plan", "packages", str(c), "--register")
    run("plan", "update", "engine-port", "--status", "running", "--tokens-used", "1000")
    st = json.loads(run("plan", "status", "--stale-min", "30"))
    assert st["running"] == ["engine-port"]


PROJECT = {"game": {"languages_original": ["en"]},
           "languages": {"user": "it", "translate": None,
                         "available": {"en": "ufficiale (testi e voci)",
                                       "it": "ufficiale solo testi nella versione floppy; amatoriale per la CD"}},
           "graphics": {"pixel_aspect": {"stretch": 1.2}, "widescreen": {"enabled": True}},
           "engine": {"layer_hooked": False}}


def test_language_availability_is_for_the_users_edition():
    st = project.language_status("ufficiale solo testi nella versione floppy; amatoriale per la CD")
    assert st["text"] == "official" and st["edition"] == "other" and not st["usable"] and not st["voice"]
    assert project.language_status("ufficiale (testi e voci)")["usable"]
    assert not project.language_status("traduzione amatoriale")["usable"]
    assert project.language_status({"text": "official", "edition": "same"})["usable"]
    assert project.translation_plan(PROJECT) == {"it": "import"}
    assert project.user_needs_translation(PROJECT)
    # explicit choice of the user wins; an unusable fan text still means "translate"
    p2 = json.loads(json.dumps(PROJECT))
    p2["languages"]["translate"] = ["it", "de"]
    p2["languages"]["available"]["de"] = "amatoriale"
    assert project.translation_plan(p2) == {"it": "import", "de": "translate"}
    p2["languages"]["available"]["it"] = {"text": "official", "edition": "other", "user_owns": False}
    assert project.translation_plan(p2)["it"] == "translate"


def test_plan_from_project_import_aspect_bar_hook_restore_lipsync():
    counts = {k: v for k, v in COUNTS.items() if k != "translate_languages"}
    counts.update(voice_clips=3000, lipsync=True, screen=[320, 200], playfield_h=144,
                  scenes_by_class={"scroll-wide": 10, "scroll-narrow": 6, "scroll-narrow-open": 2,
                                   "closed-static": 70, "open-static": 34, "ui-fixed": 5, "skip": 2})
    by = {i["id"]: i for i in plan.estimate(counts, project=PROJECT)["items"]}
    assert by["text-import-it"]["units"] == 3200
    assert by["translate-it"]["units"] == round(140000 * 0.15) and by["translate-it"]["depends"] == ["text-import-it"]
    assert {"translate-it", "text-import-it"} <= set(by["dub"]["depends"])
    assert by["pixel-aspect"]["depends"] == ["engine-layer"] and "1.2" in by["pixel-aspect"]["label"]
    assert "56 px" in by["ui-bar"]["label"]
    assert by["engine-layer"]["depends"] == ["engine-hook"]
    assert by["voice-restore"]["units"] == 3000
    assert by["lipsync"]["requires"] == "voice"
    # paid bands only for open sides (34 open-static + 2 scroll-narrow with open sides); closed interiors
    # are continued locally by default (real bands, not black), so the local package counts them too
    assert by["ws-fal"]["quote"]["scenes"] == 36 and by["ws-local"]["units"] == 110
    # an old plan without the split counts every scroll-narrow as open
    old = dict(counts, scenes_by_class={"scroll-narrow": 6, "open-static": 34})
    assert {i["id"]: i for i in plan.estimate(old)["items"]}["ws-fal"]["quote"]["scenes"] == 40
    # lip-sync follows the dub: without ElevenLabs it is not in the packages
    ids = {p["item"] for p in plan.packages(plan.estimate(counts, project=PROJECT))["packages"]}
    assert "lipsync" not in ids and "dub" not in ids and "pixel-aspect" in ids
    # Layer already hooked, square pixels, no bar: those packages disappear
    p2 = json.loads(json.dumps(PROJECT))
    p2["engine"]["layer_hooked"] = True
    p2["graphics"]["pixel_aspect"]["stretch"] = 1.0
    by2 = {i["id"]: i for i in plan.estimate(dict(counts, playfield_h=200), project=p2)["items"]}
    assert not {"engine-hook", "pixel-aspect", "ui-bar"} & set(by2) and by2["engine-layer"]["depends"] == ["engine-port"]


def test_table_groups_the_lots_of_an_item():
    pk = plan.packages(plan.estimate(COUNTS), paid={"voice"})
    n = sum(1 for p in pk["packages"] if p["item"] == "dub")
    assert n > 3
    grouped = plan.table(pk)
    rows = [r for r in grouped.splitlines() if r.startswith("| 🎙️")]
    assert len(rows) == 1 and f"{n} lotti" in rows[0] and "2.600 battute" in rows[0]
    assert "translate-it" in rows[0]
    detail = plan.table(pk, group=False)
    assert sum(1 for r in detail.splitlines() if r.startswith("| 🎙️")) == n
    # the totals do not change with the grouping
    assert grouped.splitlines()[-1] == detail.splitlines()[-1]


def test_one_selectable_question_at_a_time(tmp_path):
    data = project.init(None, str(tmp_path))
    seen = []

    def answer(value):
        q = project.next_question(data)
        assert len(q["options"]) <= 4 and len(q["header"]) <= 12
        assert q["free_text"] or len(q["options"]) >= 2
        seen.append(q["key"])
        project.set_key(data, q["key"], value)
    answer("aggiornamento")
    answer(["grafica", "suono"])
    assert project.goal_missing(data)
    answer(["sfondi", "formato"])
    assert project.goal_missing(data)  # the second group is still open
    answer(["sfondi", "formato", "audio"])
    assert not project.goal_missing(data)
    answer("Avventura di prova")
    answer("/giochi/x")
    answer("it")
    project.set_key(data, "goal.sources.audio", "assente")
    answer("originale")
    answer("attuale")
    assert seen == ["goal.kind", "goal.groups", "goal.areas", "goal.areas", "game.title", "paths.game_files", "languages.user",
                    "goal.sources.sfondi", "goal.sources.formato"]
    assert project.next_question(data) is None and project.missing_answers(data) == ["analisi (fase 1) e stime"]
    project.set_key(data, "trial.status", "mostrate")
    answer("approvate")
    assert project.next_question(data) is None
    assert report.wanted(data) == {"backgrounds", "audio", "engine"}  # the report shows only the chosen areas
    everything = project.init("Altra", str(tmp_path / "b"))
    project.set_key(everything, "goal.kind", "nuovo")
    project.set_key(everything, "goal.groups", ["tutto"])
    assert not project.goal_missing(everything) and project.area_on(everything, "voci")
    grouped = [a for _, _, inside in project.AREA_GROUPS.values() for a in inside]
    assert sorted(grouped) == sorted(project.AREAS)
