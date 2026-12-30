"""The report of a remaster: one page for the whole project, in the colours of the game, updated by its data only.

`report.json` lives in the private repository of the game. It is created once, when the analysis is done and the user has
decided what to do; from then on the work only changes its data. The page never changes: it reads `data.json` and a few
picture sheets, so an update publishes just those files.

Section: {id, title, glyph, goal, unit, counts {state: n}, items [...]}. Things with a picture or a sound are items; things
only counted (hundreds of frames) go in `counts`. Item: {id, name, group, state, note, before, after, audio, n, rev, made}.
`made`: what was done to it, in words ("Ridisegnato", "Ingrandito ×3"): the page writes it on every item and counts it.
The user marks only what is wrong. A mark is tied to the revision it was put on: when the item changes, it is answered.
`ask` {question, options [{id, label, hint, then}]}: a decision the user takes on the page, looking at the thing itself. `then` says
what the answer means: "ok" approves the item, "fix" sends it back, nothing just records the choice.
`before_name`: what the picture on the other side of the slider is, when it is not the original ("Versione attuale").
`anim` {after [frames], before [frames], ms}: the item moves, original and new in step; `ms` is the length of the whole cycle.
"""
import datetime as _dt
import hashlib
import html
import json
import os
import re
import shutil

from PIL import Image

from . import project as _project, theme as _theme

STATES = {"todo": "da fare", "doing": "in corso", "enlarged": "ingrandito", "ready": "da guardare", "approved": "approvato", "fix": "da correggere"}
COUNTED = {**STATES, "enlarged": "ingranditi", "approved": "approvati"}
WEIGHT = {"todo": 0, "doing": .3, "enlarged": .3, "ready": .9, "approved": 1, "fix": .6}
# the standard sections; `init` drops what the user has left out of the project
SECTIONS = [
    ("protagonisti", "Personaggi principali", "主", "sprites", "fotogrammi"),
    ("secondari", "Personaggi secondari", "脇", "sprites", "fotogrammi"),
    ("volti", "Volti dei dialoghi", "顔", "", "volti"),                     # only with `add-section`: a game may have none
    ("ambientazioni", "Scenari", "景", "backgrounds", "schermate"),
    ("oggetti", "Oggetti", "物", "sprites", "oggetti"),
    ("ui", "Interfaccia", "窓", "ui", "elementi"),
    ("musiche", "Musiche", "音", "audio", "brani"),
    ("sfx", "Effetti sonori", "響", "audio", "effetti"),
    ("doppiaggio", "Doppiaggio", "声", "voice", "battute"),
    ("loader", "Avvio e caricamento", "始", "ui", "schermate"),
    ("motore", "Adeguamento motore", "機", "engine", "funzioni"),
]
# the menu of the page: every entry opens its sections; the first screen is the summary of all of them. A section not named here is an entry of its own
PAGES = [("scenari", "Scenari", ["ambientazioni"]), ("personaggi", "Personaggi", ["protagonisti", "secondari"]), ("volti", "Volti", ["volti"]), ("oggetti", "Oggetti", ["oggetti"]),
         ("ui", "Interfaccia", ["ui"]), ("musiche", "Musiche", ["musiche"]), ("sfx", "Effetti sonori", ["sfx"]), ("loader", "Avvio e caricamento", ["loader"]),
         ("doppiaggio", "Doppiaggio", ["doppiaggio"]), ("motore", "Motore", ["motore"])]
THEME = {"ground": "#20303a", "board": "#30424d", "paper": "#f3ead8", "ink": "#1d1a18", "accent": "#c8402c", "second": "#d9a441",
         "display": "Barlow Condensed", "body": "Barlow", "frame": "line", "glyphs": False}
TAGS = ["Forma sbagliata", "Colori sbagliati", "Poco definito", "Manca qualcosa", "Cosa in più", "Scritta sbagliata", "Non coerente"]
AUDIO_TAGS = ["Sembra finto", "Stonato", "Volume", "Troppo lungo", "Voce sbagliata", "Tono sbagliato", "Pronuncia"]
_ID = re.compile(r"[a-z0-9][a-z0-9-]*")


def _now():
    return _dt.datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(data, path):
    data["updated"] = _now()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def section(data, sid):
    for s in data["sections"]:
        if s["id"] == sid:
            return s
    raise ValueError(f"sezione sconosciuta: {sid} ({', '.join(s['id'] for s in data['sections'])})")


def wanted(project):
    """parts of the remaster the user has kept, from remaster.json"""
    g, parts = project.get("graphics") or {}, set()
    if g.get("enabled", True):
        have = set(g.get("parts") or ["backgrounds", "sprites", "ui"])
        parts |= have & {"backgrounds", "sprites", "ui"}
    if (project.get("audio") or {}).get("enabled", True):
        parts.add("audio")
    if (project.get("voice") or {}).get("enabled") is not False:
        parts.add("voice")
    if (project.get("goal") or {}).get("areas"):  # only what the user has asked for
        on = lambda *a: any(_project.area_on(project, x) for x in a)  # noqa: E731
        parts &= {p for p, yes in (("backgrounds", on("sfondi", "formato")), ("sprites", on("personaggi", "movimento")),
                                   ("ui", on("interfaccia", "scritte")), ("audio", on("audio")), ("voice", on("voci"))) if yes}
    return parts | {"engine"}


def init(path, title, project=None, screens=(), theme=None, force=False):
    """after the analysis and the user's decisions: sections, goals and look, everything still to do"""
    if os.path.exists(path) and not force:
        raise ValueError(f"{path} esiste già: si aggiorna con «report set» e «report items», non si ricrea")
    keep = wanted(project or {})
    data = {"title": title, "intro": "", "round": 1, "theme": {**THEME, **(colors(screens) if screens else {}), **(theme or {})},
            "sections": [{"id": i, "title": t, "glyph": g, "goal": "", "unit": u, "counts": {"todo": 0}, "items": []}
                         for i, t, g, part, u in SECTIONS if part in keep]}
    check_theme(data["theme"])
    save(data, path)
    return {"written": path, "sections": [s["id"] for s in data["sections"]], "theme": data["theme"]}


def add_section(data, sid):
    """a standard section that the report does not have yet, everything still to do"""
    if any(s["id"] == sid for s in data["sections"]):
        raise ValueError(f"la sezione {sid} c'è già")
    std = next((x for x in SECTIONS if x[0] == sid), None)
    if std is None:
        raise ValueError(f"sezione sconosciuta: {sid} ({', '.join(x[0] for x in SECTIONS)})")
    order = [x[0] for x in SECTIONS]
    at = next((k for k, s in enumerate(data["sections"]) if s["id"] in order and order.index(s["id"]) > order.index(sid)), len(data["sections"]))
    data["sections"].insert(at, {"id": sid, "title": std[1], "glyph": std[2], "goal": "", "unit": std[4], "counts": {}, "items": []})
    return sid


def set_aspect(data, stretch):
    """height of a pixel of the game against its width, as the engine shows it"""
    if not .5 <= stretch <= 2:
        raise ValueError(f"proporzione non valida: {stretch}")
    data["pixel_aspect"] = stretch
    return stretch


def move(data, src, dst, group=None, ids=()):
    """items that belong to another section, with their revision and the judgement of the user"""
    a, b = section(data, src), section(data, dst)
    if a is b:
        raise ValueError("le due sezioni sono la stessa")
    go = [i for i in a["items"] if i["id"] in ids or group is not None and i.get("group", "") == group]
    if not go or set(ids) - {i["id"] for i in go}:
        raise ValueError(f"voci non trovate in {src}: {', '.join(set(ids) - {i['id'] for i in go}) or group}")
    double = {i["id"] for i in b["items"]} & {i["id"] for i in go}
    if double:
        raise ValueError(f"già in {dst}: {', '.join(sorted(double))}")
    a["items"] = [i for i in a["items"] if i not in go]
    b["items"] += go
    return len(go)


def pages(sections):
    """menu and summary, from the sections already counted ({id, title, glyph, unit, counts})"""
    have, res, used = {s["id"]: s for s in sections}, [], set()
    for pid, title, ids in [*PAGES, *((s["id"], s["title"], [s["id"]]) for s in sections if s["id"] not in {i for _, _, q in PAGES for i in q})]:
        mine = [have[i] for i in ids if i in have]
        if not mine:
            continue
        c = {}
        for s in mine:
            for k, v in s["counts"].items():
                c[k] = c.get(k, 0) + v
        c = {k: c[k] for k in STATES if c.get(k)}
        used.update(ids)
        res.append({"id": pid, "title": title, "glyph": mine[0]["glyph"], "unit": mine[0]["unit"], "sections": [s["id"] for s in mine], "counts": c,
                    "percent": percent(c), "total": sum(c.values()), "finished": c.get("ready", 0) + c.get("approved", 0)})
    return res


def colors(screens):
    """look of the page from screenshots of the game's own menus: ground, board, paper, ink, accent, second"""
    from collections import Counter
    c = Counter()
    for p in screens:
        im = Image.open(p).convert("RGB")
        im.thumbnail((240, 240), Image.NEAREST)
        q = im.quantize(24, dither=Image.Dither.NONE).convert("RGB")
        c.update(q.get_flattened_data() if hasattr(q, "get_flattened_data") else q.getdata())
    total = sum(c.values())
    cs = [(rgb, n / total) for rgb, n in c.most_common(40)]
    lum = lambda x: (.3 * x[0] + .59 * x[1] + .11 * x[2]) / 255  # noqa: E731
    sat = lambda x: (max(x) - min(x)) / (max(x) or 1)            # noqa: E731
    hx = lambda x: "#%02x%02x%02x" % tuple(x)                    # noqa: E731
    big = [x for x, n in cs if .05 < lum(x) < .5 and n > .02] or [cs[0][0]]
    far = lambda a, b: sum(abs(p - q) for p, q in zip(a, b))      # noqa: E731
    ground = big[0]
    board = next((x for x in big[1:] if far(x, ground) > 60), ground)
    paper = max((x for x, _ in cs), key=lum)
    vivid = sorted((x for x, n in cs if n > .001 and lum(x) > .2), key=lambda x: -sat(x) * max(x))
    accent = next((x for x in vivid if x[0] > 1.4 * x[1] and far(x, board) > 120), vivid[0] if vivid else (200, 64, 44))
    second = next((x for x in vivid if far(x, accent) > 150 and lum(x) > .4), paper)
    return {"ground": hx(ground), "board": hx(board), "paper": hx(paper) if lum(paper) > .7 else "#f3ead8", "accent": hx(accent), "second": hx(second)}


def check_theme(t):
    """readable first: the pairs of colours used for text need a contrast of 4.5"""
    bad = [k for k in ("ground", "board", "paper", "ink", "accent", "second") if not re.fullmatch(r"#[0-9a-fA-F]{6}", t.get(k, ""))]
    if bad:
        raise ValueError(f"colori non validi nel tema: {', '.join(bad)}")
    low = [f"{a} su {b}" for a, b in (("ink", "paper"), ("paper", "ground"), ("paper", "board")) if _theme.contrast(t[a], t[b]) < 4.5]
    if low:
        raise ValueError(f"contrasto troppo basso: {', '.join(low)}")


def missing(s, item):
    """steps of the section this item has not been through. Without them it is not finished, however good it looks"""
    return [x for x in s.get("steps") or [] if x not in (item.get("done") or [])]


def _hold(s, item):
    """what lacks a step is in progress: it cannot be shown as finished, nor approved by silence"""
    if missing(s, item):
        if item["state"] in ("ready", "enlarged", "approved"):
            item["held"], item["state"] = "enlarged" if item["state"] == "enlarged" else "ready", "doing"
    elif item.get("held"):
        held = item.pop("held")
        if item["state"] == "doing":
            item["state"] = held


def made(item):
    """what was done to the picture or the sound: said by who did it, or known from its steps and its state"""
    if item.get("made") is not None:
        return list(item["made"])
    return list(item.get("done") or []) or (["Ingrandito"] if item["state"] == "enlarged" else ["Originale"] if item["state"] == "todo" else [])


def check_ask(ask):
    """a question with at least two answers, each with its own id"""
    opts = (ask or {}).get("options") or []
    if not (ask.get("question") or "").strip() or len(opts) < 2:
        raise ValueError("una domanda vuole il testo e almeno due risposte")
    ids = [o.get("id", "") for o in opts]
    if len(set(ids)) < len(ids) or not all(_ID.fullmatch(i) for i in ids) or not all((o.get("label") or "").strip() for o in opts):
        raise ValueError("ogni risposta vuole un id diverso (minuscole, cifre e trattini) e un testo")
    if {o.get("then") for o in opts} - {None, "ok", "fix"}:
        raise ValueError("`then` è «ok» (approva), «fix» (da correggere) o manca (si registra e basta)")
    return ask


def set_ask(data, sid, iid, ask):
    """puts a question on an item already in the report; None takes it away. A new question has no answer yet"""
    it = next((i for i in section(data, sid)["items"] if i["id"] == iid), None)
    if it is None:
        raise ValueError(f"voce sconosciuta: {iid}")
    if ask is None:
        it.pop("ask", None)
        it.pop("answer", None)
    elif check_ask(ask) != it.get("ask"):
        it["ask"] = ask
        _ask_again(it)
    return it


def _ask_again(it):
    """the marks on the page are tied to the revision: a new question is a new revision, or an old answer would fit it"""
    it["rev"] += 1
    it.pop("answer", None)
    it.pop("asked", None)
    if it["state"] in ("approved", "fix"):
        it["state"] = "ready"


def questions(data):
    """decisions still waiting for the user: they are taken on the page, never in words in the chat"""
    return [{"id": f"{s['id']}--{i['id']}", "name": i["name"], "question": i["ask"]["question"]}
            for s in data["sections"] for i in s["items"] if i.get("ask") and not i.get("answer")]


def set_section(data, sid, goal=None, note=None, counts=None, title=None, steps=None):
    s = section(data, sid)
    if steps is not None:
        s["steps"] = list(steps)
        for i in s["items"]:
            _hold(s, i)
    for k, v in (("goal", goal), ("note", note), ("title", title)):
        if v is not None:
            s[k] = v
    if counts is not None:
        bad = set(counts) - set(STATES)
        if bad:
            raise ValueError(f"stati sconosciuti: {', '.join(sorted(bad))} ({', '.join(STATES)})")
        s["counts"] = {k: int(v) for k, v in counts.items() if int(v)}
    return s


def _digest(base, item):
    h = hashlib.sha1()
    for p in [item.get("after"), item.get("audio"), *((item.get("anim") or {}).get("after") or [])]:
        if p:
            with open(p if os.path.isabs(p) else os.path.join(base, p), "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:12]


def merge(data, sid, items, base="."):
    """adds or updates items by id. A new picture or sound is a new revision: it goes back to «ready» and answers the marks."""
    s = section(data, sid)
    have = {i["id"]: i for i in s["items"]}
    changed = []
    for new in items:
        if not _ID.fullmatch(new.get("id", "")):
            raise ValueError(f"id non valido: {new.get('id')!r} (minuscole, cifre e trattini)")
        if new.get("state", "ready") not in STATES:
            raise ValueError(f"{new['id']}: stato sconosciuto {new['state']!r}")
        if new.get("ask"):
            check_ask(new["ask"])
        if new.get("anim") and not new["anim"].get("after"):
            raise ValueError(f"{new['id']}: un'animazione vuole i fotogrammi nuovi (anim.after)")
        old = have.get(new["id"])
        it = {**(old or {"rev": (s.get("gone") or {}).get(new["id"], 0)}), **new}
        dig = _digest(base, it)
        if old is None or dig != old.get("digest"):
            it["rev"] += 1
            it["state"] = new.get("state", "ready")
            it["done"] = new.get("done", [])        # another picture has to go through every step again
            it.pop("asked", None)
            it.pop("held", None)
            it.pop("answer", None)
            if "ask" not in new:                        # the question was about the old picture
                it.pop("ask", None)
            if "made" not in new:                       # what was said of the old picture is not true of this one
                it.pop("made", None)
            if not it["done"]:
                it.pop("done")
            changed.append(it["id"])
        elif it.get("ask") and it["ask"] != old.get("ask"):
            _ask_again(it)
        elif old.get("state") in ("approved", "fix") and new.get("state") in ("ready", "enlarged"):
            it["state"] = old["state"]              # same picture as before: the judgement stays
        it["digest"] = dig
        it.setdefault("state", "ready")
        unknown = set(new.get("done") or []) - set(s.get("steps") or new.get("done") or [])
        if unknown:
            raise ValueError(f"{it['id']}: passaggi sconosciuti: {', '.join(sorted(unknown))}")
        _hold(s, it)
        have[it["id"]] = it
    first = [i["id"] for i in items]                # the order of the list given: what needs the eye of the user goes first
    s["items"] = [have[k] for k in dict.fromkeys(first)] + [v for k, v in have.items() if k not in set(first)]
    return changed


def remove(data, sid, ids):
    """items that are not part of the section any more. Their revision is remembered: if one comes back, old marks stay answered"""
    s = section(data, sid)
    have = {i["id"]: i for i in s["items"]}
    lost = [i for i in ids if i not in have]
    if lost:
        raise ValueError(f"voci sconosciute: {', '.join(lost)}")
    s.setdefault("gone", {}).update({i: have[i]["rev"] for i in ids})
    s["items"] = [i for i in s["items"] if i["id"] not in set(ids)]
    return len(ids)


def notes(data, docs):
    """marks of the user, as read from the database of the page: [{id, data {bad, tags, text, rev, at}}] plus
    `review` {round, seen {id: rev}, at} when the review is finished: then what was on the page, in that very revision, and
    without a mark or a note is approved. What the page had not shown, or has changed since, still waits. `choice` is the answer to the
    question of an item, and counts at once; a question without an answer is never approved in silence. Returns what to correct."""
    items = {f"{s['id']}--{i['id']}": i for s in data["sections"] for i in s["items"]}
    review = next((d.get("data") or {} for d in docs if d["id"] == "review" and (d.get("data") or {}).get("round") == data["round"]), None)
    todo, waiting, comments, answers = [], [], [], []
    for d in docs:
        it, v = items.get(d["id"]), d.get("data") or {}
        if it is None or v.get("rev") != it["rev"]:
            continue                                # put on an older picture: already answered
        opt = next((o for o in (it.get("ask") or {}).get("options", []) if o["id"] == v.get("choice")), None)
        if it.get("ask"):
            text = (v.get("text") or "").strip()
            was = it.pop("answer", None)
            if it["state"] == "fix" or was and it["state"] == "approved":
                it["state"] = "ready"               # the answer can change until the picture does
                it.pop("asked", None)
            if opt:
                it["answer"] = {"choice": opt["id"], "label": opt["label"], **({"text": text} if text else {})}
                answers.append({"id": d["id"], "name": it["name"], "question": it["ask"]["question"], **it["answer"]})
                if opt.get("then") == "fix":
                    it["state"], it["asked"] = "fix", " · ".join(x for x in (opt["label"], text) if x)
                    todo.append({"id": d["id"], "name": it["name"], "asked": it["asked"]})
                elif opt.get("then") == "ok" and it["state"] in ("ready", "enlarged"):
                    it["state"] = "approved"
            elif text:
                comments.append({"id": d["id"], "name": it["name"], "note": text})
            continue
        if not v.get("bad"):
            if (v.get("text") or "").strip():       # a note without the mark: to be read, and never approved in silence
                comments.append({"id": d["id"], "name": it["name"], "note": v["text"].strip()})
            if it["state"] == "fix":                # the user has taken the mark back
                it["state"] = "ready"
                it.pop("asked", None)
            continue
        it["state"] = "fix"
        it["asked"] = " · ".join([*v.get("tags", []), v.get("text", "")]).strip(" ·")
        todo.append({"id": d["id"], "name": it["name"], "asked": it["asked"]})
    if review is not None:
        seen = review.get("seen") or {}
        for k, it in items.items():
            if it.get("ask"):
                if not it.get("answer"):
                    waiting.append(k)
            elif it["state"] in ("ready", "enlarged"):    # an enlargement nobody complains about is good enough
                if seen.get(k) == it["rev"] and k not in {c["id"] for c in comments}:
                    it["state"] = "approved"
                else:
                    waiting.append(k)
        data["round"] += 1
    return {"answers": answers, "to_fix": todo, "comments": comments, "review_closed": review is not None, "still_to_look_at": waiting}


def totals(s):
    """{state: n} of a section: items (each counts `n`, default 1) plus the things only counted"""
    c = dict(s.get("counts") or {})
    for i in s["items"]:
        c[i["state"]] = c.get(i["state"], 0) + i.get("n", 1)
    return {k: c[k] for k in STATES if c.get(k)}


def percent(c):
    n = sum(c.values())
    p = round(100 * sum(WEIGHT[k] * v for k, v in c.items()) / n) if n else 0
    return min(p, 99) if n and c.get("approved", 0) < n else p      # 100 means everything, not almost everything


def table(data):
    """for the chat"""
    rows = ["| Sezione | Fatto | Dettaglio |", "|---|---|---|"]
    for s in data["sections"]:
        c = totals(s)
        rows.append(f"| {s['title']} | {percent(c)}% | " + (", ".join(f"{v} {COUNTED[k]}" for k, v in c.items()) or "—") + " |")
    ask = questions(data)
    if ask:
        rows += ["", "Da decidere nel report: " + "; ".join(f"{q['name']}: {q['question']}" for q in ask)]
    return "\n".join(rows)


def _picture(p):
    im = Image.open(p)
    return im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getextrema()[3][0] < 255 else "RGB")


class _Sheets:
    """few picture files instead of hundreds: shelves of pictures of one section. A sheet is named by its content, so an
    unchanged one is not published again."""
    def __init__(self, folder, prefix, width=1984, height=2000, quality=86):
        self.folder, self.prefix, self.w, self.h, self.q = folder, prefix, width, height, quality
        self.sheets, self.cells = [], []

    def add(self, im, lossless=False):
        if im.width > self.w or im.height > self.h:
            im.thumbnail((self.w, self.h), Image.LANCZOS)
        w, h, g = im.width, im.height, 2
        for sh in self.sheets:
            if sh["lossless"] != lossless:
                continue
            for row in sh["rows"]:
                if h <= row["h"] <= h * 1.4 + 8 and row["x"] + w <= self.w:
                    return self._put(sh, row, im)
            top = sum(r["h"] + g for r in sh["rows"])
            if top + h <= self.h:
                sh["rows"].append({"y": top, "h": h, "x": 0})
                return self._put(sh, sh["rows"][-1], im)
        self.sheets.append({"lossless": lossless, "rows": [{"y": 0, "h": h, "x": 0}], "put": []})
        return self._put(self.sheets[-1], self.sheets[-1]["rows"][0], im)

    def _put(self, sh, row, im):
        cell = [self.sheets.index(sh), row["x"], row["y"], im.width, im.height, im.mode == "RGBA"]
        sh["put"].append((im, row["x"], row["y"]))
        row["x"] += im.width + 2
        self.cells.append(cell)
        return cell

    def write(self):
        for k, sh in enumerate(self.sheets):
            w = max(x + im.width for im, x, _ in sh["put"])
            h = max(y + im.height for im, _, y in sh["put"])
            alpha = any(im.mode == "RGBA" for im, _, _ in sh["put"])
            page = Image.new("RGBA" if alpha else "RGB", (w, h))
            for im, x, y in sh["put"]:
                page.paste(im.convert(page.mode), (x, y))
            tmp = os.path.join(self.folder, f"{self.prefix}-tmp.webp")
            page.save(tmp, lossless=True, quality=60) if sh["lossless"] else page.save(tmp, quality=self.q, method=5)
            with open(tmp, "rb") as f:
                name = f"{self.prefix}-{hashlib.sha1(f.read()).hexdigest()[:8]}.webp"
            os.replace(tmp, os.path.join(self.folder, name))
            sh["file"] = {"f": f"media/{name}", "w": w, "h": h}
        # a cell becomes [file, sheet width, sheet height, x, y, w, h]
        return [[self.sheets[c[0]]["file"]["f"], self.sheets[c[0]]["file"]["w"], self.sheets[c[0]]["file"]["h"], *c[1:5]] for c in self.cells]


def build(path, folder, base=None):
    """folder ready to publish: index.html, data.json, media/. Returns what changed since the last build."""
    data = load(path)
    check_theme(data["theme"])
    base = base or os.path.dirname(os.path.abspath(path))
    at = lambda p: p if os.path.isabs(p) else os.path.join(base, p)  # noqa: E731
    media = os.path.join(folder, "media")
    os.makedirs(media, exist_ok=True)
    out = {k: data.get(k) for k in ("title", "intro", "updated", "round")}
    out["pixel_aspect"] = data.get("pixel_aspect", 1)       # pictures are shown as the player sees them; `square` items (screenshots) already are
    out.update(states=STATES, counted=COUNTED, tags=data.get("tags", TAGS), audio_tags=data.get("audio_tags", AUDIO_TAGS), sections=[])
    used = set()
    for s in data["sections"]:
        news, olds = _Sheets(media, s["id"]), _Sheets(media, s["id"] + "-orig")
        rows, where, tally = [], [], {}
        for it in s["items"]:
            r = {k: it[k] for k in ("id", "name", "group", "state", "note", "asked", "rev", "n", "square", "before_name") if it.get(k) not in (None, "")}
            slot = {}
            for k, sheet in (("after", news), ("before", olds)):
                if it.get(k):
                    im = _picture(at(it[k]))
                    slot[k] = len(sheet.cells)
                    sheet.add(im, lossless=k == "before")
                frames = [_picture(at(p)) for p in (it.get("anim") or {}).get(k) or []]
                if len({f.size for f in frames}) > 1:
                    raise ValueError(f"{it['id']}: i fotogrammi di anim.{k} hanno misure diverse: vanno sulla stessa tela, con i piedi nello stesso punto")
                if frames:
                    slot["f" + k] = range(len(sheet.cells), len(sheet.cells) + len(frames))
                    for f in frames:
                        sheet.add(f, lossless=k == "before")
                    slot.setdefault(k, slot["f" + k][0])
            if it.get("audio"):
                with open(at(it["audio"]), "rb") as f:
                    name = f"{s['id']}-{it['id']}-{hashlib.sha1(f.read()).hexdigest()[:8]}{os.path.splitext(it['audio'])[1].lower()}"
                shutil.copyfile(at(it["audio"]), os.path.join(media, name))
                r["audio"] = f"media/{name}"
                used.add(name)
            if "after" in slot and news.cells[slot["after"]][5]:
                r["cut"] = True                         # a cut-out figure: its black outline needs a light ground
            if it.get("ask"):
                r["ask"] = it["ask"]
                if it.get("answer"):
                    r["answer"] = it["answer"]["choice"]
            if it.get("anim"):
                r["ms"] = it["anim"].get("ms", 1000)
            r["made"] = made(it)
            for m in r["made"]:
                tally[m] = tally.get(m, 0) + it.get("n", 1)
            if s.get("steps") and missing(s, it):
                r["missing"] = missing(s, it)
            rows.append(r)
            where.append(slot)
        cells = {"after": news.write(), "before": olds.write()}
        for r, slot in zip(rows, where):
            for k, i in slot.items():
                got = cells[k.removeprefix("f")]
                if k in cells:
                    r[k] = got[i]
                else:
                    r.setdefault("anim", {})[k[1:]] = [got[j] for j in i]
                used.update(os.path.basename(got[j][0]) for j in (i if k not in cells else [i]))
        c = totals(s)
        out["sections"].append({**{k: s.get(k, "") for k in ("id", "title", "glyph", "goal", "note", "unit")}, "counts": c, "percent": percent(c), "made": tally, "items": rows})
    out["pages"] = pages(out["sections"])
    parts = [p["percent"] for p in out["pages"] if p["total"]]
    out["percent"] = round(sum(parts) / len(parts)) if parts else 0
    with open(os.path.join(folder, "data.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    with open(os.path.join(os.path.dirname(__file__), "templates", "report.html"), encoding="utf-8") as f:
        page = f.read()
    t = data["theme"]
    fonts = "&".join("family=" + t[k].replace(" ", "+") + w for k, w in (("display", ""), ("body", ":wght@400;700")))
    css = ";".join(f"--{k}:{t[k]}" for k in ("ground", "board", "paper", "ink", "accent", "second"))
    on = "#ffffff" if _theme.contrast("#ffffff", t["accent"]) >= _theme.contrast("#111111", t["accent"]) else "#111111"
    for k, v in (("TITLE", html.escape(data["title"])), ("FONTS", html.escape(fonts)), ("CSS", f"{css};--on:{on};--display:\"{t['display']}\";--body:\"{t['body']}\""),
                 ("FRAME", html.escape(t.get("frame", "line"))), ("GLYPHS", "1" if t.get("glyphs") else "")):
        page = page.replace(f"@@{k}@@", v)
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    for n in os.listdir(media):
        if n not in used:
            os.remove(os.path.join(media, n))
    now = {}
    for rel in ["index.html", "data.json"] + sorted(f"media/{n}" for n in used):
        with open(os.path.join(folder, rel), "rb") as f:
            now[rel] = hashlib.sha1(f.read()).hexdigest()
    seen = os.path.join(folder, ".published.json")
    old = load(seen) if os.path.exists(seen) else {}
    res = {"folder": os.path.abspath(folder), "publish": [r for r in now if old.get(r) != now[r]], "remove": [r for r in old if r not in now],
           "bytes": sum(os.path.getsize(os.path.join(folder, r)) for r in now), "questions": questions(data)}
    with open(os.path.join(folder, ".next.json"), "w", encoding="utf-8") as f:
        json.dump(now, f)
    return res


def published(folder):
    """after a successful publish: the next build lists only what changes from here"""
    os.replace(os.path.join(folder, ".next.json"), os.path.join(folder, ".published.json"))
    return {"ok": True}
