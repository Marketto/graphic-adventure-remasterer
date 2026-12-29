# Pose coerenti, scritte sui vestiti, scene e luci: procedura

Dettaglio della skill `hd-graphics`. Perché e misure: `../conoscenza/grafica/13-coerenza-tra-pose.md` e `14-scene-ridisegnate-e-luci.md`.
Tutto gira in locale e gratis. Le immagini del gioco restano nel repository privato.

## Ridisegno locale
`rstool.py gfx redraw lavoro.json --model <cartella pesi>` (esempio: `references/ridisegno.example.json`; prima `--dry-run`).
- `refs`: per prima la guida, poi i riferimenti approvati. Lati multipli di 16.
- Nel prompt: cosa ripulire, chi è il personaggio, e cosa **non** deve cambiare (posa, sagoma, lunghezza degli arti, colori, spessore delle linee).
- La prima volta crea copie dei pesi a 8 bit (~8 GB su disco). Mai insieme a un altro modello.

## Personaggio
Vale per **ogni** personaggio del gioco, comparse comprese: cambia solo quante pose servono.
0. **Scheda di posa** (`references/scheda-posa.example.json`): `gfx pose-card read scheda.json --out foglio.png`, si guarda l'originale ingrandito e si scrive cosa fanno
   braccia, mani, testa, bocca, gambe, cosa tiene, cosa non si vede. In `look_at` i punti da ingrandire (mani, volto). `gfx pose-card prompt` ne ricava la richiesta per il modello.
1. **Rapporti**: `gfx heights <riferimento.raw> <altri.raw>`, stessa posa ferma. Il rapporto fissa la scala HD di ciascuno.
2. **Fronte e profilo in un foglio solo**, con il ritratto come secondo riferimento. L'utente approva: il fronte diventa la posa di riferimento.
3. **Ogni posa nuova**: guida con le misure del fronte → `gfx redraw` con il fronte come riferimento.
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
