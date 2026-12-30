# Fase 4: QA

Dettaglio della skill `remaster-orchestrator`.

Regressione visiva tra una passata e l'altra (`review diff`) e peso del pacchetto per telefono e
web (`release budget`) fanno parte della QA. Gli esiti stanno nel registro (`qa record`); prima del
rilascio `qa coverage` dice cosa non è ancora provato, versione per versione.
Partita completa automatica con lo stesso percorso sul remaster e, dove si può emulare, sull'originale
(`play run`, `play compare`), varianti fuori percorso (`play variants`), volume e memoria (`qa audio-level`,
`qa leaks`), screenshot affiancati, foto di ogni stanza guardate una per una, test del toggle in ogni
schermata tipo, salva/carica in ogni parte, controllo testi (troncamenti, glifi mancanti),
sincronia voci, fluidità di mouse e tasti (`engine controls`), menu nel tema del gioco, manuale
e aiuti (H avanza e non torna indietro), prova di avvio su ogni piattaforma prodotta. Il verificatore non deve essere
l'agente che ha prodotto gli asset.
