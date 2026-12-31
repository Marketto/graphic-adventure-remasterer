# Movimento e animazione dei personaggi: tutte le tecniche

È **il** documento sul movimento: ogni tecnica nuova si aggiunge qui, nella tabella e nel passo che la usa. Dettaglio della skill `hd-graphics`.
Perché e misure: `../conoscenza/grafica/16-animazioni-con-lo-scheletro.md`. Prima servono i disegni approvati di profilo, fronte e spalle, con le stesse
misure (`hd-graphics-pose-e-luci.md`).

**Il metodo per i personaggi è il modello 3D completo con il disegno sopra** (skill `solid-body`, `solid-body-modello-completo.md`). Le tecniche qui sotto dicono come si muove un corpo e valgono anche sul modello;
`gfx walk`, che le applica a disegni piatti, resta per provare il passo e per figure lontane o secondarie.

## Le tecniche in una tabella
Con `gfx walk` partono dai disegni approvati e non generano fotogrammi. **Per ogni personaggio si passano una per una**: usata, oppure scritto perché no.

| Che cosa si muove | Tecnica | Dove si scrive |
|---|---|---|
| Gambe, braccia, piedi | un solo movimento 3D letto dall'originale, proiettato in tutte le direzioni | `legs`, `arms` nel movimento |
| Avambraccio, mano, orlo dei pantaloni | arrivano in ritardo sul pezzo prima | `delay`, `hand_drag`; `loose` nella vista |
| Peso | bacino sopra la gamba d'appoggio, poi petto, poi testa; il piede d'appoggio comanda l'altezza | `weight` |
| Schiena | si flette due volte per ciclo, la testa compensa | `spine` (`bounce`) |
| **Busto** | un **solido**, mai un foglio: petto, bacino e testa sono blocchi rigidi che ruotano in 3D e si piegano solo in vita e al collo | `turn`, `spine`, `weight` nel movimento; `angle` e `thick` nella vista |
| Attacco di spalle e anche | stanno sul busto che gira: quella vicina arretra mentre la lontana avanza | `shoulder_part`, `hip_part` |
| Capelli lunghi, code, gonne, cappotti, mantelli | **guida 3D**: poche masse, ferme alla radice, unite tra loro, su un disegno a parte completo; il disegno resta quello approvato | skill `hair-and-cloth`: `follow` con `kind: strands` e `guide` |
| Ciuffi, frange, orli | la stessa molla dentro una maschera | `follow` con `mask`, `legs` |
| Pancia, guance, stoffa larga | si muovono dentro il contorno, che resta fermo | `follow` con `kind: soft` |
| Occhi, palpebre, testa | lo sguardo scatta, la testa segue, le palpebre coprono il passaggio | `look`, `head` |
| Scritte e disegni sui vestiti | riproiettati con le spalle | `mark` |
| Pose senza scheletro (fronte e spalle a due pose, pose speciali) | capelli, S e inclinazione sulla posa ferma | `gfx follow` |
| Versione lontana, travestimento | derivate dai disegni animati, stesse fasi | `gfx pack-small`, stesso movimento |

**Verso della torsione**, se il movimento non viene da `gfx walk` (un modello 3D fatto a parte): a passo aperto l'anca avanti è quella della gamba avanti, la spalla indietro è quella del braccio indietro. Si stampa la posizione di
anca e spalla vicine accanto a piede e braccio: con un segno sbagliato le due torsioni si annullano e il busto sembra un asse, anche con angoli giusti.

**Controllo del busto**: si guarda il ciclo in movimento, a velocità vera, e si cercano due difetti opposti. **Asse**: petto e bacino girano insieme. **Gelatina o foglio**: qualcosa si allunga,
si schiaccia o ondeggia. Il secondo è peggiore. Mai correggere un busto rigido deformando il disegno: si aumenta la rotazione (`turn`), non l'elasticità.

1. **Leggi il gesto**: nei fotogrammi originali di profilo segna gli angoli della gamba vicina, dal passo aperto in poi, e scrivili in `passo.json`
   (`references/passo.example.json`). Ogni personaggio ha il suo: chi è pesante oscilla di più e piega meno, chi è ingobbito ha `spine` più inclinata.
   Controlla nel motore l'ordine dei fotogrammi e quanti passi dura ognuno.
   Poi **ingrandisci i volti di tutti i fotogrammi** e annota pupille, palpebre, sopracciglia, bocca e testa: se cambiano, vanno in `look` (movimento) e
   `head` (vista), partendo da un volto frontale senza pupille.
2. **Profilo**: prepara il disegno senza braccia e gambe (busto, testa e cintura), completando schiena e petto dove gli arti li coprivano. Togli
   anche le scritte: vanno in `mark`.
   - **Tre quarti** (si vedono due occhi, due mani): `far_hip` e `far_arm`/`far_leg`, perché anello, guanto o tatuaggio stanno da una parte sola.
   - **Destra e sinistra non sono sempre speculari**: ciuffo su un occhio, benda, cicatrice. Si guardano i fotogrammi delle due direzioni; se sono diversi la sinistra ha
     disegni suoi (`faces: left`). Conviene partire dal disegno approvato specchiato e far cambiare al modello solo la parte diversa, ingrandita: se riparte da zero copia la vista di fronte.
   - Il corpo senza braccia si ottiene chiedendo al modello la stessa figura "con le braccia dietro la schiena": completa da solo il vestito che il braccio copriva.
   - **Di fronte e di spalle anche se i fotogrammi originali sono due**: due pose bastano per fermarsi, non per 24 pose intermedie. Braccia che non oscillano (mani sui fianchi, un oggetto portato):
     si tolgono `arm_left` e `arm_right` e restano disegnate col busto, che ruota comunque. Basta il disegno della posa ferma: niente generazioni.
   - **Gambe nude**: la maschera della gamba segue il bordo della scarpa (il tratto d'inchiostro nasconde la giuntura) e `lap` 8 fa continuare la scarpa sotto la pelle, se no si apre una riga vuota. Tacchi: `sole: false`.
   - `track`: metà distanza tra i piedi. 27 è il passo normale; 15 è la passerella, coi piedi quasi in fila. Si legge dai fotogrammi originali, non si sceglie a gusto.
   - Un costume diverso sullo stesso corpo riusa le stesse maschere, spostate: si misura lo scarto tra le due sagome dalla vita in giù.
3. **Descrivi le viste** in `camminata.json` (`references/camminata.example.json`): maschera e articolazioni di ogni arto. Le maschere seguono la linea
   d'inchiostro tra arto e corpo; in alternativa l'arto si prepara come immagine a parte (`"image"` dentro `leg` o `arm`), completato dove era coperto; la maschera della gamba sale sotto la maglia, così la giuntura resta coperta.
3b. **Ciò che il corpo si trascina dietro** (`follow` nella vista, oppure `gfx follow` per le pose senza scheletro; esempio `references/seguito.example.json`). Obbligatorio per ogni personaggio:
   si fa l'elenco di capelli, ciuffi, code, gonne, mantelli, giacche aperte, sciarpe, pance, guance, e per ognuno si decide se si muove e quanto.
   - Il movimento **non si disegna**: è una molla tirata dal corpo, quindi arriva tardi, va oltre e torna, e il ciclo si chiude da solo.
   - Le voci di una zona:

     | Voce | Che cos'è |
     |---|---|
     | `name`, `mask` oppure `image` | nome (unico) e contorno nel disegno, oppure un disegno a parte grande quanto il corpo |
     | `root`, `length` | i due estremi della riga a cui è attaccata; quanti pixel dalla riga alla punta |
     | `swing`, `damping` | oscillazioni proprie per ciclo (lungo e pesante < 1,5, corto > 2,5); smorzamento (0,2 capelli, 0,45 stoffa) |
     | `gain`, `most`, `drag`, `late`, `bend` | forza (1 = fisica pura, 3-4 per farla vedere), limite in pixel, scia fissa, ritardo della punta (parte di ciclo), curva dalla radice alla punta |
     | `behind` | `true` dietro a tutto (mantello), `"body"` dietro al busto ma sopra gambe e braccio lontano (capelli lunghi sciolti), `false` davanti |
     | `tones` | colori da prendere (`in`) e da lasciare (`out`) dentro una maschera approssimativa |
     | `legs` | solo di lato: apertura dell'orlo |

     `flex` è un elenco di `[altezza, pixel, ritardo in cicli]`. `follow` e `flex` stanno in **ogni vista**, in pixel di quel disegno; mai nel movimento.
   - Capelli lunghi, mantelli, code: un **disegno a parte** (`image`), completato dove il corpo li copriva e tolto dal disegno del corpo. Ritagliarli con una maschera lascia frammenti di spalla.
   - Ciuffi, orli, frange: una `mask`. Se accanto c'è un braccio, la maschera si ferma prima della sua linea nera.
   - Gonna di lato: `legs`, l'orlo si apre con le cosce. Gonna lunga di fronte: `image` con `behind: false`. Pancia, guance, maglione largo: `kind: soft`, si muovono dentro il contorno.
   - `flex`: bacino, vita, petto e testa vanno di lato in istanti diversi. Solo **di fronte e di spalle**, pochi pixel; di lato è un movimento che non esiste e sembra gelatina. I piedi restano fermi.
   - **Il busto è un solido**: `angle` dice da dove si guarda (90 di profilo, 50-60 di tre quarti), `thick` quanto è profondo rispetto alla larghezza (0,6-0,7). Lo strumento legge la
     sagoma, ne fa una pila di ellissi e la fa girare: il centro scorre, i bordi restano. `turn` 7-12° per le spalle e 5-8° per il bacino bastano; chi è largo gira meno.
     L'inclinazione laterale si vede di fronte, quella in avanti di lato: lo strumento le mescola secondo `angle`. Di lato non serve `flex`.
   - **Capelli lunghi, gonne, cappotti, mantelli: skill `hair-and-cloth`** (`kind: strands` con `guide`): una guida 3D muove le masse del disegno approvato. Quel che segue vale per ciocche singole senza guida.
   - **Capelli lunghi**: `kind: strands`. Si dà la linea di mezzo di ogni ciocca (3-8 punti, dalla radice alla punta, ricci compresi); i confini tra ciocche li trova lo strumento
     lungo le linee d'inchiostro. Ogni ciocca gira attorno alla radice e tiene lunghezza e larghezza; la punta arriva dopo. `most` 24 su 1250 per le ciocche esterne, 12-16 per le interne, `late` 0,22, `bend` 2.
     `behind`: `"body"` dove i capelli passano dietro le braccia (di fronte), `false` dove le coprono (di spalle). `mask` a poligoni che lasciano fuori viso e contorno delle braccia.
     `locks` (una stoffa sola tagliata in fasce) deforma il disegno e i capelli sembrano gelatina: solo per tende, frange, erba.
   - Pancia, guance, maglione (`soft`): appena accennati, 2-5 pixel su 1250. Di più è gelatina.
   - Valori di partenza, per una figura alta 1250 pixel: `swing` / `damping` / `most`: capelli lunghi 1,5 / 0,25 / 24 (`strands`); ciuffo 2,8 / 0,2 / 6; orlo 2,6 / 0,45 / 6; pancia 2,3 / 0,4 / 5.
     Chi è magro e rigido si muove poco, chi è pesante di più e più tardi: il carattere viene prima della fisica.
   - Il rapporto di `gfx walk` scrive in `moves` quanto si sposta ogni zona, da un estremo all'altro: diviso per la riduzione dello sprite deve restare almeno un pixel, o non si vede.
4. **Prova veloce**: `rstool.py gfx walk camminata.json --out prova --frames 6`. Guarda le pose affiancate e ingrandite: buchi all'ascella e al cavallo,
   suola, mani tagliate (`cut_at_the_border`).
5. **Ciclo**: `--frames 24`, poi la pagina di confronto con originale, HD con gli stessi fotogrammi e HD fluido, con rallentatore.
   **Ascelle e pugni ingranditi**: con le spalle che girano si aprono fessure che prima non c'erano. Lo strumento le riempie con il colore del braccio e toglie i ritagli
   di pantaloni o di sfondo presi dalla maschera; una riga staccata che resta è nel disegno di partenza, e si toglie lì.
6. **Correggi il movimento, non i fotogrammi**: busto rigido → più `turn`; busto di gomma → meno `soft`, niente `flex` di lato; tutto rigido → aumenta `delay`, `bounce`; molle → riduci; capelli e stoffa di gomma → più `damping`, meno `most`. Una modifica a `passo.json` vale per tutte le direzioni; `flex` e `follow` si cambiano vista per vista.
7. Dopo l'approvazione, **nel gioco** (con le pose intermedie: voce `fluid` `{name, images: [le 24 pose], at: [quale posa è ogni fotogramma, null se fermo]}` nel gruppo): `rstool.py gfx pack-frames fotogrammi.json --out remaster/gfx/spr` (`references/fotogrammi.example.json`) mette ogni
   disegno al posto del suo fotogramma originale, con sagoma propria e luce della scena. Servono tutte le pose, anche quelle ferme. Gli scarti `head_off` e
   `feet_off` si correggono per gruppo (`dx`, `dy`), mai fotogramma per fotogramma: allineando ogni piede il personaggio salta a ogni passo. Poi si prova
   in almeno due stanze: dietro un oggetto, davanti a un oggetto animato, in una stanza con luce diversa. Le pose ben diverse tra loro nel registro di addestramento.

Vale anche per altre azioni che usano gli stessi disegni (salutare, indicare, correre): cambia il file del movimento. Per azioni con altri punti di vista
serve prima un disegno chiave approvato.

## Dal ciclo ai fotogrammi del gioco
`gfx walk … --frames 24`, poi `gfx walk-match <fasi> <originali .raw in ordine> --out <cartella>` per **ogni** direzione: il gioco può partire da un piede diverso a destra e a
sinistra. Mai prendere le fasi a passi regolari dalla prima. Si guarda un foglio originale sopra, scelto sotto: stesso piede avanti.
