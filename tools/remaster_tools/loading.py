"""How long scenes take to load, from the engine log: measure first, then decide what to speed up and which waiting
signal to show. The Layer writes, with --debuglevel=1:
    Remaster: background <scene> in <N> ms, <M> decoded
A game engine adds, if it can, the time from the click to the first frame of the new scene:
    Remaster: scene <scene> shown after <N> ms
"""
import re
import statistics

_BG = re.compile(r"Remaster: background (\S+) in (\d+) ms, (\d+) decoded")
_SHOWN = re.compile(r"Remaster: scene (\S+) shown after (\d+) ms")


def parse(path):
    """[{scene, ms, decoded, shown_ms|None}] in order."""
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = _BG.search(line)
            if m:
                rows.append({"scene": m[1], "ms": int(m[2]), "decoded": int(m[3]), "shown_ms": None})
                continue
            m = _SHOWN.search(line)
            if m:
                for r in reversed(rows):
                    if r["scene"] == m[1]:
                        if r["shown_ms"] is None:
                            r["shown_ms"] = int(m[2])
                        break
    return rows


def _by_scene(rows):
    out = {}
    for r in rows:
        if r["decoded"]:
            out.setdefault(r["scene"], []).append(r["shown_ms"] if r["shown_ms"] is not None else r["ms"])
    return {k: statistics.median(v) for k, v in out.items()}


def report(path, before=None, threshold=600, worst=10):
    """First visits and returns apart (a return comes from the cache). threshold: ms from which the wait needs the full
    transition instead of the small signal."""
    rows = parse(path)
    if not rows:
        raise ValueError(f"{path}: nessuna riga «Remaster: background ...» (serve --debuglevel=1)")
    first, back = [r for r in rows if r["decoded"]], [r for r in rows if not r["decoded"]]
    now = _by_scene(rows)
    med = lambda v: round(statistics.median(v)) if v else None  # noqa: E731
    out = {"loads": len(rows), "scenes": len({r["scene"] for r in rows}),
           "background_ms": {"first": med([r["ms"] for r in first]), "return": med([r["ms"] for r in back])},
           "whole_change_measured": sum(r["shown_ms"] is not None for r in rows),
           "slow": sorted(k for k, v in now.items() if v >= threshold),
           "worst": [{"scene": k, "ms": round(v)} for k, v in sorted(now.items(), key=lambda e: -e[1])[:worst]],
           # two pictures for one scene: fine for a translated picture without its wide version, else a waste
           "decoded_twice": sorted({r["scene"] for r in rows if r["decoded"] > 1})}
    if before:
        old = _by_scene(parse(before))
        common = sorted(set(old) & set(now))
        if not common:
            raise ValueError("nessuna scena in comune tra i due log")
        a, b = sum(old[k] for k in common), sum(now[k] for k in common)
        out["compare"] = {"scenes": len(common), "before_ms": round(a), "after_ms": round(b),
                          "change": round(b / a - 1, 3) if a else None,
                          "slower": [k for k in common if now[k] > old[k] * 1.1 + 5]}
    return out
