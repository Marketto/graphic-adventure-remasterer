"""Completion of the games in the engine: weighted features, a table for the chat and a page in pixel art.

Data (JSON, see references/progress.example.json): every feature has a weight and, for each version of the game, shares
that add up to 100: "before:70 101:20 doing:5 missing:5". A number is a pull request, whose state decides the phase.
"-" = that version does not have the feature. The total is the plain average of the versions.
The optional "code" section shows who wrote the engine: numbers from authors.py, summaries written by hand.
The drawings are data too: rows of letters, one letter = one pixel. Draw them new, never from the game's graphics.
"""
import html
import json
import os
import re
import subprocess

PHASES = {"before": "prima", "merged": "PR unite", "waiting": "PR in attesa", "doing": "in corso", "missing": "manca"}
SQUARES = dict(zip(PHASES, "🟦🟩🟧🟨⬜"))
# a pull request closed without merging delivers nothing: its work is again to be finished
PR_PHASE = {"merged": "merged", "open": "waiting", "closed": "doing"}
SCENE = (160, 40)                       # pixels of the drawing above the bars
_COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?")


def shares(feature, version, prs):
    """{phase: percent} of a feature, or None if the version does not have it."""
    name, text = feature["name"], feature["share"]
    if isinstance(text, dict):
        if version not in text:
            raise ValueError(f"«{name}»: manca la versione «{version}»")
        text = text[version]
    if text.strip() == "-":
        return None
    q = dict.fromkeys(PHASES, 0.0)
    for piece in text.split():
        key, _, value = piece.partition(":")
        if key.isdigit():
            if key not in prs:
                raise ValueError(f"«{name}»: PR {key} non elencata in «pull_requests»")
            if prs[key] not in PR_PHASE:
                raise ValueError(f"PR {key}: stato «{prs[key]}» sconosciuto ({', '.join(PR_PHASE)})")
            key = PR_PHASE[prs[key]]
        if key not in q:
            raise ValueError(f"«{name}»: fase «{key}» sconosciuta ({', '.join(PHASES)} o il numero di una PR)")
        if not re.fullmatch(r"\d+(\.\d+)?", value):
            raise ValueError(f"«{name}»: quota non valida «{piece}»")
        q[key] += float(value)
    if abs(sum(q.values()) - 100) > 0.01:
        raise ValueError(f"«{name}», {version}: le quote sommano a {sum(q.values()):g}, non a 100")
    return q


def whole(q, total=100):
    """Integers that still add up to the total (largest remainders)."""
    exact = {k: v * total / 100 for k, v in q.items()}
    low = {k: int(v + 1e-9) for k, v in exact.items()}
    for k in sorted(q, key=lambda k: low[k] - exact[k])[:total - sum(low.values())]:
        low[k] += 1
    return low


def _mean(pairs):
    tot = sum(w for w, _ in pairs)
    return {f: sum(w * q[f] for w, q in pairs) / tot for f in PHASES}


def compute(data):
    """[{name, bars: [(label, {phase: int})], features: [{name, only, source, share}], ...}], oldest game first."""
    prs, games = data.get("pull_requests", {}), []
    for g in sorted(data["games"], key=lambda g: g.get("year", 0)):
        per = {}
        for v in g["versions"]:
            per[v] = [(f, q) for f in g["features"] if (q := shares(f, v, prs))]
            if not per[v] or any(f.get("weight", 1) <= 0 for f, _ in per[v]):
                raise ValueError(f"«{g['name']}», {v}: serve almeno una voce, con peso maggiore di zero")
        means = {v: _mean([(f.get("weight", 1), q) for f, q in per[v]]) for v in per}
        bars = [(v, whole(q)) for v, q in means.items()]
        if len(means) > 1:
            bars.append(("Totale", whole(_mean([(1, q) for q in means.values()]))))
        features = []
        for f in g["features"]:
            has = {v: q for v in g["versions"] if (q := shares(f, v, prs))}
            if not has:
                raise ValueError(f"«{g['name']}», «{f['name']}»: nessuna versione ha questa voce")
            features.append({"name": f["name"], "source": f.get("source", ""), "share": whole(_mean([(1, q) for q in has.values()])),
                             "only": "" if len(has) == len(per) else "solo " + ", ".join(has)})
        games.append({**g, "bars": bars, "features": features})
    return games


def done(q):
    return 100 - q["missing"]


def table(games):
    """Markdown, one small square = 5%."""
    rows = [" · ".join(f"{SQUARES[f]} {t}" for f, t in PHASES.items()) + " (un quadratino = 5%)", "",
            "| Gioco | Versione | Barra | Fatto | " + " | ".join(SQUARES.values()) + " |", "|" + "---|" * (4 + len(PHASES))]
    for g in games:
        for i, (label, q) in enumerate(g["bars"]):
            bar = "".join(SQUARES[f] * n for f, n in whole(q, 20).items())
            name = f"{g['name']} ({g['year']})" if g.get("year") else g["name"]
            rows.append(f"| {'' if i else name} | {label} | {bar} | {done(q)}% | " + " | ".join(f"{q[f]}%" for f in PHASES) + " |")
    return "\n".join(rows)


def _pull_request(number, repo):
    """(state, last commit) read with gh; state "" if it cannot be read."""
    try:
        r = subprocess.run(["gh", "pr", "view", str(number), "-R", repo, "--json", "state,headRefOid", "-q", '.state + " " + .headRefOid'],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "", ""
    state, _, head = r.stdout.strip().lower().partition(" ")
    return (state, head) if state in PR_PHASE else ("", "")


def refresh(data, repo):
    """Reads the real state of the pull requests with gh. Returns the warnings; the file of the data is not touched."""
    notes = []
    for n, old in data.get("pull_requests", {}).items():
        new, _ = _pull_request(n, repo)
        if not new:
            notes.append(f"PR {n}: stato non letto, uso «{old}»")
        elif new != old:
            notes.append(f"PR {n}: ora è «{new}», nei dati «{old}»: aggiornare i dati")
            data["pull_requests"][n] = new
    return notes


# ---- code of the engine by author ----
CODE_KEYS = ("tip", "waiting", "files", "lines", "lines_merged", "authors")
SHOWN = 10                              # authors listed when the data do not choose them


def code_path(data, path):
    """The file with the numbers, relative to the file of the data."""
    name = data.get("code", {}).get("stats")
    return os.path.join(os.path.dirname(os.path.abspath(path)), name) if name else None


def code(data, path):
    """Numbers of authors.py and summaries by hand of the authors in the data, in their order; None without numbers."""
    stats = code_path(data, path)
    if not stats or not os.path.exists(stats):
        return None
    with open(stats, encoding="utf-8") as f:
        c = json.load(f)
    if not isinstance(c, dict) or any(k not in c for k in CODE_KEYS) or not c["lines"] or not c["lines_merged"]:
        raise ValueError(f"{stats}: non è un file di «qa authors»")
    known = {a["name"]: a for a in c["authors"]}
    wanted = data["code"].get("authors") or [{"name": a["name"]} for a in c["authors"][:SHOWN]]
    for w in wanted:
        if w["name"] not in known:
            raise ValueError(f"autore «{w['name']}» assente in {stats}")
    names = {w["name"] for w in wanted}
    rest = [a for a in c["authors"] if a["name"] not in names]
    return {**c, "authors": [{**known[w["name"]], "did": w.get("features", ""), "fixed": w.get("fixes", "")} for w in wanted],
            "others": {"people": len(rest), **{k: sum(a[k] for a in rest) for k in ("lines", "lines_merged")}}}


def code_notes(c, data, repo):
    """Warnings if the numbers are older than the open pull request. To be called after refresh."""
    known = data.get("pull_requests", {})
    mine = [str(c["pull_request"])] if c.get("pull_request") else [n for n, s in known.items() if s == "open"]
    read = {n: _pull_request(n, repo) for n in mine}
    lost = [n for n, (state, _) in read.items() if not state]
    if lost:
        return [f"PR {', '.join(lost)}: non lette, non so se i numeri del codice sono aggiornati"]
    heads = [head for state, head in read.values() if state == "open"]
    if c["tip"].lower() in heads if heads else not c["waiting"]:
        return []
    return ["i numeri del codice sono vecchi (la PR è cambiata): rilanciare «qa authors»"]


def _thousands(n):
    return f"{n:,}".replace(",", ".")


def _part(n, total):
    return f"{100 * n / total:.1f}%".replace(".", ",")


def _with(c):
    return f"con la PR {c['pull_request']}" if c.get("pull_request") else "con i commit in attesa"


def code_table(c):
    """Markdown. Without waiting commits the two measures are the same: one column."""
    two, cell = c["waiting"] > 0, lambda x: str(x or "–").replace("|", "/").replace("\n", " ")
    lines = lambda a: ([f"{_thousands(a['lines_merged'])} ({_part(a['lines_merged'], c['lines_merged'])})"]  # noqa: E731
                       + ([f"{_thousands(a['lines'])} ({_part(a['lines'], c['lines'])})"] if two else []))
    head = ["Autore", "Righe già unite", *([f"Righe {_with(c)}"] if two else []), "Commit solo sul motore",
            *(["di cui in attesa"] if two else []), "Funzioni", "Correzioni", "Riordino e altro", "Commit generali"]
    rows = [[cell(a["name"]), *lines(a), a["engine_commits"], *([a["waiting"]] if two else []), a["features"], a["fixes"], a["other"],
             a["commits"] - a["engine_commits"]] for a in c["authors"]]
    if c["others"]["people"]:
        rows.append([f"Altre persone: {c['others']['people']}", *lines(c["others"])])
    out = [f"Codice del motore, righe presenti: {_thousands(c['lines_merged'])} già unite"
           + (f", {_thousands(c['lines'])} {_with(c)} ({c['waiting']} commit)" if two else "")
           + f", {c['files']} file. Il tipo di commit è dedotto dal titolo: è indicativo.", "",
           "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(map(str, r + [""] * (len(head) - len(r)))) + " |" for r in rows]
    if any(a["did"] or a["fixed"] for a in c["authors"]):
        out += ["", "| Autore | Funzioni | Correzioni |", "|---|---|---|"]
        out += [f"| {cell(a['name'])} | {cell(a['did'])} | {cell(a['fixed'])} |" for a in c["authors"]]
    return "\n".join(out)


def _code_window(c):
    e, two = lambda s: html.escape(str(s)), c["waiting"] > 0  # noqa: E731

    def who(title, a, more=""):
        kept = min(a["lines"], a["lines_merged"])
        bar = "".join(f'<i class="{k}" style="width:{100 * n / c["lines"]:.2f}%"></i>'
                      for k, n in (("before", kept), ("waiting", a["lines"] - kept)) if n)
        merged = f"<p>Solo codice già unito: {_part(a['lines_merged'], c['lines_merged'])}, {_thousands(a['lines_merged'])} righe</p>"
        return (f'<div class="who"><h3><span>{title}</span><span>{_part(a["lines"], c["lines"])}, {_thousands(a["lines"])} righe</span></h3>'
                f'<div class="mini" aria-hidden="true">{bar}</div>{merged if two else ""}{more}</div>')

    def commits(a):
        general = a["commits"] - a["engine_commits"]
        waiting = f" ({a['waiting']} in attesa)" if a["waiting"] else ""
        more = f" Commit generali che toccano anche il motore: {general}." if general else ""
        return (f'<p>Commit solo sul motore: {a["engine_commits"]}{waiting}. Funzioni {a["features"]}, correzioni {a["fixes"]}, '
                f'riordino e altro {a["other"]}.{more}</p>'
                + "".join(f"<p><b>{t}:</b> {e(a[k])}</p>" for t, k in (("Funzioni", "did"), ("Correzioni", "fixed")) if a[k]))
    people = "".join(who(e(a["name"]), a, commits(a)) for a in c["authors"])
    if c["others"]["people"]:
        people += who(f"Altre persone: {c['others']['people']}", c["others"])
    total = (f"{_thousands(c['lines'])} righe in {c['files']} file"
             + (f", {e(_with(c))} ({c['waiting']} commit). Il codice già unito ne ha {_thousands(c['lines_merged'])}" if two else ""))
    return (f'<section class="win code"><h2>Il codice del motore</h2><div class="in"><p>{total}. Ogni riga conta per chi l\'ha '
            f'toccata per ultimo, anche solo per riordinarla: non misura il valore del lavoro.</p><p>Il tipo di commit è dedotto dal '
            f'titolo: è indicativo.</p>{people}</div></section>')


# ---- page ----
def _color(c):
    if not _COLOR.fullmatch(str(c)):
        raise ValueError(f"colore «{c}»: serve #rgb o #rrggbb")
    return c


def _rect(c, x, y, w, h):
    return f'<path fill="{_color(c)}" d="M{x} {y}h{w}v{h}h-{w}z"/>'


def _sprite(sprites, name, x0=0, y0=0):
    rows = sprites.get("shapes", {}).get(name)
    if not rows:
        raise ValueError(f"disegno «{name}» assente in «sprites.shapes»")
    out = []
    for y, row in enumerate(rows):
        for m in re.finditer(r"([^.])\1*", row):
            if m[1] not in sprites.get("colors", {}):
                raise ValueError(f"disegno «{name}»: colore «{m[1]}» assente in «sprites.colors»")
            out.append(_rect(sprites["colors"][m[1]], x0 + m.start(), y0 + y, len(m[0]), 1))
    return "".join(out)


def _scene(sprites, scene):
    w, h = SCENE
    sky, out = scene.get("bands", ["#203060"]), []
    for i, c in enumerate(sky):             # horizontal bands of the same height, from the top
        y = h * i // len(sky)
        out.append(_rect(c, 0, y, w, h * (i + 1) // len(sky) - y))
    out += [_sprite(sprites, n, int(x), int(y)) for n, x, y in scene.get("items", [])]
    return (f'<svg class="scene" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMax slice" aria-hidden="true">'
            + "".join(out) + "</svg>")


def _marker(sprites, name, left):
    if not name:
        return ""
    draw, rows = _sprite(sprites, name), sprites["shapes"][name]
    return (f'<svg class="tip" style="left:{left}%" viewBox="0 0 {max(map(len, rows))} {len(rows)}" '
            f'preserveAspectRatio="xMidYMax meet" aria-hidden="true">{draw}</svg>')


CSS = """
:root{color-scheme:dark;--bg:#0b4aa2;--pit:#06285c;--before:#a9d4ff;--merged:#ff8a1f;--doing:#ffe14d;--px:ui-monospace,Consolas,Menlo,monospace}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:#fff;font:16px/1.5 system-ui,sans-serif;overflow-x:clip}
main{padding:clamp(24px,4vw,48px) 0;width:min(100% - 32px,1100px);margin:auto}
h1,h2,.n{font-family:var(--px);font-weight:700;line-height:1.1;margin:0}
h1{font-size:clamp(28px,5vw,46px);text-wrap:balance}
p{margin:0;max-width:68ch}header p,.note{margin-top:14px}
i{display:block;background:var(--k)}
.before{--k:var(--before)}.merged{--k:var(--merged)}.doing{--k:var(--doing)}.missing{--k:var(--pit)}
.waiting{background:repeating-linear-gradient(0deg,var(--merged) 0 4px,#8f3f00 4px 7px)}
.key{display:flex;flex-wrap:wrap;gap:8px 20px;padding:0;margin:20px 0 26px;list-style:none}
.key li{display:flex;align-items:center;gap:8px}.key i{width:18px;height:18px}.key .missing{outline:2px solid #fff;outline-offset:-2px}
#games{display:grid;gap:32px}
.win{--pit:#14101f;border:3px solid #fff;background:var(--t);box-shadow:8px 8px 0 #06285c}
.scene{display:block;width:100%;aspect-ratio:4;max-height:270px;shape-rendering:crispEdges;border-bottom:3px solid #fff}
h2{background:#fff;color:#14101f;font-size:clamp(20px,4vw,26px);padding:8px 14px}
.in{padding:16px clamp(14px,3vw,26px) 24px}
.row{display:grid;grid-template-columns:80px minmax(0,1fr) 84px;gap:4px 14px;align-items:end;margin-top:12px}
.row>span{font-weight:600;padding-bottom:5px;overflow-wrap:anywhere}
.n{font-size:26px;text-align:right;padding-bottom:3px}
.track{position:relative;padding-top:30px}
.tip{position:absolute;top:0;width:28px;height:30px;transform:translateX(-50%);shape-rendering:crispEdges}
.bar{display:flex;height:34px;background:var(--pit);border:3px solid #fff;padding:3px}
.fill{display:flex;width:100%}
.bar i,.mini i{-webkit-mask:repeating-linear-gradient(90deg,#000 0 9px,#0000 9px 11px);mask:repeating-linear-gradient(90deg,#000 0 9px,#0000 9px 11px)}
.tot .bar{height:50px}.tot .n{font-size:32px}.tot>span,.tot .n{padding-bottom:9px}
.row small{grid-column:2/4;font-size:14px}
.test{list-style:none;padding:0;margin:22px 0 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px 22px}
.test b{display:block;font:700 26px/1.1 var(--px)}
details{margin-top:18px;border-top:2px solid #ffffff80}
summary{cursor:pointer;min-height:44px;padding-top:10px;font-weight:600}
:focus-visible{outline:3px solid var(--doing);outline-offset:2px}
.list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:16px 28px;padding-top:8px}
.list strong,.list small{display:block}.list small{font-size:13px}
.mini{display:flex;height:12px;background:var(--pit);margin:4px 0}
.code{--t:#1f4a3c}.code .in>p+p{margin-top:8px}
.who{margin-top:18px;padding-top:12px;border-top:2px solid #ffffff80}.who p{margin-top:6px}
.who h3{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 14px;margin:0;font-size:18px;overflow-wrap:anywhere}
@media(prefers-reduced-motion:no-preference){
.bar .fill{animation:load 1.8s steps(24) both}.tip{animation:ride 1.8s steps(24) both}
.bar .doing{animation:blink 1.2s steps(2) 1.8s infinite}}
@keyframes load{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0)}}
@keyframes ride{from{left:0}}
@keyframes blink{50%{opacity:.35}}
@media(max-width:560px){.row{grid-template-columns:minmax(0,1fr) auto}.track{grid-column:1/3;grid-row:2;padding-top:28px}
.row small{grid-column:1/3}.row>span,.row .n{padding:0}.win{box-shadow:5px 5px 0 #06285c}.scene{aspect-ratio:2.6}}
"""


def page(data, games, code=None):
    """A single file without scripts, fonts or images from outside."""
    e = lambda s: html.escape(str(s))  # noqa: E731
    sprites = data.get("sprites", {})
    fill = lambda q: "".join(f'<i class="{f}" style="width:{q[f]}%"></i>' for f in PHASES if q[f] and f != "missing")  # noqa: E731
    say = lambda q: ", ".join(f"{t} {q[f]}%" for f, t in PHASES.items() if q[f])  # noqa: E731
    title = data.get("title") or ", ".join(f"{g['name']} al {done(g['bars'][-1][1])}%" for g in games)
    wins = []
    for g in games:
        rows = "".join(
            f'<div class="row{" tot" if label == "Totale" else ""}"><span>{e(label)}</span><div class="track">'
            f'{_marker(sprites, g.get("marker"), done(q))}<div class="bar" role="img" aria-label="{e(label)}: {say(q)}">'
            f'<div class="fill">{fill(q)}</div></div></div><div class="n">{done(q)}%</div><small>{say(q)}</small></div>'
            for label, q in g["bars"])
        tests = "".join(f"<li><b>{e(t['done'])} / {e(t['of'])}</b>{e(t['name'])}</li>" for t in g.get("tests", []))
        items = "".join(
            f'<div><strong>{e(f["name"])}{" (" + e(f["only"]) + ")" if f["only"] else ""}</strong><div class="mini">{fill(f["share"])}'
            f'</div><small>{say(f["share"])}. {e(f["source"])}</small></div>' for f in g["features"])
        wins.append(
            f'<section class="win" style="--t:{_color(g.get("color", "#5b2c86"))}">'
            f'{_scene(sprites, g["scene"]) if g.get("scene") else ""}<h2>{e(g["name"])} {e(g.get("year", ""))}</h2><div class="in">{rows}'
            f'{f"<ul class=test>{tests}</ul>" if tests else ""}<p class="note">{e(g.get("note", ""))}</p>'
            f'<details><summary>Da dove viene il numero: {len(g["features"])} voci</summary><div class="list">{items}</div></details>'
            "</div></section>")
    key = "".join(f'<li><i class="{f}"></i>{t}</li>' for f, t in PHASES.items())
    return (f'<!DOCTYPE html>\n<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,'
            f'initial-scale=1">\n<title>{e(title)}</title>\n<style>{CSS}</style></head><body><main>\n<header><h1>{e(title)}</h1>'
            f'<p>Aggiornato al {e(data["updated"])}. È una stima: ogni voce ha un peso e una quota per fase; il totale è la media '
            f'delle versioni.</p></header>\n<ul class="key">{key}</ul>\n<div id="games">{"".join(wins)}{_code_window(code) if code else ""}</div>\n</main></body></html>\n')


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for k in ("updated", "games"):
        if not data.get(k):
            raise ValueError(f"{path}: manca «{k}»")
    return data
