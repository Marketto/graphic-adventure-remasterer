# Movimento e animazione dei personaggi: tutte le tecniche

È **il** documento sul movimento: ogni tecnica nuova si aggiunge qui, nella tabella e nel passo che la usa. Dettaglio della skill `hd-graphics`.
Perché e misure: `../conoscenza/grafica/16-animazioni-con-lo-scheletro.md`. Prima servono i disegni approvati di profilo, fronte e spalle, con le stesse
misure (`hd-graphics-pose-e-luci.md`).

## Le tecniche in una tabella
Tutte partono dai disegni approvati e non generano fotogrammi. **Per ogni personaggio si passano una per una**: usata, oppure scritto perché no.

| Che cosa si muove | Tecnica | Dove si scrive |
|---|---|---|
| Gambe, braccia, piedi | un solo movimento 3D letto dall'originale, proiettato in tutte le direzioni | `legs`, `arms` nel movimento |
| Avambraccio, mano, orlo dei pantaloni | arrivano in ritardo sul pezzo prima | `delay`, `hand_drag`; `loose` nella vista |
| Peso | bacino sopra la gamba d'appoggio, poi petto, poi testa; il piede d'appoggio comanda l'altezza | `weight` |
| Schiena | si flette due volte per ciclo, la testa compensa | `spine` (`bounce`) |
| **Busto: spalle contro bacino** | di lato il petto si apre e si chiude mentre le spalle girano, il bacino fa il contrario | `turn`; di lato `chest` |
| **Busto: inclinazione** | spalle e bacino pendono uno contro l'altro | `tilt` di lato e in `gfx follow`; `weight` di fronte e di spalle |
| **Busto: compressione** | a ogni appoggio il tronco cede e ritorna, la testa di più | `squash` (di lato) |
| Busto: la S | testa, petto, vita e bacino vanno di lato in istanti diversi | `flex` |
| **Tutto il busto insieme** | valori di partenza misurati sulla figura; ciò che è scritto a mano vince | `life`: 1 normale, 0,5 secco e rigido, 1,5 morbido e pesante |
| Capelli, code, mantelli | molla tirata dal corpo, su un disegno a parte dietro al busto | `follow` con `image`, `behind` |
| Ciuffi, frange, orli | la stessa molla dentro una maschera | `follow` con `mask`, `legs` |
| Pancia, guance, stoffa larga | si muovono dentro il contorno, che resta fermo | `follow` con `kind: soft` |
| Occhi, palpebre, testa | lo sguardo scatta, la testa segue, le palpebre coprono il passaggio | `look`, `head` |
| Scritte e disegni sui vestiti | riproiettati con le spalle | `mark` |
| Pose senza scheletro (fronte e spalle a due pose, pose speciali) | capelli, S e inclinazione sulla posa ferma | `gfx follow` |
| Versione lontana, travestimento | derivate dai disegni animati, stesse fasi | `gfx pack-small`, stesso movimento |

**Controllo del busto**: `gfx walk` scrive in `trunk` quanto il tronco cambia forma, in millesimi dell'altezza, tolti spostamento e rotazione. Un'asse vale 0. Di lato, le
versioni giudicate rigide stavano tra 2 e 6, quelle vive tra 12 e 17; sotto 8 il rapporto scrive `stiff`. Di fronte e di spalle 15-25. Il numero
trova le figure rigide, non dice se il movimento è bello: quello lo dice l'occhio, sul ciclo intero.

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
   - Quando di fronte e di spalle i fotogrammi sono due e le braccia non oscillano (mani sui fianchi), bastano due pose ridisegnate: lo scheletro serve di lato.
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
   - `flex`: bacino, vita, petto e testa vanno di lato in istanti diversi. È la S che toglie l'effetto "manico di scopa". I piedi restano fermi.
   - **Il busto non è un pezzo solo**: capelli e gambe morbidi su un tronco rigido si notano di più. Di lato si parte da `life`, poi si scrivono a mano le voci da cambiare:
     `chest` `{"open": 1, "near": x, "far": x}` (i due bordi del petto, vicino e lontano), `tilt` `[[altezza, gradi, ritardo], …]` (spalle 4-5°, bacino -3/-4,5°, vita 0),
     `squash` `[pixel, ritardo]` (6-10 su 1250). `shoulder_half` e `hip_half` sono le mezze larghezze: più grandi, più il petto si apre. Braccia, capelli e scritte seguono da soli.
     Nel movimento, `turn` 14-21° per le spalle e 9-13° per il bacino. Un petto molto largo si apre meno e si comprime di più; uno magro il contrario.
   - Valori di partenza, per una figura alta 1250 pixel: `swing` / `damping` / `most`: capelli lunghi 1,5 / 0,2 / 40; ciuffo 2,8 / 0,2 / 8; orlo 2,6 / 0,45 / 9; pancia 2,3 / 0,25 / 13; bacino 6-13.
     Chi è magro e rigido si muove poco, chi è pesante di più e più tardi: il carattere viene prima della fisica.
   - Il rapporto di `gfx walk` scrive in `moves` quanto si sposta ogni zona, da un estremo all'altro: diviso per la riduzione dello sprite deve restare almeno un pixel, o non si vede.
4. **Prova veloce**: `rstool.py gfx walk camminata.json --out prova --frames 6`. Guarda le pose affiancate e ingrandite: buchi all'ascella e al cavallo,
   suola, mani tagliate (`cut_at_the_border`).
5. **Ciclo**: `--frames 24`, poi la pagina di confronto con originale, HD con gli stessi fotogrammi e HD fluido, con rallentatore.
   **Ascelle e pugni ingranditi**: con le spalle che girano si aprono fessure che prima non c'erano. Lo strumento le riempie con il colore del braccio e toglie i ritagli
   di pantaloni o di sfondo presi dalla maschera; una riga staccata che resta è nel disegno di partenza, e si toglie lì.
6. **Correggi il movimento, non i fotogrammi**: busto rigido → `life` più alto; tutto rigido → aumenta `delay`, `bounce`, `turn`, `flex`; molle → riduci; capelli e stoffa di gomma → più `damping`, meno `most`. Una modifica a `passo.json` vale per tutte le direzioni; `flex` e `follow` si cambiano vista per vista.
7. Dopo l'approvazione, **nel gioco**: `rstool.py gfx pack-frames fotogrammi.json --out remaster/gfx/spr` (`references/fotogrammi.example.json`) mette ogni
   disegno al posto del suo fotogramma originale, con sagoma propria e luce della scena. Servono tutte le pose, anche quelle ferme. Gli scarti `head_off` e
   `feet_off` si correggono per gruppo (`dx`, `dy`), mai fotogramma per fotogramma: allineando ogni piede il personaggio salta a ogni passo. Poi si prova
   in almeno due stanze: dietro un oggetto, davanti a un oggetto animato, in una stanza con luce diversa. Le pose ben diverse tra loro nel registro di addestramento.

Vale anche per altre azioni che usano gli stessi disegni (salutare, indicare, correre): cambia il file del movimento. Per azioni con altri punti di vista
serve prima un disegno chiave approvato.

## Dal ciclo ai fotogrammi del gioco
`gfx walk … --frames 24`, poi `gfx walk-match <fasi> <originali .raw in ordine> --out <cartella>` per **ogni** direzione: il gioco può partire da un piede diverso a destra e a
sinistra. Mai prendere le fasi a passi regolari dalla prima. Si guarda un foglio originale sopra, scelto sotto: stesso piede avanti.
