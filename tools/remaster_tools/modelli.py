"""Licences of the local models: the registry is references/modelli.json."""
import json
import os

REGISTRY = os.path.join(os.path.dirname(__file__), "..", "..", "references", "modelli.json")
ALLOW = "REMASTER_MODELLI_ESCLUSI"


def registry():
    with open(REGISTRY, encoding="utf-8") as f:
        return json.load(f)["modelli"]


def lookup(path):
    """registry entry of a weights file, from its name; None when the model is not registered"""
    name = os.path.basename(str(path)).lower()
    return next((m for m in registry() if any(k in name for k in m["match"])), None)


def check(path):
    """refuse a model whose licence does not fit the suite; returns the licence, for the asset's data"""
    m = lookup(path)
    if m and m["uso"] == "escluso" and os.environ.get(ALLOW) != "1":
        default = next(x for x in registry() if x["uso"] == "ok")
        raise RuntimeError(f"{m['nome']} è escluso dalla suite: {m['motivo']}. Usa {default['nome']} ({default['fonte']}). "
                           f"Se hai il permesso degli autori: {ALLOW}=1")
    return m["licenza"] if m else "non registrata: verificala e aggiungila a references/modelli.json"


def table():
    """what the suite uses, keeps in reserve or has refused, for the chat"""
    order = {"scelto": 0, "riserva": 1, "scartato": 3}
    rows = ["| Modello | Giudizio | A cosa serve | Licenza |", "|---|---|---|---|"]
    for m in sorted(registry(), key=lambda m: 4 if m["uso"] == "escluso" else order.get(m.get("giudizio"), 2)):
        g = "escluso (licenza)" if m["uso"] == "escluso" else m.get("giudizio", "non provato")
        rows.append(f"| {m['nome']} | {g} | {m.get('perche') or m['ruolo']} | {m['licenza']} |")
    return "\n".join(rows)


def _hub(repo):
    import urllib.request
    q = urllib.request.Request("https://huggingface.co/api/models/" + repo, headers={"User-Agent": "remaster-suite"})
    with urllib.request.urlopen(q, timeout=30) as r:
        return json.load(r)


def updates(ask=_hub):
    """registered models whose repository has moved on since the revision we checked. A changed licence comes first: until
    somebody has read it again the model is not to be downloaded anew. Nothing is downloaded or written here."""
    res = {"changed": [], "same": 0, "unreachable": []}
    for m in registry():
        if not m.get("repo"):
            continue
        try:
            j = ask(m["repo"])
        except (OSError, ValueError) as e:
            res["unreachable"].append({"repo": m["repo"], "why": str(e)[:80]})
            continue
        lic = next((t[8:] for t in j.get("tags", []) if t.startswith("license:")), "")
        plain = lambda s: "".join(c for c in s.lower() if c.isalnum())  # noqa: E731
        # "other" on the hub is a licence with its own name: only a named one can be compared
        moved = lic not in ("", "other") and not (plain(lic) in plain(m["licenza"]) or plain(m["licenza"]) in plain(lic))
        if j.get("sha") != m["revisione"] or moved:
            res["changed"].append({"nome": m["nome"], "repo": m["repo"], "from": m["revisione"], "to": j.get("sha"), "date": j.get("lastModified", "")[:10],
                                   "licence_changed": f"{m['licenza']} → {lic}" if moved else None})
        else:
            res["same"] += 1
    res["changed"].sort(key=lambda c: not c["licence_changed"])
    return res
