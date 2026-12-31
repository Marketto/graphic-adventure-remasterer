# Pose coerenti, scritte sui vestiti, scene e luci: procedura

Dettaglio della skill `hd-graphics`. Perché e misure: `../conoscenza/grafica/13-coerenza-tra-pose.md` e `14-scene-ridisegnate-e-luci.md`.
Tutto gira in locale e gratis. Le immagini del gioco restano nel repository privato.

## Ridisegno locale
`rstool.py gfx redraw lavoro.json --model <cartella pesi>` (esempio: `references/ridisegno.example.json`; prima `--dry-run`).
- `character`: la scheda del personaggio (`null` se non ci sono figure). Senza un suo volto che parla tra i riferimenti il lavoro è rifiutato; di spalle `face_hidden: true`.
- `refs`: per prima la guida, poi i riferimenti approvati. Lati multipli di 16.
- Nel prompt: cosa ripulire, chi è il personaggio, e cosa **non** deve cambiare (posa, sagoma, lunghezza degli arti, colori, spessore delle linee).
- La prima volta crea copie dei pesi a 8 bit (~8 GB su disco). Mai insieme a un altro modello.

## Personaggio
La procedura, uguale per ogni personaggio, comparse comprese:
0. **Proporzione dei pixel decisa e verificata** (`widescreen aspect-auto`, `aspect-verify`). Se è diversa da 1, riferimenti e guide passano prima da `widescreen to-display` e il disegno finito da `to-pack`
   (`widescreen-geometria-e-proporzione.md`): il motore corregge anche l'HD.
1. **Raccogli i volti che parlano**: i ritratti animati dei dialoghi, **tutte** le espressioni, in tutte le parti del gioco. Di solito sono il volto più
   grande che esista (4-5 volte la testa dello sprite). Poi gli altri primi piani: ritratti, menu, schermate intere, scene animate, manuale. Lì il gioco mostra ciò che lo sprite non può.
2. **Scheda di identità**: volto, trucco, capelli, segni distintivi, vestiti, accessori e i colori misurati sull'originale.
3. **Scheda di posa**: per ogni posa cosa fanno braccia, mani, testa, bocca, gambe; cosa tiene; cosa non si vede.
   **Primo giro, sui dettagli** (sezione sotto): ogni volto che parla e ogni primo piano si migliora e si conferma **prima** di toccare una figura intera.
4. **Secondo giro, le figure intere. Modello principale HD**: fronte, lato e spalle, con gli elementi migliorati del primo giro come riferimento. Si mostra all'utente prima di continuare.
5. **Altre pose**: ognuna dal modello approvato, che porta già volto, trucco, segni e accessori; più **un volto che parla** dove il volto si vede
   (`gfx pose-card faces scheda.json 0 --out volto.png`), mai il quadro intero. Il disegno approvato da solo non basta: ciò che ha perso si perde in tutte le pose.
6. **Colori**: ogni materiale riportato al tono dell'originale.
7. **Controllo**: sagoma, mani, volto, segni e colori con l'originale accanto.
8. **Animazione** con lo scheletro, con le stesse fasi dell'originale. Tre cose sempre: **movimento fluido** (ritardi tra i segmenti, 24 fasi da cui scegliere), **corpo non rigido** (petto e bacino
   solidi che girano in 3D uno contro l'altro, mai un disegno stirato), **capelli e vestiti che seguono** (`follow`). Si guarda in movimento, non su un foglio.
9. **Versioni derivate**: travestimenti (con la loro scheda di identità), versione lontana, ritratti.
10. **Prova nel gioco**, con la luce della stanza.

### Primo giro: gli elementi più dettagliati
Il gioco disegna la stessa cosa a più grandezze. Si parte da dove è più grande, perché lì il ridisegno ha informazioni vere, e si scende.
1. **Trova**: `gfx closeups-find <sprite> <cartelle dell'estratto> --part head --out trovati.json --sheet trovati.png`, su **tutto** l'estratto (dialoghi, menu, filmati,
   schermate, ogni parte del gioco). Poi `--part hands`, `body`, `whole` per mani, vestiti e figure grandi. I primi della lista sono i più probabili, ma due personaggi
   con gli stessi colori si confondono: si guarda il foglio e si scrive `ok` o `scartata`.
2. **Scheda**: i volti in `identity.faces`, il resto in `identity.close_ups` con il riquadro. `pixel_aspect` se i pixel del gioco non sono quadrati.
3. **Migliora**: `gfx closeups job scheda.json --out giro1` prepara un ridisegno per elemento (640 pixel di lato; la richiesta descrive solo ciò che sta nel
   riquadro: nominando la persona o i vestiti il modello disegna la figura intera), poi `gfx redraw giro1/dettagli.json`.
4. **Colori**: `gfx closeups recolour scheda.json` rimette le tinte del gioco dentro le forme nuove (disegni a tinte piatte; altrimenti `gfx faithful`).
   Un dettaglio che il modello cambia (iridi, labbra socchiuse) si scrive in `shows` di quell'elemento e si rifà solo quello.
   **Più semi**: `job --seeds 1 2 3` prepara un tentativo per seme, `closeups rank scheda.json --out semi.png` li ricolora e li mette in fila accanto all'originale, dal più
   vicino, `closeups choose scheda.json f0 --seeds 2` prende quello scelto. Su 8 volti veri il primo della classifica era quello scelto a occhio in 7 casi; il foglio si guarda comunque.
   **Parole misurate in `shows`**: "wide open", "square", "big" vengono esagerate (occhi sbarrati, bocche a scatola). `job` le segnala (`strong_words`): si descrive la forma
   ("almond shaped", "no larger than in image 1").
   **Un solo particolare sbagliato** in un disegno buono: `closeups graft scheda.json f0 --seeds 1 --zone X0,Y0,X1,Y1` prende dal tentativo 1 la sola linea a inchiostro (sopracciglia,
   una ruga) e copre la vecchia col colore vicino: nessuna giunta. Riquadri nei pixel dell'originale, che contengano tutta la linea in entrambi i disegni; se tocca un'altra linea si
   aggiungono quattro numeri, il riquadro stretto da cui prendere. Va fatto dopo i colori.
   **Provato e scartato**: copiare dal volto già approvato le parti che il gioco ripete identiche (spezza le linee) e la guida mista, volto approvato più pixel originali
   (accordo 0,67-0,82 contro 0,83-0,92 del ridisegno normale, sopracciglia doppie).
5. **Confronta**: `gfx closeups check scheda.json --out confronto.png`: forme riportate alla grandezza dell'originale (accordo almeno 0,8), colori, e gli occhi di chi guarda.
   Prima si guardano i riquadri viola (`look_here`): lì il disegno è diverso anche se l'insieme torna (in una prova gli occhi si erano chiusi con accordo 0,88).
   Non bloccano: decide chi guarda. Sguardo, espressione, riflessi, forma di occhiali e gioielli uguali all'originale. Se si allontana: altro seme.
6. **Conferma**: si mostra all'utente nel report con la domanda (`report ask`), poi `gfx closeups confirm scheda.json f0 f1 --by <chi>`. Vale per quel disegno: se cambia si riguarda.
7. **Usa**: `gfx pose-card faces` e `identity` compongono i riferimenti con gli elementi **migliorati**. Finché ne manca uno, `prompt` e `gfx redraw` delle figure si fermano.
   Un elemento che va bene com'è, o troppo piccolo per guadagnarci: `keep_original` con il motivo.

Stesso ordine fuori dai personaggi: l'oggetto grande (icona, primo piano) prima di quello piccolo nella stanza; il fondale ravvicinato prima di quello intero, che poi
si arricchisce con `gfx related-apply … enrich --hd`.

### Modello principale a zone (fronte, poi profilo, poi spalle: uno per volta, ognuno approvato)
Nato da due bocciature: un disegno ricalcato dallo sprite e ridotto alla sua tavolozza («sembra tutto come prima») e un corpo 3D ridisegnato a fotogrammi («sembra un burattino»).
1. **Fonte più grande per ogni vista**, non solo per il volto: `gfx closeups-find --part body` e `whole`, animazioni di una sola scena, copertina e manuale. In un gioco reale la vista
   di spalle e quella di profilo più grandi erano ciascuna in una scena sola. Vale più dello sprite per forme e dettagli; lo sprite vale per misure, posa e colori.
2. **Figura intera** da una guida pulita, per l'insieme: posa, vestiti, luce.
3. **Misure**: il modello allarga spalle e gambe anche con una guida giusta. Si tiene il suo tratto e lo si riporta alle misure dello sprite con una sessantina di coppie di punti (deformazione morbida, thin plate spline):
   spalle, gomiti, polsi, orlo, ginocchia, caviglie, punte delle scarpe, orecchie, mento.
4. **Zone**: testa, busto e gambe ingranditi e ridisegnati uno alla volta, ciascuno con **il suo** riferimento più grande; poi si riuniscono. Le lettere e i loghi si disegnano in geometria.
5. **Colori per materiale senza appiattire**: si fissa la tinta e si conservano chiari e scuri del disegno (chiarezza divisa per quella tipica del materiale). Mai portare ogni pixel al colore di tavolozza più vicino.
   I riflessi restano della famiglia del materiale: capelli rossi con riflessi rosso chiaro, mai grigi.
6. **Una vista per volta nel report**, accanto all'originale; dalla seconda in poi anche **tutte le viste insieme alla stessa altezza**.

**Testa di profilo o di spalle.** Descrivere la persona la rende realistica e la gira di tre quarti. Si dà una guida a forme nette e si chiede solo di ricalcarla pulita; tratteggio, ciocche e trama si aggiungono con una
**seconda passata** che non cambia altro. Un foglio con due figure fa disegnare anche la seconda. Con 3 GB di memoria video stanno al massimo tre riferimenti, e una figura per immagine.

**Le spalle si ricavano dal fronte approvato**, non si inventano:
- la sagoma della testa è quella del fronte **specchiata**: ciuffo, ciocche e orecchie passano dall'altra parte. Si ribalta il disegno approvato, se ne prende il contorno e dentro si disegnano solo capelli;
- attaccatura sulla nuca, pieghe della schiena e tasche dallo sprite di spalle e dalla sua versione più grande;
- niente che le altre viste non abbiano (vortici, ciuffi in cima, riflessi di un'altra forma), stessa grana dei tessuti: si misura sulle zone lisce del fronte e si riporta;
- `rstool.py gfx views-check fronte.png spalle.png --out foglio.png`: blu ciò che manca, rosso ciò che è di troppo. In un caso reale la versione bocciata dall'utente dava 0,84, quella rifatta così 0,92 (soglia 0,9).
  Se `not_mirrored` supera `agree` le spalle sono girate al contrario.

### Le due schede (`references/scheda-posa.example.json`)
- **Identità** (`identity`): `faces` sono i volti che parlano (se il gioco non ne ha, `no_faces` dice dove si è cercato: senza uno dei due la richiesta e il
  ridisegno si fermano); danno lineamenti, occhi, lenti, capelli, orecchini, mentre espressione e bocca restano quelle dello sprite. `close_ups` sono i file con il riquadro da guardare e che cosa mostrano; `marks` i segni da non perdere (neo, trucco, unghie, anelli, cicatrici, toppe);
  `materials` i colori di ogni materiale, il primo è il tono medio **letto dalla tavolozza dello sprite**, non a occhio. `gfx pose-card identity scheda.json --out primi-piani.png`
  prepara il riferimento per il modello.
  - Un travestimento o un cambio d'abito è un'altra scheda di identità.
  - Un dettaglio che compare solo in una scena (un oggetto in bocca, le manette) non è un segno distintivo.
  - Se le fonti non sono d'accordo su un colore vale lo sprite; i primi piani valgono per forme e dettagli.
- **Posa** (`poses`): `gfx pose-card read scheda.json --out foglio.png`, si guarda l'originale ingrandito e si scrive cosa fanno braccia, mani, testa, bocca, gambe, cosa tiene,
  cosa non si vede. Di lato si guarda se è un profilo netto o un **tre quarti**: quanti occhi, quante mani, quante gambe si vedono. In `look_at` i punti da ingrandire.
- `gfx pose-card prompt` ne ricava la richiesta; si rifiuta se manca una delle due. `gfx pose-card recolour scheda.json disegno.png --out corretto.png` riporta i materiali ai colori dell'originale.

### Misure e comandi
1. **Rapporti**: `gfx heights <riferimento.raw> <altri.raw>`, stessa posa ferma. Il rapporto fissa la scala HD di ciascuno.
2. **Fronte e profilo in un foglio solo**, con il quadro dei primi piani come secondo riferimento. L'utente approva: il fronte diventa la posa di riferimento.
   Spalle: `gfx views-check` contro il fronte prima di mostrarle.
3. **Ogni posa nuova**: guida con le misure del fronte → `gfx redraw` con il fronte approvato come riferimento (più un solo primo piano se serve).
4. **Misura**: segna le articolazioni in `pose.json` (`references/pose.example.json`) e lancia `gfx pose-check`. Guarda i segmenti, non l'altezza totale.
5. **Correggi**: `gfx pose-fit --pose <nome>` con un poligono per segmento; mani e scarpe restano rigide. Poi una passata di `gfx redraw` per le giunture.
6. **Colori**: `gfx match-colors <posa> <fronte> --colors ...`, un colore per materiale.
7. **Dettagli su corpo e vestiti** (scritte, loghi, tatuaggi, toppe, strisce), su qualsiasi parte: togli quello disegnato, `gfx decal`, poi `gfx redraw` per
   contorno e pieghe. Il busto si aggancia al bordo del petto (`edge`, `references/decal.example.json`); braccia, gambe, collo, testa e accessori
   si agganciano al loro asse tra due articolazioni, con qualunque inclinazione (`bone`, `references/decal-arto.example.json`).
   `yaw` positivo o negativo secondo il lato verso cui gira. Nella vista speculare il segno non si specchia: si riproietta dal disegno originale.
8. `gfx pose-card audit scheda.json --out foglio.png`: sagoma, mani e volto accanto all'originale. Poi `confirm <posa> --by <chi ha guardato>`. Confronta anche con la guida: posa, dita, accessori, oggetti comparsi dal nulla. Si riprende dalla guida ciò che è cambiato.
9. Le animazioni non si disegnano posa per posa: dai disegni approvati di fronte, profilo e spalle si passa allo scheletro (`hd-graphics-animazioni.md`).

## Scena
La ricetta e l'ordine dei passi sono in `../conoscenza/grafica/14-scene-ridisegnate-e-luci.md`: ridisegno, 16:9, colori e contenuto, luci
(`references/luci.example.json`), prova nel gioco. I personaggi entrano alla scala del punto 1, con l'ombra a terra.

## Revisione
Pagina **privata** con originale, nuova e precedente; note per punto e giudizio per immagine; elenco di cosa è corretto e cosa resta.
Ogni nota che vale in generale diventa una regola scritta. Le immagini approvate si conservano con guida, prompt e seme:
si registrano con `gfx train-set` e sono il materiale per un modello su misura (`../conoscenza/grafica/15-modello-su-misura.md`).
**Approvare una cosa per volta**: disegni fermi, poi proporzioni, poi movimento. Una correzione sui disegni arriva da sola in tutti i fotogrammi.
