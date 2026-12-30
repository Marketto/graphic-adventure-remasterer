"""A project that already had a remaster has rules of its own, often older than the suite. Agents read those first, and repeat mistakes solved long ago.
Here: which instructions of the project contradict the suite, which of its skills take the place of ours, and whether the suite itself is up to date."""
import glob
import hashlib
import json
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCES = ("CLAUDE.md", "AGENTS.md", "CLAUDE.local.md", ".claude/skills/*/SKILL.md", ".claude/agents/*.md", ".claude/commands/*.md")
AREAS = {"hd-graphics": r"\b(sprite|sfond|fondal|grafic|upscal|graphics|backgrounds?)", "widescreen": r"16[:/-]9|widescreen|bande laterali",
         "voice-dubbing": r"\b(voci|doppiagg|dubbing|elevenlabs)", "localization": r"\b(traduzion|localizza|testi)", "audio-remaster": r"\b(musica|remaster audio|soundtrack)"}


def _files(repo):
    return sorted({f for p in SOURCES for f in glob.glob(os.path.join(repo, p)) if os.path.isfile(f)})


def _text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def fingerprint(repo):
    """changes when an instruction file changes: a check done on other rules is no longer worth anything"""
    h = hashlib.sha256()
    for f in _files(repo):
        h.update(os.path.relpath(f, repo).encode() + b"\0" + _text(f).encode() + b"\0")
    with open(os.path.join(ROOT, "references", "pratiche-superate.json"), "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:12]


def conflicts(repo):
    """instructions of the project that say the opposite of the suite, line by line. A line that already says the practice is left behind is fine"""
    with open(os.path.join(ROOT, "references", "pratiche-superate.json"), encoding="utf-8") as f:
        rules = json.load(f)["practices"]
    gone = re.compile(r"superat|non (si )?usa|niente fal|mai fal|sostituit|deprecat|obsolet|superseded|no longer", re.I)
    found, own = {}, []
    for path in _files(repo):
        rel, text = os.path.relpath(path, repo), _text(path)
        for n, line in enumerate(text.splitlines(), 1):
            if gone.search(line):
                continue
            for r in rules:
                if any(re.search(p, line, re.I) for p in r["any"]):
                    q = found.setdefault(r["id"], {"practice": r["id"], "why": r["why"], "instead": r["instead"], "where": [], "example": line.strip()[:160]})
                    q["where"].append(f"{rel}:{n}")
        if rel.replace(os.sep, "/").startswith((".claude/skills/", ".claude/agents/")):
            head = text.split("---")[1] if text.startswith("---") and text.count("---") > 1 else text[:400]
            takes = [k for k, p in AREAS.items() if re.search(p, head, re.I)]
            if takes and not re.search(r"graphic-adventure-remasterer|rstool", text):
                own.append({"file": rel, "instead_of": takes})
    return {"fingerprint": fingerprint(repo), "conflicts": list(found.values()), "own_procedures": own, "ok": not found}


def behind(root=ROOT, fetch=True):
    """how many commits the copy of the suite in use is missing. None: it cannot be known (no network, not a clone)"""
    def git(*a):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=60)
        return r.stdout.strip() if r.returncode == 0 else None
    try:
        if git("rev-parse", "--git-dir") is None:
            return {"behind": None, "why": "non è un clone git: si aggiorna il plugin"}
        if fetch and git("fetch", "-q", "origin") is None:
            return {"behind": None, "why": "aggiornamenti non leggibili (rete)"}
        n = git("rev-list", "--count", "HEAD..origin/main")
    except (OSError, subprocess.TimeoutExpired):
        return {"behind": None, "why": "git non risponde"}
    if n is None:
        return {"behind": None, "why": "manca origin/main"}
    return {"behind": int(n), "commit": git("rev-parse", "--short", "HEAD"), "how": f"git -C {root} pull --ff-only" if int(n) else ""}


def open_items(data, repo):
    """what `work ready` adds: nothing where the project has no rules in contrast, or where they were settled"""
    c = conflicts(repo)
    if c["ok"] or (data.get("rules") or {}).get("checked") == c["fingerprint"]:
        return []
    return [{"missing": f"regole del progetto in contrasto con la suite: {sum(len(q['where']) for q in c['conflicts'])} righe",
             "key": "rules.checked", "how": "rstool start <repository>, si correggono (o le conferma l'utente), poi rstool start <repository> --settled"}]
