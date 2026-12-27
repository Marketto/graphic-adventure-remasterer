"""Who wrote the code of the engine that is there today, from the history of a git clone.

Two measures: the code already merged and the code with the commits still waiting in a pull request (the last ones
of the tip). Lines come from git blame, so a line belongs to whoever touched it last. Commits cover the whole
history. How to read the numbers: references/conoscenza/motore/27-pagina-di-completamento.md."""
import collections
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

_PREFIX = re.compile(r"^([A-Z0-9_/-]+: *)+")        # "ENGINE: VARIANT: title"
_FIX = re.compile(r"\b(fix\w*|bugs?|crash\w*|leaks?|workaround|regression|correct(ed|ly)?|prevent|safety|solved?)\b", re.I)
_FEATURE = re.compile(r"\b(feat|implement\w*|add(ed|s)?|support|enabled?|introduced?|new)\b", re.I)


def _git(clone, *args):
    r = subprocess.run(["git", "-C", clone, *args], capture_output=True)
    if r.returncode:
        raise ValueError(f"git {args[0]}: {r.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return r.stdout.decode("utf-8", "replace")      # not text=True: the encoding would depend on the system


def kind(title):
    """features, fixes or other, guessed from the words of the title: an indication, not a count."""
    t = _PREFIX.sub("", title)
    if re.match(r"revert\b", t, re.I):
        return "other"
    if re.match(r"implement", t, re.I):
        return "features"
    return "fixes" if _FIX.search(t) else "features" if _FEATURE.search(t) else "other"


def _lines(clone, rev, folder, name):
    """({author: lines}, number of files) of the text files of the folder."""
    empty = _git(clone, "hash-object", "-t", "tree", os.devnull).strip()
    stat = _git(clone, "diff", "--numstat", "--no-renames", "-z", empty, rev, "--", folder)
    files = [f.split("\t", 2) for f in stat.split("\0") if f]
    files = [path for added, _, path in files if added != "-"]      # "-" = binary
    if not files:
        raise ValueError(f"nessun file di testo in «{folder}» ({rev[:10]})")

    def one(path):
        text = _git(clone, "blame", "-w", "-M", "-C", "--line-porcelain", rev, "--", path)
        return collections.Counter(name(x[7:]) for x in text.split("\n") if x.startswith("author "))
    with ThreadPoolExecutor(os.cpu_count() or 4) as pool:
        return sum(pool.map(one, files), collections.Counter()), len(files)


def measure(clone, folder, tip="HEAD", waiting=0, aliases=None, pull_request=None):
    """Statistics for each author. `waiting`: how many of the last commits of the tip are not merged yet.
    `aliases`: {other signature: name}, for a person who signed in more than one way."""
    if waiting < 0:
        raise ValueError("i commit in attesa non possono essere negativi")
    clone = _git(clone, "rev-parse", "--show-toplevel").strip()
    if _git(clone, "rev-parse", "--is-shallow-repository").strip() == "true":
        raise ValueError("clone senza storia completa: git fetch --unshallow")
    folder = folder.replace("\\", "/").strip("/")
    tip = _git(clone, "rev-parse", "--verify", f"{tip}^{{commit}}").strip()
    base = _git(clone, "rev-parse", "--verify", f"{tip}~{waiting}").strip()
    name = lambda a: (aliases or {}).get(a, a)  # noqa: E731

    now, files = _lines(clone, tip, folder, name)
    merged = _lines(clone, base, folder, name)[0] if waiting else now
    # %aN and not %an: like blame, it follows the .mailmap of the project
    new = collections.Counter(name(a) for a in _git(
        clone, "log", "--no-merges", "--format=%aN", f"{base}..{tip}", "--", folder).split("\n") if a)
    count = collections.defaultdict(collections.Counter)
    log = _git(clone, "log", "--no-merges", "--no-renames", "--full-diff", "--name-only", "--format=%x01%aN%x02%s", tip, "--", folder)
    for block in log.split("\x01")[1:]:
        head, *paths = block.strip().split("\n")
        author, title = head.split("\x02", 1)
        c = count[name(author)]
        c["commits"] += 1
        if all(p.lstrip('"').startswith(folder + "/") for p in paths if p):
            c["engine_commits"] += 1
            c[kind(title)] += 1
    people = [{"name": a, "lines": now[a], "lines_merged": merged[a], "waiting": new[a],
               **{k: count[a][k] for k in ("commits", "engine_commits", "features", "fixes", "other")}}
              for a in {*now, *merged, *count}]
    people.sort(key=lambda p: (-p["lines"], -p["commits"], p["name"]))
    return {"folder": folder, "tip": tip, "base": base, "waiting": waiting, "pull_request": pull_request, "files": files,
            "lines": sum(now.values()), "lines_merged": sum(merged.values()), "authors": people}
