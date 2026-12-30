# Comodità moderne

Dettaglio della skill `engine-integration`.

- Manuale e aiuti in gioco (tasto H): skill `manual-hints` (formato `hint/<lang>.txt`,
  condizioni monotone su flag/oggetti/stanze visitate, indizio e soluzione a richiesta;
  manuale `manual/<lang>.md` leggibile dal menu).
- Clic destro breve per l'inventario; soglia di trascinamento in **pixel di gioco** (6 px), non
  dello schermo; pressione e rilascio nello stesso frame (tocco) gestiti; combinare oggetti
  dall'inventario; clic durante la camminata che cambia destinazione.
- Salvataggi con miniatura dallo schermo di gioco (non dal menu), formato originale invariato
  con intestazione estesa in coda; versione della patch nel menu.
- Sottotitoli in basso con fascia; attese delle voci sempre interrompibili da clic o tasto.
- **Evidenziare i punti cliccabili** (tasto, es. Tab, e pulsante sul telefono): contorno o icona
  sulle zone attive della stanza, letto dalle zone del motore (non dipinto negli sfondi).
- **Accessibilità**: dimensione dei sottotitoli e dei testi regolabile, fascia più scura,
  sottotitoli sempre attivi con le voci, cursore più grande, nessuna azione legata al tempo di
  reazione se l'originale non lo richiede.
- **Accelerare ciò che è già noto**: battute già lette saltabili in blocco, doppio clic su
  un'uscita per cambiare stanza subito, velocità di camminata regolabile (solo resa: la logica
  resta al passo originale, quindi con cautela sugli script a tempo).
Tutte disattivabili nel menu "Opzioni remaster"; in modalità originale (F8) spente.
