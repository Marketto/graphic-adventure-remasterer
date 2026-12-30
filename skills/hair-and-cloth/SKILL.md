---
name: hair-and-cloth
description: Movimento di capelli e vestiti sciolti (chiome lunghe, code, gonne, cappotti, mantelli, nastri) nelle animazioni dei personaggi, senza effetto gelatina, plastica o foglio di carta. Una guida 3D nascosta muove poche masse, il disegno resta quello approvato. Usala ogni volta che un personaggio ha qualcosa che pende o ondeggia, o quando l'utente dice che capelli o vestiti sembrano rigidi, molli o di gomma.
---

# Capelli e vestiti

**Il 3D serve solo a sapere dove va ogni massa. Non si vede mai.** Ciò che si vede è il disegno approvato, spostato senza stirarlo.
Si parte dai disegni approvati del personaggio e dalla camminata di `gfx walk` (skill `hd-graphics`): il corpo tira, capelli e stoffa seguono.

## Perché funziona
| Difetto che si vede | Causa | Cosa fa la guida |
|---|---|---|
| gelatina | tutto si deforma allo stesso modo | ferma alla radice, morbida solo in punta |
| blocco di plastica | tutto si muove insieme e basta | le masse vicine si tirano, le punte si separano e arrivano dopo |
| spaghetti, tubi | troppe ciocche indipendenti, o il 3D usato come disegno | 3-10 masse, quelle che l'inchiostro separa già; il disegno resta |
| gomma | le ciocche si allungano | lunghezza e larghezza fisse |
| crepe, bordi a zig-zag | ogni ciocca tagliata e spostata da sola | un disegno solo, con le guide che si mescolano ai confini |

Non serve un capello per volta: anche nei film d'animazione si simulano poche curve guida, tenute insieme, e si corregge sul disegno.

## Procedura
1. **Conta le masse** sul disegno approvato, vista per vista: le linee d'inchiostro le mostrano già. Capelli lunghi 7-10, gonna o cappotto 2-4 per falda, coda o nastro 1.
2. **Due disegni interi.** Il corpo senza la parte sciolta, completo anche sotto (spalle, schiena, vita); la parte sciolta da sola, completa anche dove il corpo la copriva.
   Un disegno solo con una maschera lascia frammenti di braccio attaccati ai capelli: va bene solo per un orlo o una falda che non copre niente.
   - Una versione del personaggio coi capelli raccolti o senza cappotto, se il gioco ce l'ha, è già il corpo.
   - Per la parte sciolta: `rstool.py gfx masses blank capelli.png coperto.png --out in.png` (`coperto.png`: bianco dove manca) prepara l'immagine e la richiesta in `in.png.json`;
     si ridisegna in locale (`gfx redraw`; per i vestiti `--what "an empty long raincoat" --parts "heavy folds"`); poi
     `rstool.py gfx masses join in.png.json nuovo.png --out capelli-interi.png`: il nuovo entra solo dove mancava, con i colori approvati. `filled` deve stare sopra 0,95.
   - Contorni netti dove i due disegni si toccano: ascella, fianco, collo. Un bordo sfilacciato fermo si nota poco, in movimento sfarfalla.
3. **Le linee guida** nella vista, dalla radice alla punta, 3-8 punti sopra la massa disegnata, ricci compresi:
   ```json
   {"name": "capelli", "kind": "strands", "image": "capelli-interi.png", "behind": "body", "guide": "hair",
    "strands": [[[385,110],[328,235],[290,345],[240,358]], {"line": [[550,95],[598,153],[614,142]], "most": 8}]}
   ```
   `behind`: `"body"` se passano dietro alle braccia, `true` dietro a tutto, `false` davanti (chioma di spalle, falde del cappotto). Di spalle la chioma comprende la calotta.
4. **La materia**: `"guide": "hair"`, `"cloth"` (gonna, camicia larga), `"heavy"` (cappotto, pelle, mantello), `"ribbon"` (nastri, lacci, code sottili).
   Un dizionario cambia i singoli valori: `{"matter": "hair", "drag": -22}`. Tutte le voci sono in testa a `tools/remaster_tools/masses.py`.
   - Di lato: `drag` negativo, la parte sciolta resta indietro (15-25 pixel su una figura di 1250). Gonne e cappotti di lato: `legs` 0,2-0,5, l'orlo si apre con le cosce.
   - `seconds` è la durata vera del ciclo nel gioco: un passo lento muove meno.
5. **Controllo**: `rstool.py gfx masses check camminata.json --out foglio.png`. `ok` falso = si corregge prima di mostrare.
   `root_moves` 0; `longer` sotto 0,06; `loose_bits` 0-2; `apart` è quanto le punte si separano rispetto al movimento comune: capelli 0,6-1,2, stoffa meno.
   Il foglio si guarda ingrandito: ascelle, tempie, punte, bordo tra capelli e braccia.
6. **Un video, non un foglio**: tre cicli da vicino e due a figura intera, in tutte le direzioni. L'utente giudica in movimento. Se non ha ancora scelto lo stile, si mostrano due rese sullo
   stesso movimento (disegno approvato, tinte piatte) e la consigliata è il disegno approvato: resta coerente con viso e corpo.
7. **Nel gioco**: `gfx walk`, poi `gfx pack-frames` con le pose intermedie. Le pose ferme si rifanno dagli **stessi due disegni** sovrapposti, o il personaggio cambia quando si ferma.

## Se non va
| L'utente dice | Si cambia |
|---|---|
| troppo rigidi | `firm` più basso (2,4), `together` in punta più basso, `drag` |
| ancora gelatina | `firm` più alto (3,6), `together` più alto; si controlla che le linee guida seguano davvero le masse |
| si muovono troppo | `damping` più alto, `most` sulla singola ciocca |
| tutti insieme come un mantello | `together` `[0.7, 0.1]`, una massa in più ai lati |
| un ciuffo corto scatta | `most` basso per quella riga |
| la gonna trema | materia `heavy`, meno guide |

Una modifica alla materia vale per tutte le viste; `drag`, `legs`, `most` sono della singola vista.

## Provato e no
Provato: chioma lunga ondulata in quattro direzioni dentro un gioco, falde di un cappotto di fronte e di spalle (prova fuori dal gioco). Non ancora provato: gonna lunga di lato con `legs` su un disegno vero, nastri.
Fuori portata: capelli che girano davanti e dietro alla testa durante una voltata: servono i disegni delle pose intermedie.
