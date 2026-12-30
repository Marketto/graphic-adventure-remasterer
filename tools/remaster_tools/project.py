"""remaster.json: the state of a remaster project (decisions, phase, paths)."""
import datetime as _dt
import json
import os

FILE = "remaster.json"

PHASES = ["intake", "analysis", "engine", "assets", "qa", "release", "done"]

# What the user can ask to create or update, and the plan items of each area. Items of no area
# (engine, QA, release) follow the kind of work.
AREAS = {
    "sfondi": ("bg",), "formato": ("ws-", "ui-bar", "pixel-aspect"), "personaggi": ("sprites",),
    "scritte": ("fonts-ui",), "movimento": ("framerate",), "testi": ("text", "translate-"),
    "audio": ("audio", "voice-restore"), "voci": ("dub", "lipsync"), "interfaccia": ("engine-theme",),
    "extra": ("manual", "hints"),
}
# a selectable question holds at most four answers: first the group, then its areas
AREA_GROUPS = {
    "grafica": ("Grafica", "sfondi, formato dello schermo, personaggi, movimento", {
        "sfondi": ("Sfondi", "le stanze e i luoghi"),
        "formato": ("Formato", "16:9 e telefono, proporzioni giuste"),
        "personaggi": ("Personaggi", "personaggi, oggetti e animazioni"),
        "movimento": ("Movimento", "animazioni e scorrimento più fluidi")}),
    "suono": ("Testi, audio e voci", "testi e traduzione, musica ed effetti, doppiaggio", {
        "testi": ("Testi", "correzioni e traduzione"),
        "audio": ("Musica ed effetti", "suoni ripuliti e bilanciati, voci originali restaurate"),
        "voci": ("Doppiaggio", "voci nuove; a pagamento, con preventivo prima")}),
    "contorno": ("Menu e aiuti", "scritte, menu, manuale e aiuti in gioco", {
        "scritte": ("Scritte", "caratteri, etichette, sottotitoli"),
        "interfaccia": ("Menu", "menu nello stile del gioco"),
        "extra": ("Manuale e aiuti", "consultabili durante il gioco")}),
}
ALL_AREAS = "tutto"
GOAL_KINDS = ("nuovo", "aggiornamento")
SOURCES = ("originale", "attuale", "assente")
TRIAL_STATUS = (None, "mostrate", "da cambiare", "approvate")

# The first question is what to create or update (`goal`). Inside the chosen areas everything
# that is free is ON by default (the user can remove items from the plan); the paid parts (fal.ai, ElevenLabs) stay None until the analysis
# has counted what they would cost and the user has answered with the quote in front of him.
DEFAULT = {
    "schema": 2,
    "phase": "intake",
    # kind: nuovo (first remaster) | aggiornamento (a remaster exists: its engine and approved
    # assets stay); areas: ids of AREAS, or ["tutto"]. None / [] = not asked yet
    # sources (only for an update), per area: work from the "originale" or from the "attuale" remaster;
    # "assente" = that area was never remastered, so there is nothing to ask
    "goal": {"kind": None, "groups": [], "areas": [], "sources": {}},
    # samples made before the full plan. status: None (to do) | "mostrate" | "da cambiare" | "approvate"
    "trial": {"status": None, "samples": [], "recipe": None},
    "game": {"title": None, "year": None, "developer": None, "publisher": None,
             "platform": None, "version": None, "languages_original": [],
             "codepage": None},   # code page of the game texts (cp850, cp437...); None = per command default
    "engine": {"id": None, "runtime": None, "support": None, "notes": None,
               "base_commit": None, "patchable": True, "smooth_controls": True,
               # True once the Remaster Layer is hooked into this engine (dump, keys, HD, viewport)
               "layer_hooked": None},
    # the film, series or animated work the game is based on (checked in phase 1, sources cited);
    # characters: the recognisable ones, with the original performer and, per target language,
    # the dubbing voice of the time the game came out. imitate_voice: None = not asked yet,
    # asked only when the dub is chosen. Data only in the private repository of the game.
    "source_work": {"checked": False, "type": None, "title": None, "year": None, "sources": [],
                    "characters": []},
    "existing_work": [],
    "reuse_existing_work": True,
    "graphics": {"enabled": True, "parts": ["backgrounds", "sprites", "fonts", "ui", "cursors"],
                 "scale": 3,
                 # stretch 1.0 = square pixels; another value only if the game was made for a
                 # display that stretched its pixels (decided in the analysis, see platforms.py)
                 # decided_by: "auto" (`widescreen aspect-auto`: table and measured shapes agree),
                 # "ask" (in doubt: asked with the comparison sheet), "user" (answered)
                 "pixel_aspect": {"stretch": None, "reason": None, "decided_by": None},
                 # fill: local methods (LaMa 1x + quilting + recipes); fal_ai: paid outpainting,
                 # asked only after the analysis with the quote (None = not asked yet)
                 "widescreen": {"enabled": True, "aspect": "16:9", "fill": "local", "fal_ai": None,
                                "closed_static": "extend"},
                 "framerate": {"enabled": True, "target": 60}},
    "ui_theme": {"enabled": True},
    # user: the language of the user (asked in phase 0); translate: None = not decided yet, the
    # default proposal is the user's language when the game does not exist in it
    "languages": {"user": None, "requested": [], "available": {}, "translate": None,
                  "existing_translations": []},
    "audio": {"enabled": True, "music": True, "sfx": True, "restore_original_voices": True,
              # stage 1: normalization per group; stage 2: levels of the groups in the mix (LUFS)
              "mix": {"voice": -18.0, "sfx": -16.0, "music": -25.0}},
    "extras": {"manual": True, "hints": True},
    # spending cap for the whole project (on top of the quote per batch) and the ledger
    "budget": {"cap_usd": None, "cap_credits": None, "spent": []},
    # enabled: decided after the analysis (None = not asked); existing: language → True when the
    # game already has a dub in that language (then ElevenLabs is not proposed for it).
    # credits_available: credits the user can spend on the dub (None = not asked); scope: the whole
    # game ("tutto") or only some parts in play order ("parti", ids of the analysis voice.parts) when
    # the credits are not enough. The lines outside the scope keep the original behaviour.
    "voice": {"enabled": None, "provider": "elevenlabs", "license_confirmed": False,
              "languages": [], "existing": {}, "credits_available": None,
              "scope": {"mode": "tutto", "parts": []},
              # models: main characters always with the model that acts the audio tags; secondary
              # ones (cast[name].secondary true) may use a cheaper one when the credits ask for it
              "model_main": "eleven_v4", "model_secondary": None, "cast": {}},
    "platforms": ["windows", "linux", "macos", "android", "web"],
    "distribution": {"mode": "recipe", "rights_confirmed": False},
    "toggle_key": "F8",
    "paths": {"game_files": None, "workdir": "."},
    # analysis: path of the counts (plan estimate input) once phase 1 is done
    "analysis": {"done": False, "counts": None},
    # the plan proposed in phase 1c and the sub-sessions that carry it out
    "plan": {"approved": None, "token_budget": 200000, "token_hard_limit": 250000},
    "work_packages": [],
    "decisions": [],
}

# deferred: a package left out on purpose (e.g. a dub part outside voice.scope), not run
PACKAGE_STATES = ["pending", "running", "done", "failed", "stopped", "deferred"]


def path(workdir="."):
    return os.path.join(workdir, FILE)


def load(workdir="."):
    p = path(workdir)
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(data, workdir="."):
    os.makedirs(workdir, exist_ok=True)
    p = path(workdir)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def init(title=None, workdir=".", force=False):
    if load(workdir) is not None and not force:
        raise FileExistsError(f"{path(workdir)} esiste già (usa --force per ricrearlo)")
    data = json.loads(json.dumps(DEFAULT))
    data["game"]["title"] = title
    data["paths"]["workdir"] = os.path.abspath(workdir)
    data["created"] = _now()
    save(data, workdir)
    return data


def parse_value(raw: str):
    """JSON when it parses (true, 3, ["it"], {...}), plain string otherwise."""
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


UI_BAR_CHOICES = ("A", "B", "C", "none")
UI_BAR_ICONS = ("game", "paid")


def _check_ui_bar(dotted: str, value):
    """`graphics.widescreen.ui_bar` = {option: A|B|C|none, notes, icons: game|paid}."""
    if not dotted.endswith("widescreen.ui_bar") and ".widescreen.ui_bar." not in "." + dotted:
        return
    tail = dotted.split("widescreen.ui_bar", 1)[1].lstrip(".")
    if not tail:
        if value is None:
            return
        if not isinstance(value, dict):
            raise ValueError("widescreen.ui_bar va scritto come {option, notes}")
        for k, v in value.items():
            _check_ui_bar(dotted + "." + k, v)
        return
    if tail == "option" and value not in UI_BAR_CHOICES:
        raise ValueError(f"widescreen.ui_bar.option «{value}» non valida: {', '.join(UI_BAR_CHOICES)}")
    if tail == "icons" and value not in UI_BAR_ICONS:
        raise ValueError(f"widescreen.ui_bar.icons «{value}» non valida: {', '.join(UI_BAR_ICONS)}")


def ui_bar_question(data):
    """The fixed bar in 16:9 (A/B/C/none) is asked with the other 16:9 choices when the analysis
    found a play area lower than the screen (or the 16:9 check found black bands beside the bar)."""
    g = data.get("graphics") or {}
    ws = g.get("widescreen") or {}
    if not (g.get("enabled") and ws.get("enabled")):
        return []
    counts = (data.get("analysis") or {}).get("counts")
    if isinstance(counts, str):
        try:
            with open(counts, encoding="utf-8") as f:
                counts = json.load(f)
        except (OSError, ValueError):
            counts = {}
    counts = counts if isinstance(counts, dict) else {}
    scr, pf = counts.get("screen") or [], counts.get("playfield_h")
    has_bar = bool(counts.get("ui_bar_unfilled")) or (len(scr) == 2 and pf and int(pf) < int(scr[1]))
    if has_bar and ((ws.get("ui_bar") or {}).get("option") is None):
        return ["barra fissa in 16:9: A riempitivo / B allargata / C B + icone / none (mockup e fattibilità)"]
    return []


def _check_goal(dotted: str, value):
    """Wrong areas would silently empty the plan: refuse them here."""
    def bad(what, allowed):
        raise ValueError(f"{dotted}: {what!r} non valido, scegli tra: {', '.join(allowed)}")
    if dotted in ("goal", "trial"):
        raise ValueError(f"imposta i singoli campi, es. {dotted}.{'areas' if dotted == 'goal' else 'status'}")
    if dotted == "goal.kind" and value not in GOAL_KINDS:
        bad(value, GOAL_KINDS)
    if dotted == "goal.groups":
        allowed = [ALL_AREAS, *AREA_GROUPS]
        if not isinstance(value, list) or not value or any(v not in allowed for v in value):
            bad(value, allowed)
    if dotted == "goal.areas":
        allowed = [ALL_AREAS, *AREAS]
        if not isinstance(value, list) or not value or any(v not in allowed for v in value):
            bad(value, allowed)
    if dotted == "goal.sources" and (not isinstance(value, dict) or any(k not in AREAS for k in value)):
        bad(value, AREAS)
    for k, v in (value.items() if dotted == "goal.sources" else [(dotted, value)] if dotted.startswith("goal.sources.") else []):
        if k.split(".")[-1] not in AREAS:
            bad(k, AREAS)
        if v not in SOURCES:
            bad(v, SOURCES)
    if dotted == "trial.status" and value not in TRIAL_STATUS:
        bad(value, TRIAL_STATUS[1:])


def set_key(data, dotted: str, value):
    _check_goal(dotted, value)
    _check_ui_bar(dotted, value)
    node = data
    parts = dotted.split(".")
    for p in parts[:-1]:
        if not isinstance(node.get(p), dict):
            node[p] = {}
        node = node[p]
    node[parts[-1]] = value
    if dotted == "goal.groups" and ALL_AREAS in value:  # everything: no need to ask area by area
        node["areas"], node["groups"] = [ALL_AREAS], []
    return data


def get_key(data, dotted: str):
    node = data
    for p in dotted.split("."):
        if not isinstance(node, dict) or p not in node:
            raise KeyError(dotted)
        node = node[p]
    return node


def decide(data, what: str, why: str = ""):
    data.setdefault("decisions", []).append({"date": _now(), "decision": what, "why": why})
    return data


def spend(data, service: str, amount: float, unit: str = "usd", note: str = ""):
    """Record money or credits actually spent; returns the totals and whether a cap is passed."""
    unit = (unit or "").strip().lower()
    if unit not in ("usd", "credits"):
        raise ValueError(f"unità «{unit}» non valida: usd o credits")
    if amount < 0:
        raise ValueError("importo negativo")
    b = data.setdefault("budget", {"cap_usd": None, "cap_credits": None, "spent": []})
    b.setdefault("spent", []).append({"date": _now(), "service": service, "amount": float(amount),
                                      "unit": unit, "note": note})
    usd = sum(e["amount"] for e in b["spent"] if e["unit"] == "usd")
    cred = sum(e["amount"] for e in b["spent"] if e["unit"] == "credits")
    over = []
    if b.get("cap_usd") is not None and usd > b["cap_usd"]:
        over.append(f"speso {usd:.2f} $ oltre il tetto di {b['cap_usd']} $")
    if b.get("cap_credits") is not None and cred > b["cap_credits"]:
        over.append(f"usati {cred:.0f} crediti oltre il tetto di {b['cap_credits']}")
    return {"usd": round(usd, 2), "credits": round(cred), "over_cap": over}


def set_phase(data, phase: str):
    if phase not in PHASES:
        raise ValueError(f"fase sconosciuta: {phase} (valide: {', '.join(PHASES)})")
    data["phase"] = phase
    return decide(data, f"fase → {phase}")


_FAN = ("amatorial", "fan", "non ufficial", "unofficial", "community")
_OTHER_ED = ("floppy", "altra edizione", "other edition", "altra versione", "other version", "edizione diversa",
             "solo nella versione", "only in the")
_NO_VOICE = ("solo testi", "text only", "doppiaggio assente", "senza voci", "no voice", "no dub")


def language_status(value):
    """What `languages.available[lang]` really offers for the USER'S edition.

    The value is either a dict {"text": "official"|"fan"|None, "voice": bool,
    "edition": "same"|"other", "user_owns": bool} or a free description (then read with
    keywords: "amatoriale"/"fan" → fan text, "floppy"/"altra edizione" → official text only in
    another edition). Returns {"text", "voice", "edition", "user_owns", "usable"}, where usable
    means an official text in the user's own edition (nothing to translate)."""
    if isinstance(value, dict):
        st = {"text": value.get("text"), "voice": bool(value.get("voice")),
              "edition": value.get("edition") or "same", "user_owns": value.get("user_owns")}
    elif isinstance(value, str) and value.strip():
        v = value.lower()
        official = "ufficial" in v.replace("non ufficial", "") or "official" in v.replace("unofficial", "")
        fan = any(k in v for k in _FAN)
        st = {"text": "official" if official else ("fan" if fan else None),
              "voice": any(k in v for k in ("voc", "voice", "doppia", "dub", "parlat"))
              and not any(k in v for k in _NO_VOICE),
              "edition": "other" if any(k in v for k in _OTHER_ED) else "same", "user_owns": None}
    elif value:
        st = {"text": "official", "voice": False, "edition": "same", "user_owns": None}
    else:
        st = {"text": None, "voice": False, "edition": "same", "user_owns": None}
    st["usable"] = st["text"] == "official" and st["edition"] == "same"
    return st


def translation_plan(data):
    """{lang: "translate" | "import"} for the languages to bring into the game.

    `languages.translate` (when decided) wins; otherwise the user's language when the game does
    not really exist in it for his edition. "import": the official text exists in ANOTHER edition
    (e.g. a text-only release): import it from the user's copy of that edition and align it, then
    translate only the lines missing there. Fan translations are reused only with permission
    (`existing_work`), so they still count as "translate"."""
    lang = data.get("languages", {}) or {}
    avail = lang.get("available") or {}
    original = set(data.get("game", {}).get("languages_original") or [])
    wanted = lang.get("translate")
    if wanted is None:
        user = lang.get("user")
        wanted = [user] if user and user not in original and not language_status(avail.get(user)).get("usable") else []
    out = {}
    for code in wanted or []:
        st = language_status(avail.get(code))
        if st["usable"]:
            continue
        out[code] = "import" if (st["text"] == "official" and st["edition"] == "other"
                                 and st["user_owns"] is not False) else "translate"
    return out


def user_needs_translation(data):
    """True when the user's language is known and the game does not really exist in it for his
    edition (an official text only in another edition or a fan translation do not count)."""
    lang = data.get("languages", {})
    user = lang.get("user")
    if not user:
        return False
    if user in set(data.get("game", {}).get("languages_original") or []):
        return False
    return not language_status((lang.get("available") or {}).get(user))["usable"]


def needs_dub_question(data):
    """ElevenLabs is proposed only when the user's language has no dub already."""
    user = data.get("languages", {}).get("user")
    return not (data.get("voice", {}).get("existing") or {}).get(user)


def apply_defaults(data):
    """Fill the proposals that follow from other answers (never overrides a choice)."""
    lang = data.setdefault("languages", {})
    if lang.get("translate") is None and lang.get("user") and data["game"].get("languages_original"):
        lang["translate"] = [lang["user"]] if user_needs_translation(data) else []
    if lang.get("user") and not lang.get("requested"):
        lang["requested"] = [lang["user"]]
    return data


def goal_missing(data):
    """True when the first question is still open; projects born before it (no `goal`) go on as they were."""
    g = data.get("goal")
    if g is None:
        return False
    areas = g.get("areas") or []
    return not (g.get("kind") and areas) or any(
        ALL_AREAS not in areas and not any(a in areas for a in AREA_GROUPS[k][2]) for k in g.get("groups") or [])


def sources_to_ask(data):
    """Chosen areas of an update whose starting material (original or current remaster) is not decided."""
    g = data.get("goal") or {}
    if g.get("kind") != "aggiornamento":
        return []
    return [a for a in AREAS if area_on(data, a) and (g.get("sources") or {}).get(a) not in SOURCES]


def area_on(data, area):
    """Is this area part of the job? No goal recorded = everything."""
    areas = (data.get("goal") or {}).get("areas") or [ALL_AREAS]
    return ALL_AREAS in areas or area in areas


def item_in_goal(data, item_id):
    """Does this plan item belong to the job the user asked for?"""
    goal = data.get("goal") or {}
    if goal.get("kind") == "aggiornamento" and item_id in ("engine-port", "engine-hook", "engine-layer", "engine-patch"):
        return False
    if item_id == "mix":
        return area_on(data, "audio") or area_on(data, "voci")
    for area, prefixes in AREAS.items():
        if any(item_id == p or (p != "text" and item_id.startswith(p)) or item_id.startswith(p + "-") for p in prefixes):
            return area_on(data, area)
    return True


def trial_missing(data):
    """True until the user has approved the samples; projects without `trial` are not stopped."""
    t = data.get("trial")
    return t is not None and t.get("status") != "approvate"


def _ask(key, header, text, options, multi=False, free=False):
    """One question in the shape of AskUserQuestion; `value` is what to store with `project set <key>`."""
    return {"key": key, "header": header, "question": text, "multiSelect": multi, "free_text": free,
            "options": [{"label": lab, "description": d, "value": v} for lab, d, v in options]}


def next_question(data):
    """The ONE question to ask now, with answers to pick, or None when the next step is not a choice
    ready to be asked (analysis, quotes: see missing_answers)."""
    g = data.get("goal")
    if g is not None:
        if not g.get("kind"):
            return _ask("goal.kind", "Obiettivo", "Che cosa vuoi fare?", [
                ("Aggiornare un remaster", "ne esiste già uno e vuoi migliorarlo", "aggiornamento"),
                ("Creare un remaster nuovo", "si parte dal gioco originale", "nuovo")])
        areas = g.get("areas") or []
        if not areas and not g.get("groups"):
            return _ask("goal.groups", "Cosa", "Che cosa vuoi rimasterizzare?" if g["kind"] == "nuovo" else "Che cosa vuoi aggiornare?",
                        [(lab, d, k) for k, (lab, d, _) in AREA_GROUPS.items()]
                        + [("Tutto", "tutte le parti del gioco", ALL_AREAS)], multi=True)
        for k in g.get("groups") or []:
            inside = AREA_GROUPS[k][2]
            if ALL_AREAS not in areas and not any(a in areas for a in inside):
                return _ask("goal.areas", AREA_GROUPS[k][0][:12], f"{AREA_GROUPS[k][0]}: quali parti?",
                            [(lab, d, a) for a, (lab, d) in inside.items()], multi=True)
    names = {a: v[0] for _, _, inside in AREA_GROUPS.values() for a, v in inside.items()}
    if not (data.get("game") or {}).get("title"):
        return _ask("game.title", "Gioco", "Di quale gioco si tratta?", [], free=True)
    if not (data.get("paths") or {}).get("game_files"):
        return _ask("paths.game_files", "File", "Dove sono i file della tua copia del gioco?", [], free=True)
    if not (data.get("languages") or {}).get("user"):
        return _ask("languages.user", "Lingua", "In che lingua vuoi giocare?", [], free=True)
    for a in sources_to_ask(data):
        return _ask("goal.sources." + a, "Partenza", f"{names[a]}: da quale materiale partiamo?", [
            ("Originale", "colori e forme dell'autore; si rifà tutto", "originale"),
            ("Remaster attuale", "tiene i ritocchi già fatti, ma anche i difetti", "attuale")])
    t = data.get("trial") or {}
    if t.get("status") == "mostrate":
        return _ask("trial.status", "Prove", "Le prove nel report vanno bene?", [
            ("Va bene", "si passa al piano completo con questa ricetta", "approvate"),
            ("Cambia qualcosa", "si correggono e si rifanno gli stessi campioni", "da cambiare")])
    return None


def missing_answers(data):
    """What must still be asked, at the right moment.

    Phase 0 asks what to create or update, then title, game files and the user's language
    (platforms and distribution have defaults). The paid choices (fal.ai, ElevenLabs, spending cap, licence) are asked only
    once the analysis has produced the counts (`analysis.counts`), so that every question comes
    with its estimated cost; then the samples, and only with those approved the full plan."""
    out = ["cosa creare o aggiornare"] if goal_missing(data) else []
    for key, label in (("game.title", "nome del gioco"), ("paths.game_files", "file di gioco"),
                       ("languages.user", "lingua dell'utente")):
        try:
            v = get_key(data, key)
        except KeyError:
            v = None
        if v in (None, "", []):
            out.append(label)
    ask = [] if goal_missing(data) else sources_to_ask(data)
    if ask:
        out.append("partire dall'originale o dal remaster attuale per: " + ", ".join(ask))
    if out:
        return out
    an = data.get("analysis") or {}
    if not (an.get("done") and an.get("counts")):
        return ["analisi (fase 1) e stime"]
    out += ["opera d'origine: " + p for p in source_work_problems(data)]
    g = data.get("graphics", {})
    out += pixel_aspect_question(data)
    ws = g.get("widescreen", {})
    if area_on(data, "formato") and g.get("enabled") and ws.get("enabled") and ws.get("fal_ai") is None:
        out.append("fal.ai per le bande 16:9 (con preventivo)")
    out += ui_bar_question(data)
    v = data.get("voice", {})
    if area_on(data, "voci") and v.get("enabled") is None and needs_dub_question(data):
        out.append("doppiaggio ElevenLabs (con preventivo)")
    out += paid_followups(data)
    ask = voice_likeness_to_ask(data)
    if ask:
        out.append("voce simile all'opera d'origine per: " + ", ".join(ask))
    if not out and not (data.get("plan") or {}).get("approved"):
        if trial_missing(data):
            return ["prove da mostrare e far approvare"]
        out.append("approvazione del piano")
    return out


def pixel_aspect_question(data):
    """The pixel aspect is decided automatically (`widescreen aspect-auto`); it is asked only
    when the automatic check left a doubt (decided_by "ask"), with the comparison sheet."""
    pa = (data.get("graphics") or {}).get("pixel_aspect") or {}
    if pa.get("decided_by") != "ask" or pa.get("stretch") is not None:
        return []
    doubt = next((r[len("dubbi: "):] for r in pa.get("reasons") or [] if r.startswith("dubbi: ")), "")
    q = f"proporzione dei pixel (proposta {pa.get('proposed')}"
    if pa.get("sheet"):
        q += f", foglio {pa['sheet']}"
    return [q + (f"; dubbi: {doubt})" if doubt else ")")]


SOURCE_TYPES = ("film", "series", "animation", "comic", "book", "other")


def new_character(name, performer=None, voices=None, sources=None):
    """A recognisable character of the source work. voices: {lang: {"name", "year", "sources"}}
    (the original language holds the performer, the others the dubbing voice of the time)."""
    return {"name": name, "performer": performer, "voices": voices or {}, "sources": sources or [],
            "imitate_voice": None}


def source_work_problems(data):
    """What is missing in `source_work` once it has been checked (sources above all)."""
    sw = data.get("source_work") or {}
    if not sw.get("checked") or not sw.get("title"):
        return []
    out = []
    if sw.get("type") not in SOURCE_TYPES:
        out.append(f"tipo dell'opera d'origine non valido ({', '.join(SOURCE_TYPES)})")
    if not sw.get("sources"):
        out.append("opera d'origine senza fonti")
    v = data.get("voice") or {}
    langs = set(v.get("languages") or [])
    if not langs and v.get("enabled"):
        user = (data.get("languages") or {}).get("user")
        langs = {user} if user else set()

    def found(val):
        # a placeholder ("da verificare", "?", "") means the period voice was not found yet
        name = val.get("name") if isinstance(val, dict) else val
        return bool(name) and not str(name).strip().lower().startswith(("da verificare", "?", "sconosciut", "n/d"))
    for c in sw.get("characters") or []:
        if not c.get("sources"):
            out.append(f"{c.get('name')}: senza fonti")
        voices = c.get("voices") or {}
        for lg in sorted(langs):
            if not found(voices.get(lg)):
                out.append(f"{c.get('name')}: voce dell'epoca in «{lg}» non trovata o da verificare")
    return out


def voice_likeness_to_ask(data):
    """Recognisable characters still without the "similar voice" answer — only when the dub has
    been chosen (voice.enabled true)."""
    if not (data.get("voice") or {}).get("enabled"):
        return []
    sw = data.get("source_work") or {}
    return [c.get("name") or "?" for c in sw.get("characters") or [] if c.get("imitate_voice") is None]


def paid_followups(data):
    """Spending cap and licence, needed as soon as a paid service is chosen."""
    out = []
    paid = data.get("voice", {}).get("enabled") or data.get("graphics", {}).get("widescreen", {}).get("fal_ai")
    b = data.get("budget", {})
    if paid and b.get("cap_usd") is None and b.get("cap_credits") is None:
        out.append("tetto di spesa del progetto")
    if data.get("voice", {}).get("enabled") and not data["voice"].get("license_confirmed"):
        out.append("conferma licenza ElevenLabs")
    return out


def set_voice_scope(data, mode, parts=()):
    """Record the dubbing scope: "tutto" (whole game) or "parti" with the ids of the parts."""
    if mode not in ("tutto", "parti"):
        raise ValueError(f"voice.scope.mode «{mode}» non valido: tutto o parti")
    parts = [str(x) for x in parts]
    if mode == "parti" and not parts:
        raise ValueError("voice.scope «parti» senza parti: indicane almeno una")
    data.setdefault("voice", {})["scope"] = {"mode": mode, "parts": parts if mode == "parti" else []}
    return data


def register_packages(data, packages, budget=None, hard_limit=None, deferred=()):
    """Write the planned work packages in the registry, keeping the state of the ones already
    there (same id). `deferred` (packages of parts left out of voice.scope) are registered as
    `deferred`; a package back in the scope returns to `pending`."""
    reg = {p["id"]: p for p in data.setdefault("work_packages", [])}
    for pk in deferred:
        cur = reg.get(pk["id"])
        if cur is None:
            reg[pk["id"]] = {"id": pk["id"], "label": pk.get("label"), "agent": pk.get("agent"),
                             "depends": [], "group": None, "status": "deferred",
                             "tokens_est": pk.get("tokens"), "tokens_used": 0, "started": None,
                             "last_progress": None, "attempts": 0, "task_id": None,
                             "note": "fuori da voice.scope"}
        elif cur.get("status") == "pending":
            cur["status"] = "deferred"
    for pk in packages:
        cur = reg.get(pk["id"])
        if cur is not None and cur.get("status") == "deferred":
            cur["status"] = "pending"
    for pk in packages:
        cur = reg.get(pk["id"])
        if cur is None:
            reg[pk["id"]] = {"id": pk["id"], "label": pk.get("label"), "agent": pk.get("agent"),
                             "depends": pk.get("depends", []), "group": pk.get("group"),
                             "status": "pending", "tokens_est": pk.get("tokens"),
                             "tokens_used": 0, "started": None, "last_progress": None,
                             "attempts": 0, "task_id": None, "note": ""}
        else:
            cur.update({k: pk.get(k2) for k, k2 in (("label", "label"), ("agent", "agent"),
                                                    ("depends", "depends"), ("group", "group"),
                                                    ("tokens_est", "tokens")) if pk.get(k2) is not None})
    data["work_packages"] = list(reg.values())
    pl = data.setdefault("plan", {})
    if budget:
        pl["token_budget"] = budget
    if hard_limit:
        pl["token_hard_limit"] = hard_limit
    return data


def update_package(data, pid, status=None, tokens_used=None, note=None, task_id=None, now=None):
    """Update one package: `running` starts an attempt, every update counts as progress."""
    now = now or _now()
    for p in data.get("work_packages", []):
        if p["id"] == pid:
            break
    else:
        raise KeyError(f"pacchetto sconosciuto: {pid}")
    if status:
        if status not in PACKAGE_STATES:
            raise ValueError(f"stato «{status}» non valido: {', '.join(PACKAGE_STATES)}")
        if status == "running" and p["status"] != "running":
            p["attempts"] = p.get("attempts", 0) + 1
            p["started"] = now
            p["tokens_used"] = 0
        p["status"] = status
    if tokens_used is not None:
        p["tokens_used"] = int(tokens_used)
    if note is not None:
        p["note"] = note
    if task_id is not None:
        p["task_id"] = task_id
    p["last_progress"] = now
    return p


def summary(data):
    g = data["game"]
    lines = [f"Gioco: {g.get('title') or '?'} ({g.get('year') or '?'}, {g.get('platform') or '?'})",
             f"Fase: {data['phase']}",
             f"Motore: {data['engine'].get('id') or '?'} — supporto {data['engine'].get('support') or '?'}"]
    goal, trial = data.get("goal") or {}, data.get("trial") or {}
    if goal.get("kind"):
        lines.append(f"Obiettivo: {goal['kind']} — " + (", ".join(goal.get("areas") or []) or "aree da scegliere"))
        src = goal.get("sources") or {}
        if src:
            lines.append("Si parte da: " + ", ".join(f"{a} {s}" for a, s in src.items()))
        lines.append("Prove: " + (trial.get("status") or "da fare"))
    gr = data["graphics"]
    if gr.get("enabled"):
        lines.append("Grafica: " + (", ".join(gr.get("parts") or []) or "sì")
                     + (" · 16:9" if gr["widescreen"].get("enabled") else "")
                     + (f" · {gr['framerate'].get('target')} fps" if gr["framerate"].get("enabled") else ""))
    pa = gr.get("pixel_aspect") or {}
    if pa.get("stretch") is not None:
        how = {"auto": "decisa da sola", "user": "scelta dall'utente"}.get(pa.get("decided_by"), "")
        proof = (pa.get("reasons") or [""])[-1] if pa.get("decided_by") == "auto" else (pa.get("reason") or "")
        lines.append(f"Proporzione dei pixel: {pa['stretch']:g}" + (f" ({how})" if how else "")
                     + (f" — {proof}" if proof else ""))
    lang = data["languages"]
    if lang.get("user"):
        lines.append(f"Lingua dell'utente: {lang['user']}")
    if lang.get("requested"):
        lines.append("Lingue: " + ", ".join(lang["requested"])
                     + (f" (da tradurre: {', '.join(lang['translate'])})" if lang.get("translate") else ""))
    wp = data.get("work_packages") or []
    if wp:
        done = sum(1 for p in wp if p.get("status") == "done")
        run = sum(1 for p in wp if p.get("status") == "running")
        lines.append(f"Pacchetti di lavoro: {done}/{len(wp)} fatti, {run} in corso")
    if data["audio"].get("enabled"):
        lines.append("Audio: rimasterizzato")
    if data["voice"].get("enabled"):
        lines.append("Doppiaggio: ElevenLabs" + ("" if data["voice"].get("license_confirmed") else " (licenza da confermare)"))
    sw = data.get("source_work") or {}
    if sw.get("title"):
        lines.append(f"Opera d'origine: {sw['title']} ({sw.get('type') or '?'}, {sw.get('year') or '?'})"
                     f" · personaggi riconoscibili: {len(sw.get('characters') or [])}")
    elif sw.get("checked"):
        lines.append("Opera d'origine: nessuna")
    lines.append("Piattaforme: " + ", ".join(data.get("platforms", [])))
    lines.append(f"Distribuzione: {data['distribution']['mode']}")
    miss = missing_answers(data)
    if miss:
        lines.append("Da chiedere: " + ", ".join(miss))
    return "\n".join(lines)


ROADMAP_EMOJI = {"done": "✅", "running": "🟡", "pending": "⏳", "failed": "❌", "stopped": "⏸️", "deferred": "❓"}


def roadmap(data):
    """docs/roadmap.md of the private game repository: one row per work package (status emoji,
    progress, note). Regenerate it in the same PR that changes a package; answer "how is it going?"
    from this table (current work first)."""
    wp = data.get("work_packages") or []
    order = {"running": 0, "failed": 1, "stopped": 2, "pending": 3, "deferred": 4, "done": 5}
    rows = ["# Roadmap", "", "| Voce | Stato | Avanzamento | Nota |", "|---|---|---|---|"]
    for p in sorted(wp, key=lambda p: order.get(p.get("status"), 9)):
        cell = lambda v: str(v or "").replace("|", "/").replace("\n", " ")  # noqa: E731
        rows.append(f"| {cell(p.get('label') or p.get('id') or '?')} | {ROADMAP_EMOJI.get(p.get('status'), '❓')} | "
                    f"{cell(p.get('progress'))} | {cell(p.get('note'))} |")
    rows += ["", "Legenda: " + " · ".join(f"{e} {k}" for k, e in ROADMAP_EMOJI.items())]
    return "\n".join(rows) + "\n"


def _now():
    return _dt.datetime.now().replace(microsecond=0).isoformat()


def install_hooks(repo):
    """Copy into the private game repository the git pre-commit hook against accidental deletions
    (.githooks/ + guard_deletions.py, core.hooksPath) and the agent Stop hook that reports pending work
    (.claude/hooks/, registered in .claude/settings.json), from references/templates/progetto-privato.
    An existing pre-commit is kept as pre-commit.local and still runs first."""
    import shutil
    import subprocess
    if subprocess.run(["git", "-C", repo, "rev-parse", "--git-dir"], capture_output=True).returncode:
        raise ValueError(f"{repo} non è un repository git")
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    tpl = os.path.join(root, "references", "templates", "progetto-privato")
    done, notes = [], []
    pre = os.path.join(repo, ".githooks", "pre-commit")
    new_pre = open(os.path.join(tpl, ".githooks", "pre-commit"), encoding="utf-8").read()
    if os.path.exists(pre) and open(pre, encoding="utf-8", errors="replace").read() != new_pre:
        shutil.move(pre, pre + ".local")
        notes.append("pre-commit esistente conservato come pre-commit.local (eseguito prima)")
    files = [(os.path.join(tpl, ".githooks", "pre-commit"), os.path.join(".githooks", "pre-commit")),
             (os.path.join(root, "tools", "guard_deletions.py"), os.path.join(".githooks", "guard_deletions.py")),
             (os.path.join(tpl, ".claude", "hooks", "lavoro-in-sospeso.sh"), os.path.join(".claude", "hooks", "lavoro-in-sospeso.sh"))]
    for src, rel in files:
        dst = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        done.append(rel)
    settings = os.path.join(repo, ".claude", "settings.json")
    with open(os.path.join(tpl, ".claude", "settings.json"), encoding="utf-8") as f:
        stop = json.load(f)["hooks"]["Stop"]
    cur = {}
    if os.path.exists(settings):
        with open(settings, encoding="utf-8") as f:
            cur = json.load(f)
    hooks = cur.setdefault("hooks", {}).setdefault("Stop", [])
    if "lavoro-in-sospeso.sh" not in json.dumps(hooks):
        hooks.extend(stop)
        with open(settings, "w", encoding="utf-8") as f:
            json.dump(cur, f, indent=2)
        done.append(os.path.join(".claude", "settings.json"))
    r = subprocess.run(["git", "-C", repo, "config", "core.hooksPath", ".githooks"], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"git config core.hooksPath: {r.stderr.strip()}")
    return {"installed": done, "notes": notes}
