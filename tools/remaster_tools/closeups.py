"""The most detailed drawings first: find them, redo them, and only then redo the whole figures with them as reference.

A game draws the same thing at several sizes: a head is 40 pixels wide in the sprite and 160 in the dialogues, a ring is one pixel
on the hand and a real ring in a full-screen picture. `find` looks in everything that was extracted for larger drawings of (a part of)
a figure; `job` prepares their redraw; `check` puts each result beside its original; `confirm` says who has looked. Until every
element of the card is confirmed, posecard and klein refuse to work on the whole figures.

An element is a talking head (`identity.faces`) or a close-up (`identity.close_ups`), called f0, f1... and c0, c1... in the order of
the card. {"file", "box", "shows", "hd": "redrawn.png", "confirmed": {...}}, or `"keep_original": "why it is not worth redrawing"`."""
import json
import os

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin
from scipy import ndimage as ndi

from . import posecard

EXT = (".raw", ".png")
PARTS = {"head": (0, .28), "hands": (.4, .65), "body": (.25, 1), "whole": (0, 1)}
GAIN = 1.3                  # less than this many times larger is not more detail
ALIKE = .55                 # share of the colours of the part that the drawing has too
PLACE = .5                  # the same, in each small place: on real faces .42-.48 where the eyes had closed, .55 and more where they were right
AGREE = .8                  # the redraw, brought back to the size of the original, against the original


def _signature(rgba):
    """{colour: share} of the opaque pixels, ink apart: near black is in every drawing and says nothing"""
    a = rgba[rgba[..., 3] > 127][:, :3].astype(int)
    a = a[a.max(1) > 48]
    if not len(a):
        return {}, 0
    c, n = np.unique(a // 24, axis=0, return_counts=True)
    return {tuple(int(x) for x in k): v / len(a) for k, v in zip(c, n)}, len(a)


def _files(places):
    for p in places:
        if os.path.isfile(p):
            yield p
            continue
        for r, _, names in sorted(os.walk(p)):
            yield from (os.path.join(r, n) for n in sorted(names) if n.lower().endswith(EXT) and not n.startswith("."))


def _load(path):
    if path.lower().endswith(".raw"):
        from . import rawframe
        return rawframe.read_raw(path).rgba().convert("RGBA")
    return Image.open(path).convert("RGBA")


def find(figure, places, out, part="head", sheet=None, most=24):
    """larger drawings of a part of the figure, best first. The list is a proposal: somebody looks at the sheet and writes
    `"status": "ok"` or `"scartata"`; the same colours may belong to another character"""
    im = _load(figure)
    im = im.crop(im.getbbox())
    lo, hi = PARTS[part]
    want, size = _signature(np.asarray(im)[int(lo * im.height):max(1, round(hi * im.height))])
    if not want:
        raise ValueError("la figura non ha colori: serve lo sprite originale, con lo sfondo trasparente")
    seen, rows, common = set(), [], {}
    for p in _files(places):
        if os.path.realpath(p) == os.path.realpath(figure):
            continue
        c = _load(p)
        k = (c.size, c.tobytes())
        if hash(k) in seen or not c.getbbox():
            continue
        seen.add(hash(k))
        have, n = _signature(np.asarray(c))
        for q in have:
            common[q] = common.get(q, 0) + 1
        rows.append((p, c.size, have, n))
    weight = {q: v ** .5 * (1 + np.log((len(rows) + 1) / (common.get(q, 0) + 1))) for q, v in want.items()}      # a colour that only a few drawings have says more
    found = []
    for p, wh, have, n in rows:
        both = {q for q in want if have.get(q, 0) >= .1 * want[q]}
        alike = sum(weight[q] for q in both) / sum(weight.values())
        shared = sum(have[q] for q in both)
        gain = (shared * n / size) ** .5
        # two redheads have the same colours, not in the same amounts
        mix = sum(min(want[q] / sum(want[k] for k in both), have[q] / shared) for q in both) if both else 0
        if alike >= ALIKE and gain >= GAIN:
            found.append({"file": os.path.relpath(p, os.path.dirname(os.path.abspath(out))), "size": list(wh), "alike": round(float(alike), 2),
                          "same_mix": round(float(mix), 2), "times_larger": round(float(gain), 1), "status": "da guardare"})
    found.sort(key=lambda r: (-r["alike"] * r["same_mix"], -r["times_larger"]))
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"figure": figure, "part": part, "found": found}, f, ensure_ascii=False, indent=1)
    if sheet and found:
        ims = []
        for i, r in enumerate(found[:most]):
            c = _load(os.path.join(os.path.dirname(os.path.abspath(out)), r["file"]))
            c = c.crop(c.getbbox())
            c.thumbnail((300, 280))
            t = Image.new("RGB", (310, 310), posecard.GREY)
            t.paste(c, (5, 24), c)
            ImageDraw.Draw(t).text((4, 4), f"{i} {os.path.basename(r['file'])} {r['alike']} {r['same_mix']} x{r['times_larger']}", fill=(255, 230, 120))
            ims.append(t)
        posecard._strip(ims).save(sheet)
    return {"looked_at": len(rows), "found": len(found), "written": out, "best": found[:5]}


def _pick(card, ids):
    every = dict(posecard.elements(card))
    for i in ids:
        if i not in every:
            raise ValueError(f"elemento sconosciuto: {i} (ci sono {', '.join(every)})")
    return {i: every[i] for i in ids} if ids else {i: e for i, e in every.items() if not e.get("keep_original")}


def _original(card, e):
    im = posecard._open(card, e["file"])
    return im.crop(e["box"]) if e.get("box") else im


def job(path, folder, ids=(), side=640, style="Clean confident ink outlines, flat colours with crisp shadow shapes, exactly those of image 1."):
    """the first round: one picture for each detailed element not yet confirmed, to be run with gfx redraw. Writes `hd` in the card"""
    card = posecard.load(path)
    posecard.need_faces(card)
    todo = {i: e for i, e in _pick(card, ids).items() if posecard.not_ready(card, e)}
    os.makedirs(folder, exist_ok=True)
    images, tall = [], card.get("pixel_aspect", 1)
    for i, e in todo.items():
        im = _original(card, e)
        w, h = im.width, im.height * tall
        k = side / max(w, h)
        size = [max(16, round(v * k / 16) * 16) for v in (w, h)]
        _flat(im).resize(size, Image.LANCZOS).save(os.path.join(folder, f"{i}-guida.png"))
        e["hd"] = os.path.relpath(os.path.join(os.path.abspath(folder), f"{i}-hd.png"), card["_at"])
        images.append({"out": f"{i}-hd.png", "size": size, "seed": 1, "refs": [f"{i}-guida.png"], "detail": True,
                       "character": os.path.relpath(path, folder),
                       # never who the character is or how he is dressed: the model would draw the whole person instead of the close-up
                       "prompt": f"Trace image 1 into a clean high resolution drawing, without pixels. It is a close-up ({e.get('shows', 'detail')}): keep exactly "
                                 "the same framing and size, every edge where it is, the parts cut off stay cut off. Same features, expression, "
                                 f"direction of the eyes, shapes, shadows, colours and plain grey background. Add nothing, remove nothing, no text. {style}"})
    where = os.path.join(folder, "dettagli.json")
    with open(where, "w", encoding="utf-8") as f:
        json.dump({"images": images}, f, ensure_ascii=False, indent=1)
    posecard.save(path, card)
    return {"written": where, "to_redraw": list(todo), "next": f"gfx redraw {where}, poi gfx closeups check"}


def _agree(a, b):
    a, b = (np.asarray(i.convert("L"), np.float32).ravel() for i in (a, b))
    a, b = a - a.mean(), b - b.mean()
    return float(a @ b / max(1e-6, (a @ a * (b @ b)) ** .5))


def _flat(im):
    b = Image.new("RGB", im.size, posecard.GREY)
    b.paste(im, (0, 0), im)
    return b


def _cut(card, e, n):
    """the redraw with the outline of the original: what was transparent in the game is not part of the drawing"""
    a = _original(card, e).getchannel("A").resize(n.size, Image.BICUBIC).point(lambda v: 255 if v > 127 else 0)
    n = n.convert("RGBA")
    n.putalpha(a)
    return n


def recolour(path, ids=(), reach=1.6):
    """the colours of the game inside the shapes of the redraw. Every area enclosed by ink takes, piece by piece, the original colour most
    common around it; ink lines stay as drawn. For games with flat colours; the first redraw is kept as `<name>-prima.png`"""
    card, res = posecard.load(path), {}
    for i, e in _pick(card, ids).items():
        p = os.path.join(card["_at"], e.get("hd") or "")
        if not os.path.isfile(p):
            raise ValueError(f"{i}: manca il ridisegno (gfx closeups job, gfx redraw)")
        o, first = _original(card, e), p[:-4] + "-prima.png"
        if not os.path.exists(first) or not (Image.open(p).info.get("recoloured")):
            os.replace(p, first)
        n = Image.open(first).convert("RGB")
        k = n.width / o.width
        a, src = np.asarray(n, np.float32), np.asarray(_flat(o))
        tones, idx = np.unique(src.reshape(-1, 3), axis=0, return_inverse=True)
        if len(tones) > 64:
            raise ValueError(f"{i}: {len(tones)} colori: non è un disegno a tinte piatte, si usa gfx faithful")
        idx = np.asarray(Image.fromarray(idx.reshape(src.shape[:2]).astype(np.uint8)).resize(n.size, Image.NEAREST))
        dark = tones.max(1) < 48
        lab, tl = posecard._lab(a), posecard._lab(tones.astype(np.float32))
        light = a.max(2)
        score = np.full((len(tones), *light.shape), -1e9, np.float32)
        for t in range(len(tones)):
            if dark[t]:
                continue
            near = ndi.gaussian_filter((idx == t).astype(np.float32), reach * k)            # how much of this colour there is here in the game
            score[t] = near - .004 * np.linalg.norm((lab - tl[t]) * (.4, 1, 1), axis=-1)     # and, at the edges, what the redraw says
            score[t][near < .02] = -1e9
        pick = score.argmax(0)
        for _ in range(2):                                                                   # no specks
            votes = np.stack([ndi.uniform_filter((pick == t).astype(np.float32), 5) for t in range(len(tones))])
            pick = votes.argmax(0)
        body = tones[pick].astype(np.float32)
        base = np.stack([ndi.percentile_filter(light, 80, int(2 * k) | 1)], 0)[0]
        ink = np.clip((light / np.maximum(base, 60) - .25) / .45, 0, 1)                       # 0 on the lines, 1 in the colour, soft between
        solid = ndi.gaussian_filter((np.isin(idx, np.nonzero(dark)[0]) & (light < 90)).astype(np.float32), 1)
        ink = np.minimum(ink, 1 - solid)[..., None]
        ground = tones[dark][0].astype(np.float32) if dark.any() else np.zeros(3, np.float32)
        r = Image.fromarray((body * ink + ground * (1 - ink)).clip(0, 255).round().astype(np.uint8))
        mark = PngImagePlugin.PngInfo()
        mark.add_text("recoloured", "1")
        r.save(p, pnginfo=mark)
        res[i] = {"written": p, "colours": int((~dark).sum())}
    return res


def weak_spots(a, b, parts=14, limit=PLACE):
    """places where a small thing has changed although the whole agrees: an eye that has closed. [agreement, x, y] in the original's pixels, worst first"""
    side = max(8, round(max(a.size) / parts))
    x, y = (ndi.gaussian_filter(np.asarray(i.convert("L"), np.float32), 1) for i in (a, b))          # a line one pixel aside is not a change
    mean = lambda v: ndi.uniform_filter(v, side)
    vx, vy = mean(x * x) - mean(x) ** 2, mean(y * y) - mean(y) ** 2
    c = (mean(x * y) - mean(x) * mean(y)) / np.sqrt(np.maximum(vx, 1) * np.maximum(vy, 1))
    c[np.maximum(vx, vy) < 150] = 1                                                                  # nothing drawn there
    found = []
    for _ in range(6):
        j, i = np.unravel_index(c.argmin(), c.shape)
        if c[j, i] >= limit:
            break
        found.append([round(float(c[j, i]), 2), int(i), int(j)])
        c[max(0, j - side):j + side, max(0, i - side):i + side] = 1
    return found


def check(path, out=None, ids=()):
    """each redrawn element beside its original: same shapes when it is brought back to that size, same colours, looked at by somebody"""
    card = posecard.load(path)
    res, rows = {}, []
    for i, e in _pick(card, ids).items():
        p = os.path.join(card["_at"], e.get("hd") or "")
        if not os.path.isfile(p):
            res[i] = {"hd": None, "ok": False}
            continue
        o = _original(card, e)
        n = _cut(card, e, Image.open(p))
        flat, over = _flat(o), _flat(n)
        off = posecard.colours(card, n) if (card.get("identity") or {}).get("materials") else {}
        was = posecard.colours(card, o) if off else {}
        # a close-up may be lit in its own way: what counts is how far the redraw went from it
        r = {"agree": round(_agree(flat, over.resize(o.size, Image.BOX)), 3),
             "colours_off": {k: v for k, v in off.items() if v > max(posecard.OFF, was.get(k, 0) + 6)},
             "look_here": weak_spots(flat, over.resize(o.size, Image.BOX)), "confirmed": not posecard.not_ready(card, e)}
        r["ok"] = r["agree"] >= AGREE and not r["colours_off"] and r["confirmed"]
        res[i] = r
        h = 420
        big = over.resize((round(over.width * h / over.height), h), Image.LANCZOS)
        t = Image.new("RGB", (big.width * 2 + 6, h + 18), posecard.GREY)
        t.paste(flat.resize(big.size, Image.NEAREST), (0, 18))
        t.paste(big, (big.width + 6, 18))
        d, z, q = ImageDraw.Draw(t), h / o.height, max(o.size) / 28
        for _, x, y in r["look_here"]:
            for left in (0, big.width + 6):
                d.rectangle([left + (x - q) * big.width / o.width, 18 + (y - q) * z, left + (x + q) * big.width / o.width, 18 + (y + q) * z], outline=(255, 0, 255), width=2)
        ImageDraw.Draw(t).text((4, 3), f"{i}  {e.get('shows', '')}  accordo {r['agree']}  colori lontani {list(r['colours_off'])}", fill=(255, 230, 120))
        rows.append(t)
    if out and rows:
        posecard._strip(rows).save(out)
    return {"ok": bool(res) and all(r["ok"] for r in res.values()), "written": out if rows else None, "elements": res}


def confirm(path, ids, by):
    """who has looked at the original and at the redraw side by side. It holds for these two pictures only"""
    if not ids or not by:
        raise ValueError("confirm: servono gli elementi guardati e --by")
    r = check(path, ids=ids)["elements"]
    bad = [i for i, x in r.items() if x.get("agree", 0) < AGREE or x.get("colours_off")]
    if bad:
        raise ValueError(f"{', '.join(bad)}: il ridisegno manca o si è allontanato dall'originale ({ {i: r[i] for i in bad} }): si corregge o si rifà con un altro seme")
    card = posecard.load(path)
    for i, e in _pick(card, ids).items():
        e["confirmed"] = {"by": by, "pictures": posecard.pictures(card, e)}
    posecard.save(path, card)
    return {"confirmed": list(ids), "still_to_do": posecard.unfinished(posecard.load(path))}


def command(action, card, ids=(), out=None, by=None):
    if action == "confirm":
        return confirm(card, ids, by)
    if action == "recolour":
        return recolour(card, ids)
    if action == "check":
        return check(card, out, ids)
    if not out:
        raise ValueError("job: serve --out, la cartella del giro")
    return job(card, out, ids)
