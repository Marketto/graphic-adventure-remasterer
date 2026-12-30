"""Work done once: what must be decided before a job starts, what was made and never delivered, which side areas
are really to be redone, and where people walk out of a scene. Every check here comes from work that had to be redone."""
import json
import math
import os
import re
from collections import defaultdict

JOBS = {
    # job: (question, where the answer is in remaster.json, how to get it)
    "draw": (("proporzione dei pixel", "graphics.pixel_aspect.stretch", "widescreen aspect-auto … --record, poi aspect-decide"),
             ("stile approvato su una prova", "style.approved", "2-3 scene diverse nel gioco, poi project set style.approved true"),
             ("censimento d'uso", "analysis.usage", "usage scan, poi project set analysis.usage <file>")),
    "widen": (("proporzione dei pixel", "graphics.pixel_aspect.stretch", "widescreen aspect-auto … --record, poi aspect-decide"),
              ("si gioca anche a tutto schermo su un telefono (20:9): sì o no", "graphics.widescreen.phones", "project set graphics.widescreen.phones true|false"),
              ("passaggi di persone e veicoli ai bordi", "graphics.widescreen.paths", "widescreen paths, poi project set graphics.widescreen.paths <file>")),
    "animate": (("proporzione dei pixel", "graphics.pixel_aspect.stretch", "widescreen aspect-auto … --record, poi aspect-decide"),
                ("viste ferme approvate dall'utente", "style.characters_approved", "si mostrano prima di animarle"),
                ("pose intermedie nel motore: sì o no", "graphics.fluid", "project set graphics.fluid true")),
    "voice": (("tetto di spesa", "budget.cap_credits", "preventivo e ok dell'utente"),
              ("chi parla, verificato", "voice.speakers_checked", "voice speaker-audit")),
}


def _get(data, dotted):
    for k in dotted.split("."):
        if not isinstance(data, dict) or k not in data:
            return None
        data = data[k]
    return data


def ready(data, job):
    """What is still open before `job`: a lot started with one of these open is a lot to redo."""
    if job not in JOBS:
        raise ValueError(f"lavoro sconosciuto: {job} ({', '.join(JOBS)})")
    todo = [{"missing": q, "key": key, "how": how} for q, key, how in JOBS[job] if _get(data or {}, key) in (None, "", [], {})]
    return {"job": job, "ok": not todo, "open": todo}


# ------------------------------------------------------------------ made, but did it arrive?
def sync(data, root=".", fix=False):
    """remaster.json, `deliveries`: [{"from": "work/wide/f_*.png", "to": ["pack/gfx/bg/*.wide.png", …], "skip": ["name"]}].
    Lists what was made and is missing or older in one of its places. fix copies it where the format is the same."""
    import glob
    import shutil
    rows = data.get("deliveries") or []
    if not rows:
        raise ValueError("nessuna consegna descritta: remaster.json, «deliveries» (from con un *, to con lo stesso *)")
    out, done, copied = [], 0, []
    for r in rows:
        src = os.path.join(root, r["from"])
        if src.count("*") != 1 or any(t.count("*") != 1 for t in r["to"]):
            raise ValueError(f"un solo * per percorso: {r}")
        head, tail = src.split("*")
        for f in sorted(glob.glob(glob.escape(head) + "*" + glob.escape(tail))):
            name = f[len(head):len(f) - len(tail) if tail else None]
            if name in r.get("skip", ()):
                continue
            for t in r["to"]:
                dst = os.path.join(root, t.replace("*", name))
                why = "manca" if not os.path.exists(dst) else "più vecchio" if os.path.getmtime(dst) + 1 < os.path.getmtime(f) else None
                if why and fix and os.path.splitext(dst)[1].lower() == os.path.splitext(f)[1].lower():
                    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
                    shutil.copy2(f, dst)
                    copied.append(t.replace("*", name))
                    why = None
                if why:
                    out.append({"name": name, "to": t.replace("*", name), "why": why})
                else:
                    done += 1
    return {"ok": not out, "delivered": done, "copied": copied, "undelivered": out}


# ------------------------------------------------------------------ side areas: which ones, really
def wide_status(bg, side, scenes=None, fixed=()):
    """side: columns per side the widest window shows. A wider picture is NOT redone: the engine crops it."""
    names = {f[:-len(".wide.json")] for f in os.listdir(bg) if f.endswith(".wide.json")}
    allnames = set(scenes) if scenes else {re.sub(r"(\.wide)?\.(json|png|jpg|webp)$", "", f) for f in os.listdir(bg)}
    res = {"side": side, "enough": [], "narrow": {}, "missing": [], "picture_lost": []}
    for n in sorted(allnames - set(fixed)):
        if n not in names:
            res["missing"].append(n)
            continue
        with open(os.path.join(bg, n + ".wide.json"), encoding="utf-8") as f:
            w = json.load(f)
        if w.get("camera") == "clamp":
            res["enough"].append(n)
        elif not any(os.path.exists(os.path.join(bg, n + ".wide" + e)) for e in (".png", ".jpg", ".webp")):
            res["picture_lost"].append(n)
        elif min(w.get("left", 0), w.get("right", 0)) < side:
            res["narrow"][n] = [w.get("left", 0), w.get("right", 0)]
        else:
            res["enough"].append(n)
    res["redo"] = len(res["narrow"]) + len(res["missing"]) + len(res["picture_lost"])
    return res


# ------------------------------------------------------------------ where they walk out
PLACED = re.compile(r"Remaster: placed (\S+) (\S+) (-?\d+) (-?\d+) (\d+) (\d+)")


def paths(logs, screen_w, margin=2, still=3):
    """Lines «Remaster: placed <scene> <object> x y w h» of the engine (debug level 5). For every scene and side, the
    band of feet rows (original pixels) where something really moves across the border: those rows stay free."""
    seen = defaultdict(list)
    for p in logs:
        with open(p, encoding="utf-8", errors="ignore") as f:
            for line in f:
                m = PLACED.search(line)
                if m:
                    x, y, w, h = map(int, m.groups()[2:])
                    seen[m[1], m[2]].append((x, y, w, h))
    res = {}
    for (scene, _), v in sorted(seen.items()):
        if len({q[0] for q in v}) < still:
            continue                                    # parked, not walking
        for side, out in (("left", [q for q in v if q[0] < -margin]), ("right", [q for q in v if q[0] + q[2] > screen_w + margin])):
            if not out:
                continue
            feet = [q[1] + q[3] for q in out]
            far = max(-q[0] if side == "left" else q[0] + q[2] - screen_w for q in out)
            s = res.setdefault(scene, {}).setdefault(side, {"feet": [min(feet), max(feet)], "far": 0, "tall": 0})
            s["feet"] = [min(s["feet"][0], *feet), max(s["feet"][1], *feet)]
            s["far"], s["tall"] = max(s["far"], far), max(s["tall"], max(q[3] for q in out))
    return res


def path_words(sides):
    """What to add to the request of a scene whose sides are crossed."""
    if not sides:
        return ""
    where = " and ".join(sorted(sides))
    return (f"The floor in the foreground goes on, flat and free, up to the {where} edge{'s' if len(sides) > 1 else ''}; "
            "behind it the same place goes on exactly as it is in the picture, indoors if it is indoors.")      # naming vehicles here made one appear in a room


# ------------------------------------------------------------------ short answers
def brief(obj, keep=5, text=160):
    """The same answer with long lists and texts cut: counts instead of contents."""
    if isinstance(obj, dict):
        items = list(obj.items())
        d = {k: brief(v, keep, text) for k, v in items[:4 * keep]}
        if len(items) > 4 * keep:
            d["…"] = f"altre {len(items) - 4 * keep} voci"
        return d
    if isinstance(obj, (list, tuple)):
        v = [brief(x, keep, text) for x in obj[:keep]]
        return v + [f"… altri {len(obj) - keep} di {len(obj)}"] if len(obj) > keep else v
    if isinstance(obj, str) and len(obj) > text:
        return obj[:text] + "…"
    if isinstance(obj, float) and math.isfinite(obj):
        return round(obj, 3)
    return obj
