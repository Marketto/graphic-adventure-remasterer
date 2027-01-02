#!/usr/bin/env python3
"""rstool — command line of the graphic-adventure-remasterer pipeline. Every command prints JSON.

Run `rstool.py <group> -h` for the commands of a group:
  project, engine, key, assets, style, gfx, font, widescreen, video, review, text, audio, voice, ui,
  hint, manual, recipe, release, plan, usage, qa, play
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import importlib

_MODULES = ("assets details posecard closeups walkmatch follow masses solid mannequin drape turnhead mocap outpaint related refpack pose decal walk framepack trainset lighting klein phrase audio audio_midi audio_restyle audio_band audio_sf2 authors controls detect extract falai font font_bitmap gfx hints keys modelli "
            "loading manual plan platforms playthrough progress project qa rawframe recipe release report review style regia text theme timing "
            "symmetry transcribe usage video voice voiceref voiceseg walls widescreen work").split()


class _Lazy:
    """Module imported at its first use: `rstool.py project show` does not pay for numpy and PIL."""
    __slots__ = ("_name", "_mod")

    def __init__(self, name):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        if self._mod is None:
            object.__setattr__(self, "_mod", importlib.import_module("remaster_tools." + self._name))
        return self._mod

    def __getattr__(self, k):
        return getattr(self._load(), k)

    def __setattr__(self, k, v):
        setattr(self._load(), k, v)

    def __dir__(self):
        return dir(self._load())

    def __repr__(self):
        return f"<lazy module remaster_tools.{self._name}>"


globals().update({_n: _Lazy(_n) for _n in _MODULES})


BRIEF = None     # --brief: the short answer on the screen, the whole one in this file


def out(obj):
    if BRIEF:
        os.makedirs(os.path.dirname(BRIEF), exist_ok=True)
        with open(BRIEF, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        full = json.dumps(obj, ensure_ascii=False)
        short = json.dumps(work.brief(obj), ensure_ascii=False)
        print(short if len(short) < len(full) else full)
        if len(short) < len(full):
            print(f"(tutto in {BRIEF})")
        return
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _friendly(fn, *args, **kw):
    """Expected problems (missing optional dependency, bad input) as a one-line message."""
    try:
        return fn(*args, **kw)
    except (RuntimeError, ValueError) as e:
        sys.exit(f"errore: {e}")


def _klein(path):
    if not path or not os.path.isdir(path):
        raise ValueError("manca la cartella dei pesi: --model o REMASTER_MODEL_KLEIN (fonte e licenza in references/modelli.json)")
    return path


def cmd_aspect_verify(a):
    res = _friendly(lambda: platforms.aspect_verify(project.load("."), a.w, a.h, a.shots, a.engine))
    out(res)
    return 0 if res["ok"] else 1


def cmd_aspect_auto(a):
    res = platforms.aspect_auto(a.platform, a.w, a.h, a.year, a.art, a.evidence, a.measure, a.sheet)
    if a.record:
        data = need_project(a.workdir)
        platforms.record_aspect(data, res)
        project.save(data, a.workdir)
        res["recorded"] = project.path(a.workdir)
    out(res)


def cmd_aspect_decide(a):
    data = need_project(a.workdir)
    pa = _friendly(lambda: platforms.decide_aspect(data, a.stretch, a.why))
    project.save(data, a.workdir)
    out(pa)


def cmd_work_ready(a):
    from remaster_tools import housekeeping
    data = need_project(a.workdir)
    res = _friendly(work.ready, data, a.job)
    if a.job != "voice":
        res["open"] = housekeeping.open_items(data, a.repo or a.workdir) + res["open"]
        res["ok"] = not res["open"]
    out(res)
    return 0 if res["ok"] else 1


def cmd_start(a):
    from remaster_tools import housekeeping
    res = _friendly(housekeeping.conflicts, a.repo)
    if a.settled:
        data = need_project(a.workdir)
        data["rules"] = {"checked": res["fingerprint"], "note": a.note}
        project.save(data, a.workdir)
        return out(data["rules"])
    res["suite"] = housekeeping.behind(fetch=not a.offline)
    res["read_first"] = "references/errori-gia-risolti.md"
    res["ok"] = res["ok"] and res["suite"]["behind"] in (0, None)
    out(res)
    return 0 if res["ok"] else 1


def cmd_work_sync(a):
    res = _friendly(work.sync, need_project(a.workdir), a.workdir, a.fix)
    out(res)
    return 0 if res["ok"] else 1


def cmd_wide_paths(a):
    res = work.paths(a.logs, a.w)
    for s in res.values():
        s["words"] = work.path_words([k for k in s if k in ("left", "right")])
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    out({"out": a.out, "scenes": {k: {s: {"feet": q["feet"], "far": q["far"]} for s, q in v.items() if s != "words"} for k, v in res.items()}})


def cmd_wide_status(a):
    side = a.side if a.side is not None else widescreen.geometry(
        a.w, a.h, _friendly(platforms.stretch_of, need_project(a.workdir)), _friendly(widescreen.parse_aspect, a.aspect))["left"]
    out(work.wide_status(a.bg, side, a.scenes, a.fixed))


def cmd_wide_joints(a):
    rows = []
    for p in a.wide:
        n = os.path.basename(p).split(".")[0]
        src = next((q for e in ("png", "webp", "jpg") for q in [os.path.join(a.src, f"{n}.{e}")] if os.path.exists(q)), None)
        if src:
            rows.append(_friendly(walls.joints, p, src, a.side, a.warn))
    rows.sort(key=lambda r: -max(r["left"] or 0, r["right"] or 0))
    out({"checked": len(rows), "to_look_at": [r for r in rows if r["look"]], "all": rows})


def cmd_wide_axis(a):
    from PIL import Image
    with Image.open(a.img) as im:
        out(_friendly(symmetry.axis, im.convert("RGB"), [int(v) for v in a.box.split(",")]))


def cmd_wide_vanish(a):
    from PIL import Image
    with Image.open(a.img) as im:
        out(_friendly(walls.vanishing, im, [int(v) for v in a.box.split(",")]))


def cmd_wide_turn(a):
    import numpy as np
    from PIL import Image
    if a.index.endswith(".png"):
        with Image.open(a.index) as im:
            if im.mode not in ("P", "L"):
                raise SystemExit("errore: serve l'immagine a 8 bit con la tavolozza del gioco, non quella a colori pieni")
            ix = np.asarray(im)
    else:
        ix = np.fromfile(a.index, np.uint8).reshape(a.h, a.w)
    colours = [v for c in a.colours.split(",") for v in range(int(c.split("-")[0]), int(c.split("-")[-1]) + 1)]
    boxes = [[int(v) for v in b.split(",")] for b in a.box] if a.box else None
    out(_friendly(outpaint.turn_map, ix, colours, a.wide, a.side, a.out, boxes=boxes, period=a.period))


def cmd_wide_wall(a):
    from PIL import Image, ImageOps
    with Image.open(a.img) as im:
        im = im.convert("RGB")
        im = ImageOps.mirror(im) if a.mirror else im
    s = json.load(open(a.spec, encoding="utf-8")) if os.path.exists(a.spec) else json.loads(a.spec)
    w = _friendly(walls.wall, im.size, **s)
    im.paste(w, (0, 0), w)
    (ImageOps.mirror(im) if a.mirror else im).save(a.out)
    out({"out": a.out, "size": list(im.size)})


def cmd_review_sheet(a):
    from PIL import Image, ImageOps
    from remaster_tools import imaging
    ims = []
    for p in a.images:
        with Image.open(p) as im:
            im = im.convert("RGB")
            if a.crop:
                im = im.crop([int(v) for v in a.crop.split(",")])
            ims.append(ImageOps.contain(im, (a.thumb, a.thumb)))
    sheet = imaging.contact_sheet(ims, a.cols, a.thumb, [os.path.basename(p).split(".")[0] for p in a.images], max(i.height for i in ims))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    sheet.save(a.out)
    out({"out": a.out, "images": len(ims), "size": list(sheet.size)})


def need_project(workdir):
    data = project.load(workdir)
    if data is None:
        sys.exit("Nessun progetto: esegui prima `rstool.py project init \"<titolo>\"`")
    return data


def cmd_project(a):
    wd = a.workdir
    if a.action == "init":
        out(project.init(a.args[0] if a.args else None, wd, a.force))
    elif a.action == "show":
        data = project.load(wd)
        if data is None:
            out({"project": None})
        else:
            print(project.summary(data))
    elif a.action == "set":
        data = need_project(wd)
        for pair in zip(a.args[0::2], a.args[1::2]):
            project.set_key(data, pair[0], project.parse_value(pair[1]))
        project.apply_defaults(data)
        project.save(data, wd)
        out({"ok": True})
    elif a.action == "get":
        out(project.get_key(need_project(wd), a.args[0]))
    elif a.action == "decide":
        data = need_project(wd)
        project.decide(data, a.args[0], a.args[1] if len(a.args) > 1 else "")
        project.save(data, wd)
        out({"ok": True})
    elif a.action == "phase":
        data = need_project(wd)
        project.set_phase(data, a.args[0])
        project.save(data, wd)
        out({"phase": a.args[0]})
    elif a.action == "missing":
        out(project.missing_answers(need_project(wd)))
    elif a.action == "next":
        data = need_project(wd)
        out({"ask": project.next_question(data), "missing": project.missing_answers(data)})
    elif a.action == "spend":
        data = need_project(wd)
        if len(a.args) != 2:
            sys.exit("uso: project spend <servizio> <importo> --unit usd|credits --note \"...\"")
        res = project.spend(data, a.args[0], float(a.args[1]), a.unit, a.note)
        project.save(data, wd)
        out(res)
    elif a.action == "roadmap":
        md = project.roadmap(need_project(wd))
        dst = a.args[0] if a.args else os.path.join(wd, "docs", "roadmap.md")
        os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(md)
        out({"roadmap": dst})
    elif a.action == "hooks":
        out(project.install_hooks(a.args[0] if a.args else wd))


def _gate(a):
    res = usage.gate(a.census, a.batch, tuple(x for x in a.allow.split(",") if x))
    out(res)
    if not res["ok"]:
        sys.exit(1)


def _paid(a):
    """--paid: auto (choices in remaster.json), none, all, or a list like fal,voice."""
    v = a.paid.strip().lower()
    if v == "none":
        return set()
    if v == "all":
        return {"fal", "voice"}
    if v == "auto":
        data = project.load(a.workdir) or {}
        got = set()
        if (data.get("graphics", {}).get("widescreen") or {}).get("fal_ai"):
            got.add("fal")
        if (data.get("voice") or {}).get("enabled"):
            got.add("voice")
        return got
    got = {x.strip() for x in v.split(",") if x.strip()}
    if got - {"fal", "voice"}:
        sys.exit(f"--paid: valori validi auto, none, all, fal, voice (ricevuto «{a.paid}»)")
    return got


def _plan_packages(a):
    with open(a.counts, encoding="utf-8") as f:
        counts = json.load(f)
    c = plan.load_coeffs(a.coeffs)
    data = project.load(a.workdir)
    budget = a.budget or ((data or {}).get("plan") or {}).get("token_budget") or 200000
    return plan.packages(plan.estimate(counts, c, data), _paid(a), budget, c)


def cmd_plan(a):
    if a.action == "estimate":
        with open(a.counts, encoding="utf-8") as f:
            counts = json.load(f)
        est = plan.estimate(counts, plan.load_coeffs(a.coeffs), project.load(a.workdir))
        if a.record:
            data = need_project(a.workdir)
            project.set_key(data, "analysis.counts", os.path.abspath(a.counts))
            project.set_key(data, "analysis.done", True)
            project.save(data, a.workdir)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(est, f, ensure_ascii=False, indent=2)
        out(est)
    elif a.action == "packages":
        pk = _plan_packages(a)
        if a.register:
            data = need_project(a.workdir)
            if project.trial_missing(data):
                sys.exit("prima le prove: mostra i campioni all'utente e registra la risposta con "
                         "`project set trial.status approvate`, poi si registra il piano completo")
            project.register_packages(data, pk["packages"], budget=pk["budget"], deferred=pk.get("deferred") or [])
            project.save(data, a.workdir)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(pk, f, ensure_ascii=False, indent=2)
        out(pk)
    elif a.action == "table":
        text = plan.table(_plan_packages(a), a.parallel, group=not a.detail)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as f:
                f.write(text)
        print(text, end="")
    elif a.action == "status":
        out(plan.status(need_project(a.workdir), a.stale_min, a.max_attempts))
    elif a.action == "update":
        data = need_project(a.workdir)
        pk = project.update_package(data, a.id, a.status, a.tokens_used, a.note, a.task_id)
        project.save(data, a.workdir)
        out(pk)


def main(argv=None):
    p = argparse.ArgumentParser(prog="rstool", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--workdir", default=".", help="cartella del progetto (remaster.json)")
    p.add_argument("--brief", action="store_true", help="risposta corta su una riga; quella intera in .tmp/rstool/ultima.json (per gli agenti: meno token)")
    g = p.add_subparsers(dest="group", required=True)

    s = g.add_parser("work", help="lavoro fatto una volta sola: cosa decidere prima, cosa è fatto e non consegnato")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("ready", help="prima di un lotto: decisioni ancora aperte (uscita 1 se ce ne sono)")
    x.add_argument("job", choices=["draw", "widen", "animate", "voice"]); x.add_argument("--repo", help="repository del gioco, se non è la cartella di lavoro"); x.set_defaults(fn=cmd_work_ready)
    x = sg.add_parser("sync", help="ciò che è stato fatto è arrivato dappertutto? (remaster.json, deliveries)")
    x.add_argument("--fix", action="store_true", help="copia ciò che manca, se il formato è lo stesso"); x.set_defaults(fn=cmd_work_sync)

    s = g.add_parser("project", help="stato del progetto (remaster.json)")
    s.add_argument("action", choices=["init", "show", "set", "get", "decide", "phase", "missing", "next", "spend", "roadmap", "hooks"],
                   help="next: la sola domanda da fare adesso, con le risposte da selezionare; spend <servizio> <importo> --unit usd|credits --note ...: registra una spesa e controlla il tetto; "
                        "roadmap [file]: tabella dei pacchetti con emoji; hooks <repo>: hook contro le cancellazioni "
                        "e il lavoro in sospeso nel repository privato")
    s.add_argument("args", nargs="*")
    s.add_argument("--force", action="store_true")
    s.add_argument("--unit", choices=["usd", "credits"], default="usd", help="per spend")
    s.add_argument("--note", default="", help="per spend")
    s.set_defaults(fn=cmd_project)

    s = g.add_parser("start", help="prima di lavorare in un progetto che esiste già: la suite è aggiornata? le sue regole la contraddicono?")
    s.add_argument("repo", nargs="?", default="."); s.add_argument("--offline", action="store_true", help="non cerca aggiornamenti")
    s.add_argument("--settled", action="store_true", help="i contrasti sono stati corretti o confermati dall'utente: si registra")
    s.add_argument("--note", default="", help="con --settled: che cosa ha deciso l'utente"); s.set_defaults(fn=cmd_start)

    s = g.add_parser("engine", help="riconoscimento motore e MD5 dei file")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("detect"); x.add_argument("dir"); x.add_argument("--scummvm")
    x.set_defaults(fn=lambda a: out(detect.detect(a.dir, a.scummvm)))
    x = sg.add_parser("extract", help="estrazione senza Layer: esegue l'adattatore del repository privato e valida il dump")
    x.add_argument("--adapter", required=True, help="comando o script (.py) con {game} e {out}, altrimenti riceve --game/--out")
    x.add_argument("--game", default=".", help="cartella dei file del gioco (default: la corrente)")
    x.add_argument("--out", required=True, help="cartella del dump (formato in remaster_tools/extract.py)")
    x.add_argument("--timeout", type=int)
    x.set_defaults(fn=lambda a: out(extract.run_adapter(a.adapter, a.game, a.out, a.timeout)))
    x = sg.add_parser("validate-dump", help="controlla un dump (del Layer o di un adattatore) contro il contratto")
    x.add_argument("dump")
    x.set_defaults(fn=lambda a: out(extract.validate_dump(a.dump)))
    x = sg.add_parser("md5"); x.add_argument("dir"); x.add_argument("--out", required=True); x.add_argument("--version-name", default="default")
    x.set_defaults(fn=lambda a: out(release.game_md5(a.dir, a.out, a.version_name)))
    x = sg.add_parser("reference", help="emulatore o VM di riferimento per la piattaforma dell'originale")
    x.add_argument("--platform", required=True)
    x.set_defaults(fn=lambda a: out(platforms.reference_emulators(a.platform)))
    x = sg.add_parser("timing", help="durata dei passi misurata da una registrazione dello schermo")
    x.add_argument("video"); x.add_argument("--segments", help='JSON [{"name","start","duration"}] in secondi')
    x.add_argument("--crop", help="x,y,w,h dell'area di gioco nel video"); x.add_argument("--out")
    x.set_defaults(fn=cmd_timing)
    x = sg.add_parser("timing-compare", help="confronta le misure dell'originale e del remaster")
    x.add_argument("original"); x.add_argument("remaster"); x.add_argument("--tolerance", type=float, default=0.03)
    x.set_defaults(fn=lambda a: out(timing.compare(_json(a.original), _json(a.remaster), a.tolerance)))
    x = sg.add_parser("cadence", help="quale orologio della macchina d'epoca spiega un passo misurato")
    x.add_argument("--platform", required=True); x.add_argument("--step-ms", type=float, required=True)
    x.add_argument("--mode", help="modo video, se è noto (es. vga-320x200, pal)")
    x.set_defaults(fn=lambda a: out(_friendly(platforms.cadence, a.platform, a.step_ms, a.mode)))
    x = sg.add_parser("machine-speed", help="la velocità dell'originale dipende dalla macchina? misure `engine timing` a confronto")
    x.add_argument("measures", nargs="+", help="macchina=misura.json (le stesse scene su macchine diverse)")
    x.add_argument("--target", required=True, help="la macchina da riprodurre: quella consigliata dal gioco all'uscita")
    x.set_defaults(fn=cmd_machine_speed)
    x = sg.add_parser("dosbox-cycles", help="cicli di DOSBox indicativi per un processore d'epoca")
    x.add_argument("cpu", nargs="?", help="es. 486dx2-66; senza: tutta la tabella")
    x.set_defaults(fn=cmd_dosbox_cycles)
    x = sg.add_parser("loading", help="tempi di caricamento delle scene dal log del motore")
    x.add_argument("log"); x.add_argument("--before", help="log di prima della modifica, per il confronto")
    x.add_argument("--threshold", type=int, default=600, help="ms oltre i quali serve la transizione intera")
    x.set_defaults(fn=lambda a: out(_friendly(loading.report, a.log, a.before, a.threshold)))
    x = sg.add_parser("controls", help="fluidità di mouse e tasti dal log del driver (inputlog)")
    x.add_argument("log"); x.add_argument("--continuous", nargs="*", default=list(controls.CONTINUOUS),
                                          help="azioni che possono ripetersi a tasto premuto (scorrimento, camminata)")
    x.set_defaults(fn=lambda a: out(controls.analyze(a.log, tuple(a.continuous))))

    s = g.add_parser("key", help="chiavi RAC")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("frame"); x.add_argument("raw")
    x.set_defaults(fn=lambda a: out({"key": rawframe.read_raw(a.raw).key}))
    x = sg.add_parser("text"); x.add_argument("string"); x.add_argument("--codepage", default="auto:cp850")
    x.set_defaults(fn=lambda a: out({"key": keys.text_key(a.string, a.codepage)}))

    s = g.add_parser("assets", help="inventario del dump")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("inventory"); x.add_argument("dump"); x.add_argument("--out", default="analysis/assets.csv")
    x.set_defaults(fn=lambda a: out(assets.inventory(a.dump, a.out)))
    x = sg.add_parser("coverage", help="cosa del dump il pacchetto sostituisce; voci mai richieste dal motore")
    x.add_argument("dump"); x.add_argument("pack"); x.add_argument("--lang")
    x.set_defaults(fn=lambda a: out(assets.coverage(a.dump, a.pack, a.lang)))
    x = sg.add_parser("canary", help="pacchetto di prova con marcatori visibili su testi, fondali, sprite (e voci)")
    x.add_argument("dump"); x.add_argument("--out", required=True); x.add_argument("--lang", required=True)
    x.add_argument("--codepage", default="auto:cp850"); x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3")
    x.add_argument("--voices", type=int, default=0)
    x.set_defaults(fn=lambda a: out(assets.canary(a.dump, a.out, a.lang, a.codepage, a.scale, a.voices)))

    s = g.add_parser("style", help="misure dello stile originale")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("analyze"); x.add_argument("dump"); x.add_argument("--out", default="analysis/style")
    x.set_defaults(fn=lambda a: out({k: v for k, v in style.analyze(a.dump, a.out).items() if k != "backgrounds"}
                                    | {"report": os.path.join(a.out, "style-metrics.json")}))

    s = g.add_parser("gfx", help="grafica HD")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("backends"); x.set_defaults(fn=lambda a: out(gfx.backends()))
    x = sg.add_parser("bg"); x.add_argument("src"); x.add_argument("--out", required=True)
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--recipe"); x.add_argument("--seed", type=int, default=1234)
    x.add_argument("--model", help="pesi spandrel (.pth/.safetensors, es. RealESRGAN_x4plus_anime_6B.pth) o nome modello ncnn; "
                                   "default REMASTER_MODEL_BG")
    x.add_argument("--no-ai", action="store_true"); x.add_argument("--format", choices=["png", "jpg"], default="png")
    x.add_argument("--no-resume", action="store_true", help="rifai anche le scene già fatte con lo stesso modello")
    x.set_defaults(fn=lambda a: out(gfx.batch_backgrounds(a.src, a.out, a.scale, a.recipe, a.seed, not a.no_ai, a.format,
                                                          a.model, not a.no_resume)))
    x = sg.add_parser("sprites", help="pipeline deterministica: upscaler, sagoma smussata, inchiostro, colori di bordo")
    x.add_argument("dump"); x.add_argument("--out", required=True)
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--recipe"); x.add_argument("--seed", type=int, default=1234)
    x.add_argument("--model", help="pesi spandrel (es. RealESRGAN_x4plus_anime_6B.pth) o nome modello ncnn; default REMASTER_MODEL_SPR")
    x.add_argument("--no-ink", action="store_true", help="senza la fascia d'inchiostro sul contorno scuro")
    x.add_argument("--format", choices=["png", "jpg"], default="png", help="png (default, con alpha: usala col Layer comune); jpg solo se il motore ricostruisce l'alpha")
    x.add_argument("--ai", action="store_true", help="img2img per fotogramma: sconsigliato sulle animazioni (sfarfallio)")
    x.add_argument("--tag", default="RSPR")
    x.set_defaults(fn=lambda a: out(gfx.batch_sprites(a.dump, a.out, a.scale, a.recipe, a.seed, a.ai, a.tag.encode(),
                                                      a.model, not a.no_ink, a.format)))
    x = sg.add_parser("index"); x.add_argument("dump"); x.add_argument("hd"); x.add_argument("--out", required=True)
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--tag", default="RSPR")
    x.set_defaults(fn=lambda a: out(rawframe.build_index_from_dump(a.dump, a.hd, a.out, a.scale, a.tag.encode())))
    x = sg.add_parser("effect-mask", help="maschera di un effetto di scena dalle voci del ciclo di colori originale")
    x.add_argument("src", help="sfondo originale indicizzato"); x.add_argument("--entries", required=True, help="es. 174-254,12")
    x.add_argument("--out", required=True); x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--grow", type=int, default=0)
    x.set_defaults(fn=lambda a: out(gfx.effect_mask(a.src, a.entries, a.out, a.scale, a.grow)))
    x = sg.add_parser("check"); x.add_argument("orig"); x.add_argument("hd")
    x.add_argument("--min-ssim", type=float, default=0.85); x.add_argument("--max-de", type=float, default=6.0)
    x.set_defaults(fn=lambda a: out(gfx.check_dirs(a.orig, a.hd, a.min_ssim, a.max_de)))
    x = sg.add_parser("compare"); x.add_argument("orig"); x.add_argument("hd"); x.add_argument("--out", required=True)
    x.set_defaults(fn=cmd_compare)

    x = sg.add_parser("related", help="trova i fondali che mostrano la stessa zona (intera e ravvicinata, o porzioni diverse)")
    x.add_argument("src", help="cartella dei fondali originali (1x)"); x.add_argument("--out", default="analysis/fondali-correlati.json")
    x.add_argument("--sheet", default="review/fondali-correlati.png"); x.add_argument("--min-ncc", type=float, default=.6)
    x.add_argument("--min-votes", type=int, default=5, help="riquadri (su 9) che devono concordare per uno zoom")
    x.add_argument("--workers", type=int)
    x.set_defaults(fn=lambda a: out(related.find(a.src, a.out, min_ncc=a.min_ncc, min_votes=a.min_votes, sheet=a.sheet, workers=a.workers)))
    x = sg.add_parser("related-apply", help="allarga i ravvicinati con il fondale intero (widen) o arricchisce l'intero (enrich)")
    x.add_argument("relations"); x.add_argument("mode", choices=["widen", "enrich"]); x.add_argument("--orig", required=True, help="fondali 1x")
    x.add_argument("--hd", help="fondali HD (altrimenti lavora a 1x)"); x.add_argument("--out", default="review/correlati")
    x.add_argument("--extend", type=int, default=0, help="widen: pixel originali da aggiungere per lato")
    x.add_argument("--only", nargs="*"); x.add_argument("--all", action="store_true", help="anche le relazioni non ancora verificate")
    x.set_defaults(fn=lambda a: out(related.apply(a.relations, a.orig, a.out, a.mode, a.extend, a.hd, a.only, a.all)))
    x = sg.add_parser("ref-pack", help="fogli e prompt per ridisegnare sprite usando ritratti e primi piani come riferimento")
    x.add_argument("frames", nargs="+", help=".raw del dump o PNG con alpha"); x.add_argument("--refs", nargs="*", default=[])
    x.add_argument("--card", help="scheda del personaggio (JSON)"); x.add_argument("--style", default="cartoon")
    x.add_argument("--size", default="1536x1024"); x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(refpack.pack(a.frames, a.out, a.refs, a.card, a.style, a.size)))
    x = sg.add_parser("ref-import", help="ritaglia la risposta del modello, la riallinea alle sagome e la misura")
    x.add_argument("pack"); x.add_argument("answer"); x.add_argument("--out", required=True)
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3")
    x.add_argument("--min-iou", type=float, default=.85)
    x.set_defaults(fn=lambda a: out(refpack.import_sheet(a.pack, a.answer, a.out, a.scale or 3, a.min_iou)))

    x = sg.add_parser("heights", help="rapporti di altezza tra i personaggi, dai fotogrammi originali nella stessa posa ferma")
    x.add_argument("frames", nargs="+", help=".raw del dump o PNG con alpha; il primo è il riferimento"); x.add_argument("--reference")
    x.set_defaults(fn=lambda a: out(pose.heights(a.frames, a.reference)))
    x = sg.add_parser("pose-check", help="lunghezza di ogni segmento del corpo tra le articolazioni, rispetto alla posa di riferimento")
    x.add_argument("spec"); x.add_argument("--out"); x.set_defaults(fn=lambda a: out(pose.check(a.spec, a.out)))
    x = sg.add_parser("views-check", help="la testa di spalle ha la sagoma del fronte specchiata? (blu = manca, rosso = di troppo)")
    x.add_argument("front"); x.add_argument("back"); x.add_argument("--part", type=float, default=.27, help="parte alta della figura da confrontare")
    x.add_argument("--least", type=float, default=.9); x.add_argument("--out"); x.set_defaults(fn=lambda a: out(pose.views(a.front, a.back, a.part, a.least, a.out)))
    x = sg.add_parser("pose-fit", help="riporta i segmenti fuori misura alla lunghezza di riferimento (poi va ripulito alle giunture)")
    x.add_argument("spec"); x.add_argument("--pose", required=True); x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(pose.fit(a.spec, a.pose, a.out)))
    x = sg.add_parser("decal", help="proietta scritte, loghi, tatuaggi o altri dettagli su una parte 3D del corpo o dei vestiti, all'angolo della posa")
    x.add_argument("spec"); x.add_argument("--out", required=True); x.set_defaults(fn=lambda a: out(decal.apply(a.spec, a.out)))
    x = sg.add_parser("walk", help="ciclo di camminata in tutte le direzioni dai disegni approvati: un solo movimento 3D, fotogrammi a piacere")
    x.add_argument("spec"); x.add_argument("--out", required=True); x.add_argument("--frames", type=int, default=24)
    x.add_argument("--only", nargs="*", help="solo queste viste"); x.set_defaults(fn=lambda a: out(walk.render(a.spec, a.out, a.frames, a.only)))
    x = sg.add_parser("pack-frames", help="mette i fotogrammi ridisegnati nel pacchetto al posto degli originali, con sagoma propria e luce della scena")
    x.add_argument("spec", help="references/fotogrammi.example.json"); x.add_argument("--out", required=True, help="remaster/gfx/spr: l'indice esistente si aggiorna")
    x.set_defaults(fn=lambda a: out(_friendly(framepack.pack, a.spec, a.out)))
    x = sg.add_parser("settle", help="oggetti fermi che fanno parte della scena (siepi, banchi, fontane): stessa luce del fondale nuovo, punte tagliate sfumate")
    x.add_argument("sprite", help="disegno HD senza luce (RGBA)"); x.add_argument("--out", required=True)
    x.add_argument("--flat", nargs="+", required=True, help="scena prima delle luci (una o più stanze)"); x.add_argument("--lit", nargs="+", required=True, help="la stessa, dopo")
    x.add_argument("--at", required=True, help="x,y nel gioco, in pixel originali contati dal bordo dell'immagine"); x.add_argument("--scale", type=int, default=3)
    x.add_argument("--trim", help="x0,x1: fuori sfuma"); x.add_argument("--bottom", type=float, help="riga dove sfuma in basso")
    x.set_defaults(fn=lambda a: out(_friendly(lighting.settle, a.sprite, a.flat, a.lit, a.out, [int(v) for v in a.at.split(",")], a.scale,
                                              [float(v) for v in a.trim.split(",")] if a.trim else None, a.bottom)))
    x = sg.add_parser("pack-small", help="versione lontana di un personaggio, ricavata dai disegni grandi approvati")
    x.add_argument("spec", help="JSON {groups: [{name, frames: [{raw, big}]}]}"); x.add_argument("--drawings", required=True, help="cartella dei disegni piccoli")
    x.add_argument("--out", required=True, help="remaster/gfx/spr"); x.set_defaults(fn=lambda a: out(_friendly(framepack.small, a.spec, a.drawings, a.out)))
    x = sg.add_parser("masses", help="capelli e vestiti mossi da una guida 3D: completa il disegno dove il corpo lo copre, controlla il movimento (skill hair-and-cloth)")
    ms = x.add_subparsers(dest="step", required=True)
    y = ms.add_parser("blank", help="immagine per il modello: la parte sciolta approvata, con una tinta piatta dove il corpo la copriva")
    y.add_argument("drawing"); y.add_argument("covered", help="PNG della stessa misura, bianco dove manca"); y.add_argument("--out", required=True); y.add_argument("--size", type=int, default=704)
    y.add_argument("--what", default="long loose hair", help='in inglese: "an empty long raincoat", "a pleated skirt"...'); y.add_argument("--parts", default="wavy locks", help='"heavy folds"...')
    y.set_defaults(fn=lambda a: out(_friendly(masses.blank, a.drawing, a.covered, a.out, a.size, a.what, a.parts)))
    y = ms.add_parser("join", help="mette la parte ridisegnata solo dove mancava, con i colori di quella approvata")
    y.add_argument("job", help="il .json scritto da blank"); y.add_argument("new"); y.add_argument("--out", required=True); y.add_argument("--shade", type=float, default=.9)
    y.set_defaults(fn=lambda a: out(_friendly(masses.join, a.job, a.new, a.out, a.shade)))
    y = ms.add_parser("check", help="radice ferma, niente che si allunga, niente strappi, punte che si muovono davvero; foglio da guardare")
    y.add_argument("spec", help="lo stesso file di gfx walk"); y.add_argument("--out"); y.set_defaults(fn=lambda a: out(_friendly(masses.check, a.spec, a.out)))
    x = sg.add_parser("mannequin", help="il modello 3D completo sotto al disegno: un corpo solo per tutte le viste, mani vere, tacchi, gonna, capelli; reso come creta (skill solid-body)")
    ms = x.add_subparsers(dest="step", required=True)
    y = ms.add_parser("fetch", help="scarica il corpo umano libero (MakeHuman, CC0) e le forme nominate nella scheda")
    y.add_argument("spec", help="references/manichino.example.json"); y.add_argument("--out", required=True, help="cartella fuori dal repository, la stessa di `base`")
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.fetch, a.spec, a.out)))
    y = ms.add_parser("guide", help="i fotogrammi del manichino, una cartella per vista: si approva il movimento, poi si disegna sopra")
    y.add_argument("spec"); y.add_argument("--out", required=True); y.add_argument("--view", nargs="*"); y.add_argument("--only", type=int, nargs="*")
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.guide, a.spec, a.out, a.view, a.only)))
    y = ms.add_parser("head", help="mette la testa già disegnata della posa ferma sulle guide della stessa vista: lo stesso volto in ogni fotogramma")
    y.add_argument("still", help="la posa ferma disegnata e approvata, o una cartella con una testa per ogni fotogramma (sguardo, palpebre, testa che gira)"); y.add_argument("guide", help="cartella della vista"); y.add_argument("--out", required=True)
    y.add_argument("--tall", type=int, required=True, help="altezza della testa in pixel, dalla cima al mento")
    y.add_argument("--outline", type=json.loads, metavar="[[x,y],...]", help="contorno della testa, in pixel dalla sua mezzeria e dalla sua cima: per chi ha la testa bassa tra le spalle")
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.head, a.still, a.guide, a.out, a.tall, a.outline)))
    y = ms.add_parser("cut", help="toglie lo sfondo e l'ombra a terra ai disegni grezzi e li rimette sulla tela del manichino")
    y.add_argument("drawn"); y.add_argument("guide"); y.add_argument("--window", type=int, nargs=4, help="x y larghezza altezza del pezzo di tela disegnato"); y.add_argument("--out", required=True)
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.cut, a.drawn, a.guide, a.out, a.window)))
    y = ms.add_parser("pin", help="ogni disegno torna esattamente sul suo manichino: senza, la camminata saltella. Elenca i fotogrammi da ridisegnare")
    y.add_argument("drawn", help="cartella di png a fondo trasparente"); y.add_argument("guide", help="cartella della stessa vista scritta da gfx mannequin guide"); y.add_argument("--out", required=True)
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.pin, a.drawn, a.guide, a.out)))
    y = ms.add_parser("tint", help="disegni finiti -> colori misurati sullo sprite originale; linee, neri e ombre restano disegnati")
    y.add_argument("drawn", help="cartella di png a fondo trasparente"); y.add_argument("colours", help='json: {"pelle": [[colore nel disegno], [colore nello sprite], [colore sul manichino, facoltativo]], ...}'); y.add_argument("--guide", help="cartella del manichino: ogni stoffa si cerca vicino a dove sta davvero"); y.add_argument("--out", required=True)
    y.add_argument("--strict", nargs="+", default=(), metavar="MATERIALE", help="materiali che non compaiono lontano dal loro posto sul manichino, di solito pelle e bianco: toglie le luci di bordo copiate dal riferimento")
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.tint, a.drawn, a.out, a.colours, a.guide, a.strict)))
    y = ms.add_parser("legs", help="il passo di fronte o di spalle e' simmetrico: le gambe sbagliate si prendono da mezzo ciclo dopo, allo specchio")
    y.add_argument("done", help="cartella dei disegni finiti"); y.add_argument("guide", help="cartella della stessa vista scritta da gfx mannequin guide")
    y.add_argument("--swap", nargs="+", required=True, metavar="A=B", help="13=1m: il 13 prende le gambe dell'1 allo specchio; 22=10: quelle del 10 cosi' come sono")
    y.add_argument("--cloth", type=int, nargs=3, metavar=("R", "G", "B"), help="colore della gonna sul manichino: si taglia all'orlo"); y.add_argument("--cut", type=float, help="pantaloni: altezza del taglio, 0 cima della figura, 1 suole")
    y.set_defaults(fn=lambda a: out(_friendly(mannequin.legs, a.done, a.guide, {p.split("=")[0].zfill(2): p.split("=")[1].rstrip("m").zfill(2) + "m" * p.endswith("m") for p in a.swap}, a.cloth, a.cut)))
    x = sg.add_parser("solid", help="corpo in 3D vero sotto al disegno: guida per ridisegnare ogni fotogramma, ombre che non saltano, volto approvato (skill solid-body)")
    ms = x.add_subparsers(dest="step", required=True)
    y = ms.add_parser("from-walk", help="la scheda del corpo da quella di gfx walk: stessi disegni, stesse articolazioni, stesso passo")
    y.add_argument("walk"); y.add_argument("--view", required=True); y.add_argument("--out", required=True)
    y.set_defaults(fn=lambda a: out(_friendly(solid.from_walk, a.walk, a.view, a.out)))
    y = ms.add_parser("guide", help="i fotogrammi 3D sopra cui si ridisegna: non si mostrano mai")
    y.add_argument("spec", help="references/solido.example.json"); y.add_argument("--out", required=True); y.add_argument("--only", type=int, nargs="*")
    y.set_defaults(fn=lambda a: out(_friendly(solid.guide, a.spec, a.out, a.only)))
    y = ms.add_parser("job", help="il lavoro per gfx redraw: ogni fotogramma sopra alla sua guida")
    y.add_argument("spec"); y.add_argument("guide", help="cartella scritta da gfx solid guide"); y.add_argument("--out", required=True, help="job.json: accanto nascono in/ e raw/")
    y.add_argument("--who", required=True, help="in inglese: chi e', vestiti, posa a parole, quante mani e scarpe si vedono"); y.add_argument("--portrait", help="primo piano del volto, mai la figura intera")
    y.add_argument("--character", help="scheda del personaggio (gfx pose-card)"); y.add_argument("--notes", help='JSON {"9": "words added to the request of that frame"}')
    y.set_defaults(fn=lambda a: out(_friendly(solid.job, a.spec, a.guide, a.out, a.who, a.portrait, a.character, notes=json.load(open(a.notes, encoding="utf-8")) if a.notes else None)))
    y = ms.add_parser("finish", help="disegni del modello -> tela della guida, colori del gioco, ombre del solido, volto approvato")
    y.add_argument("spec"); y.add_argument("job"); y.add_argument("--out", required=True); y.set_defaults(fn=lambda a: out(_friendly(solid.finish, a.spec, a.job, a.out)))
    y = ms.add_parser("shade", help="tiene linee e forme disegnate, prende le ombre dal corpo 3D")
    y.add_argument("spec"); y.add_argument("drawn", help="cartella con 00.png, 01.png ..."); y.add_argument("--out", required=True); y.set_defaults(fn=lambda a: out(_friendly(solid.shade, a.spec, a.drawn, a.out)))
    y = ms.add_parser("face", help="porta il volto approvato sulla testa che cammina; --still: senza movimento proprio")
    y.add_argument("spec"); y.add_argument("drawn"); y.add_argument("--out", required=True); y.add_argument("--still", action="store_true")
    y.set_defaults(fn=lambda a: out(_friendly(solid.face, a.spec, a.drawn, a.out, 0. if a.still else 1.)))
    y = ms.add_parser("steady", help="quanto salta la luce tra un fotogramma e il successivo: si confronta prima e dopo shade")
    y.add_argument("drawn"); y.add_argument("--frames", type=int, default=24); y.set_defaults(fn=lambda a: out(_friendly(solid.steady, a.drawn, a.frames)))
    x = sg.add_parser("drape", help="pochi disegni, tutta la camminata: i disegni si stendono sul modello 3D completo e passano a tutte le pose lungo la stoffa (skill solid-body)")
    ms = x.add_subparsers(dest="step", required=True)
    y = ms.add_parser("plan", help="quali pose conviene disegnare, prima di disegnarle: di solito due per vista")
    y.add_argument("spec", help="references/drape.example.json"); y.add_argument("--gain", type=float, default=.02, help="una posa in più deve scoprire almeno questa parte della figura"); y.add_argument("--most", type=int, default=4)
    y.add_argument("--avoid", nargs="+", metavar="vista:posa", help="pose che il ridisegno non tiene")
    y.set_defaults(fn=lambda a: out(_friendly(drape.plan, a.spec, a.gain, a.most, None, a.avoid)))
    y = ms.add_parser("guide", help="la guida a china di ogni posa: contorni esatti, colori piatti")
    y.add_argument("spec"); y.add_argument("--out", required=True); y.add_argument("--only", nargs="*", metavar="vista:posa"); y.set_defaults(fn=lambda a: out(_friendly(drape.guide, a.spec, a.out, a.only)))
    y = ms.add_parser("job", help="il lavoro per gfx redraw: guida, disegno approvato della vista, fotogramma del gioco (mai più di tre immagini)")
    y.add_argument("spec"); y.add_argument("guides", help="cartella scritta da gfx drape guide"); y.add_argument("--out", required=True); y.add_argument("--only", nargs="+", required=True, metavar="vista:posa", help="quelle scelte da plan")
    y.add_argument("--with", dest="with_", required=True, help='JSON {"who": {vista: parole in inglese}, "approved": {vista: immagine}, "old": {vista: immagine o {posa: immagine}}}, percorsi dalla cartella corrente')
    y.add_argument("--seed", type=int, default=3); y.add_argument("--character", help="scheda del personaggio (gfx pose-card)")
    y.set_defaults(fn=lambda a: out(_friendly(lambda: drape.job(a.spec, a.guides, a.out, a.only, seed=a.seed, character=a.character, **json.load(open(a.with_, encoding="utf-8"))))))
    y = ms.add_parser("check", help="i disegni che non hanno tenuto la posa, parte per parte (braccia dritte, mani in più, scarpe fuori posto)")
    y.add_argument("spec"); y.add_argument("--least", type=float, default=.6); y.set_defaults(fn=lambda a: out(_friendly(drape.check, a.spec, a.least)))
    y = ms.add_parser("finish", help="tutte le pose dai pochi disegni: ogni parte dal disegno che la mostra meglio, contorni dal modello, testa approvata")
    y.add_argument("spec"); y.add_argument("--out", required=True); y.add_argument("--only", nargs="*", metavar="vista:posa"); y.set_defaults(fn=lambda a: out(_friendly(drape.finish, a.spec, a.out, a.only)))
    y = ms.add_parser("steady", help="quanto cambia lo stesso punto di stoffa da una posa alla successiva: i picchi si vedono come scatti")
    y.add_argument("spec"); y.add_argument("drawn", help="cartella scritta da finish"); y.set_defaults(fn=lambda a: out(_friendly(drape.steady, a.spec, a.drawn)))
    x = sg.add_parser("turnhead", help="la testa tra due viste approvate (rotazioni, passo in diagonale) senza ridisegnarla: parti dei disegni approvati portate dove le mette il giro (skill solid-body)")
    x.add_argument("spec", help="references/turnhead.example.json"); x.add_argument("--out", required=True); x.add_argument("--only", nargs="*", metavar="vista")
    x.set_defaults(fn=lambda a: out(_friendly(turnhead.turn, a.spec, a.out, a.only)))
    x = sg.add_parser("glance", help="cammina guardandosi intorno: la testa disegnata, una sola, gira di pochi gradi scivolando sul suo volume, uguale in ogni direzione (skill solid-body)")
    x.add_argument("done", help="cartella dei disegni finiti di un ciclo, tutti con la stessa testa"); x.add_argument("--tall", type=float, required=True, help="pixel dalla cima della testa al mento")
    x.add_argument("--degrees", type=float, default=12., help="per parte; 12 si nota e resta naturale"); x.add_argument("--peak", type=float, default=0., help="fotogramma in cui lo sguardo e' piu' lontano: lo stesso in tutte le viste")
    x.add_argument("--turns", type=int, default=1); x.add_argument("--only", nargs="*", type=int)
    x.set_defaults(fn=lambda a: out(_friendly(turnhead.glance, a.done, a.tall, a.degrees, a.peak, a.turns, a.only)))
    x = sg.add_parser("mocap", help="una camminata vera (.bvh) ridotta a un ciclo medio che si chiude, e le sue misure: si sceglie quella più vicina al personaggio")
    x.add_argument("files", nargs="+"); x.add_argument("--save", help="cartella: un .npz per file, con le rotazioni di ogni osso (x avanti, y sinistra, z in alto)")
    x.set_defaults(fn=lambda a: out(_friendly(mocap.measure, a.files, a.save)))
    x = sg.add_parser("follow", help="capelli, gonne, mantelli e pance che seguono il corpo in ritardo, su disegni senza scheletro (dentro gfx walk basta `follow` nella vista)")
    x.add_argument("spec", help="references/seguito.example.json")
    x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(_friendly(follow.still, a.spec, a.out)))
    x = sg.add_parser("walk-match", help="quale fase di `gfx walk` è ciascun fotogramma originale della camminata: stesso piede avanti, stesso passo")
    x.add_argument("phases", help="cartella delle fasi (gfx walk --frames 24)")
    x.add_argument("originals", nargs="+", help="fotogrammi .raw nell'ordine del passo, senza quello fermo")
    x.add_argument("--out", help="cartella dove copiare le fasi scelte")
    x.set_defaults(fn=lambda a: out(_friendly(walkmatch.match, a.originals, a.phases, a.out)))
    x = sg.add_parser("pack-fill", help="aggiunge al pacchetto i fotogrammi ingranditi che mancano, senza toccare quelli già presenti")
    x.add_argument("raw", help="cartella degli originali <chiave>.raw"); x.add_argument("hd", help="cartella degli ingranditi <chiave>.png")
    x.add_argument("--out", required=True, help="remaster/gfx/spr"); x.add_argument("--replace", help="cartella degli ingranditi di prima: quelli rimasti tali e quali nel pacchetto lasciano il posto ai nuovi (dopo gfx details)")
    x.set_defaults(fn=lambda a: out(_friendly(framepack.fill, a.raw, a.hd, a.out, replace=a.replace)))
    x = sg.add_parser("train-set", help="raccoglie le immagini approvate e bocciate nelle revisioni per addestrare un modello su misura")
    x.add_argument("spec"); x.add_argument("--out", required=True); x.add_argument("--size", type=int, default=1024)
    x.set_defaults(fn=lambda a: out(trainset.build(a.spec, a.out, a.size)))
    x = sg.add_parser("model-card", help="scheda per Hugging Face del modello da addestrare, dai dati di `train-set`; dice se bastano")
    x.add_argument("folder", help="cartella scritta da train-set"); x.add_argument("--subject", default="stile"); x.add_argument("--name", required=True)
    x.add_argument("--out", required=True); x.add_argument("--base", default="FLUX.2 klein base 4B"); x.add_argument("--licence", help="solo con immagini proprie o libere")
    x.add_argument("--no-real-people", action="store_true", help="dichiarazione dell'autore: nelle immagini non c'è nessuna persona reale")
    x.set_defaults(fn=lambda a: out(_friendly(trainset.card, a.folder, a.subject, a.out, a.name, a.base, a.licence, a.no_real_people)))
    x = sg.add_parser("details", help="dettagli persi nell'ingrandimento (occhi, puntini, rivetti, scritte): controlla e, con --out, rimette quelli dell'originale")
    x.add_argument("originals", help="cartella degli originali, .raw o .png")
    x.add_argument("enlarged", help="cartella degli ingrandimenti .png, stessi nomi")
    x.add_argument("--out", help="cartella dei corretti (può essere quella degli ingrandimenti)")
    x.add_argument("--sheet", help="foglio originale | ingrandito | corretto dei casi peggiori")
    x.add_argument("--report", help="elenco completo in JSON")
    x.set_defaults(fn=lambda a: out(_friendly(details.run, a.originals, a.enlarged, a.out, a.sheet, a.report)))
    x = sg.add_parser("pose-card", help="scheda di posa: cosa fanno mani, braccia, testa nell'originale, prima e dopo il ridisegno")
    x.add_argument("action", choices=["identity", "faces", "read", "prompt", "recolour", "audit", "confirm"])
    x.add_argument("card", help="scheda JSON del personaggio")
    x.add_argument("ids", nargs="*", help="pose (vuoto = tutte, dove ha senso); recolour: il disegno; faces: numeri dei volti")
    x.add_argument("--out", help="read e audit: foglio da guardare; identity e faces: riferimento per il modello; recolour: disegno corretto")
    x.add_argument("--by", help="confirm: chi ha guardato")
    x.add_argument("--mark", nargs="*", default=[], help="recolour: segni troppo piccoli per il modello, x,y,diametro,#colore (un neo, un orecchino)")
    x.set_defaults(fn=lambda a: out(_friendly(lambda: (a.action == "prompt" and os.path.exists(project.FILE) and platforms.stretch_of(project.load(".")),
                                                    posecard.command(a.action, a.card, a.ids, a.out, a.by, a.mark))[1])))
    x = sg.add_parser("closeups-find", help="cerca in tutto l'estratto i disegni più dettagliati di una figura: volti che parlano, primi piani, schermate")
    x.add_argument("figure", help="sprite originale (.raw o .png trasparente)"); x.add_argument("places", nargs="+", help="cartelle o file dove cercare")
    x.add_argument("--part", choices=list(closeups.PARTS), default="head"); x.add_argument("--out", required=True); x.add_argument("--sheet", help="foglio da guardare")
    x.set_defaults(fn=lambda a: out(_friendly(closeups.find, a.figure, a.places, a.out, a.part, a.sheet)))
    x = sg.add_parser("closeups", help="primo giro, sugli elementi più dettagliati della scheda: job (prepara), rank (classifica i semi), choose (ne sceglie uno), graft (prende una linea da un altro), recolour (colori del gioco nelle forme nuove), check (confronta), confirm (chi ha guardato)")
    x.add_argument("action", choices=["job", "rank", "choose", "graft", "recolour", "check", "confirm"]); x.add_argument("card"); x.add_argument("ids", nargs="*", help="f0 f1... volti, c0 c1... primi piani")
    x.add_argument("--out", help="job: cartella del giro; rank, check: foglio"); x.add_argument("--by")
    x.add_argument("--seeds", nargs="+", type=int, default=[], help="job: un tentativo per seme; choose, graft: il seme da cui si prende")
    x.add_argument("--zone", nargs="+", default=[], metavar="X0,Y0,X1,Y1", help="graft: riquadri nei pixel dell'originale; altri 4 numeri = riquadro più stretto da cui prendere")
    x.set_defaults(fn=lambda a: out(_friendly(closeups.command, a.action, a.card, a.ids, a.out, a.by, a.seeds, [[float(v) for v in z.split(",")] for z in a.zone])))
    x = sg.add_parser("relight", help="luci, riflessi e ombre calcolati dalle maschere del gioco")
    x.add_argument("src"); x.add_argument("spec"); x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(_friendly(lighting.apply, a.src, a.spec, a.out)))
    x = sg.add_parser("tone", help="riporta i toni lenti dell'originale su un fondale ridisegnato")
    x.add_argument("new"); x.add_argument("ref", help="originale ingrandito"); x.add_argument("--out", required=True)
    x.add_argument("--strength", type=float, default=.7); x.set_defaults(fn=lambda a: out(lighting.tone(a.new, a.ref, a.out, a.strength)))
    x = sg.add_parser("faithful", help="ridisegno senza libertà: colori e contenuto dell'originale, tratto nuovo solo dove le forme coincidono")
    x.add_argument("new"); x.add_argument("ref", help="originale ingrandito"); x.add_argument("--out", required=True)
    x.add_argument("--low", type=float, default=.09, help="differenza sotto cui resta il ridisegno"); x.add_argument("--high", type=float, default=.15, help="differenza sopra cui torna l'originale")
    x.add_argument("--sigma", type=float, default=.0075, help="quanto sono lenti i colori ripresi, in frazione della larghezza: .02 non lascia bordi chiari")
    x.add_argument("--restore", nargs="*", default=[], metavar="X0,Y0,X1,Y1", help="zone da riprendere dall'originale, in frazioni dell'immagine")
    x.set_defaults(fn=lambda a: out(_friendly(lighting.faithful, a.new, a.ref, a.out, a.low, a.high, a.sigma, restore=[[float(v) for v in z.split(",")] for z in a.restore])))
    x = sg.add_parser("match-colors", help="riporta i colori di una posa a quelli della posa approvata, materiale per materiale")
    x.add_argument("new"); x.add_argument("ref"); x.add_argument("--colors", nargs="+", required=True, help="es. '#4a90b6' '#fb803d'")
    x.add_argument("--out", required=True); x.add_argument("--reach", type=float, default=60)
    x.set_defaults(fn=lambda a: out(lighting.regions(a.new, a.ref, a.colors, a.out, a.reach)))
    x = sg.add_parser("redraw", help="ridisegno locale e gratuito con più riferimenti (FLUX.2 klein 4B su CPU)")
    x.add_argument("job"); x.add_argument("--model", default=os.environ.get("REMASTER_MODEL_KLEIN"), help="cartella locale dei pesi; default REMASTER_MODEL_KLEIN")
    x.add_argument("--threads", type=int); x.add_argument("--dry-run", action="store_true", help="controlla il lavoro senza caricare il modello")
    x.add_argument("--resume", action="store_true", help="salta le immagini che ci sono già")
    x.add_argument("--card", metavar="CARTELLA", help="usa la scheda video con stable-diffusion.cpp (bin/sd-cli e i pesi .gguf): bastano 3 GB"); x.add_argument("--vram", type=float, default=2.36, help="GB che il programma può usare")
    x.set_defaults(fn=lambda a: out({"images": klein.plan(a.job)} if a.dry_run else _friendly(klein.redraw_card, a.job, a.card, a.vram, a.resume) if a.card else klein.redraw(a.job, _klein(a.model), a.threads, a.resume)))

    s = g.add_parser("font", help="atlanti font HD")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("build"); x.add_argument("ttf"); x.add_argument("--name", required=True); x.add_argument("--out", default="remaster/fonts")
    x.add_argument("--size", type=int, default=36); x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3")
    x.add_argument("--codepage", default="auto:cp850"); x.add_argument("--outline", type=int, default=0)
    x.set_defaults(fn=cmd_font)
    x = sg.add_parser("from-bitmap", help="HD dei font bitmap originali (3x, angoli vivi)")
    x.add_argument("src", help="dump del font: JSON o cartella di PNG indicizzati <hex>.png")
    x.add_argument("--name", required=True); x.add_argument("--out", default="remaster/fonts")
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--codepage", default="cp437", help="tabella dei glifi del font (non sempre quella dei testi)")
    x.add_argument("--extra-edition", help="dump dello stesso font da un'altra edizione dell'utente")
    x.add_argument("--compose-accents", action="store_true",
                   help="costruisce le accentate mancanti e rifà le maiuscole accorciate a piena altezza")
    x.add_argument("--texts", nargs="*", default=[], help="testi (TSV) i cui caratteri vanno garantiti")
    x.add_argument("--reserve", default="", help="codici hex usati dal motore, separati da virgola")
    x.add_argument("--slot-codepage", default="cp850")
    x.set_defaults(fn=cmd_font_bitmap)
    x = sg.add_parser("coverage", help="caratteri dei testi coperti da charmap e atlanti")
    x.add_argument("fonts"); x.add_argument("--texts", nargs="+", required=True)
    x.set_defaults(fn=cmd_font_coverage)

    s = g.add_parser("widescreen", help="16:9")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("geometry"); x.add_argument("--w", type=int, required=True); x.add_argument("--h", type=int, required=True)
    x.add_argument("--par", type=float, default=1.0, help="allungamento verticale del pixel: 1.0 quadrati (default); altro solo se deciso con `aspect`")
    x.add_argument("--aspect", default="16:9", help="finestra: 16:9 (default), 20:9 per i telefoni")
    x.set_defaults(fn=lambda a: out(widescreen.geometry(a.w, a.h, a.par, _friendly(widescreen.parse_aspect, a.aspect))))
    x = sg.add_parser("aspect", help="proporzione del pixel: candidata da piattaforma, risoluzione, anno, tipo di arte")
    x.add_argument("--platform", required=True); x.add_argument("--w", type=int, required=True); x.add_argument("--h", type=int, required=True)
    x.add_argument("--year", type=int); x.add_argument("--art", choices=["pixel", "digitized"])
    x.set_defaults(fn=lambda a: out(platforms.pixel_aspect(a.platform, a.w, a.h, a.year, a.art)))
    x = sg.add_parser("aspect-auto", help="proporzione del pixel decisa da sola (tabella + forme rotonde misurate nel dump + misure); chiede solo nei casi dubbi")
    x.add_argument("--platform", required=True); x.add_argument("--w", type=int, required=True); x.add_argument("--h", type=int, required=True)
    x.add_argument("--year", type=int); x.add_argument("--art", choices=["pixel", "digitized"])
    x.add_argument("--evidence", nargs="+", help="cartelle o immagini del dump (fondali, oggetti, icone) dove cercare forme rotonde")
    x.add_argument("--measure", nargs="+", help="JSON salvati da `aspect-measure`")
    x.add_argument("--sheet", default="review/aspect.png", help="foglio di confronto (prodotto solo se si deve chiedere)")
    x.add_argument("--record", action="store_true", help="scrive graphics.pixel_aspect in remaster.json (e la decisione, se automatica)")
    x.set_defaults(fn=cmd_aspect_auto)
    x = sg.add_parser("aspect-decide", help="registra la scelta dell'utente quando aspect-auto ha lasciato un dubbio; una misura successiva non la cambia")
    x.add_argument("stretch", type=float, help="1 pixel quadrati, 1.2 monitor 4:3 a 320x200")
    x.add_argument("--why", required=True, help="parole dell'utente e che cosa gli è stato mostrato")
    x.set_defaults(fn=cmd_aspect_decide)
    x = sg.add_parser("aspect-verify", help="la proporzione decisa vale davvero nel motore e sullo schermo? (obbligatorio prima di disegnare e prima di un rilascio)")
    x.add_argument("--w", type=int, required=True, help="colonne mostrate, bande comprese"); x.add_argument("--h", type=int, required=True)
    x.add_argument("--engine", nargs="+", default=[], help="patch o sorgenti dove si imposta pixelAspect"); x.add_argument("--shots", nargs="+", default=[], help="schermate del remaster in gioco")
    x.set_defaults(fn=cmd_aspect_verify)
    for name, back, text in (("to-display", False, "riferimenti e guide come li vedrà il giocatore: si disegna solo qui"), ("to-pack", True, "disegno finito → pixel del pacchetto: la correzione del motore lo rimette com'era")):
        x = sg.add_parser(name, help=text)
        x.add_argument("image"); x.add_argument("--out", required=True); x.add_argument("--stretch", type=float, help="predefinito: quello deciso in remaster.json")
        x.add_argument("--size", help="LxA esatti dell'immagine nel pacchetto")
        x.set_defaults(fn=lambda a, back=back: out(_friendly(lambda: platforms.to_display(a.image, a.out, a.stretch or platforms.stretch_of(project.load(".")), back,
                                                                                         [int(v) for v in a.size.lower().split("x")] if a.size else None))))
    x = sg.add_parser("aspect-sheet", help="stesse scene a pixel quadrati e allungati, affiancate")
    x.add_argument("images", nargs="+"); x.add_argument("--out", default="review/aspect.png")
    x.add_argument("--stretch", type=float, nargs="+", default=[1.0, 1.2])
    x.set_defaults(fn=lambda a: out(platforms.aspect_sheet(a.images, a.out, tuple(a.stretch))))
    x = sg.add_parser("aspect-measure", help="misura larghezza/altezza di una forma rotonda (disco, ruota, luna)")
    x.add_argument("images", nargs="+"); x.add_argument("--compose", help="CxR: ricompone più immagini in griglia (es. 2x2)")
    x.add_argument("--box", help="x,y,w,h attorno alla forma"); x.add_argument("--color", help="#rrggbb della forma")
    x.add_argument("--tolerance", type=int, default=40); x.add_argument("--out", help="immagine con il riquadro misurato")
    x.set_defaults(fn=lambda a: out(platforms.aspect_measure(
        a.images, tuple(int(v) for v in a.compose.lower().split("x")) if a.compose else None,
        tuple(int(v) for v in a.box.split(",")) if a.box else None, a.color, a.tolerance, out_path=a.out)))
    x = sg.add_parser("classify"); x.add_argument("src"); x.add_argument("--screen-w", type=int, required=True)
    x.add_argument("--screen-h", type=int, required=True); x.add_argument("--par", type=float, default=1.0)
    x.add_argument("--aspect", default="16:9", help="bande per la finestra più larga, es. 20:9: il motore ne ritaglia il 16:9")
    x.add_argument("--out", default="analysis/widescreen-plan.json")
    x.add_argument("--names", help="JSON {scena: nome della stanza} (default: <src>/names.json)")
    x.add_argument("--playfield-h", type=int, help="altezza dell'area di gioco (default: l'altezza più comune dei fondali)")
    x.set_defaults(fn=lambda a: out((lambda pl: {"counts": pl["counts"], "ui_bar": pl["ui_bar"], "plan": a.out})(
        widescreen.classify(a.src, a.screen_w, a.screen_h, a.par, a.out, a.names, a.playfield_h,
                            _friendly(widescreen.parse_aspect, a.aspect)))))
    x = sg.add_parser("bar-rows", help="righe fisse dell'interfaccia (verbi, inventario, cornici) da catture 4:3 di stanze diverse")
    x.add_argument("captures", nargs="+"); x.add_argument("--tol", type=int, default=8)
    x.set_defaults(fn=lambda a: out(widescreen.fixed_rows(a.captures, a.tol)))
    x = sg.add_parser("bar-check", help="catture 16:9: barra fissa rimasta 4:3 con bande nere accanto?")
    x.add_argument("captures", nargs="+"); x.add_argument("--screen-w", type=int, required=True)
    x.add_argument("--screen-h", type=int, required=True); x.add_argument("--playfield-h", type=int, required=True)
    x.add_argument("--par", type=float, default=1.0)
    x.set_defaults(fn=lambda a: out(widescreen.bar_check(a.captures, a.screen_w, a.screen_h, a.playfield_h, a.par)))
    x = sg.add_parser("paths", help="dal log del motore (livello 5): dove persone e veicoli attraversano il bordo di ogni stanza, prima di disegnare le bande")
    x.add_argument("logs", nargs="+"); x.add_argument("--w", type=int, required=True, help="larghezza dello schermo originale")
    x.add_argument("--out", default="analysis/paths.json"); x.set_defaults(fn=cmd_wide_paths)
    x = sg.add_parser("status", help="quali bande vanno davvero rifatte: bastano, strette, mancanti, immagine persa. Da rilanciare quando cambia proporzione o finestra")
    x.add_argument("bg", help="cartella dei fondali del pacchetto"); x.add_argument("--w", type=int, default=320); x.add_argument("--h", type=int, default=200)
    x.add_argument("--aspect", default="16:9"); x.add_argument("--side", type=int, help="colonne per lato, senza calcolarle")
    x.add_argument("--scenes", nargs="*"); x.add_argument("--fixed", nargs="*", default=[], help="scene che restano 4:3")
    x.set_defaults(fn=cmd_wide_status)
    x = sg.add_parser("canvas", help="pagina larga da dare al modello locale: la scena al suo posto, in grigio ciò che manca")
    x.add_argument("src"); x.add_argument("--out", required=True); x.add_argument("--side", type=int, required=True, help="pixel per lato, alla scala dell'immagine")
    x.add_argument("--size", help="LxA a cui lavora il modello, multipli di 16"); x.add_argument("--vignette", action="store_true", help="stanza a riquadro su nero: si dipinge anche il nero")
    x.set_defaults(fn=lambda a: out(_friendly(outpaint.canvas, a.src, a.out, a.side, [int(v) for v in a.size.split("x")] if a.size else None, a.vignette)))
    x = sg.add_parser("axis", help="il centro di un edificio tagliato dal bordo, misurato su porta, insegna o finestre")
    x.add_argument("img"); x.add_argument("--box", required=True, help="x0,y0,x1,y1 sulla parte simmetrica che si vede"); x.set_defaults(fn=cmd_wide_axis)
    x = sg.add_parser("mirror", help="bozza larga: ogni edificio tagliato si completa rispetto al SUO asse e finisce, poi cielo e terra (la rifinisce il modello)")
    x.add_argument("src"); x.add_argument("--out", required=True); x.add_argument("--side", type=int, required=True)
    x.add_argument("--spec", required=True, help="JSON o file: references/simmetria.example.json"); x.add_argument("--size", help="LxA a cui lavora il modello")
    x.set_defaults(fn=lambda a: out(_friendly(symmetry.mirror, a.src, a.out, a.side, json.load(open(a.spec, encoding="utf-8")) if os.path.exists(a.spec) else json.loads(a.spec),
                                              [int(v) for v in a.size.split("x")] if a.size else None)))
    x = sg.add_parser("repeat", help="strade, recinti, file di colonne: continua ciò che la scena già ripete, dritto e senza inventare (niente modello)")
    x.add_argument("src"); x.add_argument("--out", required=True); x.add_argument("--side", type=int, required=True)
    x.add_argument("--bands", required=True, help='JSON o file: [{"rows": [y0,y1], "inside": [x0,x1], "period": n, "from": x, "sky": true}]; senza period si misura')
    x.add_argument("--sky", help='JSON [[r,g,b],[r,g,b]]: cielo al posto del nero nelle righe con "sky"')
    x.set_defaults(fn=lambda a: out(_friendly(outpaint.repeat, a.src, a.out, a.side, json.load(open(a.bands, encoding="utf-8")) if os.path.exists(a.bands) else json.loads(a.bands),
                                              json.loads(a.sky) if a.sky else None)))
    x = sg.add_parser("joints", help="le giunzioni tengono? Dove la scena originale finisce davvero (anche una striscia su nero) e quanto cambia lì il disegno")
    x.add_argument("wide", nargs="+"); x.add_argument("--src", required=True, help="cartella dei disegni 4:3 con gli stessi nomi")
    x.add_argument("--side", type=int, required=True, help="colonne aggiunte per lato, nei pixel dell'immagine larga")
    x.add_argument("--warn", type=float, default=2.0); x.set_defaults(fn=cmd_wide_joints)
    x = sg.add_parser("vanish", help="punto di fuga di una parete, dalle sue assi o dai suoi mattoni")
    x.add_argument("img"); x.add_argument("--box", required=True, help="x0,y0,x1,y1 su un pezzo di parete pulito"); x.set_defaults(fn=cmd_wide_vanish)
    x = sg.add_parser("wall", help="continua una parete verso chi guarda, dal suo bordo fino al lato dell'immagine")
    x.add_argument("img", help="immagine larga"); x.add_argument("--out", required=True); x.add_argument("--mirror", action="store_true", help="lato destro (le misure sono sull'immagine specchiata)")
    x.add_argument("--spec", required=True, help='JSON o file: {"edge", "point": [x,y], "course", "start", "colour": [r,g,b], "joint", "top", "foot"}')
    x.set_defaults(fn=cmd_wide_wall)
    x = sg.add_parser("turn", help="acqua, insegne e lampadine animate ruotando la tavolozza: la mappa che le fa muovere anche nelle bande (<scena>.wide.turn)")
    x.add_argument("index", help="fondale originale a 8 bit: PNG con tavolozza, o byte grezzi con --w e --h"); x.add_argument("--w", type=int, default=320); x.add_argument("--h", type=int, default=200)
    x.add_argument("--colours", required=True, help="voci della tavolozza che ruotano, es. 24-28,30-31"); x.add_argument("--wide", required=True, help="immagine larga PRIMA delle luci")
    x.add_argument("--side", type=int, required=True, help="colonne originali aggiunte per lato"); x.add_argument("--out", required=True)
    x.add_argument("--box", action="append", help="x0,y0,x1,y1 sull'immagine larga: solo lì (si ripete)"); x.add_argument("--period", type=int, help="passo di ciò che è in fila, es. lampadine")
    x.set_defaults(fn=cmd_wide_turn)
    x = sg.add_parser("merge", help="scena larga: al centro il disegno approvato, attorno solo la parte nuova con i colori accordati")
    x.add_argument("src"); x.add_argument("painted", help="risposta del modello"); x.add_argument("--out", required=True)
    x.add_argument("--side", type=int, required=True); x.add_argument("--vignette", action="store_true")
    x.add_argument("--erase", nargs="*", default=[], metavar="X0,Y0,X1,Y1", help="piccole cose inventate da togliere, in frazioni della scena larga")
    x.add_argument("--original", help="originale ingrandito: scrive anche <out>.ref.png, il riferimento largo per `gfx faithful`")
    x.set_defaults(fn=lambda a: out(_friendly(outpaint.merge, a.src, a.painted, a.out, a.side, a.vignette, erase=[[float(v) for v in z.split(",")] for z in a.erase], original=a.original)))
    x = sg.add_parser("extend", help="varianti delle bande: LaMa 1x, LaMa+quilting, ricette, (fal.ai solo se approvato), bordi")
    x.add_argument("plan"); x.add_argument("--hd", required=True); x.add_argument("--out", default="review/widescreen")
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3"); x.add_argument("--recipe")
    x.add_argument("--lama", help="modello LaMa TorchScript (big-lama.pt): bande dipinte a 1x e poi ingrandite")
    x.add_argument("--no-quilt", action="store_true", help="senza la variante LaMa + quilting")
    x.add_argument("--no-sharpen", action="store_true")
    x.add_argument("--recipes", help='JSON {scena: {"kind": "rows"|"shift"|"vanish", ...}} per le stanze residue')
    x.add_argument("--only", nargs="*", help="solo queste scene")
    x.add_argument("--fal", action="store_true", help="aggiungi la variante fal.ai (a pagamento)")
    x.add_argument("--approved-images", type=int, default=0, help="immagini fal.ai approvate dall'utente per questo lotto")
    x.add_argument("--model", help="upscaler delle bande, lo stesso dei fondali (default REMASTER_MODEL_BG)")
    x.set_defaults(fn=cmd_ws_extend)
    x = sg.add_parser("fal-estimate", help="preventivo gratuito delle bande con fal.ai")
    x.add_argument("--plan", default="analysis/widescreen-plan.json"); x.add_argument("--scenes", type=int)
    x.add_argument("--attempts", type=int, default=2); x.add_argument("--price", type=float, default=falai.PRICE_USD)
    x.set_defaults(fn=cmd_fal_estimate)
    x.add_argument("--sides", type=int, choices=[1, 2], help="immagini per scena (default: dal piano; 2 = bande larghe, una per lato)")
    x = sg.add_parser("cut-sprites", help="sprite tagliati al bordo o parcheggiati fuori schermo che nelle bande si vedono")
    x.add_argument("draws", help="TSV «scena sprite x y» scritto dal driver nel giro di tutte le stanze")
    x.add_argument("--sprites", required=True, help="cartella dei PNG degli sprite originali")
    x.add_argument("--screen-w", type=int, required=True)
    x.add_argument("--side", type=int, required=True, help="banda per lato, in pixel di gioco (`widescreen geometry`)")
    x.add_argument("--scene-w", help="JSON {scena: larghezza} delle stanze più larghe dello schermo")
    x.set_defaults(fn=lambda a: _test(_friendly(widescreen.cut_sprites, a.draws, a.sprites, a.screen_w, a.side, 4,
                                                _json(a.scene_w) if a.scene_w else None)))
    x = sg.add_parser("extend-mask", help="maschera di un effetto di scena portata nelle bande (proposta da guardare)")
    x.add_argument("picture", help="fondale allargato"); x.add_argument("mask", help="maschera del centro")
    x.add_argument("--left", type=int, required=True); x.add_argument("--right", type=int, required=True)
    x.add_argument("--out", required=True)
    x.set_defaults(fn=cmd_extend_mask)
    x = sg.add_parser("check", help="band_check e indice di nitidezza di un'immagine 16:9")
    x.add_argument("image"); x.add_argument("--left", type=int, required=True); x.add_argument("--right", type=int, required=True)
    x.set_defaults(fn=cmd_ws_check)
    x = sg.add_parser("apply"); x.add_argument("decisions"); x.add_argument("--plan", default="analysis/widescreen-plan.json")
    x.add_argument("--variants", default="review/widescreen"); x.add_argument("--out", default="remaster/gfx/bg")
    x.set_defaults(fn=lambda a: out(widescreen.apply_decisions(a.plan, a.decisions, a.variants, a.out)))

    s = g.add_parser("video", help="filmati: analisi, upscale fotogramma per fotogramma, ricodifica")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("probe", help="formato, risoluzione, fps, durata, audio (ffprobe) e stima dei tempi su CPU")
    x.add_argument("file"); x.set_defaults(fn=lambda a: out(video.probe(a.file)))
    x = sg.add_parser("upscale", help="fotogrammi 1:1, upscale deterministico con riuso dei fotogrammi identici, "
                                      "ricodifica con l'audio originale")
    x.add_argument("src", help="file video letto da ffmpeg, oppure cartella di PNG numerati (dump del motore)")
    x.add_argument("--out", required=True, help=".mkv / .mp4 (H.264) oppure .ogv (Theora)")
    x.add_argument("--scale", type=int, default=None, help="default: graphics.scale del progetto, altrimenti 3")
    x.add_argument("--model", help="pesi spandrel o modello ncnn; default REMASTER_MODEL_BG (come i fondali)")
    x.add_argument("--fps", help="obbligatorio per una cartella di PNG (es. 15 o 30000/1001)")
    x.add_argument("--audio", help="file audio separato (cartella di PNG) o sostitutivo")
    x.add_argument("--work", help="cartella di lavoro (default <out>.work): ripartibile")
    x.add_argument("--crf", type=int, default=12); x.add_argument("--pix-fmt", default="yuv420p",
                                                                 choices=["yuv444p", "yuv420p"])
    x.add_argument("--max-frames", type=int, help="solo i primi N fotogrammi (prova)")
    x.add_argument("--clean", action="store_true", help="cancella la cartella di lavoro alla fine")
    x.add_argument("--interpolate", action="store_true", help=argparse.SUPPRESS)
    x.set_defaults(fn=cmd_video_upscale)

    s = g.add_parser("review", help="pagine HTML di revisione")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("gallery"); x.add_argument("--widescreen", required=True); x.add_argument("--variants", default="review/widescreen")
    x.add_argument("--out", default="review/widescreen.html"); x.add_argument("--title", default="Revisione 16:9")
    x.set_defaults(fn=lambda a: out(review.widescreen_gallery(a.widescreen, a.variants, a.out, a.title)))
    x = sg.add_parser("sheet", help="tante immagini in un foglio solo con i nomi: si guarda una volta invece di aprirle una per una")
    x.add_argument("images", nargs="+"); x.add_argument("--out", required=True); x.add_argument("--cols", type=int, default=4)
    x.add_argument("--thumb", type=int, default=480); x.add_argument("--crop", help="x0,y0,x1,y1 uguale per tutte, es. solo ciò che si vede in 16:9")
    x.set_defaults(fn=cmd_review_sheet)
    x = sg.add_parser("diff", help="regressione visiva: schermate con lo stesso nome in due passate")
    x.add_argument("before"); x.add_argument("after"); x.add_argument("--out", default="review/diff.html")
    x.add_argument("--threshold", type=float, default=0.002)
    x.set_defaults(fn=lambda a: out(review.diff_dirs(a.before, a.after, a.out, a.threshold)))
    x = sg.add_parser("compare"); x.add_argument("orig"); x.add_argument("hd"); x.add_argument("--out", default="review/compare.html")
    x.set_defaults(fn=cmd_review_compare)
    x = sg.add_parser("choose", help="pagina di scelta tra varianti (immagini, audio, testi): messaggio pronto da incollare")
    x.add_argument("spec", help="JSON: title, items (id, label, note, variants; facoltativi group = titolo sopra la voce, details = testo da aprire, es. un diff)")
    x.add_argument("--out", default="review/scelte.html"); x.add_argument("--title")
    x.set_defaults(fn=lambda a: out(review.choice_page(a.spec, a.out, a.title)))
    x = sg.add_parser("listen", help="pagina d'ascolto (anche da telefono): più versioni audio, giudizio, difetti e nota per ognuna")
    x.add_argument("spec", help="JSON: title, intro, round, tags, groups [{id, title, text, versions [{id, label, note, file}]}]")
    x.add_argument("--out", default="review/ascolto", help="cartella: index.html e audio/")
    x.set_defaults(fn=lambda a: out(_friendly(review.listen_page, a.spec, a.out)))

    s = g.add_parser("text", help="copione, correzioni, traduzioni")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("catalog"); x.add_argument("dump"); x.add_argument("--lang", required=True); x.add_argument("--out", default="text/catalog.tsv")
    x.add_argument("--codepage", default="auto:cp850")
    x.set_defaults(fn=lambda a: out(text.catalog(a.dump, a.lang, a.out, a.codepage)))
    x = sg.add_parser("export"); x.add_argument("catalog"); x.add_argument("--out", required=True); x.add_argument("--source-if-empty", action="store_true")
    x.set_defaults(fn=lambda a: out(text.export_lang(a.catalog, a.out, a.source_if_empty)))
    x = sg.add_parser("check"); x.add_argument("catalog"); x.add_argument("--font", required=True); x.add_argument("--codepage", default="auto:cp850")
    x.set_defaults(fn=lambda a: out(text.check(a.catalog, a.font, a.codepage)))
    x = sg.add_parser("glyphs"); x.add_argument("files", nargs="+")
    x.set_defaults(fn=lambda a: out(text.glyphs(a.files)))
    x = sg.add_parser("accents"); x.add_argument("string")
    x.set_defaults(fn=lambda a: out({"text": text.italian_accents(a.string)}))

    s = g.add_parser("audio", help="musica ed effetti")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("backends"); x.set_defaults(fn=lambda a: out(audio.backends()))
    x = sg.add_parser("scan"); x.add_argument("dir"); x.set_defaults(fn=lambda a: out(audio.scan(a.dir)))
    x = sg.add_parser("midi-classify", help="brani ed effetti tra i MIDI estratti (durata e numero di note)")
    x.add_argument("dir"); x.add_argument("--min-seconds", type=float, default=20.0); x.add_argument("--min-notes", type=int, default=80)
    x.set_defaults(fn=lambda a: out(audio.midi_classify(a.dir, a.min_seconds, a.min_notes)))
    x = sg.add_parser("render-midi"); x.add_argument("mid"); x.add_argument("--soundfont", required=True); x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out({"written": audio.render_midi(a.mid, a.soundfont, a.out)}))
    x = sg.add_parser("master", help="un file a un livello fisso (per prove); per il gioco usa normalize + mix")
    x.add_argument("src"); x.add_argument("dst"); x.add_argument("--lufs", type=float, default=audio.MIX["music"])
    x.add_argument("--denoise", action="store_true"); x.add_argument("--declip", action="store_true")
    x.set_defaults(fn=lambda a: out({"written": audio.master(a.src, a.dst, a.lufs, denoise=a.denoise, declip=a.declip)}))
    x = sg.add_parser("normalize", help="fase 1: misura un gruppo (music, sfx, voice) e calcola i guadagni di normalizzazione")
    x.add_argument("group"); x.add_argument("paths", nargs="+"); x.add_argument("--out", default="analysis/audio-norm.json")
    x.add_argument("--reference", type=float, default=audio.REFERENCE_LUFS); x.add_argument("--policy", choices=["file", "group"])
    x.add_argument("--root", help="cartella di partenza per i nomi (sottocartelle mantenute)")
    x.add_argument("--declip", nargs="*", default=[], help="nomi (o parti di nomi) delle tracce già saturate nell'originale")
    x.add_argument("--loops", help='JSON {nome: [inizio, lunghezza] in campioni}: punti di loop da conservare')
    x.set_defaults(fn=lambda a: out({k: v for k, v in audio.normalize_group(a.group, a.paths, a.out, a.reference, a.policy,
                                                                          root=a.root, declip=a.declip,
                                                                          loops=_json(a.loops) if a.loops else None).items()
                                     if k != "files"}))
    x = sg.add_parser("mix", help="fase 2: livelli tra i gruppi e codifica unica dei file")
    x.add_argument("plan", nargs="?", default="analysis/audio-norm.json"); x.add_argument("--mix", help="audio/mix.json")
    x.add_argument("--out", default="remaster"); x.add_argument("--groups", nargs="*"); x.add_argument("--dry-run", action="store_true")
    # without --mix: audio.mix of remaster.json, then the defaults
    x.set_defaults(fn=lambda a: out(audio.apply_mix(a.plan, a.out, _mix_source(a), a.groups, a.dry_run)))
    x = sg.add_parser("mix-preview", help="prova d'ascolto: musica + effetto + battuta coi guadagni del mix")
    x.add_argument("--voice"); x.add_argument("--music"); x.add_argument("--sfx"); x.add_argument("--mix")
    x.add_argument("--plan", default="analysis/audio-norm.json"); x.add_argument("--out", default="review/mix.ogg")
    x.add_argument("--duration", type=float, default=12.0)
    x.add_argument("--music-offsets", type=float, nargs="+", default=[0.0], help="varianti della musica in dB, es. 0 -3 3")
    x.set_defaults(fn=lambda a: out(audio.mix_preview(a.out, a.voice, a.music, a.sfx, _mix_source(a), a.plan, a.duration,
                                                      tuple(a.music_offsets))))
    x = sg.add_parser("loudness"); x.add_argument("files", nargs="+")
    x.set_defaults(fn=lambda a: out({f: audio.loudness(f) for f in a.files}))
    x = sg.add_parser("sfx"); x.add_argument("dir"); x.add_argument("--out", default="remaster/sfx"); x.add_argument("--rates")
    x.add_argument("--default-rate", type=int, default=11025); x.add_argument("--raw-format", default="u8")
    x.add_argument("--lossless", action="store_true", help="FLAC da livellare poi con normalize + mix")
    x.set_defaults(fn=lambda a: out(audio.sfx_batch(a.dir, a.out, a.rates, a.default_rate, a.raw_format, lossless=a.lossless)))
    x = sg.add_parser("midi-arrange", help="assegna strumenti e raddoppi alle tracce di un MIDI, senza inventare note")
    x.add_argument("mid"); x.add_argument("--parts", required=True, help='JSON {traccia: [{"program": gm, "volume", "pan", "octave", "reverb"}]}')
    x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(_friendly(audio_midi.arrange, a.mid, a.out, _json(a.parts))))
    x = sg.add_parser("notes-heard", help="quante note del MIDI restano riconoscibili in una registrazione (cover di un modello, riarrangiamento)")
    x.add_argument("mid"); x.add_argument("audio", nargs="+", help="il primo è il riferimento: un rendering del MIDI")
    x.add_argument("--start", type=float, default=0.0, help="inizio nel MIDI; gli audio partono da li'"); x.add_argument("--duration", type=float, default=30.0)
    x.add_argument("--limit", type=float, default=0.15, help="calo ammesso per traccia rispetto al riferimento")
    x.set_defaults(fn=lambda a: out(_friendly(audio_midi.heard, a.mid, a.audio, a.start, a.duration, a.limit)))
    x = sg.add_parser("restyle", help="ripassata del timbro con ACE-Step 1.5 locale (acestep.cpp), a pezzi, su un brano già reso dalle note")
    x.add_argument("src"); x.add_argument("--out", required=True); x.add_argument("--caption", required=True, help="strumenti e stile, in inglese")
    x.add_argument("--engine", required=True, help="programma ace-synth compilato"); x.add_argument("--models", required=True, help="cartella dei pesi GGUF")
    x.add_argument("--strength", type=float, default=0.75, help="1 = quasi solo timbro, 0.75 predefinito, 0.5 reinterpreta")
    x.add_argument("--start", type=float, default=0.0); x.add_argument("--duration", type=float); x.add_argument("--chunk", type=float, default=24.0)
    x.add_argument("--overlap", type=float, default=2.0); x.add_argument("--seed", type=int, default=1234)
    x.add_argument("--jobs", type=int, default=1, help="pezzi in parallelo: ~4 GB di memoria l'uno")
    x.add_argument("--work", help="cartella dei pezzi già fatti: un calcolo interrotto riprende da lì")
    x.add_argument("--mode", choices=("timbre", "cover"), default="timbre", help="timbre = stesso suono ripulito; cover = tiene melodia e accordi, strumenti nuovi")
    x.add_argument("--bpm", type=int, default=0); x.add_argument("--key", default="", help='tonalità, es. "A minor"')
    x.set_defaults(fn=lambda a: out(_friendly(audio_restyle.restyle, a.src, a.out, a.caption, a.engine, a.models, a.strength, a.chunk,
                                              a.overlap, a.seed, a.jobs, a.start, a.duration, a.work, mode=a.mode, bpm=a.bpm, key=a.key)))
    x = sg.add_parser("band", help="le note di un MIDI suonate da strumenti veri registrati (SFZ): battiti, accenti, batteria, missaggio")
    x.add_argument("mid"); x.add_argument("spec", help="JSON: strumenti per traccia, tempo, batteria (vedi audio_band.render)"); x.add_argument("--out", required=True)
    x.add_argument("--sampler", required=True, help="programma sfizz_render"); x.add_argument("--only", nargs="*", help="solo queste parti, per controllarle")
    x.set_defaults(fn=lambda a: out(_friendly(audio_band.render, a.mid, a.spec, a.out, a.sampler, a.only)))
    x = sg.add_parser("loop-file", help="brano per il gioco (OGG) che ricomincia senza stacco, con la riga in music/loops.tsv")
    x.add_argument("src"); x.add_argument("--out", required=True); x.add_argument("--period", type=float, required=True, help="secondi da un inizio al successivo")
    x.add_argument("--lead", type=float, default=3.0); x.add_argument("--loops", help="loops.tsv del pacchetto"); x.add_argument("--name")
    x.set_defaults(fn=lambda a: out(_friendly(audio_band.loop_file, a.src, a.out, a.period, a.lead, a.loops, a.name)))
    x = sg.add_parser("chain", help="brano più lungo da più esecuzioni dello stesso arrangiamento, unite sulla battuta")
    x.add_argument("sources", nargs="+"); x.add_argument("--out", required=True); x.add_argument("--period", type=float, required=True, help="secondi da un inizio al successivo, battute intere")
    x.set_defaults(fn=lambda a: out(_friendly(audio_band.chain, a.sources, a.out, a.period)))
    x = sg.add_parser("midi-diagnose", help="musica MIDI dinamica: note e programmi per canale, confronto tra "
                                            "versioni, distribuzione dell'energia per bande")
    x.add_argument("midi", nargs="*", help="uno o più .mid (versioni dello stesso brano per --compare)")
    x.add_argument("--table", help="JSON: tabella di conversione dei programmi del motore (128 voci o {src: gm})")
    x.add_argument("--fixes", help='JSON {gm: gm}: correzioni da provare dopo la tabella')
    x.add_argument("--compare", action="store_true", help="confronta le note per canale col primo MIDI")
    x.add_argument("--audio", nargs="*", default=[], help="rendering o registrazioni dal motore da misurare per bande")
    x.add_argument("--start", type=float, default=0.0); x.add_argument("--duration", type=float, default=30.0)
    x.set_defaults(fn=lambda a: out(_friendly(audio_midi.diagnose, a.midi, a.table, _json(a.fixes) if a.fixes else None,
                                              a.audio, a.compare, a.start, a.duration)))
    x = sg.add_parser("midi-remap", help="riscrive un MIDI come lo suona il motore su un sintetizzatore GM "
                                         "(solo per prove d'ascolto)")
    x.add_argument("src"); x.add_argument("dst"); x.add_argument("--table", required=True)
    x.add_argument("--fixes"); x.add_argument("--keep-sysex", action="store_true")
    x.add_argument("--reverb-send", type=int, help="CC91 su ogni canale all'inizio (mandata del riverbero del motore)")
    x.set_defaults(fn=lambda a: out(_friendly(audio_midi.remap, a.src, a.dst, a.table,
                                              _json(a.fixes) if a.fixes else None, not a.keep_sysex, a.reverb_send)))
    x = sg.add_parser("bands", help="baricentro, energia per bande, ottave gravi e nota dominante di registrazioni")
    x.add_argument("files", nargs="+"); x.add_argument("--start", type=float, default=0.0)
    x.add_argument("--duration", type=float, default=30.0)
    x.set_defaults(fn=lambda a: out([_friendly(audio_midi.bands, f, a.start, a.duration) for f in a.files]))
    x = sg.add_parser("sf2-compose", help="SoundFont composito da ricetta JSON (strategia orchestra)")
    x.add_argument("recipe"); x.add_argument("--out", required=True)
    x.set_defaults(fn=lambda a: out(_friendly(audio_sf2.compose, a.recipe, a.out)))
    x = sg.add_parser("sf2-info", help="versione (sf2/sf3), campioni e preset di un SoundFont")
    x.add_argument("soundfont")
    x.set_defaults(fn=lambda a: out(_friendly(audio_sf2.info, a.soundfont)))
    x = sg.add_parser("restore-speech", help="restauro del parlato ORIGINALE (giochi già parlati): FLAC da livellare poi")
    x.add_argument("dir"); x.add_argument("--out", default="audio/clean/voice")
    x.add_argument("--model", choices=["deepfilternet"], help="modello locale di pulizia della voce, se installato")
    x.set_defaults(fn=lambda a: out(audio.restore_speech_batch(a.dir, a.out, a.model)))

    s = g.add_parser("usage", help="cosa usa davvero il gioco (prima di ogni elaborazione o spesa)")
    sg = s.add_subparsers(dest="cmd", required=True)
    x = sg.add_parser("scan", help="usati / solo in righe commentate (versione extended) / mai usati, doppioni, "
                      "candidati extended e rami con flag mai impostati")
    x.add_argument("scripts", help="cartella degli script del gioco")
    x.add_argument("--assets", help="cartella dei file da censire"); x.add_argument("--list", help="elenco .csv/.tsv (name, kind)")
    x.add_argument("--syntax", help="profilo JSON della sintassi dei commenti (vedi remaster_tools/usage.py)")
    x.add_argument("--loaded", help="log del motore o del driver: i nomi citati sono verificati")
    x.add_argument("--out", default="analysis/usage.csv"); x.add_argument("--candidates", default="analysis/extended-candidates.tsv")
    x.set_defaults(fn=lambda a: out(usage.census(a.scripts, a.assets, a.list, a.syntax, a.loaded, a.out, a.candidates)))
    x = sg.add_parser("gate", help="controllo di un lotto (voci, effetti, immagini) prima di spendere")
    x.add_argument("batch"); x.add_argument("--census", default="analysis/usage.csv")
    x.add_argument("--allow", default="used", help="stati ammessi, es. used,commented con la versione extended")
    x.set_defaults(fn=lambda a: _gate(a))

    s = g.add_parser("voice", help="doppiaggio ElevenLabs")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("script"); x.add_argument("catalog"); x.add_argument("--lang", required=True); x.add_argument("--out", required=True)
    x.add_argument("--protagonist", default="")
    x.set_defaults(fn=lambda a: out(voice.script(a.catalog, a.lang, a.out, a.protagonist)))
    x = sg.add_parser("generate"); x.add_argument("script"); x.add_argument("--cast", required=True); x.add_argument("--out", required=True)
    x.add_argument("--lang", required=True); x.add_argument("--limit", type=int); x.add_argument("--dry-run", action="store_true")
    x.add_argument("--mix", help="audio/mix.json (default: audio.mix del progetto)")
    x.add_argument("--direction", help="regia.tsv rivista di `voice direct` (colonna tag, recita)")
    x.set_defaults(fn=lambda a: out(voice.generate(a.script, a.cast, a.out, a.lang, limit=a.limit, dry_run=a.dry_run,
                                                   lufs=audio.load_mix(_mix_source(a))[0]["voice"],
                                                   direction=a.direction,
                                                   project_voice=(project.load(a.workdir) or {}).get("voice"))))
    x = sg.add_parser("direct", help="regia per battuta: scheda di contesto e tag proposto da rivedere")
    x.add_argument("script", help="copione TSV di `voice script`"); x.add_argument("--out", required=True, help="regia.tsv")
    x.add_argument("--context", type=int, default=2, help="battute prima/dopo nella stessa scena")
    x.add_argument("--lang", default="it"); x.add_argument("--rules", help="regole JSON (parole chiave, punteggiatura, cps)")
    x.add_argument("--cast", help="cast.json: le voci con \"register\": \"deep\" non ricevono tag energici")
    x.add_argument("--retag", action="store_true", help="ripropone anche dove il copione ha già un tag")
    x.set_defaults(fn=lambda a: out(regia.direct(a.script, a.out, a.context, a.lang, a.rules, a.cast, not a.retag)))
    x = sg.add_parser("reencode", help="ricodifica dalle MP3 conservate (nessuna spesa), es. dopo un cambio del mix")
    x.add_argument("script"); x.add_argument("--cast", required=True); x.add_argument("--out", required=True)
    x.add_argument("--mix", help="audio/mix.json (default: audio.mix del progetto)")
    x.set_defaults(fn=lambda a: out(voice.reencode(a.script, a.cast, a.out, audio.load_mix(_mix_source(a))[0]["voice"])))
    x = sg.add_parser("check"); x.add_argument("script"); x.add_argument("dir")
    x.set_defaults(fn=lambda a: out(voice.check(a.script, a.dir)))
    x = sg.add_parser("estimate", help="stima gratuita dei crediti: testi unici e lunghezza nella lingua di arrivo")
    x.add_argument("source", help="text.jsonl del dump o catalogo .tsv")
    x.add_argument("--dedupe", action=argparse.BooleanOptionalAction, default=True, help="ogni testo una volta (default)")
    x.add_argument("--expand", type=float, default=1.0, help="lunghezza della lingua di arrivo (it su en ≈ 1.12)")
    x.add_argument("--retake", type=float, default=1.15); x.add_argument("--codepage", default="auto:cp850")
    x.set_defaults(fn=lambda a: out(voice.estimate(a.source, a.dedupe, a.expand, a.retake, a.codepage,
                                                     cpc=a.credits_per_char)))
    x = sg.add_parser("phrase", help="scrive nel testo per la voce i legami tra parole (it: raddoppiamento, \"più ggrande\")")
    x.add_argument("text"); x.add_argument("--lang", default="it"); x.add_argument("--skip", nargs="*", default=[], help="nomi e parole straniere")
    x.set_defaults(fn=lambda a: out(dict(zip(("text", "joined"), _friendly(phrase.join_words, a.text, a.lang, a.skip)))))
    x = sg.add_parser("speaker-audit", help="chi parla davvero (ritratto mostrato, genere/età della voce, copie per "
                      "ogni personaggio giocabile) prima di un lotto")
    x.add_argument("script"); x.add_argument("--cast", required=True); x.add_argument("--voice-dir")
    x.add_argument("--players", default="", help="personaggi giocabili, separati da virgola (per players=*)")
    x.set_defaults(fn=lambda a: out(voice.speaker_audit(a.script, a.cast, a.voice_dir, a.players.split(","))))
    x = sg.add_parser("transcribe", help="trascrizione locale e gratuita delle battute (faster-whisper o whisper.cpp)")
    x.add_argument("dir"); x.add_argument("--lang", required=True); x.add_argument("--out", default="qa/trascrizioni.json")
    x.add_argument("--model", default="small", help="faster-whisper: tiny/base/small/medium; whisper.cpp: file ggml")
    x.add_argument("--backend", choices=["faster-whisper", "whisper.cpp"])
    x.set_defaults(fn=lambda a: out(transcribe.transcribe_dir(a.dir, a.out, a.lang, a.model, a.backend)))
    x = sg.add_parser("transcripts", help="confronta le trascrizioni automatiche ({chiave: testo}) col copione")
    x.add_argument("script"); x.add_argument("transcripts")
    x.set_defaults(fn=lambda a: out(voice.check_transcripts(a.script, a.transcripts)))
    x = sg.add_parser("segments", help="tratti di file lunghi: trascrizione locale e gruppi di parlanti (TSV)")
    x.add_argument("audio", nargs="+", help="file audio lunghi (trailer, clip) o cartelle")
    x.add_argument("--lang", default="it"); x.add_argument("--out", required=True, help="segmenti.tsv")
    x.add_argument("--model", default="small", help="modello faster-whisper (small, medium...)")
    x.add_argument("--speakers", type=int, help="numero di parlanti, se noto (più affidabile della soglia)")
    x.add_argument("--threshold", type=float, help="soglia di distanza per i gruppi (default del tipo di impronta)")
    x.add_argument("--prints", choices=("auto", "resemblyzer", "simple"), default="auto",
                   help="impronte vocali: resemblyzer se installato, altrimenti semplici")
    x.set_defaults(fn=lambda a: out(_friendly(voiceseg.segments, a.audio, a.out, a.lang, a.model, a.speakers,
                                              a.threshold, a.prints)))
    x = sg.add_parser("reference", help="misure del parlato di riferimento (solo numeri; i frammenti restano locali)")
    x.add_argument("audio", nargs="*", help="frammenti puliti del personaggio (file o cartelle)")
    x.add_argument("--out", required=True); x.add_argument("--start", type=float); x.add_argument("--end", type=float)
    x.add_argument("--segments", help="TSV di `voice segments`: misura i tratti senza tagliare i file")
    x.add_argument("--group", help="gruppo (o gruppi, separati da virgola) del TSV da misurare")
    x.add_argument("--select", help="righe del TSV da misurare, per id: 3,5-7")
    x.add_argument("--gender", help="genere del personaggio (male, female) per il controllo dell'altezza")
    x.add_argument("--age", help="età del personaggio (young, middle_aged, old, child)")
    x.add_argument("--delete-after", action="store_true", help="cancella l'audio misurato dopo la misura")
    x.set_defaults(fn=lambda a: out(_friendly(voiceref.reference, a.audio, a.out, a.start, a.end, a.delete_after,
                                              a.segments, a.group, a.select, a.gender, a.age)))
    x = sg.add_parser("measure", help="misura le anteprime delle voci candidate una volta sola (riusabili)")
    x.add_argument("candidates", help="file o cartella di anteprime, o voices.json (voice_id, name, file o preview_url)")
    x.add_argument("--out", required=True, help="misure.json (le voci già misurate non si rimisurano)")
    x.add_argument("--cache", help="dove scaricare le anteprime (default: previews/ accanto a --out)")
    x.set_defaults(fn=lambda a: out(_friendly(voiceref.measure, a.candidates, a.out, a.cache)))
    x = sg.add_parser("match", help="ordina le voci esistenti della libreria per somiglianza al riferimento")
    x.add_argument("ref")
    x.add_argument("--candidates", help="cartella di anteprime audio o voices.json (voice_id, name, file o preview_url)")
    x.add_argument("--measured", help="misure.json di `voice measure` (niente nuove misure)")
    x.add_argument("--gender", help="genere del personaggio, se il riferimento non lo dichiara")
    x.add_argument("--age", help="età del personaggio, se il riferimento non la dichiara")
    x.add_argument("--strict", action="store_true", help="escludi le candidate con genere o età dichiarati diversi")
    x.add_argument("--top", type=int, default=5); x.add_argument("--out", required=True)
    x.add_argument("--cache", help="dove scaricare le anteprime (default: previews/ accanto a --out)")
    x.set_defaults(fn=lambda a: out(_friendly(voiceref.match, a.ref, a.candidates, a.top, a.out, a.cache,
                                              a.measured, a.gender, a.age, a.strict)))

    s = g.add_parser("models", help="modelli locali: giudizi, licenze, aggiornamenti su Hugging Face")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("list", help="scelti, di riserva, scartati, esclusi"); x.set_defaults(fn=lambda a: print(modelli.table()))
    x = sg.add_parser("updates", help="che cosa è cambiato dalla revisione controllata (non scarica niente)"); x.set_defaults(fn=lambda a: out(modelli.updates()))

    s = g.add_parser("report", help="report del remaster: una pagina nello stile del gioco, poi cambiano solo i dati")
    sg = s.add_subparsers(dest="action", required=True)
    rep = lambda x: x.add_argument("--data", default="report/report.json", help="dati del report nel repository del gioco")  # noqa: E731
    x = sg.add_parser("init", help="dopo l'analisi e le scelte dell'utente: sezioni e aspetto, tutto ancora da fare"); rep(x)
    x.add_argument("--title", required=True); x.add_argument("--screens", nargs="*", default=[], help="schermate dei menu del gioco, per i colori")
    x.add_argument("--theme", help="JSON che corregge il tema: ground, board, paper, ink, accent, second, display, body, frame (line|beads), glyphs")
    x.add_argument("--force", action="store_true")
    x.set_defaults(fn=lambda a: out(_friendly(report.init, a.data, a.title, project.load(".") if os.path.exists(project.FILE) else None, a.screens, _json(a.theme) if a.theme else None, a.force)))
    x = sg.add_parser("set", help="obiettivo, nota e conteggi di una sezione"); rep(x)
    x.add_argument("section"); x.add_argument("--goal"); x.add_argument("--note"); x.add_argument("--title")
    x.add_argument("--count", nargs="*", metavar="STATO=N", help="cose solo contate, senza immagine: " + ", ".join(("todo", "doing", "enlarged", "ready", "approved", "fix")))
    x.add_argument("--steps", nargs="*", help="passaggi obbligatori: una voce a cui ne manca uno (campo `done`) resta in corso")
    x.set_defaults(fn=cmd_report_set)
    x = sg.add_parser("items", help="aggiunge o aggiorna gli elementi di una sezione da un JSON"); rep(x)
    x.add_argument("section"); x.add_argument("items", help="[{id, name, group, state, note, before, after, audio, n, done [passaggi fatti], ask {question, options}, anim {after [], before [], ms}}], percorsi relativi al JSON")
    x.set_defaults(fn=cmd_report_items)
    x = sg.add_parser("ask", help="mette su una voce una domanda con risposte da toccare; la decisione si prende sulla pagina"); rep(x)
    x.add_argument("section"); x.add_argument("id"); x.add_argument("--question"); x.add_argument("--clear", action="store_true", help="toglie la domanda")
    x.add_argument("--option", action="append", default=[], metavar="ID|TESTO[|ok|fix[|SPIEGAZIONE]]", help="una per risposta: ok approva la voce, fix la rimanda in lavorazione")
    x.set_defaults(fn=cmd_report_ask)
    x = sg.add_parser("questions", help="decisioni che aspettano ancora l'utente"); rep(x); x.set_defaults(fn=lambda a: out(report.questions(report.load(a.data))))
    x = sg.add_parser("remove", help="toglie voci che non fanno più parte della sezione"); rep(x)
    x.add_argument("section"); x.add_argument("ids", nargs="+"); x.set_defaults(fn=cmd_report_remove)
    x = sg.add_parser("notes", help="segnalazioni dell'utente lette dal database della pagina"); rep(x)
    x.add_argument("notes", help="JSON [{id, data}]"); x.set_defaults(fn=cmd_report_notes)
    x = sg.add_parser("add-section", help="aggiunge una sezione standard a un report già creato"); rep(x)
    x.add_argument("section"); x.set_defaults(fn=lambda a: cmd_report_change(a, lambda d: report.add_section(d, a.section)))
    x = sg.add_parser("aspect", help="proporzione dei pixel con cui la pagina mostra le immagini: la stessa del motore"); rep(x)
    x.add_argument("stretch", type=float); x.set_defaults(fn=lambda a: cmd_report_change(a, lambda d: report.set_aspect(d, a.stretch)))
    x = sg.add_parser("move", help="sposta un gruppo di voci in un'altra sezione, con i giudizi dell'utente"); rep(x)
    x.add_argument("source"); x.add_argument("target"); x.add_argument("--group"); x.add_argument("--ids", nargs="+", default=[])
    x.set_defaults(fn=lambda a: cmd_report_change(a, lambda d: report.move(d, a.source, a.target, a.group, a.ids)))
    x = sg.add_parser("table", help="avanzamento per la chat"); rep(x); x.set_defaults(fn=lambda a: print(report.table(report.load(a.data))))
    x = sg.add_parser("build", help="cartella da pubblicare; dice quali file sono cambiati"); rep(x)
    x.add_argument("--out", default="report/pagina"); x.set_defaults(fn=lambda a: out(_friendly(report.build, a.data, a.out)))
    x = sg.add_parser("published", help="dopo la pubblicazione: da qui si contano i cambiamenti")
    x.add_argument("--out", default="report/pagina"); x.set_defaults(fn=lambda a: out(report.published(a.out)))

    s = g.add_parser("ui", help="interfaccia del motore nello stile del gioco")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("palette", help="ruoli di colore proposti da uno screenshot dell'interfaccia originale")
    x.add_argument("screenshot"); x.add_argument("--out", default="analysis/ui-palette.json")
    x.set_defaults(fn=cmd_ui_palette)
    x = sg.add_parser("theme", help="tema GUI di ScummVM ricolorato (stesso commit del fork)")
    x.add_argument("--base", required=True, help="<scummvm>/gui/themes/scummremastered")
    x.add_argument("--roles", required=True); x.add_argument("--name", required=True)
    x.add_argument("--out", required=True); x.add_argument("--font"); x.add_argument("--logo")
    x.set_defaults(fn=lambda a: out(theme.build(a.base, _json(a.roles), a.out, a.name, a.font, a.logo)))

    s = g.add_parser("hint", help="aiuti in gioco (hint/<lingua>.txt)")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("check"); x.add_argument("files", nargs="+"); x.add_argument("--vocab")
    x.set_defaults(fn=lambda a: out(hints.validate(a.files, a.vocab)))

    s = g.add_parser("manual", help="manuale di gioco (manual/<lingua>.md)")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("check"); x.add_argument("md"); x.add_argument("--codepage")
    x.set_defaults(fn=lambda a: out(manual.check(a.md, a.codepage)))
    x = sg.add_parser("ocr", help="testo di un PDF (manuale, guida agli indizi); OCR se il PDF è solo immagini")
    x.add_argument("pdf"); x.add_argument("--out", required=True); x.add_argument("--dpi", type=int, default=250)
    x.add_argument("--lang", default="eng", help="lingue di tesseract, es. eng o ita+eng")
    x.set_defaults(fn=lambda a: out(manual.ocr(a.pdf, a.out, a.dpi, a.lang)))
    x = sg.add_parser("html"); x.add_argument("md"); x.add_argument("--out", required=True)
    x.add_argument("--colors", help="JSON {bg, panel, text, accent} o i ruoli di `ui palette`"); x.add_argument("--lang", default="it")
    x.set_defaults(fn=lambda a: out(manual.to_html(a.md, a.out, colors=_json(a.colors) if a.colors else None, lang=a.lang)))

    s = g.add_parser("recipe", help="ricette riproducibili")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("run"); x.add_argument("recipe"); x.add_argument("--game", required=True); x.add_argument("--out", required=True)
    x.add_argument("--engine"); x.add_argument("--work"); x.add_argument("--only", nargs="*"); x.add_argument("--dry-run", action="store_true")
    x.set_defaults(fn=lambda a: out(recipe.run(a.recipe, a.game, a.out, a.engine, a.work, a.only, a.dry_run)))

    s = g.add_parser("release", help="pacchetto distribuibile")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("package"); x.add_argument("--out", default="release"); x.add_argument("--game-md5", required=True)
    x.add_argument("--patches"); x.add_argument("--engines"); x.add_argument("--remaster"); x.add_argument("--recipes")
    x.add_argument("--licenses"); x.add_argument("--version", default="1.0.0")
    x.set_defaults(fn=lambda a: out({"package": release.package(need_project(a.workdir), a.out, a.game_md5, a.patches, a.engines,
                                                                a.remaster, a.recipes, a.licenses, a.version)}))
    x = sg.add_parser("budget", help="peso del pacchetto e memoria per desktop, Android, web")
    x.add_argument("remaster"); x.add_argument("--targets", nargs="+", default=list(release.TARGETS),
                                               choices=list(release.TARGETS))
    x.set_defaults(fn=lambda a: out(release.budget(a.remaster, tuple(a.targets))))
    x = sg.add_parser("verify"); x.add_argument("root"); x.add_argument("--game-md5")
    x.set_defaults(fn=lambda a: out(release.verify(a.root, a.game_md5)))

    s = g.add_parser("plan", help="piano: stime, pacchetti di lavoro per sotto-sessioni, tabella, stato")
    sg = s.add_subparsers(dest="action", required=True)
    for name, hlp in (("estimate", "tempi, costi e token dai conteggi dell'analisi"),
                      ("packages", "pacchetti sotto il budget di token, dipendenze e gruppi paralleli"),
                      ("table", "tabella markdown con emoji, tempi, costi, token e totali")):
        x = sg.add_parser(name, help=hlp)
        x.add_argument("counts", help="JSON dei conteggi dell'analisi")
        x.add_argument("--coeffs", help="JSON che sovrascrive i coefficienti di plan.COEFFS")
        x.add_argument("--out")
        if name == "estimate":
            x.add_argument("--record", action="store_true", help="segna l'analisi come fatta in remaster.json")
        else:
            x.add_argument("--paid", default="auto", help="auto (dal progetto), none, all, fal, voice, fal,voice")
            x.add_argument("--budget", type=int, help="token per sotto-sessione (default dal progetto, 200000)")
        if name == "packages":
            x.add_argument("--register", action="store_true", help="scrive i pacchetti in remaster.json")
        if name == "table":
            x.add_argument("--parallel", type=int, default=3, help="sotto-sessioni contemporanee")
            x.add_argument("--detail", action="store_true", help="una riga per lotto (default: lotti raggruppati)")
        x.set_defaults(fn=cmd_plan)
    x = sg.add_parser("status", help="pacchetti in corso, fermi, falliti, da riavviare o fermare")
    x.add_argument("--stale-min", type=int, default=30, help="minuti senza avanzamento = fermo")
    x.add_argument("--max-attempts", type=int, default=3)
    x.set_defaults(fn=cmd_plan)
    x = sg.add_parser("update", help="aggiorna un pacchetto nel registro (stato, token usati, nota)")
    x.add_argument("id")
    x.add_argument("--status", choices=project.PACKAGE_STATES)
    x.add_argument("--tokens-used", type=int)
    x.add_argument("--note")
    x.add_argument("--task-id")
    x.set_defaults(fn=cmd_plan)

    s = g.add_parser("qa", help="registro delle prove e controlli sulla patch del motore")
    sg = s.add_subparsers(dest="action", required=True)
    x = sg.add_parser("record", help="annota una prova: modifica, caso, versione del gioco, esito prima e dopo")
    x.add_argument("commit"); x.add_argument("--case", required=True)
    x.add_argument("--game-version", required=True, help="edizione e piattaforma, es. dos-cd-it")
    x.add_argument("--before", required=True, choices=qa.RESULTS)
    x.add_argument("--after", required=True, choices=qa.RESULTS)
    x.add_argument("--note", default="")
    x.set_defaults(fn=lambda a: out(_friendly(qa.record, a.register, a.repo, a.commit, a.case, a.game_version,
                                              a.before, a.after, a.note)))
    y = sg.add_parser("coverage", help="tabella modifiche x versioni del gioco, con ciò che non è provato")
    y.add_argument("interval", help="<da>..<a>")
    y.add_argument("--game-versions", required=True, help="separate da virgola")
    y.add_argument("--json", action="store_true")
    y.set_defaults(fn=cmd_qa_coverage)
    for z in (x, y):
        z.add_argument("--repo", default=".", help="repository del motore")
        z.add_argument("--register", default="qa/proofs.tsv")
    x = sg.add_parser("progress", help="completamento dei giochi nel motore: tabella e pagina in pixel art")
    x.add_argument("data", help="JSON con voci, pesi e quote (esempio: references/progress.example.json)")
    x.add_argument("--out", help="pagina HTML in un solo file")
    x.add_argument("--repo", metavar="PROPRIETARIO/NOME", help="legge con gh lo stato vero delle PR")
    x.set_defaults(fn=cmd_progress)
    x = sg.add_parser("authors", help="righe e commit del motore per autore, da un clone git con la storia completa")
    x.add_argument("clone")
    x.add_argument("--dir", required=True, help="cartella del motore nel clone, es. engines/nome")
    x.add_argument("--tip", default="HEAD", help="ramo o commit da misurare")
    x.add_argument("--waiting", type=int, default=0, help="quanti degli ultimi commit della punta non sono ancora uniti")
    x.add_argument("--pr", type=int, help="numero della PR che li contiene")
    x.add_argument("--data", help="dati di «qa progress»: firme da unire («code.aliases») e file di uscita («code.stats»)")
    x.add_argument("--out", help="JSON di uscita, al posto di quello dei dati")
    x.set_defaults(fn=cmd_authors)
    x = sg.add_parser("magic-numbers", help="numeri nuovi senza nome nelle righe aggiunte da una patch C/C++")
    x.add_argument("diff", help="file .patch o .diff")
    x.set_defaults(fn=cmd_magic_numbers)

    x = sg.add_parser("audio-level", help="volume (RMS) di una registrazione del gioco, anche di una sola banda di frequenze")
    x.add_argument("file", help="WAV a 16 bit, o il file grezzo del driver audio «disk» di SDL")
    x.add_argument("--last", type=float, help="solo gli ultimi secondi")
    x.add_argument("--band", type=float, nargs=2, metavar=("DA_HZ", "A_HZ"))
    x.add_argument("--min", type=float); x.add_argument("--max", type=float)
    x.add_argument("--rate", type=int, default=44100, help="solo per i file grezzi")
    x.add_argument("--channels", type=int, default=2, help="solo per i file grezzi")
    x.set_defaults(fn=lambda a: _test(_friendly(qa.audio_level, a.file, a.last, a.band, a.min, a.max, a.rate, a.channels)))
    x = sg.add_parser("leaks", help="errori di memoria e memoria non liberata, dal log di -fsanitize=leak o di valgrind memcheck")
    x.add_argument("log")
    x.set_defaults(fn=lambda a: _test(_friendly(qa.leaks, open(a.log, encoding="utf-8", errors="replace").read())))

    s = g.add_parser("play", help="partita completa: stesso percorso sul remaster, sull'originale emulato, sul telefono")
    sg = s.add_subparsers(dest="action", required=True)
    for name, hlp in (("run", "gioca uno o più percorsi in una partita sola"),
                      ("variants", "gioca ogni variante in una partita sua"),
                      ("check", "controlla la scrittura dei percorsi senza giocare")):
        x = sg.add_parser(name, help=hlp)
        x.add_argument("walkthrough", nargs="+")
        x.add_argument("--adapter", required=True, help="file Python del repository privato, uno per ambiente")
        if name != "check":
            x.add_argument("--out", required=True)
            x.add_argument("--option", action="append", default=[], metavar="CHIAVE=VALORE", help="per l'adattatore")
            x.add_argument("--timeout", type=float, default=20, help="secondi perché una verifica diventi vera")
            x.add_argument("--screenshots", action="store_true", help="una schermata per passo")
        if name == "run":
            x.add_argument("--resume", type=int, metavar="CAPITOLO", help="solo per scrivere il percorso: non è una prova completa")
        if name == "variants":
            x.add_argument("--jobs", type=int, default=2, help="partite insieme")
        x.set_defaults(fn=cmd_play)
    x = sg.add_parser("coverage", help="stanze del gioco in cui nessuna partita è mai entrata")
    x.add_argument("folders", nargs="+", help="cartelle --out di partite giocate"); x.add_argument("--places", required=True, help="un nome di stanza per riga")
    x.add_argument("--key", default="LOC", help="chiave dello stato con la stanza")
    x.set_defaults(fn=lambda a: out(_friendly(playthrough.coverage, a.folders, open(a.places, encoding="utf-8").read().split(), a.key)))
    x = sg.add_parser("compare", help="stato passo per passo: originale contro remaster")
    x.add_argument("original"); x.add_argument("remaster")
    x.add_argument("--keys", help="chiavi dello stato, separate da virgola (default: quelle in comune)")
    x.set_defaults(fn=lambda a: _test(_friendly(playthrough.compare, a.original, a.remaster,
                                                a.keys.split(",") if a.keys else None)))

    a = p.parse_args(argv)
    global BRIEF
    BRIEF = os.path.join(a.workdir, ".tmp", "rstool", "ultima.json") if a.brief else None
    _project_defaults(a)
    return a.fn(a)


def _project_defaults(a):
    """Defaults that belong to the game, read from remaster.json: scale, codepage, credits per character."""
    need_cp = isinstance(getattr(a, "codepage", None), str) and a.codepage.startswith("auto:")
    if getattr(a, "scale", 0) is not None and not need_cp and a.group != "voice":
        return
    try:
        data = project.load(getattr(a, "workdir", ".")) or {}
    except (ValueError, OSError) as e:
        sys.exit(f"errore: remaster.json non leggibile ({e})")
    if getattr(a, "scale", 0) is None:
        a.scale = int((data.get("graphics") or {}).get("scale") or 3)
    if need_cp:
        a.codepage = (data.get("game") or {}).get("codepage") or a.codepage[5:]
    a.credits_per_char = float((data.get("voice") or {}).get("credits_per_char") or 0) or None


def _test(res):
    """Print a result with "ok" and exit with 1 when it is false, so that scripts can rely on it."""
    out(res)
    if not res["ok"]:
        sys.exit(1)


def cmd_play(a):
    mod = _friendly(playthrough.load_adapter, a.adapter)
    if a.action == "check":
        verbs = getattr(mod, "VERBS", None)
        res = {w: len(_friendly(playthrough.load, w, verbs)) for w in a.walkthrough}
        return out({"steps": res, "verbs_checked": verbs is not None})
    if a.action == "variants":
        return _play_variants(a)
    opts = dict(o.partition("=")[::2] for o in a.option)
    opts["out"] = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    game = _friendly(mod.create, opts)
    try:
        res = _friendly(lambda: playthrough.play(a.walkthrough, game, a.out, a.timeout, resume=a.resume,
                                                 screenshots=a.screenshots,
                                                 log=lambda *m: print(*m, file=sys.stderr, flush=True)))
    finally:
        game.close()
    _test(res)


def _play_variants(a):
    """Each variant in its own process and its own game: one cannot leave a wrong state to the next."""
    import subprocess
    from concurrent.futures import ThreadPoolExecutor

    def one(w):
        dst = os.path.join(a.out, os.path.splitext(os.path.basename(w))[0])
        cmd = [sys.executable, os.path.abspath(__file__), "play", "run", w, "--adapter", a.adapter, "--out", dst,
               "--timeout", str(a.timeout), *(x for o in a.option for x in ("--option", o))]
        r = subprocess.run(cmd + (["--screenshots"] if a.screenshots else []), capture_output=True, text=True)
        try:
            return w, json.loads(r.stdout)
        except ValueError:
            return w, {"ok": False, "failed": {"why": (r.stderr.strip().splitlines() or ["nessuna uscita"])[-1]}}
    with ThreadPoolExecutor(max(1, a.jobs)) as pool:
        res = dict(pool.map(one, a.walkthrough))
    _test({"ok": all(r["ok"] for r in res.values()), "variants": res})


def cmd_qa_coverage(a):
    versions = [v.strip() for v in a.game_versions.split(",") if v.strip()]
    res = _friendly(qa.coverage, a.register, a.repo, a.interval, versions)
    if a.json:
        out(res)
    else:
        print(qa.coverage_markdown(res, versions))


def cmd_report_set(a):
    data = report.load(a.data)
    try:
        counts = {k: int(v) for k, v in (c.split("=") for c in a.count)} if a.count is not None else None
    except ValueError:
        sys.exit("--count: scrivere STATO=N, per esempio todo=12")
    sec = _friendly(report.set_section, data, a.section, a.goal, a.note, counts, a.title, a.steps)
    report.save(data, a.data)
    out({"section": sec["id"], "counts": report.totals(sec), "percent": report.percent(report.totals(sec))})


def cmd_report_items(a):
    data, items = report.load(a.data), _json(a.items)
    root, here = os.path.dirname(os.path.abspath(a.data)), os.path.dirname(os.path.abspath(a.items))
    rel = lambda p: os.path.relpath(p if os.path.isabs(p) else os.path.join(here, p), root)  # noqa: E731
    for i in items:
        for k in ("before", "after", "audio"):
            if i.get(k):
                i[k] = rel(i[k])
        for k in ("before", "after"):
            if (i.get("anim") or {}).get(k):
                i["anim"][k] = [rel(p) for p in i["anim"][k]]
    changed = _friendly(report.merge, data, a.section, items, root)
    report.save(data, a.data)
    out({"changed": len(changed), "ids": changed[:20], "counts": report.totals(report.section(data, a.section))})


def cmd_report_change(a, change):
    data = report.load(a.data)
    done = _friendly(change, data)
    report.save(data, a.data)
    out({"done": done})


def cmd_report_ask(a):
    data, opts = report.load(a.data), []
    for o in a.option:
        v = [x.strip() for x in o.split("|", 3)] + [""] * 3
        opts.append({k: x for k, x in zip(("id", "label", "then", "hint"), v) if x})
    it = _friendly(report.set_ask, data, a.section, a.id, None if a.clear else {"question": a.question or "", "options": opts})
    report.save(data, a.data)
    out({"id": it["id"], "ask": it.get("ask")})


def cmd_report_remove(a):
    data = report.load(a.data)
    n = _friendly(report.remove, data, a.section, a.ids)
    report.save(data, a.data)
    out({"removed": n})


def cmd_report_notes(a):
    data = report.load(a.data)
    r = _friendly(report.notes, data, _json(a.notes))
    report.save(data, a.data)
    out(r)


def cmd_progress(a):
    data = _friendly(progress.load, a.data)
    if a.repo:
        for note in progress.refresh(data, a.repo):
            print(f"avviso: {note}", file=sys.stderr)
    games = _friendly(progress.compute, data)
    code = _friendly(progress.code, data, a.data)
    if data.get("code") and not code:
        print("avviso: mancano i numeri del codice per autore: lanciare «qa authors»", file=sys.stderr)
    if code and a.repo:
        for note in progress.code_notes(code, data, a.repo):
            print(f"avviso: {note}", file=sys.stderr)
    if a.out:
        text = _friendly(progress.page, data, games, code)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(progress.table(games))
    if code:
        print("\n" + progress.code_table(code))


def cmd_authors(a):
    data = _friendly(progress.load, a.data) if a.data else {}
    dst = a.out or (progress.code_path(data, a.data) if a.data else None)
    if not dst:
        sys.exit("errore: serve --out, oppure --data con «code.stats»")
    res = _friendly(authors.measure, a.clone, a.dir, a.tip, a.waiting, data.get("code", {}).get("aliases"), a.pr)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
        f.write("\n")
    out({**res, "authors": len(res["authors"]), "path": dst})


def cmd_magic_numbers(a):
    with open(a.diff, encoding="utf-8", errors="replace") as f:
        found = qa.magic_numbers(f.read())
    out({"ok": not found, "found": found})
    if found:
        sys.exit(1)


def cmd_compare(a):
    from PIL import Image
    from remaster_tools import imaging
    orig = rawframe.read_raw(a.orig).rgb() if a.orig.endswith(".raw") else Image.open(a.orig)
    hd = Image.open(a.hd)
    img = imaging.side_by_side(orig, hd)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    img.save(a.out)
    out({"written": a.out, **gfx.check_pair(orig.convert("RGB"), hd)})


def cmd_font(a):
    os.makedirs(a.out, exist_ok=True)
    out(font.build(a.ttf, os.path.join(a.out, a.name), a.size, a.scale, a.codepage, a.outline))


def cmd_font_bitmap(a):
    chars = "".join(text.glyphs(a.texts).values()) if a.texts else ""
    r = font_bitmap.from_bitmap(a.src, a.out, a.name, a.scale, a.codepage, a.extra_edition,
                                a.compose_accents, chars, [c for c in a.reserve.split(",") if c],
                                a.slot_codepage)
    out(r)
    if r["verify_mismatch"]:
        sys.exit(1)


def cmd_font_coverage(a):
    r = font_bitmap.coverage(a.fonts, a.texts)
    out(r)
    if not r["ok"]:
        sys.exit(1)


def _json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _mix_source(a):
    """--mix file, else audio.mix of remaster.json, else the defaults of audio.MIX."""
    if getattr(a, "mix", None):
        return a.mix
    data = project.load(a.workdir)
    return (data or {}).get("audio", {}).get("mix") or None


def cmd_ui_palette(a):
    roles = theme.propose_palette(a.screenshot)
    out({"roles": roles, "file": theme.save_roles(roles, a.out)})


def _closed_static(a):
    data = project.load(a.workdir) or {}
    return ((data.get("graphics") or {}).get("widescreen") or {}).get("closed_static")


def cmd_ws_extend(a):
    rec = gfx.load_recipe(a.recipe, "background_extension") if a.recipe else None
    paid = None
    if a.fal:
        data = project.load(a.workdir)
        if data is None:
            sys.exit("fal.ai richiede il progetto (remaster.json, --workdir) con graphics.widescreen.fal_ai = true")
        try:
            chosen = project.get_key(data, "graphics.widescreen.fal_ai")
        except KeyError:
            chosen = None
        if chosen is not True:
            sys.exit("fal.ai non scelto nell'intervista (graphics.widescreen.fal_ai): chiedi all'utente prima")
        if not os.environ.get("FAL_KEY"):
            sys.exit("FAL_KEY non impostata (va nei segreti, mai in chat)")
        if a.approved_images <= 0:
            sys.exit("serve --approved-images N: il numero di immagini approvate dall'utente dopo il preventivo "
                     "(`widescreen fal-estimate`)")
        os.makedirs(a.out, exist_ok=True)
        budget = falai.Budget(a.approved_images, os.path.join(a.out, "fal-spesa.jsonl"))
        paid = falai.fill_function(budget)
    plan = widescreen.make_extensions(a.plan, a.hd, a.out, a.scale, rec, lama=a.lama, quilting=not a.no_quilt,
                                      sharpen=not a.no_sharpen, paid_fill=paid,
                                      recipes=_json(a.recipes) if a.recipes else None, only=a.only,
                                      model=a.model, closed_static=_closed_static(a))
    res = {"scenes_with_variants": sum(1 for s in plan["scenes"] if s.get("variants")), "variants_dir": a.out}
    if paid is not None:
        res["fal_images_used"] = budget.used
    out(res)


def cmd_video_upscale(a):
    if a.interpolate:
        sys.exit("--interpolate non è implementato: l'interpolazione (RIFE) cambia il ritmo dell'animatore; "
                 "va proposta su 2-3 filmati di prova e approvata (skills/hd-graphics)")
    out(video.upscale(a.src, a.out, a.scale, a.model, a.fps, a.audio, a.work, a.crf, a.pix_fmt, a.max_frames,
                      keep_work=not a.clean, log=lambda m: print(m, file=sys.stderr)))


def cmd_fal_estimate(a):
    n, sides = a.scenes, a.sides
    if n is None or (sides is None and os.path.exists(a.plan)):
        plan = _json(a.plan)
        n = widescreen.count_inventable(plan) if n is None else n
        if sides is None:
            geo = plan["geometry"]
            sides = 2 if falai.per_side(geo["screen"][0], geo["left"]) else 1
    out(falai.estimate(n, a.attempts, a.price, sides=sides or 1))


def cmd_extend_mask(a):
    from PIL import Image
    from remaster_tools import bands
    img, rep = _friendly(lambda: bands.extend_mask(Image.open(a.picture), Image.open(a.mask), a.left, a.right))
    img.save(a.out)
    out({"written": a.out, **rep, "note": "proposta: guardala sopra il fondale prima di usarla"})


def cmd_ws_check(a):
    from PIL import Image
    im = Image.open(a.image)
    from remaster_tools import bands
    out({"band_check": bands.band_check(im, a.left, a.right), "sharpness": bands.sharpness_index(im, a.left, a.right)})


def cmd_machine_speed(a):
    pairs = [m.partition("=") for m in a.measures]
    bad = [m for m, sep, f in pairs if not (m and sep and f)]
    if bad:
        raise SystemExit(f"atteso macchina=misura.json: {', '.join(bad)}")
    out(_friendly(platforms.machine_speed, {m: _json(f) for m, _, f in pairs}, a.target))


def cmd_dosbox_cycles(a):
    t = platforms.DOSBOX_CYCLES
    if a.cpu and a.cpu.lower() not in t:
        raise SystemExit(f"«{a.cpu}» non in tabella: {', '.join(t)}")
    out({"cycles": {a.cpu.lower(): t[a.cpu.lower()]} if a.cpu else t,
         "note": "valori indicativi (wiki di DOSBox-X): DOSBox non è esatto al ciclo, conferma con una sequenza di durata nota"})


def cmd_timing(a):
    segs = _json(a.segments) if a.segments else None
    crop = tuple(int(v) for v in a.crop.split(",")) if a.crop else None
    res = timing.measure(a.video, segs, crop)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)
    out(res)


def cmd_review_compare(a):
    pairs = []
    for name in sorted(os.listdir(a.orig)):
        scene, ext = os.path.splitext(name)
        if ext.lower() not in (".raw", ".png"):
            continue
        if ext.lower() == ".png" and os.path.exists(os.path.join(a.orig, scene + ".raw")):
            continue
        for e in (".png", ".jpg"):
            hp = os.path.join(a.hd, scene + e)
            if os.path.exists(hp):
                pairs.append((scene, os.path.join(a.orig, name), hp))
                break
    out(review.compare_gallery(pairs, a.out))


if __name__ == "__main__":
    sys.exit(main())
