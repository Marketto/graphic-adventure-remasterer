# Il modello 3D completo del personaggio

Dettaglio della skill `solid-body`. Regola dell'utente (31/12/2026): **prima un modello 3D completo, con mani, piedi, capelli e vestiti e un movimento fluido e naturale; poi lo si mette
nelle varie angolazioni e posizioni e ci si disegnano sopra i fotogrammi.** Vale per tutti i personaggi che si muovono.

## Perché
Muovere pezzi di disegno piatti sembra la via corta. Su un personaggio sono serviti cinque giri di correzioni e il giudizio finale è stato "braccia e mani di cartone che oscillano".
Ogni giro correggeva un sintomo (busto che si gonfia, spalle incollate, polsi, mani) di una causa sola: un disegno non ha l'altra faccia, non ha profondità, non ha dita.
Anche un corpo 3D generico non basta: un manichino rigido è stato bocciato come "burattino". Servono anatomia, vestiti e movimento veri **insieme**.

## Che cosa ha il modello
| Parte | Come deve essere | Errore tipico |
|---|---|---|
| Corpo | uno solo per tutte le viste, proporzioni misurate sui disegni approvati (segmenti tra le articolazioni) | una scheda per vista: i lati non coincidono |
| Mani | destra e sinistra vere, con pollice e dita articolate; di lato la mano lontana mostra l'altra faccia | stesso braccio copiato: due mani destre |
| Posa delle mani | rilassate, dita semiaperte e un po' piegate, polso morbido; chiuse solo se il personaggio stringe qualcosa | pugni stretti mentre cammina, solo perché l'originale ha pochi pixel |
| Piedi e scarpe | la scarpa del personaggio, con suola; tallone, pianta, punta che si piega | piede che scivola, punta tagliata |
| Capelli | masse con volume, attaccate alla testa, che seguono in ritardo (`hair-and-cloth`) | ciocche piatte |
| Vestiti | sul corpo, con cuciture, polsini, orli, risvolti; la spalla e il busto sono la stessa stoffa. Un orlo elastico non si apre con le cosce, una gonna sì | manica appoggiata sul busto; maglia che si gonfia a ogni passo |
| Segni | occhiali, lettere, stemmi, gioielli attaccati alla superficie, dal lato giusto | lettera al contrario nella vista specchiata |

La base può essere un corpo umano libero con scheletro completo di mani, portato alle proporzioni del personaggio. Licenza verificata e scritta prima di usarlo, come per ogni modello.

## Il movimento
- Si parte da una camminata umana vera (cattura del movimento con licenza libera) adattata al personaggio; tempi e appoggi dei piedi dai fotogrammi originali. Il carattere viene dall'originale, la naturalezza dalla persona.
- Si guardano, in quest'ordine: peso sulla gamba d'appoggio, bacino e spalle che si oppongono, gomiti che si piegano, **polso e dita che arrivano in ritardo**, testa ferma sulla meta, capelli e stoffa.
- Un braccio che oscilla tutto d'un pezzo, dalla spalla alle dita, è cartone, anche in 3D.
- Il ciclo si chiude e vale per tutte le direzioni. Una correzione si fa sul modello, e aggiorna tutte le viste nello stesso giro.

## I passaggi, ognuno con il suo giudizio
1. **Modello fermo**, accanto ai disegni approvati: fronte, tre quarti, lato, spalle. Mani e scarpe ingrandite.
2. **Modello che cammina**, senza disegno, da tutti i lati, a velocità vera, accanto all'originale. Una domanda sola nel report: "si muove in modo naturale?". **Non si disegna niente finché la risposta non è sì.**
3. **Un fotogramma disegnato per vista**, sopra il modello. Aspetto, volto e colori dai disegni approvati.
4. Tutti i fotogrammi, poi il gioco. Pose ferme, gesti e azioni vengono dallo **stesso modello**.

Se l'utente boccia due volte la stessa parte, ci si ferma: il difetto è nel metodo o nel modello, non nel fotogramma.

## Controlli prima di mostrare
- Di lato: pollici dalla parte giusta, una mano destra e una sinistra. Si guardano ingrandite, in ogni direzione.
- Larghezza del busto riga per riga lungo il ciclo: varia solo quanto gira il corpo. Uno sbalzo in basso è stoffa che si apre a torto.
- Spalle: nessun bordo tra manica e busto sopra la spalla.
- Video a velocità vera e rallentato: un foglio di fotogrammi fermi non mostra il cartone.

## Stato
Metodo deciso, primo personaggio in lavorazione: strumenti e tempi si aggiungono qui quando sono provati. `gfx solid` oggi costruisce il solido dai disegni, una scheda per vista: resta utile per ombre, volto,
lettere e rifinitura, e per figure lontane o secondarie; non sostituisce il modello completo quando mani, braccia o gambe si vedono bene.
