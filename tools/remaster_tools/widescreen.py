"""16:9 planning: geometry, scene classification, side extensions, decisions."""
import datetime as _dt
import json
import math
import os
import re
import shutil

import numpy as np
from PIL import Image, ImageFilter

from . import bands, comfy, imaging, rawframe

# names of interface screens, close-ups and inserts (file name or room name from bg/names.json)
UI_HINTS = re.compile(r"(menu|map|mappa|inv|intro|title|titolo|credits|crediti|logo|slide|option|"
                      r"dead|death|morte|game.?over|close.?up|primo.?piano|insert|inserto|^cu[-_]|"
                      r"overview)", re.I)
MIN_REAL_W = 64          # narrower backgrounds are dummy rooms (no real picture): never extended
SKY_LUM = 0.25           # a sky is bright: mean luminance of the top third above this
FLAT_COLORS = 3          # backgrounds with at most this many colours: content drawn by objects (UI)
OPEN_SCORE = 0.40        # above: open borders (sky/horizon); 0.15-0.40 uncertain, checked by eye
SCROLL_WIDE_RULE = "larghezza del fondale ≥ viewport (schermo + 2 × estensione per lato)"


def geometry(screen_w, screen_h, par=1.0, aspect=(16, 9)):
    """Viewport width in original pixels and the (symmetric) extension per side.

    par is the vertical stretch the remaster gives each pixel: 1.0 = square pixels (default:
    640x400 -> 36 px per side); another value ONLY if the game was conceived for a display
    that stretched its pixels (release date, target platform, devices of the time: see
    platforms.pixel_aspect), e.g. 1.2 for a 320x200 picture made for a 4:3 CRT.
    """
    target = screen_h * par * aspect[0] / aspect[1]
    side = max(0, int(math.ceil((target - screen_w) / 2 - 1e-9)))
    return {"screen": [screen_w, screen_h], "par": par, "viewport_w": screen_w + 2 * side,
            "extend_total": 2 * side, "left": side, "right": side}


def _load(path):
    if path.endswith(".raw"):
        return rawframe.read_raw(path).rgb()
    return Image.open(path).convert("RGB")


def edge_features(img: Image.Image, strip: int):
    """Per side: sky (smooth, BRIGHT and blue top third, darker or brighter monotonically
    towards the horizon), long verticals (walls), horizontal lines leaving the frame, texture."""
    f = imaging.to_f(img)
    lum = f @ np.array([0.299, 0.587, 0.114])
    h, w = lum.shape
    strip = max(4, min(strip, w // 4))
    gy, gx = np.gradient(lum)
    feats = {}
    for side, sl in (("left", slice(0, strip)), ("right", slice(w - strip, w))):
        L, GX, GY, F = lum[:, sl], gx[:, sl], gy[:, sl], f[:, sl]
        top = slice(0, max(1, h // 3))
        smooth = float((np.hypot(GX[top], GY[top]) < 0.02).mean())
        blue = float((F[top][..., 2] > F[top][..., 0] + 0.03).mean())
        top_lum = float(L[top].mean())
        rows = L[top].mean(axis=1)
        d = np.diff(rows)
        mono = float(max((d >= -0.004).mean(), (d <= 0.004).mean())) if len(d) else 1.0
        # dark tops (ceilings, night interiors) are not skies: weight by brightness
        bright = min(1.0, max(0.0, (top_lum - 0.15) / (SKY_LUM - 0.15 + 1e-9)))
        sky = smooth * (0.2 + 0.8 * blue) * bright * (0.5 + 0.5 * mono)
        col_vert = (np.abs(GX) > 0.08).mean(axis=0)
        vertical = float(col_vert.max())
        row_horiz = (np.abs(GY) > 0.08).mean(axis=1)
        horizontal = float((row_horiz > 0.6).mean())
        texture = float(np.hypot(GX, GY).mean())
        feats[side] = {"sky": round(sky, 3), "vertical": round(vertical, 3), "horizontal": round(horizontal, 3),
                       "texture": round(texture, 4), "top_lum": round(top_lum, 3), "blue": round(blue, 3),
                       "monotone": round(mono, 3)}
    return feats


def _open_score(feats):
    sc = 0.0
    for s in ("left", "right"):
        e = feats[s]
        sc += 1.2 * e["sky"] + 0.8 * e["horizontal"] - 1.5 * max(0.0, e["vertical"] - 0.35)
    return sc / 2


def _n_colors(img, limit=16):
    a = np.asarray(img.convert("RGB")).reshape(-1, 3)
    if len(a) > 20000:
        a = a[:: len(a) // 20000 + 1]
    return min(limit + 1, len(np.unique(a, axis=0)))


def classify_scene(img, screen_w, screen_h, geo, name="", room_name="", playfield_h=None):
    """(class, confidence, why, extra) for one background.

    Order: dummy rooms (narrower than MIN_REAL_W) → skip; interface hints in the file name or
    in the room name → ui-fixed; (almost) flat backgrounds → ui-fixed (the content is drawn by
    objects); width → scroll-wide / scroll-narrow (the missing sides are classified open or
    closed like a static scene); then the borders. A full-height picture in a game whose
    typical playfield is shorter (interface bar below) leans towards close-ups and inserts."""
    w, h = img.size
    extra = {}
    if w < MIN_REAL_W:
        return "skip", 0.9, f"fondale largo {w}px < {MIN_REAL_W}: stanza fittizia, non si estende", extra
    if w >= geo["viewport_w"]:   # a wide map that scrolls is still a scrolling scene
        return "scroll-wide", 0.95, f"fondale largo {w}px ≥ viewport {geo['viewport_w']}px", extra
    for label, n in (("nome del file", name), ("nome della stanza", room_name)):
        if n and UI_HINTS.search(n):
            return "ui-fixed", 0.6, f"{label} da schermata di interfaccia/primo piano ({n})", extra
    ncol = _n_colors(img)
    if ncol <= FLAT_COLORS:
        return "ui-fixed", 0.7, f"fondale quasi a tinta unita ({ncol} colori): il contenuto è disegnato dagli oggetti", extra
    score = _open_score(edge_features(img, max(8, geo["left"])))
    if w > screen_w:
        sides = "open" if score > 0.3 else "closed"
        extra["sides"] = sides
        return ("scroll-narrow", 0.7, f"fondale {w}px tra schermo {screen_w} e viewport {geo['viewport_w']}; "
                f"lati {'aperti: da estendere' if sides == 'open' else 'chiusi: pareti da continuare'} "
                f"(punteggio {score:.2f})", extra)
    full_insert = bool(playfield_h and playfield_h < screen_h and h >= screen_h)
    if full_insert:
        extra["full_height"] = True
    if score > OPEN_SCORE:
        conf = min(0.9, 0.5 + score / 2) - (0.2 if full_insert else 0)
        return "open-static", conf, f"bordi aperti (cielo/orizzonte), punteggio {score:.2f}", extra
    if score < 0.15:
        why, conf = f"bordi chiusi (pareti/verticali), punteggio {score:.2f}", min(0.9, 0.6 + (0.15 - score))
    else:
        why, conf = f"incerto (punteggio {score:.2f}): verificare a vista", 0.4
    if full_insert:
        why += (f"; a tutto schermo mentre l'area di gioco tipica è alta {playfield_h}px: "
                "forse un primo piano o un inserto (ui-fixed)")
        conf = min(conf, 0.4)
    return "closed-static", conf, why, extra


def _load_names(src_dir, names):
    """bg/names.json: {scene: room name} (from the game's index), optional."""
    path = names or os.path.join(src_dir, "names.json")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return {str(k): str(v) for k, v in json.load(f).items()}
    return {}


CLASSES = ("scroll-wide", "scroll-narrow", "closed-static", "open-static", "ui-fixed", "skip")


def parse_aspect(text):
    """"20:9" -> (20, 9)."""
    try:
        w, h = (int(v) for v in str(text).split(":"))
    except ValueError:
        raise ValueError(f"formato «{text}»: atteso L:A, per esempio 20:9") from None
    if h <= 0 or not 4 / 3 <= w / h <= 21 / 9:
        raise ValueError(f"formato «{text}»: tra 4:3 e 21:9")
    return w, h


def cut_sprites(draws_path, sprites_dir, screen_w, side, min_run=4, scene_w=None):
    """Sprites that were fine in 4:3 and give themselves away in the bands. draws: TSV `scene sprite x y` written by
    the test driver while it visits every room (command `drawlog`), sprites: PNG with alpha.
      cut     the drawing ends on the edge of its frame, and that edge now shows in the band
      parked  the sprite was waiting out of the screen, and now is in sight
    scene_w: JSON {scene: width} for the rooms wider than the screen."""
    widths, seen = scene_w or {}, {}
    cache = {}
    with open(draws_path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip() or line.startswith("#"):
                continue
            c = line.rstrip("\n").split("\t")
            if len(c) != 4:
                raise ValueError(f"{draws_path}:{n}: attese 4 colonne (scene sprite x y)")
            seen[(c[0], c[1], int(c[2]), int(c[3]))] = None
    found = {}
    for scene, name, x, _y in seen:
        if name not in cache:
            p = os.path.join(sprites_dir, name if name.lower().endswith(".png") else name + ".png")
            cache[name] = np.asarray(Image.open(p).convert("RGBA"))[..., 3] > 0
        op = cache[name]
        w, W = op.shape[1], widths.get(scene, screen_w)
        cols = np.nonzero(op.any(0))[0]
        if not len(cols):
            continue
        for border, edge, px, hidden, visible in (
                ("left", 0, x, x + cols[-1] < 0, x + cols[-1] >= -side),
                ("right", w - 1, x + w - 1, x + cols[0] >= W, x + cols[0] < W + side)):
            in_band = -side < px <= 0 if border == "left" else W - 1 <= px < W + side - 1
            if hidden:
                kind = "parked" if visible else None
            else:
                kind = "cut" if in_band and int(op[:, edge].sum()) >= min_run else None
            if kind:
                e = found.setdefault((scene, name, border, kind), {"scene": scene, "sprite": name, "side": border,
                                                                   "kind": kind, "positions": 0, "missing_px": 0})
                e["positions"] += 1
                if kind == "cut":           # how far the drawing must be completed for this band
                    e["missing_px"] = max(e["missing_px"], (px + side) if border == "left" else (W + side - 1 - px))
    rows = sorted(found.values(), key=lambda e: (e["kind"], e["scene"], e["sprite"]))
    return {"ok": not rows, "draws": len(seen), "found": rows}


def classify(src_dir, screen_w, screen_h, par=1.0, out_path=None, names=None, playfield_h=None, aspect=(16, 9)):
    """Classify every background of `src_dir` (.raw or images). `names`: JSON {scene: room name}
    (default `<src_dir>/names.json`). `playfield_h`: height of the play area when an interface bar
    sits below it (default: the most common background height, when lower than the screen)."""
    geo = geometry(screen_w, screen_h, par, aspect)
    room_names = _load_names(src_dir, names)
    items = []
    for name in sorted(os.listdir(src_dir)):
        p = os.path.join(src_dir, name)
        if not os.path.isfile(p) or not name.lower().endswith((".raw", ".png", ".bmp", ".gif", ".jpg")):
            continue
        scene = os.path.splitext(name)[0]
        if name.lower().endswith(".png") and os.path.exists(os.path.join(src_dir, scene + ".raw")):
            continue
        items.append((scene, p, _load(p)))
    if playfield_h is None:
        hs = [im.size[1] for _, _, im in items if im.size[0] >= MIN_REAL_W]
        if hs:
            common = max(set(hs), key=hs.count)
            playfield_h = common if common < screen_h else None
    scenes = []
    for scene, p, img in items:
        cls, conf, why, extra = classify_scene(img, screen_w, screen_h, geo, scene,
                                               room_names.get(scene, ""), playfield_h)
        s = {"scene": scene, "source": p, "size": list(img.size), "class": cls,
             "confidence": round(conf, 2), "why": why, "verified": False}
        if room_names.get(scene):
            s["room_name"] = room_names[scene]
        s.update(extra)
        scenes.append(s)
    counts = {c: sum(1 for s in scenes if s["class"] == c) for c in CLASSES}
    counts["scroll-narrow-open"] = sum(1 for s in scenes if s["class"] == "scroll-narrow" and s.get("sides") != "closed")
    bar = None
    if playfield_h and playfield_h < screen_h:
        bar = {"playfield_h": playfield_h, "bar_h": screen_h - playfield_h, "option": None,
               "options": dict(UI_BAR_OPTIONS),
               "note": "area di gioco più bassa dello schermo: in 16:9 la barra fissa resta 4:3 con bande nere; "
                       "proponi A/B/C con mockup e verifica di fattibilità (skill widescreen, «Barre fisse in 16:9»)"}
    plan = {"geometry": geo, "scroll_wide_rule": SCROLL_WIDE_RULE, "ui_bar": bar, "scenes": scenes,
            "counts": counts}
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(plan, f, indent=2, ensure_ascii=False)
    return plan


UI_BAR_OPTIONS = (
    ("A", "riempitivo: barra invariata, pannelli decorativi laterali nello stile della barra o del tema"),
    ("B", "barra allargata: pannello a tutta larghezza, verbi ridistribuiti, inventario con più slot visibili"),
    ("C", "B + icone dei verbi nello stile del gioco (dalla grafica del gioco o generate con preventivo)"),
    ("none", "nessun intervento: bande neutre accanto alla barra"),
)
UI_BAR_CHOICES = tuple(k for k, _ in UI_BAR_OPTIONS)


def _frames(paths):
    arrs = [np.asarray(_load(p), dtype=np.int16) for p in paths]
    sizes = {a.shape for a in arrs}
    if len(sizes) != 1:
        raise ValueError(f"le catture devono avere la stessa misura: {sorted(sizes)}")
    return np.stack(arrs)


def fixed_rows(paths, tol=8, share=0.97):
    """Rows of the screen that stay the same in captures (4:3) of DIFFERENT rooms: the interface
    (verbs, inventory, status panel, frame). Returns the fixed band at the bottom and at the top;
    `playfield_h` is what is left to the scene. Needs at least 3 rooms (with 2 a dark corner
    common to both would look fixed)."""
    if len(paths) < 3:
        raise ValueError("servono catture di almeno 3 stanze diverse")
    st = _frames(paths)
    med = np.median(st, axis=0)
    same = (np.abs(st - med).max(axis=3) <= tol).all(axis=0)      # (h, w): pixel identical everywhere
    fixed = same.mean(axis=1) >= share
    h = fixed.shape[0]
    bottom = 0
    while bottom < h and fixed[h - 1 - bottom]:
        bottom += 1
    top = 0
    while top < h - bottom and fixed[top]:
        top += 1
    return {"frames": len(paths), "size": [st.shape[2], h], "bottom": bottom, "top": top,
            "playfield_h": h - bottom - top, "bar": bool(bottom or top),
            "fixed_share": round(float(fixed.mean()), 3)}


def bar_check(paths, screen_w, screen_h, playfield_h, par=1.0, dark=0.06, share=0.9):
    """Captures of the game ALREADY in 16:9: is the fixed bar left 4:3 with black bands beside it?
    The picture of the game (4:3 centre) is screen_w x screen_h*par scaled to the capture height;
    the side columns of the bar rows are checked for near-black pixels (luminance < `dark`).
    `bar_unfilled`: the bar needs one of the options A/B/C (the scene above may be filled already)."""
    out = []
    for p in paths:
        f = imaging.to_f(_load(p))
        lum = f @ np.array([0.299, 0.587, 0.114])
        H, W = lum.shape
        cw = int(round(screen_w * H / (screen_h * par)))
        side = (W - cw) // 2
        y0 = int(round(playfield_h * H / screen_h))
        r = {"file": p, "side_px": max(0, side)}
        if side < 2 or y0 >= H:
            r.update(unfilled=False, why="cattura senza margini laterali o senza barra")
            out.append(r)
            continue
        def black(rows, cols):
            return round(float((lum[rows, cols] < dark).mean()), 3)
        bar_l, bar_r = black(slice(y0, H), slice(0, side)), black(slice(y0, H), slice(W - side, W))
        scene = black(slice(0, y0), np.r_[0:side, W - side:W])
        r.update(bar_black_left=bar_l, bar_black_right=bar_r, scene_black=scene,
                 unfilled=bar_l >= share and bar_r >= share)
        r["why"] = ("barra fissa non riempita: bande nere accanto alla barra" if r["unfilled"]
                    else "barra già riempita ai lati")
        out.append(r)
    n = sum(1 for r in out if r["unfilled"])
    return {"captures": out, "unfilled": n, "bar_unfilled": n > 0,
            "options": dict(UI_BAR_OPTIONS) if n else None}


CLOSED_MODES = ("extend", "black", "borders")   # closed interiors: real bands (default), black, decorated borders


def inventable(scene, closed="extend"):
    """True when the scene needs generated bands: open-static, scroll-narrow with open sides, and, with
    closed="extend" (default: walls, floor and ceiling continued with the local techniques), closed
    interiors too. Black bands only when the user prefers them or generation fails."""
    if scene["class"] == "open-static" or (scene["class"] == "scroll-narrow" and scene.get("sides") != "closed"):
        return True
    return closed == "extend" and scene["class"] in ("closed-static", "scroll-narrow")


def count_inventable(plan):
    """Scenes for the paid estimate: open sides only (closed interiors are continued locally)."""
    return sum(1 for s in plan["scenes"] if inventable(s, "black"))


def border_variant(img: Image.Image, left: int, right: int, darken=0.45):
    """Pillarbox in keeping with the picture: blurred, darkened stretch of the edges."""
    w, h = img.size
    out = Image.new("RGB", (w + left + right, h))
    if left:
        l = img.crop((0, 0, max(1, w // 6), h)).resize((left, h)).filter(ImageFilter.GaussianBlur(max(2, left // 6)))
        out.paste(Image.eval(l, lambda v: int(v * darken)), (0, 0))
    if right:
        r = img.crop((w - max(1, w // 6), 0, w, h)).resize((right, h)).filter(ImageFilter.GaussianBlur(max(2, right // 6)))
        out.paste(Image.eval(r, lambda v: int(v * darken)), (left + w, 0))
    out.paste(img, (left, 0))
    return out


def load_lama(path):
    """LaMa inpainting model (TorchScript big-lama.pt, e.g. from simple-lama-inpainting releases)."""
    import torch  # optional dependency
    model = torch.jit.load(path, map_location="cpu").eval()

    def fill(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        ph, pw = (8 - h % 8) % 8, (8 - w % 8) % 8
        im = np.pad(img, ((0, ph), (0, pw), (0, 0)), mode="reflect")
        m = np.pad(mask, ((0, ph), (0, pw)), mode="constant", constant_values=1)
        t = torch.from_numpy(im).permute(2, 0, 1)[None].float() / 255
        tm = torch.from_numpy(m)[None, None].float()
        with torch.inference_mode():
            out = model(t, tm)[0].permute(1, 2, 0).clamp(0, 1).numpy()
        return (out[:h, :w] * 255 + 0.5).astype(np.uint8)
    return fill


def blank_borders(src: np.ndarray, limit=20):
    """Black/blank columns at the borders of the original (repainted with the bands)."""
    lum = src.astype(np.float32).mean(2)

    def count(cols):
        n = 0
        for c in cols:
            if lum[:, c].mean() < 18 and lum[:, c].std() < 12:
                n += 1
            else:
                break
        return min(n, limit)
    w = src.shape[1]
    return count(range(w)), count(range(w - 1, -1, -1))


def extend_inpaint(orig: Image.Image, hd: Image.Image, left: int, right: int, scale: int, fill,
                   upscale=None, context=24, ramp=8, refine=None):
    """16:9 bands painted at the ORIGINAL resolution by an inpainting
    model (LaMa works best at the scale the art was drawn), then upscaled with the same
    upscaler as the HD background, with `context` original pixels and a `ramp` blend into
    the HD centre. Black border columns of the original are repainted too. Sharp, not blurred.
    `upscale(img, k)` defaults to scalers.upscale_rgb (model from REMASTER_MODEL_BG).
    `fill(img, mask)` paints the bands (LaMa, a recipe, or the optional paid outpainting);
    `refine(wide, band_mask, (x0, x1))` reworks them at 1x before upscaling (image quilting).
    left/right are in original pixels; the result is (w + left + right) * scale wide."""
    from . import scalers
    up = upscale or (lambda im, k: scalers.upscale_rgb(im, k))
    src = np.asarray(orig.convert("RGB"))
    h, w = src.shape[:2]
    S = scale
    hd_a = np.asarray(hd.convert("RGB"), np.float32)
    if hd_a.shape[1] != w * S or hd_a.shape[0] != h * S:
        raise ValueError("HD background must be the original size times the scale")
    bl, br = blank_borders(src)
    W = w + left + right
    wide = np.zeros((h, W, 3), np.uint8)
    wide[:, left:left + w] = src
    mask = np.zeros((h, W), np.float32)
    mask[:, :left + bl] = 1
    mask[:, left + w - br:] = 1
    wide = np.array(fill(wide, mask), np.uint8)
    wide[:, left + bl:left + w - br] = src[:, bl:w - br]
    if refine is not None:
        wide = np.array(refine(wide, mask > 0, (left + bl, left + w - br)), np.uint8)
        wide[:, left + bl:left + w - br] = src[:, bl:w - br]
    out = np.zeros((h * S, W * S, 3), np.float32)
    out[:, left * S:(left + w) * S] = hd_a
    for is_left, n in ((True, left), (False, right)):
        if n <= 0 and not (bl if is_left else br):
            continue
        x0, x1 = (0, left + bl + context) if is_left else (left + w - br - context, W)
        x0, x1 = max(0, x0), min(W, x1)
        strip = Image.fromarray(wide[:, x0:x1])
        big = np.asarray(up(strip, S).convert("RGB").resize(((x1 - x0) * S, h * S), Image.LANCZOS), np.float32)
        cols = np.arange((x1 - x0) * S)
        r = S * ramp
        if is_left:
            wgt = np.clip(1 - (cols - (left + bl - x0) * S) / r, 0, 1)
        else:
            wgt = np.clip(1 - ((left + w - br - x0) * S - cols) / r, 0, 1)
        dst = out[:, x0 * S:x1 * S]
        out[:, x0 * S:x1 * S] = big * wgt[None, :, None] + dst * (1 - wgt[None, :, None])
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGB")


def extend(hd_img: Image.Image, left: int, right: int, recipe=None, seeds=(11, 22, 33)):
    """Outpainted variants (ComfyUI) at HD scale; the original area is pasted back untouched."""
    variants = []
    if recipe and comfy.available():
        for s in seeds:
            out = comfy.outpaint(hd_img, left, right, recipe, s)
            out = out.resize((hd_img.width + left + right, hd_img.height), Image.LANCZOS)
            out.paste(hd_img, (left, 0))
            variants.append(("ai", s, out))
    variants.append(("borders", None, border_variant(hd_img, left, right)))
    return variants


def _recipe_fill(kind, **kw):
    """Local recipe as a `fill`: LaMa-free continuation for fog/sky (rows) or shifted texture."""
    def fill(img, mask):
        m = mask > 0
        cols = np.where(~m.all(0))[0]
        box = (int(cols.min()), int(cols.max()) + 1)
        if kind == "rows":
            return bands.recipe_rows(img, m, box, **kw)
        if kind == "shift":
            return bands.recipe_shift(img, m, box, **kw)
        if kind == "vanish":
            return bands.recipe_vanish(img, m, box, **kw)
        raise ValueError(f"ricetta sconosciuta {kind}")
    return fill


def check_variant(img, left_px, right_px):
    """Automatic checks stored next to every variant (a filter, the eye decides)."""
    return {"band_check": bands.band_check(img, left_px, right_px),
            "sharpness": bands.sharpness_index(img, left_px, right_px)}


def make_extensions(plan_path, hd_dir, out_dir, scale, recipe=None, seeds=(11, 22, 33), lama=None,
                    quilting=True, sharpen=True, paid_fill=None, recipes=None, only=None, model=None,
                    closed_static=None):
    """Variants per scene, with the local methods of the reference project first:
      v-lama     LaMa at 1x + upscaler                     (if `lama`)
      v-quilt    LaMa + image quilting from the original   (if `lama` and quilting)
      v-<recipe> local recipe for the scene (recipes={scene: {"kind": "rows"|"shift"|"vanish", ...}})
      v-fal<n>   OPTIONAL paid masked outpainting           (only with `paid_fill`, already approved)
      ai         generative outpainting with ComfyUI        (if a recipe and ComfyUI)
      borders    pillarbox in keeping with the picture
    Every inventive variant gets band_check + sharpness index; blurred bands are sharpened.
    `model` is the upscaler of the bands: the same as the HD backgrounds (default REMASTER_MODEL_BG),
    so bands and centre share the same texture."""
    from . import scalers
    fill = load_lama(lama) if isinstance(lama, str) else lama
    up = (lambda im, k: scalers.upscale_rgb(im, k, model=model, kind="bg"))
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    geo = plan["geometry"]
    closed = closed_static or plan.get("closed_static") or "extend"
    if closed not in CLOSED_MODES:
        raise ValueError(f"closed_static «{closed}» non valido: {', '.join(CLOSED_MODES)}")
    os.makedirs(out_dir, exist_ok=True)
    recipes = recipes or {}
    for s in plan["scenes"]:
        if s["class"] not in ("open-static", "scroll-narrow", "closed-static"):
            continue
        if only and s["scene"] not in only:
            continue
        hd_path = None
        for ext in (".png", ".jpg"):
            if os.path.exists(os.path.join(hd_dir, s["scene"] + ext)):
                hd_path = os.path.join(hd_dir, s["scene"] + ext)
        img = Image.open(hd_path).convert("RGB") if hd_path else _load(s["source"]).resize(
            (s["size"][0] * scale, s["size"][1] * scale), Image.NEAREST)
        need = max(0, geo["viewport_w"] - s["size"][0])
        lw, rw = need // 2, need - need // 2
        left_px, right_px = lw * scale, rw * scale
        inventable = globals()["inventable"](s, closed)
        paid_ok = globals()["inventable"](s, "black")      # the paid quote covers open sides only
        use_recipe = recipe if inventable else None
        previous = [v for v in s.get("variants", []) if os.path.exists(os.path.join(out_dir, v["file"]))]
        s["variants"] = []
        orig = _load(s["source"]) if inventable else None

        def save(tag, im, kind, seed=None):
            info = None
            if sharpen and kind != "borders":
                im, amount, _idx = bands.unsharp_band(im, left_px, right_px)
                info = amount
            vname = f"{s['scene']}.{tag}.png"
            im.save(os.path.join(out_dir, vname))
            v = {"file": vname, "kind": kind, "seed": seed}
            if kind != "borders":
                v["checks"] = check_variant(im, left_px, right_px)
                v["unsharp"] = info
            s["variants"].append(v)
        if inventable and fill is not None:
            save("v-lama", extend_inpaint(orig, img, lw, rw, scale, fill, upscale=up), "inpaint")
            if quilting:
                save("v-quilt", extend_inpaint(orig, img, lw, rw, scale, fill, upscale=up,
                                               refine=lambda w_, m_, b_: bands.quilt(w_, m_, b_)), "quilt")
        if inventable and s["scene"] in recipes:
            r = dict(recipes[s["scene"]])
            kind = r.pop("kind")
            save(f"v-{kind}", extend_inpaint(orig, img, lw, rw, scale, _recipe_fill(kind, **r), upscale=up),
                 f"recipe-{kind}")
        if inventable and paid_ok and paid_fill is not None:
            k = 1  # every paid attempt kept under its own name: v-fal1, v-fal2
            while os.path.exists(os.path.join(out_dir, f"{s['scene']}.v-fal{k}.png")):
                k += 1
            save(f"v-fal{k}", extend_inpaint(orig, img, lw, rw, scale, paid_fill, upscale=up), "fal")
        n = 0
        for kind, seed, im in extend(img, left_px, right_px, use_recipe, seeds):
            if kind == "ai":
                n += 1
                save(f"v{n}", im, "ai", seed)
            else:
                save("borders", im, "borders")
        # variants made by earlier runs (e.g. local ones before a fal.ai run) stay in the gallery
        made = {v["file"] for v in s["variants"]}
        kept = [v for v in previous if v["file"] not in made]
        s["variants"] = [v for v in kept + s["variants"] if v["kind"] != "borders"] + \
            [v for v in s["variants"] + kept if v["kind"] == "borders"][:1]
        s["extend"] = {"left": lw, "right": rw}
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    return plan


def apply_decisions(plan_path, decisions_path, variants_dir, bg_out_dir):
    """decisions: {scene: "v-lama"|"v-quilt"|"v-rows"|"v-fal1"|"v1"|"borders"|"4:3"|"redo"}"""
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    with open(decisions_path, encoding="utf-8") as f:
        decisions = json.load(f)
    os.makedirs(bg_out_dir, exist_ok=True)
    today = _dt.date.today().isoformat()
    applied, redo = [], []
    for s in plan["scenes"]:
        choice = decisions.get(s["scene"])
        if not choice:
            continue
        if choice == "redo":
            redo.append(s["scene"])
            continue
        meta = {"class": s["class"], "approved": today, "choice": choice}
        if s["class"] == "scroll-wide":
            meta.update({"left": 0, "right": 0, "camera": "clamp"})
        elif choice == "4:3":
            meta.update({"left": 0, "right": 0, "camera": "center", "pillarbox": "black"})
        else:
            v = next((v for v in s.get("variants", []) if v["file"].endswith(f".{choice}.png")), None)
            if v is None:
                raise ValueError(f"{s['scene']}: variante {choice} inesistente")
            shutil.copyfile(os.path.join(variants_dir, v["file"]), os.path.join(bg_out_dir, s["scene"] + ".wide.png"))
            meta.update({**s["extend"], "camera": "center", "kind": v["kind"], "seed": v["seed"]})
        with open(os.path.join(bg_out_dir, s["scene"] + ".wide.json"), "w") as f:
            json.dump(meta, f)
        s["decision"] = choice
        applied.append(s["scene"])
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    return {"applied": applied, "redo": redo}
