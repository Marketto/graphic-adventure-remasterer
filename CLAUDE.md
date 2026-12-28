# Istruzioni per agenti AI — graphic-adventure-remasterer

Questo repository contiene la **suite agentica** (skill, agenti, strumenti, patch del motore) per
rimasterizzare avventure grafiche 2D. Lingua di lavoro: italiano.

## Regole fisse
- **Repository pubblico.** Mai nomi di giochi, personaggi, luoghi, sviluppatori, editori o motori
  proprietari; mai testi, immagini, suoni, script o dati di un gioco, neanche come esempio nei
  test o nella documentazione (usa esempi inventati). Si possono citare strumenti e servizi open
  source o commerciali (ScummVM, AGS, DOSBox, ffmpeg, ElevenLabs, fal.ai...).
- Prima di ogni commit: `python3 tools/ip_guard.py --staged` deve passare (hook `pre-commit` e
  `commit-msg` in `.githooks/`, attivali con `git config core.hooksPath .githooks`; la CI rifà gli
  stessi controlli). Il controllo blocca: termini protetti (lista di hash), file multimediali e
  binari, file grandi, **segreti** (chiavi API, token, chiavi private), **e-mail personali**, e i
  **testi del gioco**: elenca le cartelle dei testi privati (catalogo, OCR del manuale...) in
  `<.git>/ipguard-private`, una per riga, e il controllo li usa da solo, mai committati. Se lavorando su un gioco emergono nuovi nomi
  da proteggere, aggiungili con `python3 tools/ip_guard.py --add "<termine>"` (salvati come hash).
- **Aggiornamento continuo** (richiesta dell'utente, 28/12/2026): ogni miglioramento nato lavorando su un gioco si porta
  qui subito e senza chiederlo, nello stesso lavoro: strumento o motore, test, skill, nota.
- **Soluzione generica prima di tutto**: si cerca sempre la strategia valida per qualsiasi gioco. Uno script scritto per un
  gioco solo è un segnale: si trasforma in un comando con i dati in un file. Solo i dati (disegni, testi, aggancio del
  motore) restano nel repository privato del gioco.
- Il lavoro su un gioco specifico vive in un **repository privato** del gioco, mai qui. Qui si
  portano solo tecniche e regole generalizzate (in `references/conoscenza/`, nelle skill, nel codice).
- Il codice del Remaster Layer è codice ScummVM (GPL-3.0-or-later): rispetta `AI-GUIDELINES.md`
  di ScummVM nei fork (trailer `Assisted-by:`, niente co-autorialità AI, nessuna PR upstream per
  conto dell'utente).
- Lavoro su rami e PR verso `main`; test (`python -m pytest -q tools/tests`) verdi prima della PR.

## Mappa
- `skills/remaster-orchestrator/` — il flusso completo; le altre skill sono le fasi.
- `references/conoscenza/` — esperienza pratica in file brevi per argomento (indice in `README.md`); `references/regole-comuni.md` — regole trasversali; `references/skill-dettagli/` — parti delle skill lette su richiesta.
- `references/asset-contract.md` — formati e chiavi degli asset (RAC v1).
- `engine/scummvm-remaster-layer/` — patch per ScummVM e guida di integrazione.
- `tools/` — `rstool.py` (pipeline), `ip_guard.py` (controllo del repository pubblico), test.
