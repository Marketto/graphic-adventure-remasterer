# Il modello 3D completo del personaggio

Dettaglio della skill `solid-body`. Regola dell'utente (31/12/2026): **prima un modello 3D completo, con mani, piedi, capelli e vestiti e un movimento fluido e naturale; poi lo si mette
nelle varie angolazioni e posizioni e ci si disegnano sopra i fotogrammi.** Vale per tutti i personaggi che si muovono.

## Perché
Muovere pezzi di disegno piatti sembra la via corta. Su un personaggio sono serviti cinque giri di correzioni e il giudizio finale è stato "braccia e mani di cartone che oscillano".
Ogni giro correggeva un sintomo (busto che si gonfia, spalle incollate, polsi, mani) di una causa sola: un disegno non ha l'altra faccia, non ha profondità, non ha dita.
Anche un corpo 3D generico non basta: un manichino rigido è stato bocciato come "burattino". Servono anatomia, vestiti e movimento veri **insieme**.

## Comandi
`rstool.py gfx mannequin fetch scheda.json --out corpo-libero` (una volta, fuori dal repository), `guide scheda.json --out guida` (una cartella per vista), poi `head` (dopo la posa ferma), `gfx redraw`, `cut` (sfondo e ombra a terra), `pin` (aggancio), `tint` (colori dell'originale). L'ordine è questo. Scheda: `references/manichino.example.json`.

### La scheda, voce per voce (dal personaggio al manichino)
| Se il personaggio | Si scrive |
|---|---|
| è magro, massiccio, ha la pancia | `shape`: le forme `universal-<sesso>-<età>-<muscoli>-<peso>`, più misure e pancia |
| ha testa grande, braccia grosse, gambe corte | `head`, `limbs`: spessore e lunghezza per ogni gruppo di ossa. Il manichino deve avere **la stazza del disegno approvato**: se è più stretto, il modello lo riallarga e tutto si sposta |
| è curvo, tiene le braccia larghe, cammina a papera | `posture` |
| ha già un passo approvato con `gfx walk` | `walk` con le stesse righe `legs` e `arms` |
| porta maglia larga, jeans a zampa, canottiera, cintura | `zones` con `puff`, `cloth`, `flare`; cintura e fibbia sono zone sottili |
| ha una lettera sul petto, occhiali tondi | `image` e `box`; `rings` |
| cammina con le mani sui fianchi, **e l'utente lo vuole così** | `posture.hips` |
| si ferma | `stand`: la posa ferma nasce dallo stesso manichino. Con un suo atteggiamento: `{"posture": {"hips": true}}`, uguale in tutte le viste |
| si vede di fronte o di spalle | `views`: `{"front": {"yaw": 0, "above": 0.13, "walk": {"line": 1}}}`; `line` minore per chi ha il passo pesante |

La vista opposta si disegna davvero se il personaggio ha una lettera, un gioiello o un ciuffo da un lato solo; altrimenti si specchia.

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

## Passo e sosta, coerenti in ogni direzione
Regola dell'utente (1/1/2027): **si cammina con le braccia che oscillano lungo i fianchi in tutte le direzioni; ci si ferma nella posa propria del personaggio, la stessa in tutte le direzioni.**
I giochi di allora spesso non lo fanno: di fronte e di spalle avevano due o tre fotogrammi, e le braccia restavano nella posa ferma.
1. Prima di tutto un foglio con **tutti** i fotogrammi originali, vista per vista, e una tabella: braccia mentre cammina, braccia da fermo. Le righe che non vanno d'accordo sono incoerenze dell'originale.
2. Un'incoerenza non si copia e non si decide da soli: **si chiede all'utente**, con la tabella e una proposta. Se la posa ferma è un tratto del personaggio (mani sui fianchi), vale ovunque; il passo è sempre naturale.
3. Si rifanno insieme, su un personaggio solo; dopo il suo sì, gli altri.
4. Il video mostra passo **e** sosta, una direzione dopo l'altra, accanto all'originale.

**Di fronte e di spalle il passo si legge poco**: i piedi vanno avanti e indietro, non di lato. Servono tre cose: `above` (camera un po' dall'alto, come nel gioco: il piede davanti sta più in basso), `line` (piedi quasi in fila, bacino che ondeggia, mani vicine alle cosce, dita raccolte), la parola "one foot in front of the other" nella richiesta.
Il riferimento di stile con le mani sui fianchi si taglia **sopra i gomiti**, o le mani tornano sui fianchi.

**Gambe incrociate male**: capita su mezzo ciclo solo, perché il modello tiene davanti sempre la stessa gamba. Non si cambia seme: il passo è simmetrico, e `gfx mannequin legs finiti guida/front --swap 13=1m 14=2m --cloth R G B` mette nei fotogrammi sbagliati le gambe di mezzo ciclo dopo, allo specchio
(`22=10` senza `m`: il disegno sbagliato del 10 è giusto per il 22). Per i pantaloni `--cut` al posto di `--cloth`. Secondi invece di minuti. Si guarda fila per fila quale piede è più in basso, disegno contro manichino.

**Lo stesso personaggio con altri vestiti** ha lo stesso manichino e lo stesso passo: le gambe già approvate si riusano, con le scarpe ritinte. Nella cartella dei finiti e in quella delle guide si aggiungono i suoi 24 fotogrammi come 24-47, poi `--swap 0=24 1=25 ...`.

**Quanto oscillano le braccia si misura**, non si guarda soltanto: differenza di altezza tra le due mani lungo il ciclo, manichino e disegno. Di spalle, senza `above`, la prospettiva la annulla quasi del tutto: 19 pixel contro 122 di fronte, sullo stesso corpo. Il braccio avanti si vede più in alto solo con la camera dall'alto.

**Palpebre, bocca e sguardo di lato** si aggiungono alla fine: un disegno a occhi chiusi e uno a bocca aperta della stessa testa, agganciati posa per posa, solo nelle pose in cui li ha l'originale; le pupille si spostano di pochi pixel.

**Capelli lunghi di fronte e di spalle**: presi da ogni disegno cambiano sagoma e tremano. Si prende la chioma di **una** posa, si posa su tutte agganciata alla testa e si muovono solo le punte, in ritardo (circa l'1% dell'altezza). Di lato, da fermo con le mani sui fianchi, il braccio vicino sta davanti ai capelli.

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
- **Riferimento di lato**: se mostra una falcata, si taglia sotto la cintura, o la falcata finisce in ogni fotogramma. A chi fa passi corti non si dice "walking": "in a very short slow step with both feet low".
- **Il passo del riferimento torna in ogni fotogramma** (braccia e gambe sempre uguali, di solito a metà ciclo): cambiare le parole o il seme non basta. Si fa così, in quest'ordine:
  1. si disegna e si approva la **posa ferma** della vista; è lei il riferimento di stile, tagliata **sopra la cintura e le mani** di lato; di fronte, dove la cintura non cambia altezza, fin sotto la cintura: così resta dritta e i polsini sono uguali. Ciò che il riferimento mostra viene ricopiato alla sua altezza: cintura doppia, una mano in più;
  2. `gfx mannequin head ferma.png guida/side --out base --tall 150`: la testa disegnata va sul manichino, così il volto è lo stesso in tutte le pose. Testa bassa tra le spalle: `--outline`, o arriva anche un pezzo di schiena e la spalla si sdoppia;
     Prima si confronta la posa ferma con la sua guida: se cintura o spalle stanno ad altre altezze, anche lei si rifà con `"start": 0.8`;
  3. in `gfx redraw` ogni immagine ha `"start": 0.8`: si parte dalla guida coperta di rumore e non dal solo rumore. Posa esatta, e un passo in meno: circa un terzo di tempo in meno;
  4. dalla richiesta si toglie "walking": resta "side view facing right". Un braccio nascosto si dice: "the far arm is hidden behind the body".
  Provato: a 0.6 il disegno resta creta, a 0.8 è inchiostro; a 1 torna il difetto.
- Ombra a terra: le frasi che la negano ("no shadow") spesso la fanno comparire. Funziona "the figure floats alone in the middle of an empty flat light grey background: nothing under the shoes".
- Un fotogramma sbagliato si ritenta una volta con un altro seme; se cambia lo stile si tiene il migliore dei due. In 24 pose uno imperfetto non si vede.
- Nei e piccoli segni non si nominano: cambiano posto; si aggiungono dopo, agganciati alla testa del modello.
- Un gioiello su un solo braccio: si colora sul manichino e, nei fotogrammi in cui è nascosto, la richiesta dice "both wrists bare".

### Perché la camminata saltella, e come si ferma
1. Ogni disegno cade qualche pixel fuori posto (misurati fino a 16 sulla testa): `gfx mannequin pin disegni guida/side --out fermi` lo riporta sul suo manichino, zona per zona. `draw_again` elenca quelli che non seguono la posa: si ridisegnano, non si raddrizzano.
2. Parti che spariscono: il ritaglio non si fa mai per distanza dal manichino, perché taglia tacchi, ciocche e gambe. Si toglie solo lo sfondo.
3. Colori: `gfx mannequin tint fermi colori.json --out finiti`, con le tinte **misurate sullo sprite originale**. Il modello di disegno schiarisce la pelle: non si mostra mai un disegno grezzo come definitivo.

4. Luci di bordo: se il riferimento ha una luce sul contorno, il modello la copia e la tinta ne fa macchie color pelle sulla manica. `gfx mannequin tint … --strict pelle bianco` riporta quei materiali al loro posto. Mai la cintura o i calzoni: spesso il disegno li mette più su o più giù del manichino, e hanno ragione loro.

5. **Lettere e stemmi**: un riferimento specchiato per disegnare l'altro lato gira anche la lettera, pure quando la guida è giusta. Si controlla sempre ingrandita accanto allo sprite; si ridisegna dal verso giusto nello stesso posto, senza rigenerare.
6. Lenti e altri dettagli piccoli che cambiano tinta da una posa all'altra: si prende la zona dalla posa ferma e si riporta sulle altre, dove combacia meglio.
7. Entrata nel gioco: scala, suola e mezzeria si misurano una volta per vista e si scrivono. La **fase del passo** di lato si trova confrontando le sagome, ma due pose opposte hanno la stessa sagoma: si decide guardando quale braccio è avanti. Di fronte e di spalle la sagoma non basta mai: si guarda quale piede è alzato nello sprite.

8. **Il volto che si muove**: prima di disegnare la serie si ingrandiscono i volti di tutti i fotogrammi originali. Se il personaggio si guarda intorno, chiude gli occhi o gira la testa, una testa sola per tutte le pose cancella il suo carattere: a `gfx mannequin head` si dà una cartella con una testa per fotogramma. Le teste già approvate si riusano, portate alla tinta di pelle del corpo nuovo.

9. **La testa approvata si rimette a fine lavoro.** Il ridisegno la tiene simile, ma perde ciò che la rende quella: riflessi dei capelli, colore degli occhi, trucco, nei. Dopo `tint` si riporta sopra al disegno, agganciata posa per posa, mento e linea sotto compresi. Prima di mostrare si confronta ingrandita con il volto approvato e con la scheda del personaggio, voce per voce.

10. **La testa che si gira camminando: poco, e uguale in ogni direzione.** Lo sprite originale esagera, perché con otto pose si vede solo un giro largo; ridisegnato a 24 pose lo stesso angolo (oltre 60°) sembra un tic. Circa 12° per parte bastano a far capire che si guarda intorno, e si fanno di lato, di fronte e di spalle con la stessa fase.
    Non si ridisegna niente: `gfx glance <finiti> --tall <pixel cima-mento> --peak <fotogramma>` fa scivolare l'unica testa approvata sul suo volume, quindi il volto resta quello e non trema. Stessi `--degrees` e `--peak` in tutte le viste. Per giri larghi (sopra i 20°) servono `gfx turnhead` o teste nuove.
11. **Un personaggio che cambia aspetto durante la storia** si prova nel punto esatto in cui cambia e dopo: se il motore non lo mostra, i disegni nuovi non si vedranno mai e la partita risulta lo stesso riuscita.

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
4. Con `gfx mannequin` tutti i fotogrammi, con `gfx drape` due disegni per vista stesi in tutte le pose, giudicati in movimento; poi il gioco. Pose ferme, gesti e azioni vengono dallo **stesso modello**.

Se l'utente boccia due volte la stessa parte, ci si ferma: il difetto è nel metodo o nel modello, non nel fotogramma.

## Controlli prima di mostrare
- Di lato: pollici dalla parte giusta, una mano destra e una sinistra. Si guardano ingrandite, in ogni direzione.
- Larghezza del busto riga per riga lungo il ciclo: varia solo quanto gira il corpo. Uno sbalzo in basso è stoffa che si apre a torto.
- Spalle: nessun bordo tra manica e busto sopra la spalla.
- Video a velocità vera e rallentato: un foglio di fotogrammi fermi non mostra il cartone.

## Come si costruisce
1. **Misure** dai disegni approvati: altezza di ogni articolazione, lunghezza dei segmenti, larghezze. Un'unità = un pixel del disegno grande, suolo a zero, x avanti, y a sinistra, z in alto.
2. **Base**: un corpo umano libero con scheletro completo delle dita (gli elementi di base di MakeHuman sono CC0; la licenza si ricontrolla sulla versione scaricata). Si tiene ciò che è difficile, le mani; busto, vestiti, scarpe e capelli si costruiscono sulle misure del personaggio.
3. **Pezzi con un nome**: maglia, polsini, pantaloni, risvolti, scarpe, lacci, mani, testa. Ogni vertice sa a quale pezzo appartiene: è ciò che permette di stendere il disegno.
4. **Movimento**: una cattura di camminata in .bvh con licenza libera (l'archivio di Carnegie Mellon permette ogni uso) → `gfx mocap`: ciclo medio già chiuso. Si portano le **rotazioni** della persona sulle lunghezze del personaggio, poi si fissano i piedi a terra
   e si aggiungono le dita in ritardo e l'oscillazione dei capelli misurata sui fotogrammi originali.
5. **Uscita**: `body.npz` (vertici a riposo, facce, pezzi) e `walk.npz` (stessi vertici in ogni posa), formato in testa a `tools/blender/passes.py`.

## Stato
Con `gfx mannequin`. Provato su tre protagonisti, quattro viste ciascuno (24 pose e la posa ferma), tutti portati nel gioco e fatti camminare per la loro storia intera: una donna in abito corto e tacchi (approvata dall'utente: "è perfetta"), un uomo magro con maglione e jeans a zampa, uno massiccio e curvo in canottiera.
Tempi su CPU a 2 core: manichino 1 secondo a fotogramma; disegno a 528x864 circa 1 minuto e 50 con `"start": 0.8`, 3 minuti senza; rifinitura 2-4 secondi. Una vista di 24 pose: 45-50 minuti. Si mettono in conto 10-15 pose da rifare per personaggio.
Da provare: cappotto lungo, corpi non umani, corsa e salto. 
Con `gfx drape`. Provato su un personaggio: modello e campione disegnato approvati, ciclo completo montato in quattro direzioni. Restano da provare il gioco e un secondo personaggio con vestiti lunghi. Costruire il modello è ancora lavoro a mano, personaggio per personaggio: gli strumenti generici
coprono tutto il resto (`gfx mocap`, `passes.py`, `gfx drape`). `gfx solid` resta per figure lontane o secondarie (`solid-body-scheda-per-vista.md`).
