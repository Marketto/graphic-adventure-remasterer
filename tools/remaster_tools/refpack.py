"""Redrawing sprites with an image model, guided by what the game itself shows in more detail.

`pack` lays out the small frames on a flat magenta sheet, the close-ups and portraits on a second one, and
writes the prompt from the character card and the chosen style. `import_sheet` cuts the answer back into
frames, removes the magenta, puts every figure back on its original silhouette and measures how much it
moved. Nothing here calls a service: the sheet can go to any image editor, by hand or by API."""
import json
import os

import numpy as np
from PIL import Image

from . import rawframe

MAGENTA = (255, 0, 255)
SIZES = {"1536x1024": (1536, 1024), "1024x1536": (1024, 1536), "1024x1024": (1024, 1024)}
STYLES = os.path.join(os.path.dirname(__file__), "..", "..", "references", "stili-ridisegno.json")


def load_frame(path):
    """RGBA of a dumped frame (.raw) or of a PNG with alpha, and its key"""
    name = os.path.splitext(os.path.basename(path))[0]
    if path.lower().endswith(".raw"):
        return rawframe.read_raw(path).rgba(), name
    return Image.open(path).convert("RGBA"), name


def styles():
    with open(STYLES, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def garments(card):
    """the clothes of the card in one line each"""
    rows = []
    for g in card.get("garments", []):
        t = " ".join(x for x in (g.get("color"), g.get("material"), g.get("model"), g["type"]) if x)
        if g.get("marks"):
            t += " with " + ", ".join(g["marks"])
        rows.append("- " + t + (" (uncertain: keep it as neutral as in the sprite)" if g.get("certain") is False else ""))
    return rows


def prompt(card, style, n_frames, refs, size):
    """what must not change first, one instruction per paragraph, limits last"""
    st = styles()[style]
    one = n_frames == 1
    p = [f"Image 1 shows {'one low-resolution sprite' if one else f'{n_frames} low-resolution sprites of the same character'}"
         " from an old 2D adventure game, on a flat magenta background."
         + (" Image 2 shows close-ups of that same character in more detail." if refs else ""),
         "KEEP EXACTLY: the number, position and size of the figures in the picture; every pose, silhouette and "
         "proportion; the position of arms, hands, legs and feet; the direction of the gaze; the colours.",
         "REDRAW image 1 in high definition. " + st["look"]]
    if refs:
        p.append("FACE: take features, hair, glasses and expression from image 2. Do not copy its frame, background "
                 "or pose; in profile or back views show the same person from that side.")
    if card.get("features"):
        p.append("CHARACTER: " + "; ".join(card["features"]) + ".")
    g = garments(card)
    if g:
        p.append("CLOTHES, identical in every figure:\n" + "\n".join(g))
    p.append("LIGHT: " + st["light"])
    p.append("MATERIALS: " + st["materials"])
    if not one:
        p.append("All the figures are the same person in the same light: same face, same clothes, same line weight.")
    p.append("DO NOT: " + st["avoid"] + "; add objects, text or a floor shadow; crop or move the figures. Keep the "
             f"background flat pure magenta (#FF00FF). Output the whole picture at the same size, {size}.")
    return "\n\n".join(p) + "\n"


def _grid(n, W, H, aspect):
    """columns and rows that make the figures as large as possible"""
    best = None
    for c in range(1, n + 1):
        r = -(-n // c)
        cell = min(W / c / aspect, H / r)
        if best is None or cell > best[0]:
            best = (cell, c, r)
    return best[1], best[2]


def _place(images, W, H, how, margin=.06):
    c, r = _grid(len(images), W, H, max(i.width for i in images) / max(i.height for i in images))
    cw, ch = W // c, H // r
    f = min(min(cw * (1 - 2 * margin) / i.width, ch * (1 - 2 * margin) / i.height) for i in images)
    if how == Image.NEAREST and f > 1:
        f = int(f)                        # whole blocks: the original pixels stay readable
    sheet, boxes = Image.new("RGB", (W, H), MAGENTA), []
    for n, i in enumerate(images):
        w, h = round(i.width * f), round(i.height * f)
        x, y = (n % c) * cw + (cw - w) // 2, (n // c) * ch + (ch - h) // 2
        big = i.resize((w, h), how)
        sheet.paste(big, (x, y), big)
        boxes.append([x, y, w, h])
    return sheet, boxes


def pack(frames, out, refs=(), card=None, style="cartoon", size="1536x1024"):
    if size not in SIZES:
        raise ValueError(f"formato {size}: usa {', '.join(SIZES)}")
    if style not in styles():
        raise ValueError(f"stile {style}: usa {', '.join(styles())}")
    if not frames:
        raise ValueError("nessun fotogramma")
    if card:
        with open(card, encoding="utf-8") as f:
            card = json.load(f)
    card = card or {}
    os.makedirs(out, exist_ok=True)
    loaded = [load_frame(p) for p in frames]
    names = [n for _, n in loaded]
    if len(set(names)) != len(names):
        raise ValueError("fotogrammi con lo stesso nome")
    W, H = SIZES[size]
    sheet, boxes = _place([i for i, _ in loaded], W, H, Image.NEAREST)
    sheet.save(os.path.join(out, "1-sprite.png"))
    for (i, n) in loaded:
        i.save(os.path.join(out, f"orig-{n}.png"))
    if refs:
        r, _ = _place([Image.open(p).convert("RGBA") for p in refs], W, H, Image.LANCZOS, .03)
        r.save(os.path.join(out, "2-riferimenti.png"))
    with open(os.path.join(out, "prompt.txt"), "w", encoding="utf-8") as f:
        f.write(prompt(card, style, len(frames), bool(refs), size))
    meta = {"size": [W, H], "style": style, "frames": [{"key": n, "box": b, "w": i.width, "h": i.height}
                                                      for (i, n), b in zip(loaded, boxes)]}
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return {"frames": len(frames), "refs": len(refs), "style": style, "out": out,
            "zoom": round(boxes[0][2] / loaded[0][0].width, 1)}


def unkey(rgb):
    """alpha and colours without the magenta (its light on the edges included)"""
    c = np.asarray(rgb, np.float32)
    excess = np.minimum(c[..., 0], c[..., 2]) - c[..., 1]      # 255 on pure magenta, <= 0 on most colours
    near = np.abs(c[..., 0] - c[..., 2]) < 90                  # reds and blues are not background
    a = np.where(near, 1 - np.clip((excess - 70) / 130, 0, 1), 1)
    back = np.array(MAGENTA, np.float32)
    col = np.where(a[..., None] > .02, (c - back * (1 - a[..., None])) / np.maximum(a[..., None], .02), 0)
    return col.clip(0, 255), a.astype(np.float32)


def _bbox(m):
    ys, xs = np.where(m)
    return (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) else None


def iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def import_sheet(folder, answer, out, scale=3, min_iou=.85):
    """frames of the answer on their original silhouettes, with a verdict each and a comparison sheet"""
    with open(os.path.join(folder, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    W, H = meta["size"]
    im = Image.open(answer).convert("RGB")
    if abs(im.width / im.height - W / H) > .02:
        raise ValueError(f"la risposta è {im.width}x{im.height}: proporzioni diverse dal foglio {W}x{H}")
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS)
    rgb, alpha = unkey(im)
    os.makedirs(out, exist_ok=True)
    res, cells = [], []
    for fr in meta["frames"]:
        x, y, w, h = fr["box"]
        orig = Image.open(os.path.join(folder, f"orig-{fr['key']}.png"))
        ref = np.asarray(orig.getchannel("A").resize((w, h), Image.NEAREST)) > 127
        px, py = int(w * .06), int(h * .06)
        x0, y0, x1, y1 = max(0, x - px), max(0, y - py), min(W, x + w + px), min(H, y + h + py)
        cut_a, cut_c = alpha[y0:y1, x0:x1], rgb[y0:y1, x0:x1]
        b, rb = _bbox(cut_a > .5), _bbox(ref)
        if b is None or rb is None:
            res.append({"key": fr["key"], "iou": 0.0, "ok": False, "why": "figura assente"})
            continue
        # uniform zoom and shift that put the figure back on the original one
        z = float(np.clip((rb[3] - rb[1]) / (b[3] - b[1]), .85, 1.15))
        pm = np.dstack([cut_c * cut_a[..., None], cut_a * 255]).clip(0, 255).astype(np.uint8)
        pm = Image.fromarray(pm, "RGBA").resize((max(1, round(pm.shape[1] * z)), max(1, round(pm.shape[0] * z))), Image.LANCZOS)
        best = None
        cx, cy = (rb[0] + rb[2] - (b[0] + b[2]) * z) / 2, rb[3] - b[3] * z
        A = np.asarray(pm.getchannel("A")) > 127
        for step, r in ((4, 3), (1, 3)):
            bx, by = (cx, cy) if best is None else best[1:]
            for oy in range(-r * step, r * step + 1, step):
                for ox in range(-r * step, r * step + 1, step):
                    m = np.zeros_like(ref)
                    _blit(m, A, round(bx + ox), round(by + oy))
                    v = iou(m, ref)
                    if best is None or v > best[0]:
                        best = (v, bx + ox, by + oy)
        full = np.zeros((h, w, 4), np.uint8)
        _blit(full, np.asarray(pm), round(best[1]), round(best[2]))
        small = np.asarray(Image.fromarray(full, "RGBA").resize((fr["w"] * scale, fr["h"] * scale), Image.LANCZOS), np.float32)
        al = small[..., 3:] / 255
        col = np.where(al > .004, small[..., :3] / np.maximum(al, .004), 0)
        hd = Image.fromarray(np.dstack([col, small[..., 3:]]).clip(0, 255).astype(np.uint8), "RGBA")
        hd.save(os.path.join(out, fr["key"] + ".png"))
        o = np.asarray(orig, np.float32)
        d = np.asarray(hd.resize((fr["w"], fr["h"]), Image.BOX), np.float32)
        both = (o[..., 3] > 127) & (d[..., 3] > 127)
        shift = float(np.abs(o[..., :3][both].mean(0) - d[..., :3][both].mean(0)).max()) if both.any() else 255.0
        ok = best[0] >= min_iou and shift <= 30
        res.append({"key": fr["key"], "iou": round(best[0], 3), "zoom": round(z, 3), "color_shift": round(shift, 1), "ok": ok,
                    "why": None if ok else "sagoma cambiata" if best[0] < min_iou else "colori cambiati"})
        cells += [orig.resize(hd.size, Image.NEAREST), hd]
    if cells:
        cw, ch = max(c.width for c in cells), max(c.height for c in cells)
        S = Image.new("RGB", (cw * len(cells) // 2, ch * 2), (112, 112, 116))
        for n, c in enumerate(cells):
            S.paste(c, (n // 2 * cw, n % 2 * ch), c)
        S.save(os.path.join(out, "confronto.png"))
    with open(os.path.join(out, "esito.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    return {"frames": len(res), "ok": sum(r["ok"] for r in res), "results": res, "out": out}


def _blit(dst, src, x, y):
    H, W = dst.shape[:2]
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 > x0 and y1 > y0:
        dst[y0:y1, x0:x1] = src[y0 - y:y1 - y, x0 - x:x1 - x]
