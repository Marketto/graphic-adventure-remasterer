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
