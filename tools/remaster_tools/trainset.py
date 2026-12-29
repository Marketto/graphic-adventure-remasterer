"""Training material from the reviews: approved pictures with their captions, refused ones kept apart with the reason.

The list lives in the private repository of the game (references/addestramento.example.json); what comes out stays there."""
import hashlib
import json
import os

from PIL import Image


def build(spec, out, size=1024, background=(171, 172, 174)):
    with open(spec, encoding="utf-8") as f:
        s = json.load(f)
    base, rows, seen = os.path.dirname(os.path.abspath(spec)), [], {}
    for x in s["items"]:
        verdict = x.get("verdict")
        if verdict not in ("approvata", "bocciata"):
            raise ValueError(f"{x['image']}: verdict deve essere 'approvata' o 'bocciata'")
        if verdict == "bocciata" and not x.get("reason"):
            raise ValueError(f"{x['image']}: una bocciata senza motivo non insegna nulla (reason)")
        if not x.get("rights"):
            raise ValueError(f"{x['image']}: manca rights (chi ha i diritti e cosa permettono)")
        im = Image.open(os.path.join(base, x["image"])).convert("RGBA")
        im.thumbnail((size, size), Image.LANCZOS)
        flat = Image.new("RGB", im.size, background)
        flat.paste(im, (0, 0), im)
        h = hashlib.sha256(flat.tobytes()).hexdigest()[:12]
        if h in seen:
            rows.append({"image": x["image"], "skipped": f"uguale a {seen[h]}"})
            continue
        seen[h] = x["image"]
        part = "bocciate" if verdict == "bocciata" else "prova" if x.get("holdout") else "addestramento"
        if any(c in x.get("subject", "stile") for c in "/\\"):
            raise ValueError(f"soggetto non valido: {x['subject']} (senza barre)")
        d = os.path.join(out, x.get("subject", "stile"), part)
        os.makedirs(d, exist_ok=True)
        flat.save(os.path.join(d, h + ".png"))
        cap = ", ".join(q for q in (s.get("triggers", {}).get(x.get("subject", "stile")), x["caption"]) if q)
        with open(os.path.join(d, h + ".txt"), "w", encoding="utf-8") as f:
            f.write(cap + "\n")
        rows.append({"image": x["image"], "file": os.path.join(d, h + ".png"), "part": part, "rights": x["rights"], "reason": x.get("reason"),
                     "guide": x.get("guide"), "model": x.get("model"), "seed": x.get("seed")})
    count = {}
    for r in rows:
        if "part" in r:
            k = os.path.relpath(os.path.dirname(r["file"]), out)
            count[k] = count.get(k, 0) + 1
    notes = []
    for sub in sorted({k.split(os.sep)[0] for k in count}):
        n, want = count.get(os.path.join(sub, "addestramento"), 0), 20 if sub == "stile" else 15
        if n < want:
            notes.append(f"{sub}: {n} immagini approvate, indicativamente ne servono almeno {want}")
        if not count.get(os.path.join(sub, "prova")):
            notes.append(f"{sub}: nessuna immagine tenuta da parte (holdout) per il confronto finale")
    rights = sorted({r["rights"] for r in rows if "rights" in r})
    res = {"counts": count, "rights": rights, "public_release": bool(rights) and set(rights) <= {"proprie", "libere"}, "notes": notes, "items": rows}
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "elenco.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    return {k: v for k, v in res.items() if k != "items"}


WANT = {"stile": 20}            # indicative; a character needs about 15
LICENCE = {"apache-2.0"}        # licences of the base that allow any licence on what is trained from it


def card(folder, subject, out, name, base="FLUX.2 klein base 4B", licence=None, no_real_people=False):
    """model card (README.md for Hugging Face) from the collected set, before the training: what went in, whose rights, what
    it must not do. Private unless every picture is the author's own or free. `ready` says whether there is enough material."""
    from . import modelli
    with open(os.path.join(folder, "elenco.json"), encoding="utf-8") as f:
        s = json.load(f)
    rows = [r for r in s["items"] if r.get("part") and r["file"].replace(os.sep, "/").split("/")[-3] == subject]
    if not rows:
        raise ValueError(f"nessuna immagine per «{subject}» in {folder}")
    b = next((m for m in modelli.registry() if m["nome"] == base), None)
    if b is None or b["uso"] == "escluso":
        raise ValueError(f"base non ammessa: {base} (references/modelli.json)")
    if not b.get("repo"):
        raise ValueError(f"{base}: nel registro mancano repo e revisione, non si può dichiarare da dove parte l'addestramento")
    n = {p: sum(r["part"] == p for r in rows) for p in ("addestramento", "prova", "bocciate")}
    rights = sorted({r["rights"] for r in rows if r["part"] != "bocciate"})
    public = bool(rights) and set(rights) <= {"proprie", "libere"}
    if licence and not public:
        raise ValueError("con immagini di un gioco la licenza dei pesi non si sceglie qui: non si pubblicano")
    if licence and b["etichetta"] not in LICENCE and licence != b["etichetta"]:
        raise ValueError(f"la licenza di {base} ({b['licenza']}) passa a ciò che se ne ricava: non si può dichiarare {licence}")
    lic = (licence or b["etichetta"]) if public else "other"
    want = WANT.get(subject, 15)
    missing = ([f"{n['addestramento']} immagini approvate su {want}"] if n["addestramento"] < want else []) + ([] if n["prova"] else ["nessuna immagine tenuta da parte per il confronto"])
    text = f"""---
license: {lic}
base_model: {b['repo']}
library_name: diffusers
tags: [lora, flux2-klein, image-to-image]
---
# {name}

{'LoRA di stile' if subject == 'stile' else f'LoRA del personaggio «{subject}»'} per i ridisegni di un remaster. Si allena su `{b['repo']}` (revisione `{b['revisione'][:12]}`) e si usa sulla versione veloce.

## Dati
- {n['addestramento']} immagini approvate dall'autore del progetto, {n['prova']} tenute fuori per il confronto, {n['bocciate']} bocciate con il motivo (non usate per addestrare).
- Diritti: {', '.join(rights) or 'nessuno dichiarato'}.
- Didascalie: descrivono cosa si vede. {'Nessuna persona reale, dichiarato dall\'autore.' if no_real_people else 'Persone reali: **da dichiarare** prima di usare il modello.'}

## Limiti
- Provato: ancora niente. Questa scheda si completa con il confronto sulle immagini tenute fuori, contro il modello di partenza.
- {'Pubblicabile: tutte le immagini sono proprie o libere.' if public else '**Non va su un deposito di modelli**, nemmeno privato: resta nel repository privato e sul computer di chi lo ha fatto. È un derivato del gioco, può riprodurne personaggi e scene. Non si pubblica e non si vende.'}
"""
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    return {"written": out, "counts": n, "private": not public, "ready": not missing, "missing": missing}
