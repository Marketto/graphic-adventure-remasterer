"""Local redraw with FLUX.2 klein 4B (Apache-2.0) on a plain CPU with 8 GB of RAM: weights kept at 8 bits, computed in bf16.

Several reference pictures at once: the first is the rough layout to clean up, the others say who the character is.
Never run it together with another model. torch, diffusers, transformers and safetensors are optional dependencies."""
import gc
import glob
import json
import os
import time

from . import posecard

DEPS = "servono torch, diffusers (con Flux2KleinPipeline), transformers, accelerate e safetensors: pip install torch diffusers transformers accelerate safetensors"
TILE = 16


def plan(job):
    """checks a job before loading 8 GB of weights; returns its pictures"""
    with open(job, encoding="utf-8") as f:
        j = json.load(f)
    base, items = os.path.dirname(os.path.abspath(job)), []
    for i, x in enumerate(j["images"]):
        w, h = x["size"]
        if w % TILE or h % TILE:
            raise ValueError(f"immagine {i + 1}: {w}x{h}, i lati devono essere multipli di {TILE}")
        if not x.get("refs"):
            raise ValueError(f"immagine {i + 1}: serve almeno una guida in refs")
        refs = [os.path.join(base, r) for r in x["refs"]]
        miss = [r for r in refs if not os.path.exists(r)]
        if miss:
            raise ValueError(f"immagine {i + 1}: manca {miss[0]}")
        _check_face(i, x, base, refs)
        if "start" in x and not 0 < x["start"] <= 1:
            raise ValueError(f"immagine {i + 1}: start va da 0 (resta la guida) a 1 (rumore puro)")
        items.append({"prompt": x["prompt"], "refs": refs, "size": (w, h), "seed": x.get("seed", 1),
                      "steps": x.get("steps", 3 if "start" in x else 4), "start": x.get("start"), "out": os.path.join(base, x["out"])})
    return items


def _check_face(i, x, base, refs):
    """a figure is never drawn without its talking head in front of the model: the face of the sprite is a few pixels"""
    if "character" not in x:
        raise ValueError(f"immagine {i + 1}: manca character: la scheda del personaggio, oppure null se non c'è nessuna figura")
    if x["character"] is None:
        return
    card = posecard.load(os.path.join(base, x["character"]))
    posecard.need_faces(card)
    if x.get("detail"):                                                      # first round: this is the talking head itself
        return
    posecard.need_details(card)
    if x.get("face_hidden") or not card["identity"].get("faces"):
        return
    if not any(posecard.shows_face(card, r) for r in refs[1:]):
        raise ValueError(f"immagine {i + 1}: tra i riferimenti non c'è un volto che parla del personaggio (gfx pose-card faces); "
                         "se il volto non si vede, di spalle, si scrive face_hidden: true")


def _torch():
    try:
        import torch
        import diffusers  # noqa: F401
        import safetensors  # noqa: F401
        import transformers  # noqa: F401
        return torch
    except ImportError as e:
        raise RuntimeError(f"{DEPS} ({e})")


def _quantize(src, dst, torch):
    from safetensors import safe_open
    from safetensors.torch import save_file
    if os.path.exists(dst):
        return
    out = {}
    for f in sorted(glob.glob(os.path.join(src, "*.safetensors"))):
        with safe_open(f, "pt") as h:
            for k in h.keys():
                w = h.get_tensor(k)
                if w.ndim == 2 and min(w.shape) >= 256 and "embed_tokens" not in k:
                    w = w.float()
                    s = w.abs().amax(1, keepdim=True).clamp_min(1e-9) / 127
                    out[k + ".q"], out[k + ".s"] = (w / s).round().to(torch.int8), s.to(torch.bfloat16)
                else:
                    out[k] = w.to(torch.bfloat16).clone()
    if not out:
        raise RuntimeError(f"nessun peso .safetensors in {src}")
    save_file(out, dst + ".tmp")
    os.replace(dst + ".tmp", dst)
    del out
    gc.collect()


def _fill(model, path, torch):
    from safetensors import safe_open
    nn = torch.nn

    class Linear8(nn.Module):
        def __init__(self, q, s, b):
            super().__init__()
            self.q, self.s, self.b = q, s, b

        @property
        def weight(self):                                                  # libraries read dtype and device from it
            return self.s

        def forward(self, x):
            return nn.functional.linear(x.to(torch.bfloat16), self.q.to(torch.bfloat16).mul_(self.s), self.b)

    h = safe_open(path, "pt")
    st = {k: h.get_tensor(k) for k in h.keys()}
    for n, m in list(model.named_modules()):
        if isinstance(m, nn.Linear) and n + ".weight.q" in st:
            up, _, leaf = n.rpartition(".")
            setattr(model.get_submodule(up) if up else model, leaf,
                    Linear8(st.pop(n + ".weight.q"), st.pop(n + ".weight.s"), st.pop(n + ".bias", None)))
    model.load_state_dict({k: v for k, v in st.items() if not k.endswith((".q", ".s"))}, strict=False, assign=True)
    return model.eval()


def _from_guide(pipe, guide, size, seed, start, steps, torch):
    """start from the first picture under noise and not from noise alone: the pose stays that of the guide even when another reference shows a different one"""
    import numpy as np
    from diffusers.pipelines.flux2.pipeline_flux2_klein import compute_empirical_mu
    w, h = size
    sig = [float(v) for v in np.linspace(start, start / steps, steps)]
    pipe.scheduler.set_timesteps(sigmas=sig, mu=compute_empirical_mu(image_seq_len=(h // TILE) * (w // TILE), num_steps=4))
    s, gen = float(pipe.scheduler.sigmas[0]), torch.Generator().manual_seed(seed)                # the scheduler shifts it: .8 becomes about .97
    clean = pipe._encode_vae_image(pipe.image_processor.preprocess(guide, height=h, width=w).to(pipe.vae.dtype), generator=gen)
    noise = torch.randn(clean.shape, generator=gen, dtype=torch.float32).to(clean.dtype)
    return {"sigmas": sig, "latents": (1 - s) * clean + s * noise, "generator": gen}


def redraw(job, model, threads=None, resume=False):
    """model: local folder of the diffusers repository; the 8-bit copies are written next to it the first time"""
    items = plan(job)
    if resume:
        items = [x for x in items if not os.path.exists(x["out"])]
        if not items:
            return {"images": [], "seconds": 0}
    torch = _torch()
    from PIL import Image
    from diffusers import AutoencoderKLFlux2, FlowMatchEulerDiscreteScheduler, Flux2KleinPipeline, Flux2Transformer2DModel
    from transformers import AutoConfig, AutoTokenizer, Qwen3ForCausalLM
    from transformers.models.qwen3.modeling_qwen3 import Qwen3RotaryEmbedding
    torch.set_grad_enabled(False)
    if threads:
        torch.set_num_threads(threads)
    model = model.rstrip("/")
    sub, dt, t0 = (lambda n: os.path.join(model, n)), torch.bfloat16, time.time()
    q = {n: f"{model}-{n}-int8.safetensors" for n in ("transformer", "text_encoder")}
    for n, p in q.items():
        _quantize(sub(n), p, torch)
    cfg = AutoConfig.from_pretrained(sub("text_encoder"))                    # the text first, then freed: both do not fit
    with torch.device("meta"):
        te = Qwen3ForCausalLM(cfg).to(dt)
    te = _fill(te, q["text_encoder"], torch)
    te.model.rotary_emb, te.lm_head = Qwen3RotaryEmbedding(cfg), torch.nn.Identity()
    p = Flux2KleinPipeline(scheduler=None, vae=None, text_encoder=te, transformer=None, is_distilled=True,
                           tokenizer=AutoTokenizer.from_pretrained(sub("tokenizer")))
    text = {t: p.encode_prompt(prompt=t, device="cpu")[0].clone() for t in dict.fromkeys(x["prompt"] for x in items)}      # a walk asks the same thing 24 times
    emb = [text[x["prompt"]] for x in items]
    del p, te
    gc.collect()
    with torch.device("meta"):
        tr = Flux2Transformer2DModel.from_config(sub("transformer")).to(dt)
    pipe = Flux2KleinPipeline(scheduler=FlowMatchEulerDiscreteScheduler.from_pretrained(sub("scheduler")),
                              vae=AutoencoderKLFlux2.from_pretrained(sub("vae"), torch_dtype=dt), text_encoder=None, tokenizer=None,
                              transformer=_fill(tr, q["transformer"], torch), is_distilled=True)
    rows = []
    for x, e in zip(items, emb):
        t = time.time()
        refs = [Image.open(r).convert("RGB") for r in x["refs"]]
        extra = _from_guide(pipe, refs[0], x["size"], x["seed"], x["start"], x["steps"], torch) if x["start"] else {"generator": torch.Generator().manual_seed(x["seed"])}
        im = pipe(prompt_embeds=e, image=refs, width=x["size"][0], height=x["size"][1], num_inference_steps=x["steps"], guidance_scale=1.0, **extra).images[0]
        os.makedirs(os.path.dirname(x["out"]) or ".", exist_ok=True)
        part = x["out"] + ".part.png"                                          # a picture cut short by a stop is never taken for a finished one
        im.save(part)
        os.replace(part, x["out"])
        rows.append({"out": x["out"], "seconds": round(time.time() - t)})
    return {"images": rows, "seconds": round(time.time() - t0)}


def redraw_card(job, folder, vram=2.36, resume=False, only=None):
    """the same work on a video card, even a small one (3 GB), with stable-diffusion.cpp. folder: bin/sd-cli, klein-q4.gguf, qwen-q4.gguf, vae.safetensors.
    vram: GB the program may use; with three pictures 2.0 is not enough on a 3 GB card and 2.36 is. A fourth picture never fits"""
    import subprocess
    f = lambda *a: os.path.join(os.path.expanduser(folder), *a)  # noqa: E731
    miss = [x for x in (f("bin", "sd-cli"), f("klein-q4.gguf"), f("qwen-q4.gguf"), f("vae.safetensors")) if not os.path.exists(x)]
    if miss:
        raise ValueError(f"manca {', '.join(miss)}")
    items, t0, rows = plan(job), time.time(), []
    if only:
        items = [x for x in items if os.path.splitext(os.path.basename(x["out"]))[0] in only]
    heavy = [os.path.basename(x["out"]) for x in items if len(x["refs"]) > 3]
    if heavy:
        raise ValueError(f"al massimo tre immagini di riferimento: {', '.join(heavy)}")
    if any(x["start"] for x in items):
        raise ValueError("start (partire dalla guida) funziona solo senza --card")
    for x in items:
        if resume and os.path.exists(x["out"]):
            continue
        t, (w, h) = time.time(), x["size"]
        os.makedirs(os.path.dirname(x["out"]) or ".", exist_ok=True)
        c = subprocess.run([f("bin", "sd-cli"), "--diffusion-model", f("klein-q4.gguf"), "--llm", f("qwen-q4.gguf"), "--vae", f("vae.safetensors"), *[a for r in x["refs"] for a in ("-r", r)],
                            "-o", x["out"], "-W", str(w), "-H", str(h), "-s", str(x["seed"]), "--steps", str(x["steps"]), "--cfg-scale", "1", "--sampling-method", "euler", "--diffusion-fa",
                            "--offload-to-cpu", "--max-vram", str(vram), "--vae-tiling", "--disable-image-metadata", "-p", x["prompt"]],
                           env={**os.environ, "LD_LIBRARY_PATH": f("bin")}, capture_output=True, text=True, errors="replace")
        if c.returncode or not os.path.exists(x["out"]):
            raise RuntimeError(f"{x['out']}: {(c.stdout + c.stderr)[-600:]}")
        rows.append({"out": x["out"], "seconds": round(time.time() - t)})
        print(json.dumps(rows[-1]), flush=True)
    return {"images": rows, "seconds": round(time.time() - t0)}
