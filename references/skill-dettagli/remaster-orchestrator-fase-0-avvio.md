# Fase 0: avvio

Dettaglio della skill `remaster-orchestrator`.

**Se il gioco ha già un suo repository**: `rstool.py start <repository>` prima di tutto. Un remaster precedente porta regole e skill sue; finché contraddicono la suite si ripetono errori già risolti.

**Una domanda per volta, con le risposte da selezionare.** L'utente risponde spesso dal telefono. Prima `rstool.py project init`, poi si ripete:
1. `rstool.py project next` restituisce in `ask` la sola domanda da fare adesso;
2. la si passa ad AskUserQuestion **da sola** (testo, risposte e `multiSelect` come sono, il consiglio per primo con "(consigliato)"). Senza
   AskUserQuestion: la stessa domanda in chat con le risposte numerate, e ci si ferma lì;
3. `rstool.py project set <key> <value>` registra la risposta. Con `goal.areas` si aggiungono le nuove a quelle già scelte.
Ciò che l'utente ha già detto si registra senza chiederlo. Con `free_text` proponi tu le risposte da selezionare: titolo e file riconosciuti nella
cartella, la lingua in cui sta scrivendo; resta sempre "Altro". Le domande arrivano in quest'ordine:
- **creare o aggiornare**, poi **che cosa**: prima il gruppo, poi le sue aree. Con `aggiornamento` chiedi anche, sempre a parte, **che cosa non
  piace** di com'è adesso: è ciò che le prove devono dimostrare. Motore, asset approvati e decisioni già prese si leggono prima di proporre;
- **titolo** (se lo sa: anno, piattaforma, versione, lingua della sua copia), **file**, **lingua**. I file sono la cartella, gli allegati o l'immagine
  CD (.iso/.cue/.ccd) dell'utente: non scaricare mai il gioco da siti terzi, anche se lo definiscono "abandonware";
- **originale o remaster attuale**, solo per un aggiornamento e un'area per volta, con il tuo consiglio (`skill-dettagli/remaster-orchestrator-prove.md`).
  Prima guarda quali aree sono già rimasterizzate: le altre si registrano da sole con `project set goal.sources.<area> assente`.
Piattaforme e distribuzione hanno i loro default (tutte le piattaforme, `recipe`): dillo in una
riga e cambiali solo se l'utente lo chiede (`asset-pack` solo con permesso scritto del titolare
dei diritti, `distribution.rights_confirmed`; vedi `${CLAUDE_PLUGIN_ROOT}/references/legal-distribution.md`).
`rstool.py project missing` dice cosa manca; finché elenca domande della Fase 0, non andare oltre.
