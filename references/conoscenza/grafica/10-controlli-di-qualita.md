# Controlli di qualità

- **Confrontare sempre con l'originale 1x**, ritagliando la stessa zona in 1x e in HD.
- **Indice di nitidezza banda/centro** su tutte le stanze, per trovare le bande sfocate.
- **Scansione automatica delle righe di bordo**, poi verifica a occhio dei candidati.
- **Esecuzione con il driver di test:** log di caricamento dell'HD e screenshot HD delle stanze interessate, cercando aloni, bordi tagliati e sfarfallii.
- **Differenza media del centro dopo un ritocco della banda:** deve essere vicina a 0, cioè solo ricodifica.
- **Dettagli persi nell'ingrandimento** (`gfx details <originali> <ingranditi> --out … --sheet …`). Gli upscaler scambiano per rumore ciò che è piccolo: puntini di una stoffa, pupille, rivetti, una spia colorata, fili sottili. Il controllo riporta l'ingrandito alla misura dell'originale e cerca i punti isolati che non si vedono più, le parti sparite e le zone il cui disegno è cambiato; poi li rimette. La **retinatura non è un dettaglio**: si riconosce perché alterna ovunque, e lisciarla è giusto. Su circa 1.400 fotogrammi tre su quattro avevano almeno una perdita, quasi sempre di pochi pixel.
- **Cosa la riparazione non fa**: rimette colori e punti, non ridisegna. Volti alti dieci pixel e scritte minute restano storti anche se i numeri tornano: vanno ridisegnati (o, per le scritte, ricomposti con il carattere del gioco). Il foglio `--sheet` si guarda sempre.
