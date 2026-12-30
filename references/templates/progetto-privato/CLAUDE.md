# Istruzioni per agenti AI — <TITOLO> HD (repository privato)

Progetto: rendere *<TITOLO>* giocabile e rimasterizzato su un fork di ScummVM.
Lingua di lavoro con l'utente: italiano. L'utente può lavorare dal telefono.
Creato con graphic-adventure-remasterer: le regole generali sono nelle sue skill.

## Regole
- **Metodo = suite.** Le procedure di grafica, 16:9, voci e audio sono quelle di `graphic-adventure-remasterer`, aggiornata all'ultimo `main`; qui stanno solo dati, decisioni e gusti dell'utente. Mai copiare qui un metodo: invecchia.
- **Chiusura del lavoro**: ogni lavoro completato si chiude con la skill `chiusura-lavoro`
  (documentazione, commit, push, PR verso `main`; mai commit diretti su `main`). L'hook Stop
  `.claude/hooks/lavoro-in-sospeso.sh` segnala modifiche non committate o non inviate.
- **Cancellazioni**: prima di ogni commit `git status` per i file cancellati non voluti; l'hook
  `.githooks/pre-commit` (`rstool.py project hooks .`) blocca le cancellazioni grandi o di massa.
  Se la cancellazione è voluta: dirlo all'utente e ripetere con `ALLOW_DELETIONS=1` (mai `--no-verify`).
- **Roadmap** `docs/roadmap.md` (`rstool.py project roadmap`), aggiornata nella stessa PR; a "come va?"
  si risponde con una tabella (voce, stato, avanzamento, tempo stimato).
- **Prima l'uso**: prima di generare o correggere un media, `rstool.py usage scan/gate` (usato >
  usabile > mai usato) e, per le voci, `voice speaker-audit` (chi parla davvero).
- **Scelte e giudizi dell'utente**: sempre nel report interattivo privato (skill `remaster-report`: scelte da toccare con `report ask`, cursore con
  l'originale, note), mai a parole in chat né con file sciolti. `rstool.py review choose` (pagina locale) solo se il report non si può pubblicare.
- **Dati del gioco** e tutto ciò che ne deriva (asset, sprite, testi, voci, script) restano
  privati: niente Pages, artifact pubblici, gist, Release di repo pubblici. Il sito pubblico
  contiene solo il motore e la pagina di importazione.
- **Motore e contenuto separati**: il motore offre meccanismi generici; le correzioni di
  contenuto stanno nei file della patch (`assets/patch/...`). Mai modificare i file originali.
- **Stile del gioco**: <stilizzazioni da preservare, es. alfabeti finti, gag volute nei testi>.
- **Spese** (voci, immagini generative...): solo dopo approvazione esplicita con preventivo;
  le stime gratuite si possono fare. Registra speso e rimasto.
- **Voci**: una voce per personaggio, sempre con le stesse impostazioni (`docs/voci.md`).
- **Nel dubbio, si prova l'originale**: difetto solo nostro → si corregge; presente anche nell'originale →
  miglioria dichiarata, la decide l'utente.
- **Provato = scritto nel registro** `qa/proofs.tsv` (`rstool.py qa record`); cosa manca lo dice
  `rstool.py qa coverage`, mai la memoria.
- **Niente numeri magici** nel motore: valore con nome e fonte (`rstool.py qa magic-numbers <patch>`).
- **Agenti a tappe**: a circa 120 turni o al budget di token, consegne in `.tmp/consegne/<lavoro>.md`
  (modello `references/templates/consegne.md` della suite) e si riparte con un agente nuovo.
- **Pulizia**: chi crea build di prova, worktree o cloni li toglie a fine lavoro. Cartelle durature: <elenco>.
- Motore = patch git in `engine/patches/` sul commit di `engine/SCUMMVM_COMMIT`.

## Router: richiesta → procedura
| Richiesta | Skill | Agente |
|---|---|---|
| Bug giocando (crash, input, dialoghi, script bloccati, audio) | `bug-gioco` → integrazione nel motore | motore |
| Rendering HD/16:9, opzioni del motore | `engine-integration` | motore |
| Fondali, bande 16:9, insegne, upscaler, costi | `hd-graphics`, `widescreen` | grafica |
| Voci, testi | `voice-dubbing`, `localization` | voci-testi |
| Pacchetto e versione `patch-N` | `build-release` | — |
| Fine di qualunque lavoro | `chiusura-lavoro` | `revisore` |
Problemi indipendenti: un agente per area in parallelo; gli agenti non committano, chi coordina
integra, documenta e chiude.

## Comandi pronti
- `sh tools/stato.sh`: a "riprendi" e "come va?", prima di leggere altro.
- `sh tools/doc.sh <file.md> [titolo]`: indice o una sola sezione. I documenti grandi non si leggono interi.
- `tools/chiudi.sh -m "…" [-r ramo]`: commit, push e PR (`--prova` per vedere cosa farebbe).
- Attese lunghe (build, prove) in background con notifica, mai cicli di `sleep`.

## Mappa
`docs/architettura.md`, `docs/formati.md`, `docs/build.md`, `docs/rilascio.md`,
`docs/strumenti.md`, `docs/test.md`, `docs/censimento-voci.md`, `docs/voci.md`, `docs/stato.md`
(fatto, in verifica, da fare, decisioni prese con l'utente con la data).
