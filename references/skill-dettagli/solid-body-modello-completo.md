# Il modello 3D completo del personaggio

Dettaglio della skill `solid-body`. Regola dell'utente (31/12/2026): **prima un modello 3D completo, con mani, piedi, capelli e vestiti e un movimento fluido e naturale; poi lo si mette
nelle varie angolazioni e posizioni e ci si disegnano sopra i fotogrammi.** Vale per tutti i personaggi che si muovono.

## Perché
Muovere pezzi di disegno piatti sembra la via corta. Su un personaggio sono serviti cinque giri di correzioni e il giudizio finale è stato "braccia e mani di cartone che oscillano".
Ogni giro correggeva un sintomo (busto che si gonfia, spalle incollate, polsi, mani) di una causa sola: un disegno non ha l'altra faccia, non ha profondità, non ha dita.
Anche un corpo 3D generico non basta: un manichino rigido è stato bocciato come "burattino". Servono anatomia, vestiti e movimento veri **insieme**.

## Comandi
`rstool.py gfx mannequin fetch scheda.json --out corpo-libero` (una volta, fuori dal repository), `guide scheda.json --out guida` (una cartella per vista), poi `gfx redraw`, `pin`, `tint`. Scheda: `references/manichino.example.json`.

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
**Base provata**: MakeHuman, dati CC0 (`base.obj`, `default.mhskel`, `default_weights.mhw` e i file `targets/` per età, sesso, peso e misure): 163 ossa, dita comprese, circa 3 MB, si anima e si disegna su CPU in pochi secondi a fotogramma.
- Materiali decisi punto per punto dalla **posizione a riposo** sul corpo (scollo, scarpa, bracciale): bordi netti in ogni posa.
- Sotto un vestito aderente la superficie si liscia; la gonna è un tubo teso attorno alle due cosce, calcolato nel sistema del bacino: l'orlo resta in piano e non si apre a metà.
- Tacchi: caviglia ruotata, dita piegate in senso opposto, tacco e punta aggiunti e agganciati al piede; l'altezza del corpo si ricava dal punto più basso.
- Dita: flessione verso il palmo, crescente dall'indice al mignolo, con un'oscillazione di pochi gradi in ritardo sul polso.
- Capelli: ciocche grosse con volume attorno alla testa. Bastano ingombro e movimento, le ciocche fini le disegna il modello di disegno.

## Il movimento
- Si parte da una camminata umana vera (cattura del movimento con licenza libera) adattata al personaggio; tempi e appoggi dei piedi dai fotogrammi originali. Il carattere viene dall'originale, la naturalezza dalla persona.
- Si guardano, in quest'ordine: peso sulla gamba d'appoggio, bacino e spalle che si oppongono, gomiti che si piegano, **polso e dita che arrivano in ritardo**, testa ferma sulla meta, capelli e stoffa.
- Un braccio che oscilla tutto d'un pezzo, dalla spalla alle dita, è cartone, anche in 3D.
- Il ciclo si chiude e vale per tutte le direzioni. Una correzione si fa sul modello, e aggiorna tutte le viste nello stesso giro.

## Disegnato, non cel shading
Lezione del 31/12/2026: movimento approvato, ma il risultato "sembra cel shading". Confrontando passaggio per passaggio, l'effetto nasceva in due punti nostri, non nel modello di disegno:
| Dove | Che cosa si faceva | Che cosa si fa |
|---|---|---|
| guida | contorni neri e ombre a due toni: chi disegna sopra li ricalca | **creta**: colori opachi, luce morbida, nessuna ombra netta; un filo sottile dove un arto ne copre un altro, arti lontani più scuri |
| riferimento di stile | solo il primo piano del volto: il corpo non ha uno stile da seguire | il **disegno approvato dalla testa alla coscia**, anche in un'altra posa. La richiesta dice "image 1 is only a 3D mannequin that gives the pose, image 2 is the finished drawing, for face, hair, clothes and ink style only, not for the pose" |
| rifinitura | ombre disegnate sostituite con quelle del solido (`gfx solid shade`) | le ombre restano quelle disegnate: pochi neri pieni e pochi tratti. Si correggono solo le tinte, una per materiale |

- **Le gambe del riferimento si copiano**: con la figura intera 4 passi lontani erano giusti, ma nella serie, dove le gambe si incrociano, il modello ne disegnava altre. Riferimento tagliato sopra il ginocchio e filo sui bordi del manichino: posa giusta anche lì.
- Senza filo e senza differenza di tono due gambe dello stesso colore si confondono. È la causa più comune di posa inventata.
- Parole che servono: "brush ink outlines going from thin to thick, a few solid black shadow shapes, two or three short ink strokes". Parole da negare: dots, stippling, hatching, crosshatching, texture, gradients. Senza, escono puntini e tratteggi che in movimento tremano.
- "No floor, no ground line, no shadow under the shoes", o disegna l'ombra a terra. Nei e piccoli segni non si nominano: cambiano posto; si aggiungono dopo, agganciati alla testa del modello.
- Un gioiello su un solo braccio: si colora sul manichino e, nei fotogrammi in cui è nascosto, la richiesta dice "both wrists bare".

### Perché la camminata saltella, e come si ferma
1. Ogni disegno cade qualche pixel fuori posto (misurati fino a 16 sulla testa): `gfx mannequin pin disegni guida/side --out fermi` lo riporta sul suo manichino, zona per zona. `draw_again` elenca quelli che non seguono la posa: si ridisegnano, non si raddrizzano.
2. Parti che spariscono: il ritaglio non si fa mai per distanza dal manichino, perché taglia tacchi, ciocche e gambe. Si toglie solo lo sfondo.
3. Colori: `gfx mannequin tint fermi colori.json --out finiti`, con le tinte **misurate sullo sprite originale**. Il modello di disegno schiarisce la pelle: non si mostra mai un disegno grezzo come definitivo.

### Richieste che sembrano contraddirsi
| Richiesta | Richiesta | Come stanno insieme |
|---|---|---|
| ombre che non saltano | non deve sembrare cel shading | poche ombre, piene e grandi, disegnate; niente chiaroscuro diffuso da tenere fermo |
| volto uguale al disegno approvato | volto non statico | stesso riferimento per tutti i fotogrammi, testa del modello che gira; il volto si riporta solo se nel video cambia |
| movimento approvato | modello nuovo | gli angoli e i ritardi approvati si **trasferiscono** sullo scheletro nuovo; non si riparte da un'altra camminata |

## I passaggi, ognuno con il suo giudizio
1. **Modello fermo**, accanto ai disegni approvati: fronte, tre quarti, lato, spalle. Mani e scarpe ingrandite.
2. **Modello che cammina**, senza disegno, da tutti i lati, a velocità vera, accanto all'originale. Una domanda sola nel report: "si muove in modo naturale?". **Non si disegna la serie finché la risposta non è sì.** Se il movimento era già approvato, e si è solo trasferito, si mostra insieme ai primi fotogrammi disegnati.
3. **Quattro passi lontani tra loro** (0, 6, 12, 18 su 24) nella prima vista, uno nelle altre, sopra il modello: uno solo non dice se la mano resta la stessa. Aspetto, volto e colori dai disegni approvati.
4. Tutti i fotogrammi, poi il gioco. Pose ferme, gesti e azioni vengono dallo **stesso modello**.

Se l'utente boccia due volte la stessa parte, ci si ferma: il difetto è nel metodo o nel modello, non nel fotogramma.

## Controlli prima di mostrare
- Di lato: pollici dalla parte giusta, una mano destra e una sinistra. Si guardano ingrandite, in ogni direzione.
- Larghezza del busto riga per riga lungo il ciclo: varia solo quanto gira il corpo. Uno sbalzo in basso è stoffa che si apre a torto.
- Spalle: nessun bordo tra manica e busto sopra la spalla.
- Video a velocità vera e rallentato: un foglio di fotogrammi fermi non mostra il cartone.

## Stato
Provato sul primo personaggio, vista di tre quarti: modello completo, movimento trasferito, quattro passi disegnati con la stessa mano. Tempi su CPU a 2 core: guida pochi secondi, disegno circa 4 minuti a fotogramma (640x1056).
Da provare: la serie intera in movimento, le altre viste, corpi non femminili. `gfx solid` costruisce il solido dai disegni, una scheda per vista: resta utile per lettere,
rifinitura e figure lontane o secondarie; non sostituisce il modello completo quando mani, braccia o gambe si vedono bene.
