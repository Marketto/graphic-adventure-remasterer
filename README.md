# graphic-adventure-remasterer

Suite agentica (plugin per Claude Code + app con Claude Agent SDK) per il remaster HD delle
avventure grafiche 2D uscite fino alla fine degli anni '90. Ti chiede titolo, file e lingua, verifica il supporto
del motore in ScummVM o in altri interpreti open source, ricava lo stile del gioco, rifà
grafica, testi, audio e voci, e produce eseguibili e una patch distribuibile che richiede la
copia originale del giocatore. Un tasto (F8) passa in ogni momento dalla versione originale a
quella rimasterizzata.

Le regole e le tecniche vengono da remaster completi fatti con la suite (il "banco di prova");
qui sono riportate in forma generica in `references/conoscenza/`.

> Questo repository è **pubblico** e non contiene giochi, dati di gioco, riferimenti a opere
> protette né asset derivati. Ogni remaster vive in un repository **privato** a parte.
> `tools/ip_guard.py` lo verifica a ogni commit (vedi sotto).

## Come si usa
**In Claude Code** (consigliato: serve accesso a GPU/CPU, compilatori e ai file del gioco)
```
claude --plugin-dir /percorso/graphic-adventure-remasterer
> /remaster <titolo del gioco>
```
**App standalone** (stesso plugin, interfaccia a terminale)
```
cd app && pip install -r requirements.txt
python remaster_studio.py --project ~/remaster/mio-gioco "<titolo del gioco>"
```
Variabili: `ANTHROPIC_API_KEY` (o login del CLI), `ELEVENLABS_API_KEY` per il doppiaggio,
`FAL_KEY` per l'outpainting a pagamento, `COMFYUI_URL` se usi ComfyUI in locale.

## Il flusso
1. **Avvio**, una domanda per volta con le risposte da selezionare: prima di tutto **cosa vuoi creare o aggiornare** (tutto, o solo sfondi, formato, personaggi, scritte, testi, audio,
   voci...); per ciò che è già rimasterizzato, se partire dal materiale originale o dal remaster attuale; poi titolo, file del gioco, lingua dell'utente. Dentro le aree scelte tutto ciò che è gratuito è incluso di
   default (grafica HD, 16:9 con metodi locali, framerate, audio, restauro delle voci originali,
   manuale e aiuti, tema GUI, controlli fluidi, motore patchabile, build per tutte le
   piattaforme, distribuzione a ricette) e, se il gioco non c'è nella tua lingua, la traduzione.
2. **Analisi gratuita**: compatibilità, provenienza dei file (avviso sui collegamenti a siti di
   terze parti), lavoro esistente, lingue e voci esistenti per la tua edizione, estrazione
   (dal Layer, o senza Layer con un adattatore del repository privato: `engine extract`),
   inventario, proporzione dei pixel decisa da sola (`widescreen aspect-auto`: tabella
   dell'epoca e forme rotonde misurate nel dump; chiede solo nel dubbio, con il foglio di
   confronto; misura manuale con `widescreen aspect-measure`), classificazione delle scene per il 16:9, conteggi e stime
   (`plan estimate`). Poi **solo le domande a pagamento con il costo stimato** (ElevenLabs se il doppiaggio nella tua lingua non esiste, tetto di spesa; se il gioco è
   tratto da un film, una serie o un cartone, per ogni personaggio riconoscibile se vuoi una voce
   simile a quella dell'opera, ottenuta scegliendo e regolando voci esistenti della libreria,
   senza cloni) e il **piano
   in tabella** (emoji, agente, dipendenze, tempi, costi, token: `plan table`) da approvare o
   sfoltire. Il lavoro procede a pacchetti in sotto-sessioni parallele sotto 200k token,
   monitorate dalla sessione principale (`plan status`), che resta libera per darti lo stato.
   Prima del piano completo ci sono le **prove**: pochi campioni nel formato finale, accanto a originale e versione
   attuale. Le vedi nel report del progetto e dici se vanno bene o cosa cambiare; si rifanno finché non li approvi.
3. **Motore**: fork di ScummVM + Remaster Layer, gioco completabile, motore che accetta patch su
   testi, voci e immagini, tempi calibrati sull'originale nell'emulatore o nella VM della sua
   piattaforma (DOSBox, VM Windows d'epoca, Wine...), controlli fluidi, interfaccia nello stile
   del gioco, salvataggi, menu, manuale e aiuti in gioco.
4. **Asset**: grafica HD, bande 16:9 (fogli numerati da approvare), testi e traduzioni, audio
   (normalizzazione per gruppo e poi mix), voci (censimento, provini, preventivo, approvazione,
   verifica), manuale e aiuti.
5. **QA indipendente** e **rilascio**: build per Windows, Linux, macOS, Android, Web, pagina HTML
   unica per il telefono, patch e installer che verifica la copia del giocatore.

## Contenuto
| Cartella | Cosa |
|---|---|
| `skills/` | orchestratore + 14 skill (report, motore, style bible, grafica HD, corpo solido, capelli e vestiti, 16:9, localizzazione, audio, doppiaggio, integrazione nel motore, manuale e aiuti, launcher e cloud, rilascio) |
| `agents/` | 10 subagenti specializzati, tra cui un QA indipendente e un revisore |
| `commands/remaster.md` | comando `/remaster` |
| `tools/rstool.py` | pipeline a riga di comando (moduli caricati solo quando servono): **censimento d'uso** prima di ogni lavoro (`usage scan`: usati, solo commentati per la versione extended, mai usati, flag mai impostati; `usage gate` sui lotti a pagamento), progetto (con tetto e registro delle spese e dei pacchetti di lavoro, roadmap con emoji, hook del repository privato), piano (stime di tempi, costi e token, pacchetti per sotto-sessioni, tabella, stato), rilevamento (con avviso sui collegamenti a siti di terze parti), estrazione senza Layer con adattatore e validazione del dump, emulatore di riferimento, misura dei tempi e della velocità delle macchine d'epoca (`engine cadence`, `engine machine-speed`), tempi di caricamento (`engine loading`), fluidità dei controlli, chiavi e copertura degli asset, pacchetto canary, stile, grafica (upscaler Real-ESRGAN su CPU, registro delle licenze dei modelli in `references/modelli.json`, sprite con contorno e inchiostro), filmati, font, proporzione dei pixel (candidata e misurata), 16:9 (classificatore con nomi delle stanze e lati aperti/chiusi, LaMa, quilting, ricette anche in prospettiva, controlli, fal.ai opzionale; bande fino a 20:9 per i telefoni, maschere degli effetti prolungate, sprite tagliati al bordo), gallerie di revisione, pagina di scelta tra varianti (`review choose`) e regressione visiva, maschere degli effetti di scena (`gfx effect-mask`), riferimenti incrociati (`gfx related`, `gfx related-apply`: stessa zona a zoom diversi, per allargare e arricchire i fondali; `gfx ref-pack`, `gfx ref-import`: sprite ridisegnati con ritratti, scheda dei vestiti e stile), dettagli persi nell'ingrandimento rimessi dall'originale (`gfx details`), ricerca degli elementi disegnati più grandi e loro miglioria prima delle figure intere (`gfx closeups-find`, `gfx closeups`), schede di identità e di posa per i personaggi ridisegnati, con controllo e correzione dei colori (`gfx pose-card`), animazioni con lo scheletro (`gfx walk`) con capelli, vestiti e parti morbide che seguono il corpo (`gfx follow`) e, per chiome lunghe, gonne e cappotti, una guida 3D che muove il disegno approvato (`gfx masses`, skill `hair-and-cloth`), corpo in 3D sotto al disegno con ombre continue e volto approvato (`gfx solid`, skill `solid-body`), stanze ridisegnate con colori, contenuto e luci dell'originale (`gfx redraw`, `widescreen merge`, `gfx faithful`, `gfx relight`), report del progetto con passaggi obbligatori e cursore originale/nuovo (`report`), testi, audio (gruppi e mix, restauro del parlato originale, brani ed effetti tra i MIDI), registro delle prove (`qa record`, `qa coverage`), pagina di completamento in pixel art (`qa progress`) con il contributo di ogni autore al codice del motore (`qa authors`), numeri senza nome nella patch (`qa magic-numbers`), volume e memoria (`qa audio-level`, `qa leaks`, anche dai log di valgrind), partita completa con lo stesso percorso su remaster, originale emulato e telefono (`play run`, `play variants`, `play compare`, `play coverage`), con il giocatore automatico già pronto per i motori con il Layer, voci (chi parla davvero: `voice speaker-audit`, stima sui testi unici, trascrizione locale, tratti dei parlanti in file lunghi con trascrizione e impronte locali, misure di un parlato di riferimento, misure riusabili delle candidate e classifica delle voci esistenti più simili con controlli su musica, ottava ed età: `voice segments`, `voice reference`, `voice measure`, `voice match`), tema GUI, aiuti, manuale (con OCR dei PDF scansionati), ricette (esempio in `references/recipe.example.json`), rilascio e peso del pacchetto |
| `tools/blender/passes.py` | passate del modello 3D di un personaggio per `gfx drape` (serve Blender o il modulo `bpy`) |
| `tools/ip_guard.py` | controllo che il repository resti privo di contenuti e riferimenti a giochi |
| `tools/guard_deletions.py` | blocca i commit che cancellano per errore molti file o file grandi (anche nel repository privato) |
| `tools/remaster_tools/templates/launcher/` | unione a tre vie e sincronizzazione Dropbox dei salvataggi per il launcher |
| `engine/scummvm-remaster-layer/` | patch per ScummVM (`engines/remaster/`) + guida di integrazione |
| `ci/` | workflow GitHub Actions multipiattaforma, librerie Android, build locale |
| `app/` | app standalone con Claude Agent SDK |
| `references/` | contratto degli asset (RAC v1), ricetta di stile d'esempio, distribuzione lecita, modelli (repository privato con i comandi pronti, consegne tra agenti, richiesta di permesso), `conoscenza/` (esperienza pratica in forma generica) |

## Conoscenza
| Nota | Contenuto |
|---|---|
| `references/conoscenza/` | esperienza pratica in file brevi per argomento (indice in `README.md`): `motore/` (motore e contenuto separati, renderer HD, 16:9, scorrimento, camera e veicoli, tempi, input, salvataggi, aiuti, driver di test, effetti di scena, filtri, contenuti tagliati, launcher e cloud, web, rilasci), `grafica/` (upscaler, fondali, bande 16:9, insegne, sprite, oggetti e puntatori, font, riferimenti incrociati, coerenza tra pose, luci dalle maschere, animazioni con lo scheletro, modello su misura, costi), `voci-audio/` (doppiaggio, chi parla davvero, testi, normalizzazione, musica, effetti sonori, flusso con agenti) |
| `references/regole-comuni.md` | regole trasversali in un solo posto (uso prima del lavoro, spese, motore/contenuto, scelte dell'utente, repository, privacy, confronto con l'originale, prove, agenti a tappe, pulizia) |
| `references/skill-dettagli/` | parti delle skill che servono solo in casi particolari, lette su richiesta |

## Requisiti sul tuo PC
Python 3.10+ con `numpy` e `Pillow`; `ffmpeg`; `git` e toolchain C++ per ScummVM.
Consigliati per la grafica: `torch` (build CPU) + `spandrel` per l'upscaler
(Real-ESRGAN anime 6B) e LaMa, tutto su CPU (2 core e 7 GB di RAM bastano; pesi scaricati fuori dal
repository, scelti con `REMASTER_MODEL_BG` / `REMASTER_MODEL_SPR`). Opzionali:
`realesrgan-ncnn-vulkan`, `fluidsynth` + soundfont, munt (MT-32) con le tue ROM, una GPU con
ComfyUI (solo per l'img2img), chiavi ElevenLabs e
fal.ai (solo se scegli l'outpainting a pagamento), l'emulatore o la VM della piattaforma
originale (DOSBox, 86Box/PCem, QEMU, Wine, WinUAE/FS-UAE, Hatari...) con ROM e sistemi tuoi,
Xvfb + `xdotool` per le misure automatiche, `faster-whisper` per la trascrizione locale delle
voci, `resemblyzer` (con `setuptools<81`) per le impronte vocali di `voice segments`, `yt-dlp`
con un runtime JS (`node` e il pacchetto `yt-dlp-ejs`) per l'audio dei riferimenti dalle
piattaforme video, DeepFilterNet per il restauro del parlato originale.

## Stato delle verifiche
- `tools/`: test automatici su dati sintetici (`python -m pytest tools/tests`), tutti verdi; un
  test controlla anche che skill, agenti e documenti citino solo comandi, opzioni e file esistenti.
- Remaster Layer: si applica su ScummVM `5d13ee16`, compila, collega, 419/419 test di `make test`
  verdi (12 nuovi: chiavi, composizione, 16:9/mouse, scorrimento sub-pixel, fondali localizzati,
  allungamento per pixel non quadrati: dimensioni e 16:9, righe filtrate, mouse, pixel quadrati
  invariati; sagoma, luce e bordi degli sprite; ricomposizione parziale uguale a quella intera).
- Prova del Layer su un secondo gioco vero (320x200, 32 colori, motore senza back buffer): due stanze
  con fondali e personaggio HD, 16:9, toggle; senza pacchetto 105 fotogrammi su 105 identici
  all'originale; ricomposizione parziale identica a quella intera su 589 fotogrammi.
- Build Linux in modalità release verificata; Windows, macOS, Web e Android da provare al primo
  giro di CI.
- Prova reale della Fase 1 su un secondo gioco senza Layer: estrazione con adattatore, inventario,
  stile, piano e classificazione 16:9 tarata su scene etichettate a mano
  (`references/conoscenza/grafica/04c-classificazione-16-9.md`).
- Non ancora provati con questo codice su un gioco vero: generazione grafica, ElevenLabs via API,
  fal.ai via API (il client è provato solo con un servizio finto).
- Tema GUI: generato dal tema di ScummVM dello stesso commit e caricato nel ScummVM compilato
  sotto Xvfb, con colori, font e logo sostituiti (schermata verificata).
- Da implementare per ogni gioco: i comandi `inputlog`, `mousepath`, `keyhold` del driver di
  test, che vanno scritti nel motore del gioco. Le tecniche in
  `references/conoscenza/` invece sono state usate in produzione.

## Repository pubblico: regole
- Nessun nome di giochi, personaggi, luoghi, sviluppatori o motori proprietari; nessun testo,
  immagine, suono o dato di gioco, neanche come esempio nei test. Strumenti open source citabili.
- Prima di ogni commit: `python3 tools/ip_guard.py --staged` (installa gli hook `pre-commit` e
  `commit-msg` con `git config core.hooksPath .githooks`). Controlla il contenuto davvero in
  staging e il messaggio di commit: termini protetti, file multimediali o binari, file grandi,
  segreti (chiavi API, token, chiavi private), e-mail personali e, se configurati in
  `<.git>/ipguard-private`, i testi privati del gioco (sequenze di 6 parole). La lista dei termini vietati è salvata solo come hash
  SHA-256 (`.ipguard/denylist.sha256`); nuovi termini: `python3 tools/ip_guard.py --add "termine"`.
  In locale si può aggiungere `--private-texts <testi del gioco>` per trovare frasi copiate.
- Lo stesso controllo gira in CI (`.github/workflows/ip-guard.yml`).

## Regole da sapere
- I file del gioco originale non si distribuiscono mai; l'installer verifica la copia del giocatore.
- Asset HD, traduzioni e voci sono opere derivate: per pubblicarli serve il permesso del titolare
  dei diritti, altrimenti si usa la modalità `recipe` (vedi `references/legal-distribution.md`).
- Lo scopo sono patch HD non ufficiali, senza scopo di lucro e lecite. Per i personaggi di un
  film, una serie o un cartone: voce simile solo scegliendo e regolando voci esistenti (nessuna
  clonazione, il materiale di riferimento resta locale e si cancella dopo la misura), volti dal
  solo artwork ufficiale del gioco, mai da foto della persona reale.
- ScummVM vieta la co-autorialità AI e gli asset generati con AI nel progetto ufficiale: il fork usa
  `Assisted-by:` e nulla viene proposto upstream senza la tua revisione.

## Licenza
GPL-3.0-or-later (vedi `LICENSE`), come ScummVM a cui si integra il Remaster Layer.
