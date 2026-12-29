# Fase 1c: piano tabellare e approvazione

Dettaglio della skill `remaster-orchestrator`.

Genera i pacchetti e la tabella: `rstool.py plan table analysis/conti.json` (le parti a
pagamento entrano se scelte; `--paid all` per mostrarle tutte come preventivo). Una riga per
voce di lavoro (i lotti della stessa voce stanno in una riga; il doppiaggio ha una riga per parte
del gioco con "✅ nei crediti" / "⏸️ oltre i crediti" e le parti fuori da `voice.scope` come
"⏸️ esclusa", non generate e registrate `deferred`;
`--detail` per una riga per lotto): emoji, cosa, agente, dipendenze e gruppo parallelo, tempo
stimato, costo, token stimati; gratuito e a pagamento separati, totali in fondo. L'analisi aggiunge
da sola i pacchetti che rende necessari: aggancio del Layer a un motore nuovo (`engine-hook`),
scala verticale per i pixel non quadrati (`pixel-aspect`), barra dell'interfaccia sotto l'area di
gioco secondo l'opzione scelta (`ui-bar` per A o non ancora scelta, `ui-bar-B` per B, `ui-bar-B` + `ui-bar-icons` per C), importazione del testo ufficiale da un'altra edizione (`text-import-<lingua>`),
restauro delle voci originali (`voice-restore`), sincronia labiale per le voci nuove (`lipsync`). Aggiungi sotto la tabella cosa
resta com'era e i rischi. Nel riepilogo sopra la tabella metti anche la **proporzione dei
pixel** decisa da sola, con la prova (`rstool.py project show` la riporta: candidato della tabella,
forme rotonde trovate, moda), così l'utente la vede e può contestarla. Chiedi: **approvi, o togli qualcosa?** Ciò che l'utente toglie va in
`project set` (es. `extras.manual false`) e la tabella si rigenera. Approvato:
`rstool.py plan packages analysis/conti.json --register` (registro in `remaster.json`),
`project set plan.approved true`, decisione con la data in `docs/stato.md`.
Subito dopo nasce il **report** (skill `remaster-report`): tutte le sezioni scelte, nello stile del gioco, ancora da fare.
Da qui in poi ogni avanzamento e ogni revisione passano da quella pagina, aggiornando solo i dati.
