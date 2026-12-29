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
