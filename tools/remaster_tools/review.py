"""Self-contained HTML review pages (images embedded as JPEG thumbnails)."""
import base64
import html
import io
import json
import os
import re
import shutil

from PIL import Image

from . import rawframe


def _thumb(path_or_img, width=960):
    img = path_or_img if isinstance(path_or_img, Image.Image) else (
        rawframe.read_raw(path_or_img).rgb() if str(path_or_img).endswith(".raw") else Image.open(path_or_img))
    img = img.convert("RGB")
    if img.width > width:
        img = img.resize((width, max(1, img.height * width // img.width)), Image.LANCZOS)
    elif img.width < width // 2:
        k = max(1, (width // 2) // img.width)
        img = img.resize((img.width * k, img.height * k), Image.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


CSS = """
:root{--bg:#f6f4ef;--card:#fff;--ink:#1d1b18;--mute:#6b665d;--line:#e2ddd3;--acc:#b2361f}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#15130f;--card:#1f1c17;--ink:#eee8dc;--mute:#a39b8c;--line:#353027;--acc:#e0644a}}
:root[data-theme=dark]{--bg:#15130f;--card:#1f1c17;--ink:#eee8dc;--mute:#a39b8c;--line:#353027;--acc:#e0644a}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,sans-serif}
header{padding:20px 16px;max-width:1200px;margin:auto}h1{font-size:22px;margin:0 0 6px}
p.sub{color:var(--mute);margin:0}main{max-width:1200px;margin:auto;padding:0 16px 96px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px;margin:14px 0}
.head{display:flex;flex-wrap:wrap;gap:8px;align-items:baseline;justify-content:space-between}
.tag{font-size:12px;padding:2px 8px;border-radius:99px;border:1px solid var(--line);color:var(--mute)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px;margin-top:10px}
figure{margin:0}figure img{width:100%;border-radius:6px;display:block;image-rendering:auto}
figcaption{font-size:13px;color:var(--mute);margin-top:4px}label{display:flex;gap:6px;align-items:center;cursor:pointer}
.why{color:var(--mute);font-size:13px}footer{position:fixed;bottom:0;left:0;right:0;background:var(--card);
border-top:1px solid var(--line);padding:10px 16px;display:flex;gap:10px;justify-content:center;align-items:center}
button{background:var(--acc);color:#fff;border:0;border-radius:8px;padding:9px 16px;font-size:15px;cursor:pointer}
#count{color:var(--mute)}
"""

JS = """
const KEY='rs-review-'+document.title;function load(){try{return JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){return{}}}
function save(d){try{localStorage.setItem(KEY,JSON.stringify(d))}catch(e){}}
const d=load();document.querySelectorAll('input[type=radio]').forEach(r=>{if(d[r.name]===r.value)r.checked=true;
r.addEventListener('change',()=>{const x=load();x[r.name]=r.value;save(x);count()})});
function collect(){const o={};document.querySelectorAll('input[type=radio]:checked').forEach(r=>o[r.name]=r.value);return o}
function count(){const n=Object.keys(collect()).length,t=document.querySelectorAll('.card').length;document.getElementById('count').textContent=n+' / '+t+' scene decise'}
document.getElementById('export').onclick=()=>{const b=new Blob([JSON.stringify(collect(),null,2)],{type:'application/json'});
const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='decisions.json';a.click()};
document.getElementById('copy').onclick=()=>{navigator.clipboard&&navigator.clipboard.writeText(JSON.stringify(collect(),null,2))};count();
"""


def widescreen_gallery(plan_path, variants_dir, out_path, title="Revisione 16:9"):
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    cards = []
    for s in plan["scenes"]:
        if not s.get("variants") and s["class"] != "scroll-wide":
            continue
        num = len(cards) + 1   # numbered sheets: the user can answer "scarta 4, 17, 23"
        sc = html.escape(s["scene"])
        figs = [f'<figure><img alt="originale {sc}" src="{_thumb(s["source"])}"><figcaption>Originale</figcaption></figure>']
        opts = []
        for v in s.get("variants", []):
            val = v["file"].rsplit(".", 2)[-2]
            label = {"borders": "Bordi (4:3 decorato)", "inpaint": "LaMa a 1x + upscaler",
                     "quilt": "LaMa + quilting dall'originale", "fal": "Outpainting fal.ai (a pagamento)"}.get(
                v["kind"], f"Ricetta {v['kind'][7:]}" if v["kind"].startswith("recipe-")
                else f"Generativa {val.upper()} (seed {v['seed']})")
            ck = v.get("checks")
            if ck:
                sh = [x for x in (ck.get("sharpness") or {}).values() if x is not None]
                note = ("filtro ok" if ck["band_check"].get("ok") else "filtro: da guardare") + \
                    (f" · nitidezza {min(sh):.2f}" if sh else "")
                label += f" — {note}"
            figs.append(f'<figure><img alt="{label}" src="{_thumb(os.path.join(variants_dir, v["file"]))}">'
                        f'<figcaption><label><input type="radio" name="{sc}" value="{val}"> {label}</label></figcaption></figure>')
        if s["class"] == "scroll-wide":
            opts.append(f'<label><input type="radio" name="{sc}" value="auto" checked> Allargamento automatico (scorrimento)</label>')
        opts.append(f'<label><input type="radio" name="{sc}" value="4:3"> Lascia 4:3 con bande nere</label>')
        opts.append(f'<label><input type="radio" name="{sc}" value="redo"> Da rifare</label>')
        cards.append(f'<section class="card" id="s{num}"><div class="head"><strong>{num}. {sc}</strong>'
                     f'<span class="tag">{html.escape(s["class"])} · {s.get("confidence", "")}</span></div>'
                     f'<div class="why">{html.escape(s.get("why", ""))}</div><div class="grid">{"".join(figs)}</div>'
                     f'<div style="display:flex;gap:16px;flex-wrap:wrap;margin-top:8px">{"".join(opts)}</div></section>')
    page = f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><header><h1>{html.escape(title)}</h1>
<p class="sub">Scegli per ogni scena. Le parti estese sono inventate: entrano nel remaster solo se le approvi.
I pixel originali non sono mai modificati.</p></header><main>{''.join(cards)}</main>
<footer><span id="count"></span><button id="copy" type="button">Copia scelte</button><button id="export" type="button">Esporta decisions.json</button></footer>
<script>{JS}</script></body></html>"""
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return {"scenes": len(cards), "path": out_path}


def compare_gallery(pairs, out_path, title="Originale vs HD"):
    """pairs: list of (label, original_path, hd_path)."""
    cards = []
    for label, a, b in pairs:
        cards.append(f'<section class="card"><strong>{html.escape(label)}</strong><div class="grid">'
                     f'<figure><img alt="originale" src="{_thumb(a)}"><figcaption>Originale</figcaption></figure>'
                     f'<figure><img alt="HD" src="{_thumb(b)}"><figcaption>Rimasterizzato</figcaption></figure></div>'
                     f'<div style="display:flex;gap:16px;margin-top:8px"><label><input type="radio" name="{html.escape(label)}" value="ok"> Approvato</label>'
                     f'<label><input type="radio" name="{html.escape(label)}" value="redo"> Da rifare</label></div></section>')
    page = f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body><header><h1>{html.escape(title)}</h1>
<p class="sub">Approva o rimanda indietro ogni asset.</p></header><main>{''.join(cards)}</main>
<footer><span id="count"></span><button id="copy" type="button">Copia scelte</button><button id="export" type="button">Esporta decisions.json</button></footer>
<script>{JS}</script></body></html>"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return {"items": len(cards), "path": out_path}


# ------------------------------------------------------------------ visual regression
def diff_dirs(before_dir, after_dir, out_path, threshold=0.002, level=12):
    """Screenshots with the same name in two runs (e.g. sweep of every room before and after a
    change): share of pixels changed by more than `level`; the changed ones go in a page with
    before / after / heat map, so a regression is seen at once."""
    import numpy as np
    from PIL import Image
    def shots(d):
        return {n for n in os.listdir(d) if n.lower().endswith((".png", ".jpg", ".bmp"))}
    sb, sa = shots(before_dir), shots(after_dir)
    names = sorted(sb & sa)
    rows, cards = [], []
    for n in names:
        a = Image.open(os.path.join(before_dir, n)).convert("RGB")
        b = Image.open(os.path.join(after_dir, n)).convert("RGB")
        row = {"file": n}
        if a.size != b.size:
            row["note"] = f"dimensioni diverse {a.size} → {b.size}"
            b = b.resize(a.size)
        d = np.abs(np.asarray(a, np.int16) - np.asarray(b, np.int16)).max(-1)
        share = 1.0 if "note" in row else float((d > level).mean())
        row["changed"] = round(share, 4)
        rows.append(row)
        if share > threshold:
            heat = np.zeros(d.shape + (3,), np.uint8)
            heat[..., 0] = np.clip(d * 3, 0, 255)
            mix = (np.asarray(b, np.float32) * 0.35 + heat * 0.65).astype(np.uint8)
            figs = "".join(f'<figure><img alt="{lab} {html.escape(n)}" src="{_thumb(im)}"><figcaption>{lab}</figcaption></figure>'
                           for lab, im in (("Prima", a), ("Dopo", b), ("Differenze", Image.fromarray(mix))))
            cards.append(f'<section class="card"><div class="head"><strong>{len(cards) + 1}. {html.escape(n)}</strong>'
                         f'<span class="tag">{share:.1%} cambiato</span></div><div class="grid">{figs}</div></section>')
    only_before = sorted(sb - sa)
    only_after = sorted(sa - sb)
    page = (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>Differenze</title><style>{CSS}</style></head><body>'
            f'<header><h1>Differenze tra due passate</h1><p class="sub">{len(cards)} schermate cambiate su '
            f'{len(names)}; solo nella prima: {len(only_before)}; solo nella seconda: {len(only_after)}</p></header><main>{"".join(cards)}</main></body></html>')
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return {"compared": len(names), "changed": [r for r in rows if r["changed"] > threshold],
            "missing_after": only_before, "new_after": only_after, "page": out_path}


def choice_page(spec_path, out_path, title=None):
    """Local choice page between variants: for every item the user picks a variant, "altro" or writes a
    note, then copies the message the page prepares and pastes it in the chat. spec (JSON):
    {"title": "...", "items": [{"id": "door-3", "label": "...", "note": "...",
      "group": "...", "details": {"title": "...", "text": "..."},
      "variants": [{"name": "A", "file": "a.png", "caption": "..."}, ...]}]}
    "group" (optional) is a heading above the item, only on the first of its group; "details" (optional) is a text
    that opens with a tap, e.g. a diff. New lines in "note" and in the details are kept.
    Files (images, audio, video) are referenced relative to the page, so the folder stays light enough
    for a phone. The first variant should be the original or the version already in the game."""
    with open(spec_path, encoding="utf-8") as f:
        spec = json.load(f)
    title = title or spec.get("title") or "Scelte"
    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)

    from urllib.parse import quote

    def media(fp):
        rel = os.path.relpath(os.path.join(os.path.dirname(os.path.abspath(spec_path)), fp), out_dir)
        e = os.path.splitext(fp)[1].lower()
        src = html.escape(quote(rel.replace(os.sep, "/")))
        if e in (".ogg", ".mp3", ".wav", ".flac", ".m4a"):
            return f'<audio controls preload="none" src="{src}"></audio>'
        if e in (".mp4", ".webm"):
            return f'<video controls preload="none" src="{src}"></video>'
        return f'<img loading="lazy" src="{src}" alt="">'

    cards, warn = [], []
    for it in spec["items"]:
        names = [str(v.get("name", "")).lower() for v in it.get("variants", [])]
        if names and not any(n in ("originale", "attuale", "original", "current") for n in names):
            warn.append(f"{it['id']}: manca l'originale o la versione attuale tra le varianti")
        iid = html.escape(str(it["id"]))
        opts = []
        for v in it.get("variants", []):
            nm = html.escape(str(v["name"]))
            cap = html.escape(str(v.get("caption", "")))
            files = v.get("files") or ([v["file"]] if v.get("file") else [])
            opts.append(f'<label class="v"><input type="radio" name="{iid}" value="{nm}"><b>{nm}</b>'
                        f'{"".join(media(x) for x in files)}<span>{cap}</span></label>')
        opts.append(f'<label class="v"><input type="radio" name="{iid}" value="altro"><b>Altro</b></label>')
        group, det = it.get("group"), it.get("details")
        more = (f'<details><summary>{html.escape(str(det.get("title", "Dettagli")))}</summary>'
                f'<pre>{html.escape(str(det.get("text", "")))}</pre></details>') if det else ""
        cards.append((f'<h2 class="group">{html.escape(str(group))}</h2>' if group else "")
                     + f'<section data-id="{iid}"><h2>{html.escape(str(it.get("label", it["id"])))}</h2>'
                     f'<p class="note">{html.escape(str(it.get("note", "")))}</p>{more}<div class="g">{"".join(opts)}</div>'
                     f'<input class="n" placeholder="nota (facoltativa)"></section>')
    js_title = json.dumps("Scelte (" + str(title) + "):").replace("<", "\\u003c")
    page = f"""<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>
body{{font:16px system-ui,sans-serif;margin:0 auto;max-width:1100px;padding:12px;background:#f6f4ef;color:#222}}
@media (prefers-color-scheme:dark){{body{{background:#1b1b1b;color:#eee}}section{{background:#262626!important}}}}
section{{background:#fff;border-radius:10px;padding:10px 12px;margin:10px 0}}h2{{font-size:1.05em;margin:.2em 0}}
.group{{font-size:1.25em;margin:1.4em 0 0}}.note{{white-space:pre-line;overflow-wrap:anywhere}}summary{{cursor:pointer;padding:10px 0}}
pre{{overflow:auto;max-height:60vh;font-size:13px;border:1px solid #8888;border-radius:6px;padding:8px;margin:0 0 8px}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:8px}}
.v{{display:flex;flex-direction:column;gap:4px;border:2px solid transparent;border-radius:8px;padding:6px;min-height:44px}}
.v:has(input:checked){{border-color:#c80}}img,video{{width:100%;height:auto;image-rendering:auto}}audio{{width:100%}}
.n{{width:100%;box-sizing:border-box;margin-top:6px;padding:8px;font:inherit}}
#out{{width:100%;box-sizing:border-box;min-height:7em;font:14px monospace}}button{{font:inherit;padding:10px 16px;min-height:44px}}
</style><h1>{html.escape(title)}</h1>{''.join(cards)}
<p><button id="mk">Prepara il messaggio</button> <button id="cp">Copia</button></p><textarea id="out" readonly></textarea>
<script>
const TITLE={js_title};
const mk=()=>{{const r=[];document.querySelectorAll('section').forEach(s=>{{const c=s.querySelector('input[type=radio]:checked');
const n=s.querySelector('.n').value.trim();if(c||n)r.push(s.dataset.id+': '+(c?c.value:'-')+(n?' — '+n:''));}});
document.getElementById('out').value=TITLE+'\\n'+r.join('\\n');}};
document.getElementById('mk').onclick=mk;document.getElementById('cp').onclick=()=>{{mk();const t=document.getElementById('out');
t.select();(navigator.clipboard?navigator.clipboard.writeText(t.value):Promise.reject()).catch(()=>document.execCommand('copy'));}};
</script></html>"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    return {"page": out_path, "items": len(spec["items"]), "warnings": warn}


VERDICTS = ["Va bene", "Da correggere", "Da scartare"]


def listen_page(spec, folder):
    """Folder ready to publish or open: index.html + audio/. spec (path or dict): title, intro, round (new name = new
    notes), tags, groups [{id, title, text, tags, versions [{id, label, note, file}]}]. Files are copied under plain names."""
    if not isinstance(spec, dict):
        with open(spec, encoding="utf-8") as f:
            spec = json.load(f)
    os.makedirs(os.path.join(folder, "audio"), exist_ok=True)
    groups, seen = [], set()
    for g in spec["groups"]:
        vs = []
        for v in g["versions"]:
            name = f"{g['id']}-{v['id']}"
            if name in seen or not re.fullmatch(r"[A-Za-z0-9-]+", name):
                raise ValueError(f"id ripetuto o con caratteri non ammessi: {name}")
            seen.add(name)
            dst = f"audio/{name}{os.path.splitext(v['file'])[1].lower()}"
            shutil.copyfile(v["file"], os.path.join(folder, dst))
            vs.append({**v, "file": dst})
        groups.append({**g, "versions": vs})
    data = {"round": spec.get("round", "1"), "verdicts": spec.get("verdicts", VERDICTS), "tags": spec.get("tags", []), "groups": groups}
    with open(os.path.join(os.path.dirname(__file__), "templates", "listen.html"), encoding="utf-8") as f:
        page = f.read()
    for k, v in (("LANG", spec.get("lang", "it")), ("TITLE", html.escape(spec["title"])), ("INTRO", html.escape(spec.get("intro", ""))),
                 ("DATA", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))):
        page = page.replace(f"@@{k}@@", v)
    out = os.path.join(folder, "index.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    return {"written": out, "versions": len(seen)}
