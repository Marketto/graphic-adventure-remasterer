---
name: solid-body
description: Corpo in 3D vero sotto al disegno, per camminate e animazioni in cui un personaggio sembra un cartone piatto che si piega, le ombre saltano da un fotogramma all'altro, o il volto cambia, si gonfia o resta fisso. Il 3D non si vede mai, si ridisegna ogni fotogramma sopra. Usala quando l'utente chiede volume, movimento meno rigido, corpo 3D come guida, ombre più fluide, volto uguale al disegno approvato.
---

# Corpo solido sotto al disegno

**Il 3D dice dove sta ogni cosa e come cade la luce. Ciò che si vede è disegnato, tutti i fotogrammi, uno per uno.**
Si parte dai disegni approvati del personaggio (skill `hd-graphics`). Capelli e stoffa sciolti: skill `hair-and-cloth`, sulla stessa testa e lo stesso passo.

## Chi fa che cosa
| Cosa | Da dove viene | Perché |
|---|---|---|
| posa, ingombri, contatto dei piedi | solido (`gfx solid guide`) | ossa vere: bacino e petto girano al contrario, ginocchio, caviglia |
| linee, mani, anatomia, scarpe | modello di ridisegno, su **ogni** fotogramma | i fotogrammi ricavati dai vicini si strappano dove una gamba copre l'altra |
| ombre di pelle e vestiti, pieghe | solido (`gfx solid shade`) | disegnate da capo ogni volta, saltano |
| volto | disegno approvato (`gfx solid face`) | ridisegnato ogni volta perde l'espressione |

## Procedura
1. **Le parti**, una vista per volta, tutte sulla stessa tela: busto, gambe, braccia, testa. Ogni parte è completa anche dove un'altra la copriva; coscia e braccio continuano sotto il vestito.
   Una vista di lato si fa con una gamba e un braccio soli: la seconda copia, più scura (`tone` 0,87), è l'arto lontano.
2. **La scheda** `references/solido.example.json`: materiali (tinta e ombra, presi dal disegno approvato), ossa in pixel, catene dall'alto in basso. Tutte le voci: testa di `tools/remaster_tools/solid.py`.
3. `rstool.py gfx solid guide corpo.json --out guida --only 0 6 12 18`, si guarda ingrandito, si corregge la scheda, poi tutti i fotogrammi. Prima di ridisegnare:
   - orlo di un solo tratto, senza lembi né doppia riga (la parte finisce alla curva dell'orlo, `clip`; la coscia sta dietro, `z` negativo);
   - i due piedi sempre leggibili, anche quando si incrociano (`pass` più alto), stinco non troppo accorciato (`knee` più basso);
   - capelli davanti e dietro senza scalino: la calotta sfuma nella chioma.
   Un difetto della guida ritorna in tutti i disegni: correggerla costa minuti, ridisegnare costa ore.
4. **Il ridisegno** di ogni fotogramma con il modello di `gfx redraw`: la guida come immagine da seguire, stesso seme, stessa richiesta.
   - Riferimento di stile: **solo il primo piano del volto**. Una figura intera come riferimento fa copiare anche la sua posa. Di spalle nessun riferimento.
   - La richiesta dice la posa a parole, quante mani e quante scarpe si vedono, "same position and size", "remove every computer graphics look", fondo bianco.
   - Si provano 2 fotogrammi lontani tra loro (appoggio e passaggio), poi la serie. Si riprende da dove era: un file per fotogramma.
5. Tela della guida, fondo trasparente, colori del gioco, poi `rstool.py gfx solid shade corpo.json disegni --out ombre`. `ok` falso o `weak`: materiali da correggere.
   `"folds": true` su un materiale: le pieghe interne vengono dal solido, sempre le stesse. Le firme lasciate dal modello spariscono.
6. `rstool.py gfx solid face corpo.json ombre --out finali`: occhi, naso e bocca del disegno approvato, dentro al contorno disegnato. La testa gira, lo sguardo resta sulla meta, le palpebre si muovono poco.
   `region` sta 3-5 pixel dentro al viso: la cucitura cade su pelle liscia. Senza movimento proprio (`--still`) sembra una maschera.
7. **Controllo**: `rstool.py gfx solid steady cartella` prima e dopo `shade`: `jump` deve scendere. Poi tutti i fotogrammi in un foglio (gambe, orlo, scarpe) e un video con prima e dopo.
8. **Nel gioco**: `gfx pack-frames`; pose ferme e speciali dagli stessi disegni, o il personaggio cambia quando si ferma.

## Se non va
| L'utente dice | Causa | Si cambia |
|---|---|---|
| cartone che si piega | il corpo è un disegno stirato | questa skill, non un'altra deformazione |
| sembra un videogioco in 3D | si vede la guida | si ridisegna sopra, tutti i fotogrammi |
| il viso è gonfio | il modello arrotonda la mascella | contorno più stretto verso il mento, capelli scuri attorno, poi `face` |
| il viso è statico | occhi spalancati e uguali | `face` con gli occhi del disegno approvato, `eyes` compilato |
| le ombre saltano | ogni disegno ha le sue | `shade` |
| caviglia tozza, piede staccato | stinco troppo accorciato | `knee` più basso, si ridisegnano solo quei fotogrammi |
| manca una scarpa | i piedi si coprono nella guida | `pass` più alto; "both shoes complete and visible" |
| l'orlo ha due righe | sotto al vestito è rimasta pelle nella parte del busto | `clip` alla curva dell'orlo |

Se si corregge la guida si confrontano vecchia e nuova e si ridisegnano solo i fotogrammi cambiati; quelli con un difetto visibile sempre.

## Tempi e limiti
Su un computer senza scheda video: guida e ombre pochi secondi a fotogramma, il ridisegno 3-4 minuti. Una vista di 24 fotogrammi è circa un'ora e mezza: si lavora di notte, una vista per volta, e si mostra la prima prima di fare le altre.
Mentre il modello disegna non si lancia altro di pesante: raddoppia i tempi.
Provato: camminata di fronte, di spalle e di lato di una figura con vestito corto. Non ancora provato: cappotto lungo, corpi non umani, corsa e salto (servono pose proprie, non `move`).
