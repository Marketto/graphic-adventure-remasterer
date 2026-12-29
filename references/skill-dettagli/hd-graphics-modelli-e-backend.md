# Modelli e backend per ingrandire

Dettaglio della skill `hd-graphics`.

1. **spandrel + PyTorch su CPU (pipeline collaudata).** Pesi `.pth`/`.safetensors` caricati con
   `spandrel`, inferenza a tessere sovrapposte (256 px + 16 di contesto: memoria limitata,
   senza cuciture visibili: il risultato è identico all'immagine intera solo se la portata del
   modello sta nei 16 px). Installazione:
   `pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install spandrel`.
   Modello predefinito per fondali, bande, filmati e sprite: **Real-ESRGAN anime 6B**
   (`RealESRGAN_x4plus_anime_6B.pth`, BSD-3-Clause), scaricato dalla fonte **fuori dal repository**
   (es. `~/modelli`). Licenze e indirizzi: `references/modelli.json`. Un modello segnato `escluso` viene
   rifiutato; un modello nuovo si registra lì, con la licenza dei **pesi** letta alla fonte, prima di usarlo.
   Scelta del modello: `--model <file>` oppure le variabili `REMASTER_MODEL_BG` (fondali, bande,
   filmati) e `REMASTER_MODEL_SPR` (sprite). Un modello configurato deve funzionare: se mancano
   torch/spandrel il comando si ferma con le istruzioni, non ripiega in silenzio.
   Tempi misurati (CPU 2 core): ~80 µs per pixel d'ingresso per tessera , ~110 µs
   con le sovrapposizioni: un fondale 320x200 ~7 s, 640x400 ~30 s; 100 fondali ~1 h.
2. **`realesrgan-ncnn-vulkan`** nel PATH: alternativa (Vulkan, anche senza CUDA); `--model` col
   nome del modello ncnn (es. `realesrgan-x4plus-anime`, lo stesso modello).
3. **Scale2x/3x** sugli indici di palette: sempre disponibile, deterministico, nulla di inventato.
4. **ComfyUI (opzionale, GPU)** solo per l'img2img con LoRA di stile e ControlNet tile
   (`COMFYUI_URL`, default `http://127.0.0.1:8188`), costruito da `tools/remaster_tools/comfy.py`
   dalla ricetta. Mai necessario per l'HD di base.
La riduzione finale da 4x alla scala del pacchetto usa LANCZOS per fondali e filmati e BOX per
gli sprite (niente aloni sui contorni).
