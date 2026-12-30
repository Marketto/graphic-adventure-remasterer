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
1. **Raccogli i volti che parlano**: i ritratti animati dei dialoghi, **tutte** le espressioni, in tutte le parti del gioco. Di solito sono il volto più
   grande che esista (4-5 volte la testa dello sprite). Poi gli altri primi piani: ritratti, menu, schermate intere, scene animate, manuale. Lì il gioco mostra ciò che lo sprite non può.
2. **Scheda di identità**: volto, trucco, capelli, segni distintivi, vestiti, accessori e i colori misurati sull'originale.
3. **Scheda di posa**: per ogni posa cosa fanno braccia, mani, testa, bocca, gambe; cosa tiene; cosa non si vede.
4. **Modello principale HD**: fronte, lato e spalle, con i primi piani come riferimento. Si mostra all'utente prima di continuare.
5. **Altre pose**: ognuna dal modello approvato, che porta già volto, trucco, segni e accessori; più **un volto che parla** dove il volto si vede
   (`gfx pose-card faces scheda.json 0 --out volto.png`), mai il quadro intero. Il disegno approvato da solo non basta: ciò che ha perso si perde in tutte le pose.
6. **Colori**: ogni materiale riportato al tono dell'originale.
7. **Controllo**: sagoma, mani, volto, segni e colori con l'originale accanto.
8. **Animazione** con lo scheletro, con le stesse fasi dell'originale.
9. **Versioni derivate**: travestimenti (con la loro scheda di identità), versione lontana, ritratti.
10. **Prova nel gioco**, con la luce della stanza.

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
