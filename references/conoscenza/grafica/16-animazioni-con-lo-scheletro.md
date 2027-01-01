# Animazioni con lo scheletro: camminate in tutte le direzioni

Provato su due personaggi molto diversi (uno magro, uno massiccio e ingobbito), quattro direzioni ciascuno. Il primo approvato dopo tre giri di revisione; il secondo fatto con lo stesso motore, cambiando solo disegni e movimento. Procedura: `../../skill-dettagli/hd-graphics-animazioni.md`.

- **Perché non generare i fotogrammi**: a ogni immagine il modello cambia un po' volto, pieghe e misure, e il ciclo tremola. Piegando lungo le ossa tre disegni approvati, tutto resta identico per costruzione e i fotogrammi possono essere 6 o 60.
- **Il gesto viene dall'originale**: si leggono gli angoli di coscia, stinco, piede, braccio e avambraccio nei fotogrammi originali di profilo. L'altra gamba è la stessa, mezzo ciclo dopo. Anche i dettagli contano: se nell'originale la scritta appare e scompare, le spalle stanno ruotando.
- **Il passo è del personaggio.** Quello massiccio ha falcata più corta, piede che appoggia di piatto, braccia che oscillano un terzo, meno rotazione e più dondolio laterale. Riusare il passo di un altro lo snatura.
- **Anche il volto recita.** Prima di animare si ingrandiscono i volti di **tutti** i fotogrammi, vista per vista: pupille, palpebre, sopracciglia, bocca, luce sulla nuca. In 24 pixel stanno due pupille che si spostano a ogni passo e una bocca che finge di fischiettare: è il carattere del personaggio, e perderlo si nota subito.
- **Sguardo** (`look` nel movimento, `head` nella vista): gli occhi scattano e restano fermi, la testa li segue con ~0,07 cicli di ritardo, le palpebre si chiudono mentre lo sguardo attraversa. La testa ruota come un solido arrotondato: la sagoma resta, i lineamenti scivolano (il naso di più), un orecchio si nasconde e l'altro si avvicina. Di spalle scivola tutto al contrario.
- **Il volto di partenza dev'essere frontale e neutro**, senza pupille: quelle si disegnano a ogni fotogramma. Un volto già a tre quarti guarda sempre dalla stessa parte.
- **Un solo movimento 3D per tutte le viste.** La prima prova di fronte accorciava gli arti in verticale ed è stata bocciata: "sembra che si accorcino le gambe". Con gli stessi angoli del profilo proiettati in profondità, la stessa vista è stata approvata.
- **Cosa fa leggere la profondità di fronte e di spalle**: chi viene avanti è un po' più grande, più basso e davanti agli altri; chi sta dietro è più piccolo e coperto; ciò che guarda il pavimento è più scuro; il piede che si stacca mostra la tomaia di fronte e la **suola** di spalle; l'avambraccio che avanza va verso il centro; i piedi cadono più vicini di quando si sta fermi.
- **Cosa toglie la rigidità** (richiesta dopo la prima versione, che aveva già 24 fotogrammi):
  - i segmenti arrivano in ritardo uno sull'altro: braccio, poi avambraccio (~0,08 cicli), poi mano; l'orlo largo dei pantaloni resta indietro;
  - spalle e bacino ruotano in senso opposto (circa 16° e 9°) e si inclinano in senso opposto (2-3°);
  - la schiena si flette due volte per ciclo e la testa compensa per ultima;
  - il peso passa sopra la gamba d'appoggio: il bacino si sposta più del petto, il petto più della testa;
  - il ginocchio cede un poco dopo l'appoggio.
  Valori piccoli: oltre, diventa una caricatura.
- **I piedi comandano l'altezza**: a ogni istante il punto più basso della scarpa sta a terra. La curva va smussata, altrimenti il corpo sobbalza al cambio di piede.
- **Le scritte ruotano con le spalle** e si riproiettano a ogni fotogramma; nella vista opposta si riproiettano, non si specchiano.
- **Stesso ritmo in ogni direzione.** L'originale può avere 6 fotogrammi di profilo e 2 di fronte, con cicli di durata diversa. Per il confronto si prepara anche la versione con gli stessi fotogrammi, scegliendo gli istanti più vicini alle pose originali.
- **Prova onesta**: originale, HD con gli stessi fotogrammi e HD fluido affiancati, anche rallentati, con tacche a terra che scorrono alla velocità del passo.
- **Dove si perde tempo**: nel completare ciò che gli arti coprivano (schiena, fianco, tasca, cintura) e nelle maschere. Un arto largo lascia vedere il bordo sotto appena si sposta: si ridisegna il contorno del corpo dietro pugni e braccia prima di animare.
- **Limiti**: serve un disegno approvato per ogni vista; rotazioni oltre 20-25° dalla vista disegnata mostrano parti che il disegno non ha. Per girarsi, sedersi o prendere oggetti servono altri disegni chiave.
- **Nel motore**: le 24 pose entrano con `gfx pack-frames`, voce `fluid` del gruppo (`gfx/spr/fluid.tsv`). Misurato: un ciclo di 6-8 fotogrammi durava 360-480 ms, quindi a 60 immagini al secondo si vedono quasi tutte le 24 pose; con due pose per ciclo (240 ms) il salto è ancora più evidente. Peso: ~20 KB a posa.
- **Tempi**: ~2,5 s a fotogramma alti 1300 px su 2 core, quattro direzioni a 24 fotogrammi in circa 4 minuti.
- **Versione lontana del personaggio** (la figura rimpicciolita, circa 30 pixel): non si ingrandisce, si impasta. Si ricava dai disegni grandi
  approvati, fotogramma per fotogramma, con `gfx pack-small`: una sola misura e posizione per direzione. Prima si controlla che le due serie
  abbiano le stesse pose nello stesso ordine. Vale anche se il disegno grande è solo ingrandito.
- **Chi si allontana rimpicciolendo a ogni passo** (`gfx pack-small`, gruppo con `"each": true`): misura e posizione si leggono fotogramma per fotogramma. In `big` si può dare un elenco di disegni:
  viene preso quello con la sagoma più vicina: utile quando i disegni sono ben diversi. Con pose simili la sola sagoma ripete sempre la stessa: allora l'ordine si scrive, un piede e poi l'altro. Per una camminata alla stessa distanza resta una misura sola per gruppo, altrimenti la figura trema.
- **Travestimenti e cambi d'abito**: stesse pose, altra identità. Si riparte dalle viste approvate e si cambiano solo testa e vestito, con la scheda di identità nuova; braccia, gambe e movimento restano quelli.
- **Capelli, vestiti e parti morbide** (`gfx follow`): una molla smorzata tirata dal punto in cui sono attaccati, risolta sull'intero ciclo. Nessun fotogramma generato, nessun salto alla fine del giro.
  - La molla va tirata dal movimento **vero** di quel punto (schiena, torsione, oscillazione, altezza dei piedi), non da un'onda scelta a occhio: di fronte la torsione del busto conta più dell'oscillazione, e senza di essa i capelli andavano al contrario.
  - Il bacino può andare di lato, il piede d'appoggio no: lo spostamento si annulla lungo la gamba.
  - Ordine degli strati: ciò che pende dietro sta dietro **anche a gambe e braccio lontano**; ciò che pende davanti sta sopra gli occhi e sopra le scritte.
  - Dove una zona si stacca dal corpo si vede un buco: sotto resta il disegno fermo, senza il suo bordo libero.
- **Il busto è un solido, non un disegno da stirare.** Provato in due modi, solo il secondo regge:
  - Bocciato: petto che si allarga, tronco che si comprime, spalle inclinate di lato, tutto deformando il disegno. Giudizio: "sembrano gelatine", "si muove come un foglio". Nei fotogrammi fermi sembrava buono: il difetto si vede solo in movimento.
  - Un numero aveva dato ragione all'errore: misurava quanto il tronco cambia forma, e la gelatina ha il punteggio più alto. Non si ottimizza una misura che premia il difetto.
  - Tenuto: petto, bacino e testa blocchi rigidi, uniti da vita e collo. La sagoma diventa una pila di ellissi con uno spessore; girando, la superficie scorre e il bordo resta. Distanze costanti dentro ogni blocco: è un test.
  - Stesso movimento 3D di gambe e braccia, visto dall'angolo del disegno. Di lato l'oscillazione laterale **non si vede**: chi la aggiunge inventa un'onda.
- **Capelli lunghi: tante ciocche, non una molla.** Con una molla sola la chioma è stata giudicata "un blocco di plastica che ondeggia". Servono pesi e ritardi diversi per ciocca, radice ferma, onda che scende, e due ciocche vicine che scorrono senza accavallarsi.
- **Anche tante fasce molli sono gelatina.** Seconda bocciatura ("un'enorme gelatina"): ogni fascia aveva il suo ritardo, ma il disegno restava un foglio elastico; linee interne che ondeggiano, larghezza che cambia. Approccio nuovo: la ciocca è un'asta che si piega. Si misura che la larghezza vicino alla punta resti uguale mentre la punta si sposta.
- **Più rotazione apre fessure alle ascelle.** Sotto va il colore del **braccio**, sotto a tutto: la media dei colori vicini mescolava la maglia bianca e lasciava un velo chiaro, l'inchiostro sembrava una bretella.

## Pochi disegni stesi sul modello 3D
- Misura su un ciclo di 24 pose: due disegni per vista mostrano il 92-94% di ciò che si vede in tutto il ciclo, otto il 93-96%. Il resto non lo mostra nessun disegno (interno del braccio, sotto la suola): lo dà la guida.
- Fronte e spalle si vedono lungo l'asse del corpo: un disegno vale anche specchiato, tranne lettere e segni.
- Il trasporto funziona perché ogni pixel conosce la sua posizione **a riposo** sulla stoffa; il flusso ottico tra immagini vicine invece si strappa dove una gamba copre l'altra.
- I contorni non si trasportano mai: li dà il modello in ogni posa. Si trasporta solo l'interno, a più di due pixel dal bordo.
- Lo stesso ordine di preferenza dei disegni per tutto il ciclo: cambiarlo a metà è un salto visibile, anche tra due disegni belli.
