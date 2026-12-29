"""What an upscaler has lost: eyes, dots on a cloth, rivets, small letters. The enlarged picture, brought back to the size of the
original, must still show them; where it does not, they are put back from the original with rounded pixels.

Dithering is not a detail: upscalers are right to smooth it. It is told apart because its dots are everywhere, many in a small space."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

LUM = np.array([.3, .59, .11], np.float32)
WINDOW, CROWD = 9, .20      # dithering: more than a fifth of the pixels around are dots like this one
FLIPS = .35                 # or more than a third that alternate with their neighbours
STANDS_OUT = 16             # luminance (0-255) over what surrounds it: below, the eye does not see it at game size
KEPT = .45                  # share of the original difference still there


def _down(u, h, w, k):
    a = u[..., 3:] / 255
    p = (u[..., :3] * a).reshape(h, k, w, k, 3).mean((1, 3))
    return p / np.maximum(a.reshape(h, k, w, k, 1).mean((1, 3)), 1e-3)


def _dots(c, inside, sign=None):
    med = np.stack([ndi.median_filter(c[..., i], 5) for i in range(3)], 2)
    diff = c - med
    d = (np.abs(diff) @ LUM > STANDS_OUT) & inside
    return d, diff


def lost(orig, big):
    """(mask of the lost pixels of the original, [(size, x, y)]). orig, big: RGBA arrays, big an exact multiple"""
    o, u = np.asarray(orig).astype(np.float32), np.asarray(big).astype(np.float32)
    h, w = o.shape[:2]
    k = u.shape[0] // h
    if u.shape[:2] != (h * k, w * k):
        raise ValueError(f"l'ingrandimento {u.shape[1]}x{u.shape[0]} non è un multiplo dell'originale {w}x{h}")
    solid = o[..., 3] > 127
    small = _down(u, h, w, k)
    c = np.where(solid[..., None], o[..., :3], small)
    d, diff = _dots(c, ndi.binary_erosion(solid, border_value=1))
    beside = np.stack([ndi.convolve(c[..., i], np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], np.float32) / 4) for i in range(3)], 2)
    flips = (np.abs(c - beside) @ LUM > STANDS_OUT) & solid            # a chequerboard is its own median: here every pixel differs from the four beside it
    crowd = (ndi.uniform_filter(d.astype(np.float32), WINDOW) > CROWD) | (ndi.uniform_filter(flips.astype(np.float32), WINDOW) > FLIPS)
    med = c - diff
    kept = ((small - med) * diff).sum(2) / np.maximum((diff ** 2).sum(2), 1)
    bad = d & ~crowd & (kept < KEPT)
    lab, n = ndi.label(d & ~crowd, np.ones((3, 3)))
    mask, found = np.zeros_like(d), []
    for i, box in enumerate(ndi.find_objects(lab), 1):
        m = lab[box] == i
        if (bad[box] & m).sum() * 2 >= m.sum():
            mask[box] |= m
            y, x = ndi.center_of_mass(m)
            found.append((int(m.sum()), round(x + box[1].start), round(y + box[0].start)))
    return mask, sorted(found, reverse=True)


GONE = .3                   # a pixel of the figure with less than this opacity left has disappeared


def gone(orig, big):
    """parts of the figure that are no longer there at all: thin rays, scratches, a string. Single pixels on the outline are rounding"""
    o, u = np.asarray(orig).astype(np.float32), np.asarray(big).astype(np.float32)
    h, w = o.shape[:2]
    k = u.shape[0] // h
    left = u[..., 3].reshape(h, k, w, k).mean((1, 3)) / 255
    m = (o[..., 3] > 127) & (left < GONE)
    lab, n = ndi.label(m, np.ones((3, 3)))
    size = np.bincount(lab.ravel())
    keep = size >= 2
    keep[0] = False
    return keep[lab]


def bring_back(orig, big):
    """big with the missing parts drawn again, with rounded pixels"""
    m = gone(orig, big)
    if not m.any():
        return big, 0
    o, u = np.asarray(orig.convert("RGBA")).astype(np.float32), np.asarray(big.convert("RGBA")).astype(np.float32)
    k = u.shape[0] // o.shape[0]
    solid = (o[..., 3] > 127) & ndi.binary_dilation(m, np.ones((3, 3)))            # joined to what is next to it
    a = ndi.gaussian_filter(np.repeat(np.repeat(solid.astype(np.float32), k, 0), k, 1), k * .4)
    a = ((a - .25) / .3).clip(0, 1)
    idx = ndi.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    col = _round(o[..., :3][idx[0], idx[1]], k)
    old = u[..., 3] / 255
    add = np.maximum(a - old, 0)
    tot = np.maximum(old + add, 1e-3)
    r = u.copy()
    r[..., :3] = (u[..., :3] * old[..., None] + col * add[..., None]) / tot[..., None]
    r[..., 3] = (old + add) * 255
    return Image.fromarray(r.round().clip(0, 255).astype(np.uint8)), int(m.sum())


CHANGED = 30                # luminance: how far a small area may drift from the original before its drawing is another one
ROUNDS = 6


def changed(orig, big):
    """how much the drawing itself has changed, pixel by pixel of the original (0-1): eyes turned into glasses, letters into signs.
    Dithering does not count: both are compared after the same light blur, which turns it into its average."""
    o, u = np.asarray(orig).astype(np.float32), np.asarray(big).astype(np.float32)
    h, w = o.shape[:2]
    solid = o[..., 3] > 127
    small = _down(u, h, w, u.shape[0] // h)
    d = np.where(solid[..., None], o[..., :3] - small, 0)
    d = np.stack([ndi.gaussian_filter(d[..., i], .7) for i in range(3)], 2)
    e = np.abs(d) @ LUM
    return ((e - CHANGED * .5) / (CHANGED * .5)).clip(0, 1) * solid


def redraw(orig, big):
    """where the drawing has changed, pull it back until, seen at the original size, it is the original again.
    The clean lines of the enlarged picture stay: only the difference is added, with no hard pixel edges."""
    o, u = np.asarray(orig.convert("RGBA")).astype(np.float32), np.asarray(big.convert("RGBA")).astype(np.float32)
    h, w = o.shape[:2]
    k = u.shape[0] // h
    where = changed(o, u)
    if not where.any():
        return big, 0.0
    area = ndi.gaussian_filter(ndi.maximum_filter(where, 3), .8)[..., None]
    solid = o[..., 3:] > 127
    r = u.copy()
    for _ in range(ROUNDS):
        d = np.where(solid, o[..., :3] - _down(r, h, w, k), 0) * area
        r[..., :3] = (r[..., :3] + np.stack([ndi.zoom(d[..., i], k, order=1, grid_mode=True, mode="nearest") for i in range(3)], 2)).clip(0, 255)
    return Image.fromarray(r.round().astype(np.uint8)), float((where > .5).sum() / max(solid.sum(), 1))


def _round(o, k):
    """pixels enlarged with rounded corners: nearest, then each output pixel takes the colour most seen around it"""
    z = np.repeat(np.repeat(o, k, 0), k, 1)
    return np.stack([ndi.gaussian_filter(z[..., i], k * .33) for i in range(z.shape[2])], 2)


def restore(orig, big):
    """big with the lost details back; what was not lost is not touched"""
    o, u = np.asarray(orig.convert("RGBA")).astype(np.float32), np.asarray(big.convert("RGBA")).astype(np.float32)
    mask, found = lost(o, u)
    if not found:
        return big, found
    k = u.shape[0] // o.shape[0]
    m = ndi.gaussian_filter(np.repeat(np.repeat(mask.astype(np.float32), k, 0), k, 1), k * .38)
    m = ((m - .22) / .4).clip(0, 1)[..., None]
    near = ndi.binary_dilation(mask, np.ones((3, 3)))
    src = o[..., :3].copy()                             # colours do not bleed in from what is not a detail
    idx = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    spread = np.where((near & ~mask)[..., None], src[idx[0], idx[1]], src)
    r = u.copy()
    r[..., :3] = u[..., :3] * (1 - m) + _round(spread, k) * m
    return Image.fromarray(r.round().clip(0, 255).astype(np.uint8)), found


REDRAW_SHARE = .10          # above this share of the figure changed by the upscaler, the repair gives back colours, not a drawing


def repair(items, sheet=None, worst=20):
    """items: [(name, original image, enlarged path, output path or None)] -> report; without an output path it only looks.
    The lost dots go back first, then the drawing is pulled towards the original; what had become another drawing is listed in
    `to_redraw`, because no retouch gives back a face that has become a different one."""
    from pathlib import Path
    rows, tiles = [], []
    for name, orig, big, dst in items:
        orig, img = orig.convert("RGBA"), Image.open(big).convert("RGBA")
        fixed, missing = bring_back(orig, img)
        fixed, found = restore(orig, fixed)
        fixed, before = redraw(orig, fixed)
        solid = max(int((np.asarray(orig)[..., 3] > 127).sum()), 1)
        rows.append({"name": name, "lost": len(found), "lost_px": sum(f[0] for f in found), "gone_px": missing, "changed": round(before, 3)})
        if dst:
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
        if dst and (found or before or missing):
            fixed.save(dst)
        elif dst and Path(dst) != Path(big):
            img.save(dst)
        if sheet:
            tiles.append((before + (rows[-1]["lost_px"] + missing) / solid, orig, img, fixed))
            tiles = sorted(tiles, key=lambda t: -t[0])[:worst]
    if sheet and tiles:
        from .posecard import _strip
        ims = []
        for _, o, a, b in tiles:
            z = max(1, 300 // max(o.size))
            s = (o.width * z, o.height * z)
            t = Image.new("RGB", (s[0] * 3 + 8, s[1]), (90, 92, 96))
            for i, x in enumerate((o, a, b)):
                x = x.resize(s, Image.LANCZOS if i else Image.NEAREST)
                t.paste(x, (i * (s[0] + 4), 0), x)
            ims.append(t)
        _strip(ims).save(sheet)
    return {"looked_at": len(rows), "with_losses": sum(1 for r in rows if r["lost"] or r["changed"] or r["gone_px"]), "to_redraw": [r["name"] for r in rows if r["changed"] > REDRAW_SHARE], "rows": rows}


def run(originals, enlarged, dst=None, sheet=None, report=None):
    """originals: folder of .raw or .png; enlarged: folder with the same names in .png"""
    import json
    from pathlib import Path
    from . import rawframe
    items = []
    for p in sorted(Path(enlarged).glob("*.png")):
        raw, png = Path(originals) / (p.stem + ".raw"), Path(originals) / p.name
        if not raw.exists() and not png.exists():
            continue
        im = rawframe.read_raw(raw).rgba() if raw.exists() else Image.open(png)
        items.append((p.stem, im, p, Path(dst) / p.name if dst else None))
    if not items:
        raise ValueError("nessuna coppia: servono originali .raw o .png con lo stesso nome degli ingrandimenti")
    r = repair(items, sheet)
    if report:
        Path(report).write_text(json.dumps(r, ensure_ascii=False, indent=1))
    r["rows"] = sorted((x for x in r["rows"] if x["lost"] or x["changed"] or x["gone_px"]), key=lambda x: (-x["changed"], -x["lost_px"]))[:15]
    return r
