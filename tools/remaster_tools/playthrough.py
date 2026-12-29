"""A whole game played from the first scene to the credits by a script, with only the moves of a player.

The walkthrough is a text file, the same for every environment (remastered engine, original in an emulator or
VM, phone). An ADAPTER, a Python file in the private repository of the game, knows one environment: it turns
the steps into clicks and reads the state. See references/conoscenza/motore/25-partita-completa.md.

  == Chapter title
  <verb> [arguments] [: topic=choice ...] [=> check ...]     # comment

Verbs and check keys are those of the adapter. Checks (all must hold, ! negates):
  KEY:a/b     the value is one of these, or the set of the state contains one of them
  KEY:name>3  counter of a dictionary (also < and =; a missing counter is 0)
topic=choice? means: only if the game asks. A variant starts with headers:
  #@ base <file>              linear walkthrough it belongs to
  #@ after <step>             last linear step played before the variant
  #@ linear <step> -> <step>  here play that linear stretch, ends included (without the second: to the end)
A step in a header is its text before "=>", with [n] when it appears more than once."""
import importlib.util
import json
import os
import re
import time

HEADER = re.compile(r"#@\s*(base|after|linear)\s+(.+?)\s*$")
CHECK = re.compile(r"!?[A-Z][A-Z0-9_]*:\S+$")
COUNTER = re.compile(r"([^<>=]+)([<>=])(-?\d+)$")
RECORDED = "steps.jsonl"


class Failed(Exception):
    """The move cannot be done or its check never became true."""


class Step:
    def __init__(self, file, line, text, chapter, verb, args, answers, checks):
        self.file, self.line, self.text, self.chapter = file, line, text, chapter
        self.verb, self.args, self.answers, self.checks = verb, args, answers, checks

    @property
    def move(self):
        return _move(self.text)

    def __str__(self):
        return f"{self.file}:{self.line} [{self.chapter}] {self.text}"


def _move(text):
    return " ".join(text.split("=>")[0].split())


def _error(path, n, why):
    raise ValueError(f"{os.path.basename(path)}:{n}: {why}")


def parse_file(path, verbs=None):
    """Steps of one file, headers ignored. verbs: {name: number of arguments} of the adapter."""
    steps, chapter = [], ""
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            text = raw.split("#", 1)[0].strip()
            if not text:
                continue
            if text.startswith("=="):
                chapter = text.strip("= ")
                continue
            move, _, checks = text.partition("=>")
            move, _, answers = move.partition(" : ")
            verb, *args = move.split() or [""]
            if verbs is not None and verbs.get(verb) != len(args):
                _error(path, n, f"verbo sconosciuto o argomenti sbagliati: {move.strip()}")
            pairs = []
            for a in answers.split():
                m = re.match(r"([^=]+)=(\d+)(\?)?$", a)
                if not m:
                    _error(path, n, f"risposta sbagliata: {a}")
                pairs.append((m[1], int(m[2]), bool(m[3])))
            for c in checks.split():
                if not CHECK.match(c):
                    _error(path, n, f"verifica sbagliata: {c}")
            steps.append(Step(os.path.basename(path), n, text, chapter, verb, args, pairs, checks.split()))
    return steps


def _find(steps, wanted, path):
    m = re.match(r"(.*?)\s*(?:\[(\d+)\])?$", wanted)
    hits = [i for i, s in enumerate(steps) if s.move == _move(m[1])]
    which = int(m[2] or 1)
    if len(hits) < which or (len(hits) > 1 and not m[2]):
        raise ValueError(f"{os.path.basename(path)}: il passo «{wanted}» compare {len(hits)} volte nel percorso lineare")
    return hits[which - 1]


def load(path, verbs=None):
    """Steps of a linear walkthrough or of a variant (with the linear stretches it needs)."""
    with open(path, encoding="utf-8") as f:
        heads = [(n, m[1], m[2]) for n, m in ((n, HEADER.match(x)) for n, x in enumerate(f, 1)) if m]
    if not heads:
        return parse_file(path, verbs)
    info = {k: v for _, k, v in heads if k != "linear"}
    if not {"base", "after"} <= info.keys():
        raise ValueError(f"{os.path.basename(path)}: servono le intestazioni base e after")
    base = parse_file(os.path.join(os.path.dirname(os.path.abspath(path)), info["base"]), verbs)
    own = parse_file(path, verbs)
    steps = base[:_find(base, info["after"], path) + 1]
    for n, kind, value in heads:
        if kind != "linear":
            continue
        first, _, last = value.partition(" -> ")
        a, b = _find(base, first, path), (_find(base, last, path) + 1 if last else len(base))
        if b <= a:
            _error(path, n, "tratto lineare al contrario")
        steps += [s for s in own if s.line < n] + base[a:b]
        own = [s for s in own if s.line > n]
    return steps + own


def holds(check, state):
    negate, check = check.startswith("!"), check.lstrip("!")
    key, _, value = check.partition(":")
    if key not in state:
        raise ValueError(f"l'adattatore non dà lo stato «{key}»")
    have = state[key]
    if isinstance(have, dict):
        m = COUNTER.match(value)
        if not m:
            raise ValueError(f"{check}: atteso nome>n")
        n, limit = have.get(m[1], 0), int(m[3])
        ok = {"<": n < limit, ">": n > limit, "=": n == limit}[m[2]]
    elif isinstance(have, (set, frozenset, list, tuple)):
        ok = any(v in {str(h).lower() for h in have} for v in value.lower().split("/"))
    else:
        ok = str(have).lower() in value.lower().split("/")
    return ok != negate


def _plain(state):
    return {k: sorted(v, key=str) if isinstance(v, (set, frozenset)) else v for k, v in state.items()}


def load_adapter(path):
    """An adapter file defines create(options) -> object with: verbs, do(step), state(), close();
    optional: screenshot(file), save(chapter_number), resume(chapter_number)."""
    spec = importlib.util.spec_from_file_location("playthrough_adapter", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "create"):
        raise ValueError(f"{path}: manca create(options)")
    return mod


def play(paths, adapter, out_dir, timeout=20.0, poll=0.2, resume=None, screenshots=False, log=print):
    """Play the walkthroughs one after the other in a single game. Stops at the first step that fails: what
    comes after would be judged from a wrong state. resume: chapter number, only while writing the
    walkthrough; the result says so, because the chapters before were not played."""
    steps = [s for p in paths for s in load(p, adapter.verbs)]
    if not steps:
        raise ValueError("percorso vuoto")
    chapters = list(dict.fromkeys((s.file, s.chapter) for s in steps))
    number = lambda s: chapters.index((s.file, s.chapter)) + 1  # noqa: E731
    os.makedirs(out_dir, exist_ok=True)
    res = {"ok": True, "steps": 0, "total": len(steps), "resumed_from": resume, "failed": None}
    current, started = None, time.time()
    with open(os.path.join(out_dir, RECORDED), "w", encoding="utf-8") as rec:
        if resume:
            if not 1 <= resume <= len(chapters):
                raise ValueError(f"capitolo {resume}: ce ne sono {len(chapters)}")
            adapter.resume(resume)
            steps = [s for s in steps if number(s) >= resume]
            res["total"] = len(steps)
        for s in steps:
            if number(s) != current:
                current = number(s)
                log(f"== {current} {s.chapter}")
                if res["steps"] and hasattr(adapter, "save"):
                    adapter.save(current)
            try:
                adapter.do(s)
                limit = time.time() + timeout
                while True:
                    state = adapter.state()
                    missing = [c for c in s.checks if not holds(c, state)]
                    if not missing:
                        break
                    if time.time() >= limit:
                        raise Failed("verifica mai vera: " + " ".join(missing))
                    time.sleep(poll)
            except Failed as e:
                res.update(ok=False, failed={"step": str(s), "why": str(e)})
                if hasattr(adapter, "screenshot"):
                    adapter.screenshot(os.path.join(out_dir, "failed.png"))
                log(f"FALLITO {s}\n  {e}")
                break
            res["steps"] += 1
            rec.write(json.dumps({"file": s.file, "line": s.line, "move": s.move, "state": _plain(state)},
                                 ensure_ascii=False, sort_keys=True) + "\n")
            rec.flush()
            log(f"ok {s.file}:{s.line} {s.text}")
            if screenshots and hasattr(adapter, "screenshot"):
                adapter.screenshot(os.path.join(out_dir, f"{res['steps']:04}.png"))
    if getattr(adapter, "warnings", None):
        res["warnings"] = {w: adapter.warnings.count(w) for w in sorted(set(adapter.warnings))}
    res["seconds"] = round(time.time() - started)
    return res


def coverage(folders, places, key="LOC"):
    """places of the game no played walkthrough has been in, and those not in the list (a name to add)"""
    seen = set()
    for d in folders:
        with open(os.path.join(d, RECORDED), encoding="utf-8") as f:
            seen |= {str(json.loads(x)["state"].get(key, "")).lower() for x in f if x.strip()}
    places, seen = {p.lower() for p in places}, seen - {"", "?"}
    return {"seen": len(seen & places), "of": len(places), "never": sorted(places - seen), "not_listed": sorted(seen - places)}


def compare(original_dir, remaster_dir, keys=None):
    """Same walkthrough on the original and on the remaster: first the steps whose state differs. keys: only
    these keys of the state (the adapters may know different things); default: those both have."""
    def read(d):
        with open(os.path.join(d, RECORDED), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    a, b = read(original_dir), read(remaster_dir)
    if not a or not b:
        raise ValueError("registro vuoto: una delle due partite non ha completato neanche un passo")
    common = set(a[0]["state"]) & set(b[0]["state"])
    used = sorted(set(keys) if keys else common)
    if not used or not set(used) <= common:
        raise ValueError(f"chiavi in comune: {', '.join(sorted(common)) or 'nessuna'}")
    diffs, same = [], 0
    for x, y in zip(a, b):
        if x["move"] != y["move"]:
            diffs.append({"line": x["line"], "original": x["move"], "remaster": y["move"], "why": "passi diversi"})
            break
        d = {k: {"original": x["state"].get(k), "remaster": y["state"].get(k)}
             for k in used if x["state"].get(k) != y["state"].get(k)}
        same += 1
        if d:
            diffs.append({"file": x["file"], "line": x["line"], "move": x["move"], "state": d})
    return {"ok": not diffs and len(a) == len(b), "compared": same, "keys": used,
            "steps": {"original": len(a), "remaster": len(b)}, "differences": diffs}
