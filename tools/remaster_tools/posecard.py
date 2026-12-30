"""The card of a pose: what the original frame shows (hands, arms, head, mouth, feet, things held), read before drawing, put into the
request to the model, and checked on the drawing. Models change such details without saying it: a fist becomes a pointing finger,
hands on the hips hang down, an arm hidden behind the body appears.

card.json (private repository of the game):
{"figure": "who it is, always the same words", "scale": 3, "colors": {"pelle": "#d08050", ...},
  "identity": {"faces": [{"file": "talking-0.raw|png", "box": [x0, y0, x1, y1], "shows": "smiling, mouth open"}, ...],
              "close_ups": [{"file": "portrait.raw|png", "box": [x0, y0, x1, y1], "shows": "face, make-up, earrings"}, ...],
              "marks": ["small beauty mark under the left corner of the mouth", "red nails", ...],
              "materials": {"skin": ["#mid", "#light", "#shadow"], "hair": [...], "dress": [...]}},
 "poses": [{"id": "jump-1", "original": "x.raw|png", "drawing": "y.png", "view": "...", "arms": "...", "hands": "...", "head": "...",
            "mouth": "...", "legs": "...", "holds": "...", "hidden": "...", "look_at": {"mano": [x, y]}, "accept": "why a difference is wanted"}]}
`identity`: who the character is, read where the game shows it larger than in the sprite (portraits, close-ups, full-screen pictures,
menus). `faces`: the talking heads of the dialogues, every expression; usually the largest drawing of the face in the game. If the game
has none, `"no_faces": "where they were looked for"`. The card is the same for every pose; the first colour of a material is its middle tone.
Texts are in the language the model reads best; paths are relative to the card. `look_at`: points of the original to enlarge."""
import hashlib
import json
import os

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin
from scipy import ndimage as ndi

NEEDED = ("view", "arms", "hands", "head", "mouth", "legs", "holds", "hidden")
TITLE = {"view": "View", "arms": "Arms", "hands": "Hands", "head": "Head and gaze", "mouth": "Mouth", "legs": "Legs and feet", "holds": "Holding", "hidden": "Not visible, do not draw"}
# a lump of this many pixels of the original that sticks out, or is missing, beyond one pixel of tolerance is a finger, a foot, a lock of
# hair: measured on 37 approved frames 50-64 pixels tall (their largest lump) against the ones the author sent back
LUMP = 7
# near the points of `look_at` (hands, face) a pointing finger is only two or three pixels: there the bar is lower
FINE, REACH = 2, 6
GREY = (110, 112, 116)
FACES = "talking-heads"                                                    # mark in the sheets that carry the faces of the card


def load(path):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    c["_at"] = os.path.dirname(os.path.abspath(path))
    ids = [p.get("id") for p in c.get("poses", [])]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("servono pose con id diversi")
    return c


def save(path, card):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in card.items() if k != "_at"}, f, ensure_ascii=False, indent=1)
        f.write("\n")


def lacking(pose):
    return [k for k in NEEDED if not str(pose.get(k, "")).strip()]


def lacking_identity(card):
    who = card.get("identity") or {}
    return [k for k in ("close_ups", "marks", "materials") if not who.get(k)]


def lacking_faces(card):
    """the talking heads are the best face the game has: either they are in the card, or it says where they were looked for"""
    who = card.get("identity") or {}
    if not who.get("faces") and not str(who.get("no_faces", "")).strip():
        return ["faces"]
    return [f["file"] for f in who.get("faces", []) if not os.path.exists(os.path.join(card["_at"], f["file"]))]


def need_faces(card):
    if lacking_faces(card):
        raise ValueError(f"volti che parlano mancanti ({', '.join(lacking_faces(card))}): si cercano i ritratti dei dialoghi, tutte le espressioni, e si "
                         "mettono in identity.faces; se il gioco non ne ha, si scrive dove si è cercato in identity.no_faces")


def elements(card):
    """the drawings with more detail than the sprite: (f0, talking head), ... (c0, close-up), ..."""
    who = card.get("identity") or {}
    return [(f"{k[0]}{i}", e) for k in ("faces", "close_ups") for i, e in enumerate(who.get(k, []))]


def pictures(card, e):
    """original, part of it and redraw: a confirmation holds for these only"""
    return [_digest(os.path.join(card["_at"], e["file"])), e.get("box"), _digest(os.path.join(card["_at"], e["hd"]))]


def not_ready(card, e):
    if str(e.get("keep_original", "")).strip():
        return False
    if not e.get("hd") or not os.path.exists(os.path.join(card["_at"], e["hd"])):
        return True
    return (e.get("confirmed") or {}).get("pictures") != pictures(card, e)


def unfinished(card):
    return [i for i, e in elements(card) if not_ready(card, e)]


def need_details(card):
    """first round: the detailed elements; second round: the whole figures, which take them as reference"""
    need_faces(card)
    if unfinished(card):
        raise ValueError(f"elementi più dettagliati ancora da migliorare o confermare ({', '.join(unfinished(card))}): prima il giro su quelli "
                         "(gfx closeups job, gfx redraw, gfx closeups check, confirm), poi le figure intere; se uno va tenuto com'è: keep_original con il motivo")


def best(card, e):
    """the redraw of an element, or the original when that was the choice"""
    return e["file"] if str(e.get("keep_original", "")).strip() else e["hd"]


def _faces_id(card):
    h = hashlib.sha256()
    for f in card["identity"].get("faces", []):
        with open(os.path.join(card["_at"], best(card, f)), "rb") as g:
            h.update(g.read() + json.dumps(f.get("box")).encode())
    return h.hexdigest()


def shows_face(card, path):
    """is this reference a talking head of the card, already improved, or a sheet made from them?"""
    if os.path.realpath(path) in {os.path.realpath(os.path.join(card["_at"], best(card, f))) for f in card["identity"].get("faces", [])}:
        return True
    if path.endswith(".raw"):
        return False
    with Image.open(path) as im:
        return im.info.get(FACES) == _faces_id(card)


def _pose(card, pid):
    p = next((p for p in card["poses"] if p["id"] == pid), None)
    if p is None:
        raise ValueError(f"posa sconosciuta: {pid}")
    return p


def _open(card, rel):
    path = os.path.join(card["_at"], rel)
    if path.endswith(".raw"):
        from . import rawframe
        return rawframe.read_raw(path).rgba().convert("RGBA")
    return Image.open(path).convert("RGBA")


def prompt(card, pid, style="1990s comic style, clean ink outlines, painted shading. Plain grey background, no text."):
    """the request for the model. Without a complete card there is no request: what is not said is left to chance"""
    p = _pose(card, pid)
    if lacking(p):
        raise ValueError(f"{pid}: scheda incompleta ({', '.join(lacking(p))}): prima si guarda l'originale ingrandito (gfx pose-card read)")
    if lacking_identity(card):
        raise ValueError(f"scheda di identità incompleta ({', '.join(lacking_identity(card))}): prima si cercano ritratti, primi piani e schermate intere del personaggio")
    need_details(card)
    marks = "; ".join(card["identity"]["marks"])
    face = ("The large portraits decide the features: eyes, glasses, nose, hair, earrings. Expression and mouth are those of image 1. "
            if card["identity"].get("faces") else "")
    return (f"Redraw the figure of image 1 cleanly: {card['figure']}. Always present, where visible in this view: {marks}. "
            "Skin, hair, make-up and clothes keep exactly the colours of image 1. The other images show the same character: same face, clothes, proportions. "
            + face + " ".join(f"{TITLE[k]}: {str(p[k]).rstrip('.')}." for k in NEEDED)
            + " Keep exactly the same pose, silhouette, size and position of image 1; hands exactly as described. " + style)


def read(card, out, zoom=12, only=None):
    """originals enlarged with a ruler, to fill in the card by looking"""
    ims = []
    for p in card["poses"]:
        if only and p["id"] not in only:
            continue
        im = _open(card, p["original"])
        b = im.getbbox()
        big = Image.new("RGB", (im.width * zoom + 30, im.height * zoom + 34), GREY)
        z = im.resize((im.width * zoom, im.height * zoom), Image.NEAREST)
        big.paste(z, (30, 16), z)
        d = ImageDraw.Draw(big)
        for k in range(0, im.width, 8):
            d.text((30 + k * zoom, 2), str(k), fill="white")
        for k in range(0, im.height, 8):
            d.text((2, 16 + k * zoom), str(k), fill="white")
        d.text((30, big.height - 14), p["id"], fill=(255, 230, 120))
        ims.append(big.crop((max(0, b[0] * zoom - 10) if b[0] * zoom > 60 else 0, 0, min(big.width, 30 + b[2] * zoom + 30), big.height)))
    _strip(ims).save(out)
    return {"written": out, "to_fill": {p["id"]: lacking(p) for p in card["poses"] if lacking(p)}}


def _strip(ims, width=1900):
    x = y = h = 0
    at = []
    for i in ims:
        if x and x + i.width > width:
            x, y, h = 0, y + h + 6, 0
        at.append((x, y))
        x, h = x + i.width + 6, max(h, i.height)
    o = Image.new("RGB", (max(a[0] + i.width for a, i in zip(at, ims)), y + h), GREY)
    for a, i in zip(at, ims):
        o.paste(i, a)
    return o


def _fit(orig, new, scale):
    """the drawing at the size of the original, at the shift where the two figures agree best; the size may differ a little"""
    a = np.asarray(orig.getchannel("A")) > 127
    bo, bn = orig.getbbox(), new.getbbox()
    cut, best = new.crop(bn), None
    base = (bo[3] - bo[1]) / cut.height if not scale else 1 / scale
    for k in (.94, .97, 1., 1.03, 1.06) if not scale else (1.,):
        w, h = max(1, round(cut.width * base * k)), max(1, round(cut.height * base * k))
        s = cut.resize((w, h), Image.BOX)
        m = np.asarray(s.getchannel("A")) > 127
        P = max(w, h) + 4
        A, x0, y0 = np.pad(a, P), P + (bo[0] + bo[2] - w) // 2, P + bo[3] - h
        for dy in range(-3, 4):
            for dx in range(-6, 7):
                v = A[y0 + dy:y0 + dy + h, x0 + dx:x0 + dx + w]
                iou = (v & m).sum() / (a.sum() + m.sum() - (v & m).sum())
                if best is None or iou > best[0] + 1e-9:
                    best = (iou, s, x0 + dx - P, y0 + dy - P)
    return best


def _lumps(mask):
    lab, n = ndi.label(mask, np.ones((3, 3)))
    size = ndi.sum(mask, lab, range(1, n + 1))
    mid = ndi.center_of_mass(mask, lab, range(1, n + 1))
    return [(int(s), round(x), round(y)) for s, (y, x) in sorted(zip(size, mid), reverse=True)]


def identity(card, out, height=384):
    """the close-ups of the character side by side, enlarged: the reference that goes to the model with every pose where they are seen"""
    if lacking_identity(card):
        raise ValueError(f"scheda di identità incompleta: {', '.join(lacking_identity(card))}")
    need_details(card)
    return _sheet(card, card["identity"].get("faces", []) + card["identity"]["close_ups"], out, height)


def faces(card, out, ids=(), height=256):
    """only the talking heads (or those numbered in `ids`): small enough to go along with the approved drawing in every pose"""
    need_details(card)
    every = card["identity"].get("faces", [])
    if not every:
        raise ValueError("il gioco non ha volti che parlano per questo personaggio: si usa pose-card identity")
    return _sheet(card, [every[int(k)] for k in ids] if ids else every, out, height)


def _sheet(card, parts, out, height):
    ims = []
    for c in parts:
        im = _open(card, best(card, c))
        if c.get("box") and best(card, c) == c["file"]:
            im = im.crop(c["box"])
        flat = Image.new("RGB", im.size, GREY)
        flat.paste(im, (0, 0), im)
        ims.append(flat.resize((max(1, round(flat.width * height / flat.height)), height), Image.LANCZOS))
    o = Image.new("RGB", (-(-sum(i.width for i in ims) // 16) * 16, height), GREY)
    x = 0
    for i in ims:
        o.paste(i, (x, 0))
        x += i.width
    mark = PngImagePlugin.PngInfo()
    if card["identity"].get("faces"):
        mark.add_text(FACES, _faces_id(card))
    o.save(out, format="PNG", pnginfo=mark)
    return {"written": out, "shows": [c.get("shows", "") for c in parts]}


OFF = 16                    # distance in Lab from the middle tone of the original: beyond it a skin or a dress is another colour


def _lab(rgb):
    v = np.asarray(rgb, np.float32) / 255
    v = np.where(v > .04045, ((v + .055) / 1.055) ** 2.4, v / 12.92)
    xyz = v @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]], np.float32) / np.array([.9505, 1, 1.089], np.float32)
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def _materials(card, im):
    """which material each pixel belongs to (-1: ink lines, background, small things of another colour)"""
    mats = card["identity"]["materials"]
    names = list(mats)
    tones = [(i, [int(c.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)]) for i, n in enumerate(names) for c in mats[n]]
    first = {i: next(k for k, t in enumerate(tones) if t[0] == i) for i in range(len(names))}
    tones = [t for k, t in enumerate(tones) if max(t[1]) >= 48 or first[t[0]] == k]                # a shade as black as the ink is not a sign of the material
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    lab, ref = _lab(a[..., :3]), _lab(np.array([t for _, t in tones]))
    d = np.stack([np.linalg.norm((lab - r) * (.6, 1, 1), axis=-1) for r in ref], -1)         # light and shade count less than hue
    who = np.array([i for i, _ in tones])[d.argmin(-1)]
    ink = (lab[..., 0] < 14) & (np.hypot(lab[..., 1], lab[..., 2]) < 12) | (lab[..., 0] < 4)          # a dark red lock of hair is not ink
    who[(d.min(-1) > 38) | (a[..., 3] < 200) | ink] = -1
    return names, {n: np.array(tones[next(k for k, t in enumerate(tones) if t[0] == i)][1], np.float32) for i, n in enumerate(names)}, a, lab, who


def colours(card, im):
    """{material: distance of its usual colour from the original one}, for the materials that are in the picture"""
    names, mid, a, lab, who = _materials(card, im)
    res = {}
    for i, n in enumerate(names):
        m = who == i
        if m.sum() >= max(30, .004 * (who >= 0).sum()):
            res[n] = round(float(np.linalg.norm(np.median(lab[m], 0) - _lab(mid[n]))), 1)
    return res


def recolour(card, src, out, marks=()):
    """every material brought to the middle tone it has in the game; light, shade and ink lines stay as drawn.
    marks: [x, y, diameter, colour] in the pixels of the drawing"""
    if lacking_identity(card):
        raise ValueError(f"scheda di identità incompleta: {', '.join(lacking_identity(card))}")
    im = Image.open(src)
    names, mid, a, lab, who = _materials(card, im)
    before, lum = colours(card, im), np.array([.3, .59, .11], np.float32)
    add, weight = np.zeros_like(a[..., :3]), np.zeros(who.shape, np.float32)
    for i, n in enumerate(names):
        if n not in before:
            continue
        m = who == i
        p = np.median(a[m][:, :3], 0)
        g = ndi.gaussian_filter(ndi.median_filter(m.astype(np.float32), 5), 1)
        add += (g * np.clip(a[..., :3] @ lum / max(float(p @ lum), 1), 0, 1.15))[..., None] * (mid[n] - p)
        weight += g
    a[..., :3] += add / np.maximum(1, weight)[..., None]
    r = Image.fromarray(a.clip(0, 255).round().astype(np.uint8))
    for x, y, size, colour in marks:                        # points too small for the model: a mole, a stud, a scar
        c = [int(colour.lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)]
        yy, xx = np.mgrid[:r.height, :r.width]
        k = np.clip(size / 2 + .5 - np.hypot(xx - x, yy - y), 0, 1)[..., None]
        v = np.asarray(r).astype(np.float32)
        v[..., :3] = v[..., :3] * (1 - k) + np.array(c) * k
        r = Image.fromarray(v.round().astype(np.uint8))
    (r if im.mode == "RGBA" else r.convert("RGB")).save(out)
    return {"out": out, "distance_before": before, "distance_after": colours(card, r)}


def _digest(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:12]


def audit(card, out=None, lump=LUMP):
    """every drawing against its original: what sticks out, what is missing, and the enlarged details side by side for the eye.
    ok only when the cards are complete, no lump is left unexplained and somebody has confirmed this very drawing"""
    res, rows = {}, []
    for p in card["poses"]:
        r = {"lacking": lacking(p)}
        path = os.path.join(card["_at"], p["drawing"]) if p.get("drawing") else None
        if not path or not os.path.exists(path):
            res[p["id"]] = {**r, "drawing": None, "ok": False}
            continue
        o, n = _open(card, p["original"]), _open(card, p["drawing"])
        iou, s, x, y = _fit(o, n, p.get("scale", card.get("fixed_scale")))
        pad = 12
        big = Image.new("RGBA", (o.width + 2 * pad, o.height + 2 * pad))
        big.alpha_composite(o, (pad, pad))
        a = np.asarray(big.getchannel("A")) > 127
        m = np.zeros_like(a)
        sm = np.asarray(s.getchannel("A")) > 127
        for j, i in zip(*np.nonzero(sm)):
            if 0 <= y + pad + j < m.shape[0] and 0 <= x + pad + i < m.shape[1]:
                m[y + pad + j, x + pad + i] = True
        near = np.ones((3, 3))
        extra, less = m & ~ndi.binary_dilation(a, near), a & ~ndi.binary_dilation(m, near)
        marks = [(px, py) for px, py in (p.get("look_at") or {}).values()]

        def big_enough(k, i, j):
            return k >= lump or k >= FINE and any(max(abs(i - px), abs(j - py)) <= REACH for px, py in marks)
        sticks, miss = ([(k, i - pad, j - pad) for k, i, j in _lumps(v) if big_enough(k, i - pad, j - pad)] for v in (extra, less))
        r.update(agree=round(float(iou), 3), sticks_out=sticks, missing=miss, confirmed=(p.get("confirmed") or {}).get("drawing") == _digest(path))
        r["colours_off"] = {k: v for k, v in colours(card, n).items() if v > OFF} if not lacking_identity(card) else None
        r["ok"] = not r["lacking"] and r["colours_off"] == {} and r["confirmed"] and (not r["sticks_out"] and not r["missing"] or bool(p.get("accept")))
        res[p["id"]] = r
        if out:
            rows.append(_row(p, big, n, s, x + pad, y + pad, extra, less, r))
    if out and rows:
        _strip(rows).save(out)
    return {"ok": all(r["ok"] for r in res.values()), "written": out if rows else None, "poses": res}


def _row(p, big, new, s, x, y, extra, less, r, zoom=7):
    W, H = big.width * zoom, big.height * zoom
    a = Image.new("RGB", (W, H), GREY)
    z = big.resize((W, H), Image.NEAREST)
    a.paste(z, (0, 0), z)
    b = Image.new("RGB", (W, H), GREY)
    q = new.crop(new.getbbox()).resize((s.width * zoom, s.height * zoom), Image.LANCZOS)
    b.paste(q, (x * zoom, y * zoom), q)
    c = np.asarray(b).copy()
    for mask, col in ((extra, (255, 40, 40)), (less, (40, 120, 255))):
        k = np.kron(mask, np.ones((zoom, zoom))) > 0
        c[k] = c[k] * .35 + np.array(col) * .65
    ims, half = [a, b, Image.fromarray(c)], 9
    for name, (px, py) in (p.get("look_at") or {}).items():
        box = [(v + 12) * zoom for v in (px - half, py - half, px + half, py + half)]
        t = Image.new("RGB", (216, H), GREY)
        t.paste(a.crop(box).resize((210, 210), Image.NEAREST), (0, 14))
        t.paste(b.crop(box).resize((210, 210), Image.LANCZOS), (0, 230))
        ImageDraw.Draw(t).text((2, 1), name, fill="white")
        ims.append(t)
    o = _strip(ims, 10 ** 6)
    d = ImageDraw.Draw(o)
    d.text((4, 2), f"{p['id']}  accordo {r['agree']}  sporge {[k[0] for k in r['sticks_out']]}  manca {[k[0] for k in r['missing']]}", fill=(255, 230, 120))
    d.text((4, H - 14), f"hands: {p.get('hands', '?')}", fill=(255, 230, 120))
    return o


def confirm(path, ids, by):
    """who has looked at original and drawing side by side, detail by detail. It holds for this drawing only"""
    c = load(path)
    for pid in ids:
        p = _pose(c, pid)
        if lacking(p):
            raise ValueError(f"{pid}: prima si completa la scheda")
        p["confirmed"] = {"by": by, "drawing": _digest(os.path.join(c["_at"], p["drawing"]))}
    save(path, c)
    return {"confirmed": ids}


def command(action, path, ids=(), out=None, by=None, marks=()):
    """the steps from the command line: read the original, ask the model, check the drawing, say who has looked"""
    if action == "confirm":
        if not ids or not by:
            raise ValueError("confirm: servono le pose guardate e --by")
        return confirm(path, ids, by)
    card = load(path)
    if action in ("identity", "faces", "recolour") and not out:
        raise ValueError(f"{action}: serve --out")
    if action == "faces":
        return faces(card, out, ids)
    if action == "identity":
        return identity(card, out)
    if action == "recolour":
        if len(ids) != 1:
            raise ValueError("recolour: serve un disegno, --out per il risultato")
        return recolour(card, ids[0], out, [(float(x), float(y), float(d), c) for x, y, d, c in (m.split(",") for m in marks or ())])
    if ids:
        for i in ids:
            _pose(card, i)
        card["poses"] = [p for p in card["poses"] if p["id"] in ids]
    if action == "prompt":
        return {p["id"]: prompt(card, p["id"]) for p in card["poses"]}
    if action == "read":
        if not out:
            raise ValueError("read: serve --out, il foglio da guardare")
        return read(card, out)
    return audit(card, out)
