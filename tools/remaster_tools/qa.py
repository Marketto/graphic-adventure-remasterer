"""Evidence of what was really tested, and magic numbers in an engine patch.

The register is a TSV versioned in the PRIVATE repository of the game (default qa/proofs.tsv): one row per
change, case and version of the game, with the result before and after the change. A proof belongs to a
change by its patch-id, which survives a rebase and a new message, or by its title."""
import contextlib
import datetime as _dt
import os
import re
import subprocess
import time

FIELDS = ["date", "commit", "patch", "title", "case", "version", "before", "after", "note"]
KEY = ("commit", "case", "version")
RESULTS = ("ok", "failed", "not-run")
NOT_PROVEN = "—"
LOCK_WAIT = 30                          # seconds: writing the register takes a few milliseconds
_LOCK_RETRY = 0.05


def _git(repo, *args, stdin=None):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace", input=stdin)
    if r.returncode:
        raise ValueError(f"git {args[0]}: {r.stderr.strip()}")
    return r.stdout


def _identity(repo, commit):
    pid = _git(repo, "patch-id", "--stable", stdin=_git(repo, "show", commit)).split()
    return {"commit": _git(repo, "rev-parse", "--short=10", f"{commit}^{{commit}}").strip(),
            "title": _git(repo, "log", "-1", "--format=%s", commit).strip().replace("\t", " "),
            "patch": pid[0][:12] if pid else "-"}


def _try_lock(fd):
    """The lock belongs to the system, which frees it when the process ends in any way, even killed."""
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        return False
    return True


@contextlib.contextmanager
def _locked(path, wait=LOCK_WAIT):
    """One writer at a time, through a file next to the register. A file left by a killed process locks nothing."""
    lock, end = path + ".lock", time.monotonic() + wait
    while True:
        fd = None
        try:
            fd = os.open(lock, os.O_RDWR | os.O_CREAT, 0o666)
            # whoever had it may have deleted the file in the meantime: then this lock protects nothing
            if _try_lock(fd) and os.path.samestat(os.fstat(fd), os.stat(lock)):
                break
        except FileNotFoundError:
            pass
        except PermissionError:         # Windows, while another process deletes the file
            if os.name != "nt":
                raise
        if fd is not None:
            os.close(fd)
        if time.monotonic() > end:
            raise RuntimeError(f"{path}: un altro processo lo sta scrivendo da più di {wait:g} secondi")
        time.sleep(_LOCK_RETRY)
    try:
        yield
    finally:
        if os.name != "nt":
            os.unlink(lock)             # while still locked, so nobody else can be using it
        os.close(fd)
        if os.name == "nt":             # an open file cannot be deleted there: if it fails, another process has it
            with contextlib.suppress(OSError):
                os.unlink(lock)


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        rows = [line.rstrip("\r\n").split("\t") for line in f if line.strip()]
    if not rows or rows[0] != FIELDS:
        raise ValueError(f"{path}: intestazione inattesa")
    return [dict(zip(FIELDS, r + [""] * (len(FIELDS) - len(r)))) for r in rows[1:]]


def record(path, repo, commit, case, version, before, after, note="", now=None):
    """Add a proof; the same commit, case and version replaces the previous one.
    Agents that test in parallel share the register, so reading and writing it happen under a lock."""
    for v in (before, after):
        if v not in RESULTS:
            raise ValueError(f"esito «{v}»: usa {', '.join(RESULTS)}")
    clean = lambda s: re.sub(r"\s+", " ", s or "").strip()  # noqa: E731
    row = {"date": (now or _dt.datetime.now()).strftime("%Y-%m-%d %H:%M"), **_identity(repo, commit),
           "case": clean(case), "version": clean(version), "before": before, "after": after, "note": clean(note)}
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with _locked(path):
        rows = {tuple(r[k] for k in KEY): r for r in load(path)}
        rows[tuple(row[k] for k in KEY)] = row
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write("\t".join(FIELDS) + "\n")
            for r in sorted(rows.values(), key=lambda r: (r["date"], r["title"], r["case"], r["version"])):
                f.write("\t".join(r[k] for k in FIELDS) + "\n")
        os.replace(tmp, path)
    return row


def _state(r):
    if r["after"] == "ok":
        # a case that passed before too proves that nothing broke, not that the defect is fixed
        return {"failed": "corretto", "ok": "senza regressioni"}.get(r["before"], "ok, prima non provato")
    return "FALLITO" if r["after"] == "failed" else NOT_PROVEN


def coverage(path, repo, interval, versions):
    """Every commit of the interval against every version of the game. What is not in the register is
    reported as not proven: never fill a gap from memory."""
    if ".." not in interval:
        raise ValueError("intervallo atteso: <da>..<a>")
    rows, table, gaps = load(path), [], []
    for c in _git(repo, "rev-list", "--reverse", interval).split():
        me = _identity(repo, c)
        mine = [r for r in rows if r["title"] == me["title"] or (me["patch"] != "-" and r["patch"] == me["patch"])]
        cells = {}
        for v in versions:
            last = {}
            for r in sorted((r for r in mine if r["version"] == v), key=lambda r: r["date"]):
                last[r["case"]] = r
            cells[v] = [{"case": k, "state": _state(r), "date": r["date"], "note": r["note"]} for k, r in last.items()]
            if not any(x["state"] not in (NOT_PROVEN, "FALLITO") for x in cells[v]):
                gaps.append({"commit": me["commit"], "title": me["title"], "version": v})
        table.append({"commit": me["commit"], "title": me["title"], "versions": cells})
    return {"commits": table, "not_proven": gaps}


def coverage_markdown(res, versions):
    out = ["| Commit | Titolo | " + " | ".join(versions) + " |", "|" + "---|" * (2 + len(versions))]
    for c in res["commits"]:
        cells = ["<br>".join(f"{x['case']}: {x['state']}" for x in c["versions"][v]) or NOT_PROVEN for v in versions]
        out.append(f"| `{c['commit']}` | {c['title'].replace('|', '/')} | " + " | ".join(cells) + " |")
    return "\n".join(out)


_LITERAL = re.compile(r"(?<![\w.])(0[xX][0-9a-fA-F]+|\d+(?:\.\d+)?)[uUlLfF]*(?![\w.])")
_NAMED = re.compile(r"\bconst(?:expr)?\b[^;]*=|#\s*define\b|^\s*k[A-Z]\w*\s*=")
_TRIVIAL = {0.0, 1.0}


def _literals(line):
    line = re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'', " ", line)
    line = re.sub(r"//.*|/\*.*?(\*/|$)|^\s*\*.*", " ", line)
    found = []
    for m in _LITERAL.finditer(line):
        value = float(int(m.group(1), 16)) if m.group(1)[:2].lower() == "0x" else float(m.group(1))
        if value not in _TRIVIAL:
            found.append(m.group(1))
    return found


def magic_numbers(diff, exts=(".cpp", ".h", ".c", ".cc")):
    """New numbers without a name in the added lines of a unified diff. 0 and 1, named constants, comments,
    strings and numbers that the change only moves are not reported."""
    path, line, added, removed = None, 0, [], set()
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            path = re.sub(r"^b/", "", raw[4:].split("\t")[0])
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            line = int(m.group(1)) if m else 0
        elif raw.startswith("--- ") or path is None or not path.endswith(tuple(exts)):
            continue
        elif raw.startswith("+"):
            added.append((path, line, raw[1:]))
            line += 1
        elif raw.startswith("-"):
            removed.update((path, n) for n in _literals(raw[1:]))
        elif raw.startswith(" ") or not raw:
            line += 1
    out = []
    for f, n, t in added:
        if not _NAMED.search(t):
            nums = [x for x in _literals(t) if (f, x) not in removed]
            if nums:
                out.append({"file": f, "line": n, "numbers": nums, "text": t.strip()[:100]})
    return out


def _samples(path, rate, channels):
    """Mono float samples of a WAV, or of the headerless 16 bit file written by SDL's "disk" audio driver."""
    import wave

    import numpy as np
    if path.lower().endswith(".wav"):
        with wave.open(path) as w:
            if w.getsampwidth() != 2:
                raise ValueError("serve un WAV a 16 bit")
            rate, channels, data = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    else:
        with open(path, "rb") as f:
            data = f.read()
    a = np.frombuffer(data[:len(data) // (2 * channels) * 2 * channels], "<i2").astype(np.float64)
    return a.reshape(-1, channels).mean(1), rate


def audio_level(path, last=None, band=None, minimum=None, maximum=None, rate=44100, channels=2):
    """RMS (0-32767) of a recording of the game, optionally of its last seconds or of one frequency band
    (to hear one instrument or voice). With minimum/maximum it is a test: is the music really playing, does
    the volume option have an effect, is a channel silent."""
    import numpy as np
    a, rate = _samples(path, rate, channels)
    if last:
        a = a[-int(last * rate):]
    if not len(a):
        raise ValueError(f"{path}: registrazione vuota")
    if band:
        spec = np.fft.rfft(a)
        f = np.fft.rfftfreq(len(a), 1 / rate)
        spec[(f < band[0]) | (f > band[1])] = 0
        a = np.fft.irfft(spec, len(a))
    rms = float(np.sqrt(np.mean(a * a)))
    return {"rms": round(rms, 1), "seconds": round(len(a) / rate, 2),
            "ok": (minimum is None or rms >= minimum) and (maximum is None or rms <= maximum)}


_VALGRIND = re.compile(r"^==(\d+)== ?(.*)$", re.M)
_INVALID = re.compile(r"Invalid (?:read|write|free|alignment)|Jump to the invalid address|Source and destination overlap"
                      r"|Syscall param .*unaddressable|Argument .* has a fishy")
_UNINITIALISED = re.compile(r"Conditional jump or move depends on uninitialised|Use of uninitialised|Syscall param .*uninitialised")
_LOST = re.compile(r"[\d,]+ (?:\(.*?\) )?bytes in [\d,]+ blocks are (?:definitely|indirectly) lost")


def _valgrind(log):
    """Report of valgrind memcheck. "Possibly lost" and "mismatched free" are told apart and do not fail the test:
    they are often false alarms, to be explained one by one."""
    runs = {}
    for pid, text in _VALGRIND.findall(log):
        runs.setdefault(pid, []).append(text)
    count = lambda n: int(n.replace(",", ""))  # noqa: E731
    res = {"invalid": 0, "uninitialised": 0, "bytes": 0, "allocations": 0, "possibly_lost": 0, "mismatched_free": 0}
    ended, first = [], {}
    for lines in runs.values():
        end = next((i for i, t in enumerate(lines) if t.startswith("ERROR SUMMARY:")), None)
        if end is None:
            raise ValueError("log di valgrind senza riepilogo finale: il processo è stato ucciso, il giro va rifatto")
        lines = lines[:end]             # with -s or -v the errors are printed again after the summary
        text = "\n".join(lines)
        if "LEAK SUMMARY:" not in text and "no leaks are possible" not in text:
            raise ValueError("log di valgrind senza controllo della memoria persa: serve --leak-check=full")
        ended += re.findall(r"^Process terminating with default action of signal \d+ \((\w+)\)", text, re.M)
        for what, size, blocks in re.findall(r"^ +(definitely|indirectly|possibly) lost: ([\d,]+) bytes in ([\d,]+) blocks", text, re.M):
            if what == "possibly":
                res["possibly_lost"] += count(size)
            else:
                res["bytes"] += count(size)
                res["allocations"] += count(blocks)
        inside = False                  # only the first line of the engine in each error counts
        for t in lines:
            if not t.startswith(" "):
                invalid, uninitialised = bool(_INVALID.match(t)), bool(_UNINITIALISED.match(t))
                res["invalid"] += invalid
                res["uninitialised"] += uninitialised
                res["mismatched_free"] += t.startswith("Mismatched free")
                inside = invalid or uninitialised or bool(_LOST.match(t))
            elif inside and (m := re.match(r" +(?:at|by) 0x\w+: .*\(([^()]+:\d+)\)$", t)) and not m[1].startswith("vg_replace_"):
                first[m[1]] = first.get(m[1], 0) + 1
                inside = False
    return {"ok": not (res["invalid"] or res["uninitialised"] or res["bytes"] or ended), **res, "killed_by": ended,
            "seen_in": sorted(first, key=first.get, reverse=True)[:10]}


def leaks(log):
    """Memory never freed, from the log of an engine built with -fsanitize=leak (or address), or memory errors of any
    kind from the log of valgrind memcheck. The run must have ended by itself: a killed process prints no report, and
    no report is not the same as no leaks."""
    if _VALGRIND.search(log) and "Sanitizer" not in log:
        return _valgrind(log)
    found = [(int(b), int(n)) for b, n in re.findall(r"SUMMARY: \w+: (\d+) byte\(s\) leaked in (\d+) allocation\(s\)", log)]
    if "LeakSanitizer has encountered a fatal error" in log:
        raise ValueError("LeakSanitizer non ha potuto controllare (non funziona sotto un debugger)")
    places = re.findall(r"^\s*#\d+ \S+ in (.+?) (\S+:\d+)", log, re.M)
    first = {}
    for fn, where in places:
        if not re.search(r"sanitizer|/lib/|\bmalloc\b|operator new", fn + where):
            first[where] = first.get(where, 0) + 1
    return {"ok": not found, "bytes": sum(b for b, _ in found), "allocations": sum(n for _, n in found),
            "seen_in": sorted(first, key=first.get, reverse=True)[:10]}
