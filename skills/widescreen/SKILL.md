---
name: widescreen
description: Porta le scene di un'avventura 2D al 16:9 (proporzione dei pixel, classificazione, bande con modelli e tecniche locali, barre fisse) e prepara i dati per il motore. Usala quando l'utente sceglie il 16:9.
---

# 16:9

Regole trasversali (uso prima del lavoro, spese, motore/contenuto, scelte, repository): `${CLAUDE_PLUGIN_ROOT}/references/regole-comuni.md`.

## Geometria e proporzione dei pixel
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/widescreen-geometria-e-proporzione.md` prima di fissare risoluzione, estensione e proporzione dei pixel. Le bande si disegnano una volta sola per la finestra più larga (20:9), salvo `graphics.widescreen.phones` false: il motore ne ritaglia il 16:9.
Se in `remaster.json` la proporzione è già decisa, di quel file basta la parte finale (larghezza delle bande).

## Prima di allargare, e quando cambia qualcosa
1. `rstool.py work ready widen`: proporzione, telefono sì o no, passaggi ai bordi. Se si ferma, si decide prima.
2. `rstool.py widescreen paths <log della partita automatica> --w W --out analysis/paths.json` (il motore va avviato con livello di debug 5): dove persone e veicoli attraversano il bordo. La frase `words` di ogni stanza
   va nella richiesta al modello. Chi passava dietro qualcosa al bordo resta dietro anche nella banda (`setCover` nel motore): la banda deve continuare quella stessa cosa.
3. **Cambiata la proporzione o la finestra**: `rstool.py widescreen status <pacchetto>/gfx/bg --w W --h H [--aspect 20:9] --fixed <menu…>`. Una banda più larga del necessario **non si rifà**: il motore
   la ritaglia. Si rifanno solo `narrow`, `missing` e `picture_lost`. Poi `review sheet *.wide.png --crop <parte visibile>`: un'occhiata sola al nuovo taglio.

## Classificazione (`rstool.py widescreen classify <dump>/bg --screen-w W --screen-h H --par <allungamento deciso> [--names bg/names.json] [--playfield-h H]`)
Per ogni scena il tool propone una classe; tu verifichi guardando l'immagine (Read):
| Classe | Riconoscimento | Azione |
|---|---|---|
| `scroll-wide` | larghezza del fondale ≥ viewport (schermo + 2 × estensione per lato), anche se è una mappa | automatica: la viewport mostra più fondale; ai bordi del fondale la camera si ferma prima, così non si vede mai il vuoto |
| `scroll-narrow` | fondale più largo dello schermo ma meno della viewport 16:9; `sides`: `open` o `closed` | lati `open`: come `open-static`; lati `closed`: come `closed-static` |
| `closed-static` | interno chiuso: pareti/soffitto/cornici che chiudono i lati, porte, stanza | **bande vere**: pareti, pavimento e soffitto continuati con le tecniche locali (`closed_static: "extend"`, predefinito); bande nere (`"black"`) o bordi decorati (`"borders"`) solo se l'utente li preferisce o la generazione non convince |
| `open-static` | esterno o spazio aperto delimitato: cielo, orizzonte, strada, paesaggio che continuano oltre il bordo | **parte mancante inventata** coerente con la scena; conferma obbligatoria |
| `ui-fixed` | menu, mappe, inventario a tutto schermo, primi piani e inserti (documenti, oggetti, volti), schermata di morte, logo, filmati | resta 4:3 centrato |
| `skip` | fondale largo meno di 64 px (stanza fittizia senza fondale vero) | nessuna: non si estende |

Indizi usati dal tool, in quest'ordine: larghezza (`skip`, `scroll-wide`); **nomi delle stanze**
da `bg/names.json` (dall'indice del gioco; i nomi dei file del dump sono spesso numeri: menu,
mappa, logo, morte, primo piano, `cu-`...); fondale **quasi a tinta unita** (≤ 3 colori: il
contenuto lo disegnano gli oggetti → `ui-fixed`); poi i bordi: **cielo** solo se il terzo
superiore è liscio, **luminoso** (luminanza media > 0,25) e **blu** (peso del blu 0,2-1,0),
meglio se il gradiente verticale è monotono; linee orizzontali che escono dal quadro; verticali
forti vicino ai bordi (pareti). Soffitti, interni bui e cieli notturni hanno il terzo superiore
scuro: il tool li mette tra i chiusi, e un **esterno notturno** o una strada senza cielo vanno
riconosciuti a vista. Punteggio > 0,40 aperto, 0,15-0,40 incerto (verifica a vista). Una scena
a tutto schermo in un gioco con l'area di gioco più bassa (`full_height`) è spesso un primo
piano: controlla se va in `ui-fixed`. È una proposta: la decisione finale è tua e dell'utente.

**Barra dell'interfaccia sotto l'area di gioco.** Se i fondali sono più bassi dello schermo
(es. 144 su 200: verbi e inventario sotto), il piano riporta `ui_bar` (con `option` da scegliere)
e la barra si tratta come in «Barre fisse in 16:9» qui sotto: non si allarga mai da sola.

## Prima di tutto: le bande che il gioco ha già disegnato
Se un'altra scena mostra la stessa zona da più lontano o in un'altra porzione, le bande si prendono da lì:
`rstool.py gfx related <dump>/bg`, verifica del foglio, poi `rstool.py gfx related-apply analysis/fondali-correlati.json widen --orig <dump>/bg --extend E`
(E per 16:9 o, se è previsto il telefono, per 20:9). Vale per qualunque classe, anche `closed-static`. La maschera
`.manca.png` dice cosa resta da fare con le tecniche locali: solo quelle scene, o quei lati, entrano nel
preventivo a pagamento. Dettagli: `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/hd-graphics-riferimenti-incrociati.md`.

## Estensione: prima il modello locale che continua la scena
`rstool.py widescreen canvas`, il modello scelto per i ridisegni, `rstool.py widescreen merge` (`04a-bande-16-9-generazione.md`). Vale per
stanze aperte, chiuse e a riquadro. Si provano 3 o 4 stanze diverse, si guardano nel gioco e si mostrano all'utente prima di farle tutte.
Un servizio a pagamento non si propone: si usa solo se lo chiede l'utente.
Le scene fatte così si guardano nel report (`remaster-report`, prima e dopo) invece che nella galleria qui sotto, che mostra solo le varianti del
piano; il `.wide.json` si scrive a mano, con `left` e `right` pari ai pixel aggiunti alla scala dell'originale.

**Prima del modello, si guarda la scena come la compone il gioco** (una schermata, non il solo fondale):
- siepi, sentieri e banconi possono essere **oggetti** disegnati sopra: la scena da allargare è quella composta, e le punte finali di quegli oggetti vanno tolte o restano a galleggiare;
- ciò che è dritto o si ripete (strada, recinto, siepe, colonne) si continua con `rstool.py widescreen repeat`: secondi invece di minuti, prospettiva giusta, niente inventato. Il modello, se serve,
  ripulisce solo le giunte partendo da quella bozza (prima si guarda la bozza da sola: spesso basta, e il ripasso cambia colori e forme);
- un **edificio tagliato dal bordo** ha un centro: si trova con `widescreen axis` e la metà mancante si costruisce con `widescreen mirror`, ribaltata su quell'asse, fin dove l'edificio **finisce**; poi il modello rifinisce la
  bozza (`04a`, "Edifici tagliati dal bordo"). Obbligatorio prima di chiedere al modello di continuare una facciata: da solo la allunga all'infinito;
- ciò che si **ripete** (faretti, aste di una vetrata, scaffali, lampade) si conta nella parte originale e si continua in geometria con lo stesso passo, luce compresa (`04a`, "Elementi che si ripetono"): l'utente nota subito
  quello che manca;
- una **parete** che esce di lato si continua con `widescreen vanish` (dove convergono assi o mattoni) e `widescreen wall`: mai lasciare al modello una striscia su nero, ci affianca un'altra strada;
- finito il lotto, `widescreen joints` su tutte: ogni giunzione segnalata si guarda **ingrandita**, non in miniatura;
- gli oggetti fermi che fanno parte della scena (siepi, banchi, fontane) prendono **la stessa luce** del fondale nuovo con `rstool.py gfx settle`, che ne sfuma anche le punte tagliate; altrimenti si vede la toppa;
- si prova anche una **dissolvenza**: dove prima c'era nero ora c'è disegno. Lasciato libero, il modello piega in prospettiva anche una strada vista di lato.

## Estensione di `open-static`: le altre tecniche locali
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/widescreen-estensione-open-static.md` quando generi le bande delle stanze aperte.
Gli interni chiusi in modo `extend` usano le stesse tecniche locali (LaMa a 1x, quilting, ricette)
senza fal.ai: le rette di pareti e pavimento vanno continuate dritte, il soffitto e il pavimento non
devono cambiare colore nella banda.

## Barre fisse in 16:9
Leggi `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/widescreen-barre-fisse.md` quando una barra fissa (verbi, inventario) resta 4:3 con bande nere accanto.

## Cancello di conferma
`rstool.py review gallery --widescreen analysis/widescreen-plan.json --out review/widescreen.html`
genera una pagina con le scene **numerate** (originale e varianti affiancate), scelta per
scena (`v-quilt`, `v-lama`, ricette, `v-fal1`, "bordi", 4:3, "rifai") con l'esito dei controlli,
ed esportazione delle decisioni in JSON. Dal telefono
l'utente può anche rispondere solo con i numeri da scartare ("scarta 4, 17, 23"). Mandala come file o come artifact **privato**; poi importa le scelte con `rstool.py widescreen apply decisions.json`.
Prima di chiudere: `rstool.py widescreen cut-sprites` sul giro di tutte le stanze (sprite tagliati o parcheggiati che
nelle bande si vedono) e `rstool.py widescreen extend-mask` per gli effetti di scena che toccano il bordo.
Nessuna estensione inventata entra nel pack senza una scelta esplicita dell'utente.
Animazioni tagliate al bordo dagli autori: in 16:9 si vede il taglio; il motore le segnala e si
completano nella banda (`references/conoscenza/grafica/11-oggetti-puntatori-icone.md`).

## Uscita per il motore
`remaster/gfx/bg/<scena>.wide.png` + `<scena>.wide.json`:
```json
{"left": <e>, "right": <e>, "class": "open-static", "camera": "center", "approved": "AAAA-MM-GG"}
```
Per `scroll-wide` c'è solo il `.wide.json` con `"camera": "clamp"`: il motore mostra più fondale esistente.
I nomi dei file usano la chiave della scena con `/` sostituito da `_`.
