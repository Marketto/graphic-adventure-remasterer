# Fase 0: avvio

Dettaglio della skill `remaster-orchestrator`.

L'utente risponde spesso dal telefono: **una sola schermata** AskUserQuestion (senza
AskUserQuestion: poche domande in un messaggio). Chiedi soltanto:
1. **titolo del gioco** (e, se lo sa, anno, piattaforma, versione floppy/CD, lingua della sua
   copia) → `rstool.py project init "<titolo>"`;
2. **file del gioco**: cartella del PC (tramite la connessione al computer), allegati o
   immagine CD (.iso/.cue/.ccd) → `project set paths.game_files <percorso>`. Non scaricare mai
   il gioco da siti terzi, anche se lo definiscono "abandonware": serve la copia dell'utente;
3. **lingua dell'utente** (proponi quella in cui sta scrivendo) → `project set languages.user it`.
Piattaforme e distribuzione hanno i loro default (tutte le piattaforme, `recipe`): dillo in una
riga e cambiali solo se l'utente lo chiede (`asset-pack` solo con permesso scritto del titolare
dei diritti, `distribution.rights_confirmed`; vedi `${CLAUDE_PLUGIN_ROOT}/references/legal-distribution.md`).
`rstool.py project missing` dice cosa manca; finché elenca domande della Fase 0, non andare oltre.
