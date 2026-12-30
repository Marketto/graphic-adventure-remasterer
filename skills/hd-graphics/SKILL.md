---
name: hd-graphics
description: HD di fondali, sprite, oggetti, icone, puntatori, font e filmati nel rispetto della style bible, in asset conformi al contratto RAC, usando come riferimento il materiale più dettagliato del gioco (ritratti, primi piani, fondali ravvicinati) e lo stile scelto (cartoon con luce cinematografica o fotorealismo). Usala nella fase asset del remaster.
---

# Grafica HD

Regole trasversali (uso prima del lavoro, spese, motore/contenuto, scelte, repository): `${CLAUDE_PLUGIN_ROOT}/references/regole-comuni.md`.

**Prima di disegnare**: `rstool.py work ready draw`; prima di animare: `rstool.py work ready animate`.
Prerequisiti: `analysis/style-bible.md` approvata; `analysis/style-recipes.json` solo se si userà
l'img2img (esempio commentato in `${CLAUDE_PLUGIN_ROOT}/references/style-recipes.example.json`).
Nessuna GPU richiesta: la pipeline collaudata gira su CPU (2 core, 7 GB di RAM bastano).

## Backend (`rstool.py gfx backends` dice cosa c'è e quali modelli sono configurati)
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-modelli-e-backend.md` alla prima installazione o per cambiare modello. Predefinito: Real-ESRGAN anime 6B su CPU, pesi fuori dal repository, licenza in `references/modelli.json`.

## 0. Estrazione
Dal motore con l'opzione di dump del Remaster Layer (`remaster_dump=<cartella>`): fondali per scena + palette, ogni frame di sprite come
`.raw` (w, h, colore trasparente, palette, pixel) + `.png` di anteprima.
`rstool.py assets inventory <dump>` crea `analysis/assets.csv` (tipo, chiave, dimensioni,
scena, frequenza d'uso) per dare priorità ai frame più visti.

## 0b. Riferimenti incrociati (prima di fondali e sprite)
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-riferimenti-incrociati.md`.
Prima di inventare un dettaglio, cerca dove il gioco lo mostra già:
1. fondali della stessa zona a zoom o porzioni diverse: `rstool.py gfx related <dump>/bg`, verifica del
   foglio, poi `rstool.py gfx related-apply` (allarga il ravvicinato, arricchisce l'intero);
2. ritratti e primi piani dei personaggi: riferimento per i volti degli sprite;
3. scheda di ogni personaggio (volto, capi, materiali, colori, segni distintivi).

## 1. Fondali
**Due livelli, da dire all'utente.** *Ingrandito*: i punti qui sotto. *Rifatto*: ridisegno, 16:9, colori, luci e prova nel gioco, la ricetta di
`${CLAUDE_PLUGIN_ROOT}/references/conoscenza/grafica/14-scene-ridisegnate-e-luci.md`. Se l'utente ha scelto il secondo, ogni stanza fa **tutti** i passi prima di
essere mostrata come finita (skill `remaster-report`, passaggi obbligatori).

Dettagli e misure: `${CLAUDE_PLUGIN_ROOT}/references/conoscenza/grafica/02-upscaler-modelli-provati-e-scelta.md` e `03-pipeline-degli-sfondi.md`.
`rstool.py gfx bg <dump>/bg --out remaster/gfx/bg --scale 3 --format jpg [--model ~/modelli/RealESRGAN_x4plus_anime_6B.pth] [--recipe analysis/style-recipes.json]`
1. Conversione dell'originale con **la stessa palette che usa il motore** (altrimenti il test
   "pixel uguale allo sfondo" del compositore fallisce).
2. **Scelta dell'upscaler su fogli numerati** (0 = originale, 1 = attuale, poi i candidati), con
   batterie separate per fondali e personaggi: il migliore per uno non lo è per l'altro.
   Scelta attuale: **Real-ESRGAN anime 6B** per entrambi: colori vicini all'originale, tratti puliti, volti
   non anneriti. I modelli "Sharp" 2x sfocano o cancellano i volti.
3. Solo se la style bible lo chiede e c'è una GPU con ComfyUI: img2img con LoRA di stile e
   ControlNet tile, denoise basso; poi **ricolorazione sulla palette originale** (`color_lock`,
   applicata in automatico dopo l'img2img). `--no-ai` lo esclude.
4. 4x → 3x con LANCZOS, JPEG q90 **4:4:4** (`--format jpg`; il 4:2:0 sporca i bordi colorati).
5. **Ripartibile**: una scena già fatta con stessa scala, modello e ricetta si salta
   (`--no-resume` per rifarla); il modello usato è scritto in `<scena>.jpg.json`.
6. Le bande 16:9 si ingrandiscono **con lo stesso modello** dei fondali:
   `rstool.py widescreen extend ... --model <stesso file>` (o la stessa `REMASTER_MODEL_BG`).
7. **Facoltativo, dopo una prova approvata**: scena ridisegnata per intero (`gfx redraw`), 16:9, colori
   dell'originale (`gfx faithful`), luci (`gfx relight`) e prova nel gioco, in quest'ordine:
   `${CLAUDE_PLUGIN_ROOT}/references/conoscenza/grafica/14-scene-ridisegnate-e-luci.md`. Una scena a cui manca un passo non è finita.
Controlli automatici (`rstool.py gfx check`): stessa composizione (SSIM sul ridotto ≥ 0.85),
nessuna deriva cromatica (ΔE medio ≤ 6), nessuna scritta inventata. Verifica sempre nel log del
motore che l'HD sia stato caricato: un'edizione con dimensioni diverse lo fa scartare in silenzio.

## 2. Sprite e animazioni
`rstool.py gfx sprites <dump>/spr --out remaster/gfx/spr --scale 3 [--model ~/modelli/RealESRGAN_x4plus_anime_6B.pth] [--format jpg] [--no-ink]`
- **Coerenza prima di tutto.** Migliaia di fotogrammi non reggono la generazione AI fotogramma
  per fotogramma: solo trattamenti **deterministici** (stesso input → stesso output; i test lo
  verificano). `--ai` (img2img per fotogramma) solo per pochi fotogrammi statici approvati.
- **Ridisegno guidato (facoltativo, si sceglie dopo una prova)**: `rstool.py gfx ref-pack` mette in un solo foglio le
  pose, i ritratti e la scheda del personaggio, nello stile `cartoon` o `fotorealismo`; `rstool.py gfx ref-import`
  riporta la risposta sulle sagome e la misura. Passa solo se regge l'intero ciclo di camminata
  (dettagli in `hd-graphics-riferimenti-incrociati.md`); altrimenti resta la pipeline deterministica.
- **Ridisegno locale e gratuito, con misure costanti tra le pose**: `gfx redraw`, `gfx heights`, `gfx pose-check`, `gfx pose-fit`,
  `gfx decal` (scritte, loghi, tatuaggi e altri dettagli proiettati in 3D su qualsiasi parte del corpo o dei vestiti), `gfx match-colors`. Procedura:
  `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-pose-e-luci.md`. Le pose si confrontano per segmenti tra le
  articolazioni, mai per altezza totale.
- **Scheda di identità, prima di tutto** (`gfx pose-card identity`): volto, trucco, capelli, segni, vestiti e colori letti dove il gioco li mostra più grandi: **prima i volti che parlano
  nei dialoghi, tutte le espressioni** (`faces`, obbligatori: `prompt` e `gfx redraw` si fermano senza), poi ritratti, menu, schermate intere. Guida il modello principale; le altre pose partono da quello. `recolour` riporta ogni materiale al colore dell'originale; `audit` boccia i colori lontani.
- **Due giri, sempre in quest'ordine.** Primo: `gfx closeups-find` cerca in tutto l'estratto gli elementi disegnati più grandi (volti che parlano, mani, gioielli, vestiti in
  primo piano), `gfx closeups job|rank|choose|graft|recolour|check|confirm` (più semi, classifica, scelta) li migliora uno per uno e l'utente li approva. Secondo: le figure intere, con quegli elementi come riferimento. Il secondo
  giro si ferma da solo finché il primo non è finito. Procedura: `skill-dettagli/hd-graphics-pose-e-luci.md`, "Primo giro".
- **Scheda di posa, obbligatoria per ogni posa ridisegnata**: `gfx pose-card read` (si guarda l'originale ingrandito e si scrive cosa fanno mani,
  braccia, testa, bocca, gambe, cosa tiene, cosa non si vede), `prompt` (rifiuta le schede incomplete), `audit` (sagoma e dettagli, originale accanto),
  `confirm`. Senza conferma sull'ultimo disegno la posa non è finita. I dieci passi, uguali per ogni personaggio, sono in `skill-dettagli/hd-graphics-pose-e-luci.md`.
- **Dopo ogni ingrandimento** `gfx details <originali> <ingranditi> --out … --sheet …`: rimette occhi, puntini, rivetti e fili persi, elenca ciò
  che va ridisegnato. Il foglio si guarda, volti e scritte per primi (`conoscenza/grafica/10-controlli-di-qualita.md`).
- **Camminate e altre animazioni ridisegnate**: non si genera ogni fotogramma. `gfx walk` piega lungo le ossa i disegni approvati, con
  **un solo movimento 3D per tutte le direzioni**, a quanti fotogrammi servono. Procedura:
  `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-animazioni.md`; misure e lezioni: `conoscenza/grafica/16-animazioni-con-lo-scheletro.md`.
- **Né rigida né di gelatina**: il busto è un solido in 3D (petto, bacino e testa rigidi, vita e collo che si piegano), mai un disegno stirato; capelli lunghi in ciocche rigide (`strands`),
  vestiti che seguono in ritardo (`follow`). Tutte le tecniche di movimento sono nella tabella in testa a `hd-graphics-animazioni.md`: per ogni personaggio si passano una per una. Si giudica in movimento.
- Prima l'uso: solo i fotogrammi che il gioco carica (`usage scan` o `dumpall` del driver); spesso
  la maggior parte di quelli senza HD sta in file mai caricati.
- Pipeline deterministica (`gfx sprites`): contorno smussato, inchiostro, colori fuori sagoma, PNG con alpha. Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-pipeline-sprite.md` se il risultato ha
  aloni, scalini o macchie, prima di cambiare modello.
- **Si decide guardando**: 3-4 personaggi affiancati per ogni variante; poi lo stesso valore per tutto.
- **Personaggi riconoscibili** (opera d'origine in `remaster.json` → `source_work.characters`,
  vedi `style-bible` §1b): per i lineamenti il riferimento è l'**artwork ufficiale dello stesso
  gioco** (copertina, scatola, manuale, primi piani e ritratti dei dialoghi), mai fotografie o
  fotogrammi della persona reale, né come immagine guida né come LoRA. Gli attori restano un
  riferimento d'epoca (costumi, luce), mai un modello per i volti.
- Sprite peggiorato dall'HD → toglilo dall'indice: il motore usa l'originale.
- Copertura: il dump vede solo i fotogrammi disegnati; ripeti `fuzz` su ogni parte finché i
  fotogrammi nuovi si azzerano.

## 3. Interfaccia, inventario, cursori
Come gli sprite (sono frame). Per i dettagli piccoli spesso è meglio il vettoriale ("doppio +
vettoriale"). Icone dell'inventario da un fotogramma unico pulito; puntatori HD RGBA con l'icona
dell'oggetto in mano (`ui/cursor/`). Sprite a tempo e a forma libera, fotogrammi uniformati,
varianti proposte accanto all'originale: `${CLAUDE_PLUGIN_ROOT}/references/conoscenza/grafica/11-oggetti-puntatori-icone.md`.

## 4. Font e testi
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-font-e-testi.md` per i font e i testi HD.
**Proposta di leggibilità, sempre e senza che l'utente la chieda**: con i font HD in gioco, per etichette, azioni e sottotitoli si rivalutano font,
riempimento, bordo, stacco dallo sfondo, **spazio tra lettere, tra parole e tra righe**, e si propongono 2-3 varianti su schermate vere accanto a "com'è ora":
`${CLAUDE_PLUGIN_ROOT}/references/conoscenza/grafica/17-leggibilita-delle-scritte.md`. I font non sono finiti finché l'utente non ha scelto.

## 5. Filmati
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-filmati.md` per i filmati.

## 6. Framerate alto delle animazioni (opzionale, con conferma)
Il Layer interpola lo scorrimento senza asset nuovi. Per animazioni molto scattose
(camminate a 6-8 fotogrammi) si possono generare frame intermedi (`gfx/inbetween/`) con
interpolazione video (RIFE) sul livello fedele: proponilo su 2-3 animazioni di prova e
fallo approvare, perché può tradire il ritmo voluto dall'animatore.

## Consegna e revisione
Appena pronto il primo fondale: `rstool.py gfx compare <orig> <hd> --out review/<scena>.png` e manda
l'immagine affiancata all'utente. Ogni lotto di 20 fondali: galleria di revisione
(`rstool.py review compare <dump>/bg remaster/gfx/bg`) prima di proseguire. Per i filmati:
2-3 secondi di prova (`--max-frames`) prima della passata intera.
