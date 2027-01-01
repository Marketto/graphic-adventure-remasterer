# Rotazioni e viste intermedie

Dettaglio della skill `solid-body`: il personaggio che si gira o cammina in diagonale, con angoli che non hanno un disegno approvato.

## La regola del volto
**Una testa intermedia non si ridisegna.** Un modello di ridisegno, anche con i tre disegni approvati come riferimento e più semi, dà ogni volta un volto un po' diverso: l'utente lo nota subito, perché in movimento il volto cambia e poi torna.
Si prendono le **parti** dei disegni approvati e si portano dove le mette la rotazione: la larghezza si legge sul fronte, la profondità sul profilo.

## Il corpo
Passate del modello (`passes.py`) per gli angoli nuovi; in `views` della scheda di `gfx drape`: `"threequarter": {"from": ["side", "front"]}`. La stoffa viene dai disegni delle viste vicine, senza disegni nuovi.

## La testa: `gfx turnhead`
`rstool.py gfx turnhead scheda.json --out teste`; scheda: `references/turnhead.example.json`, voci in testa a `tools/remaster_tools/turnhead.py`.
1. **Tre disegni approvati sulla stessa tela**: fronte, profilo (guarda a destra), spalle, su fondo trasparente, occhi e mento alla stessa altezza.
2. **Misure**: l'asse di rotazione sul fronte (`axis`) e sul profilo (`depth`); la x e la profondità di naso, occhi, orecchie, mento.
3. **Forme**: il contorno di ogni parte, sul disegno che la mostra meglio.
4. **Volto nudo** (`clean`): lo stesso disegno senza naso, occhi, occhiali e orecchio, con la pelle continuata. Senza, il naso si vede due volte.
5. **Livelli**, dal più lontano al più vicino. Un punto `[x, y, altra misura]` segue il giro da solo; `[x, y, X, Y]` si mette a mano, e serve quasi sempre per capelli e guancia lontana.
6. Ciò che nessun disegno mostra (il filo della guancia da dietro) è un `line` o un `fill`, non un ridisegno.
7. Il lato opposto è `mirror`, solo per teste simmetriche.

| Angolo | Volto | Capelli |
|---|---|---|
| 30, vicino al fronte | dal fronte, orecchio compreso; stanghetta degli occhiali dal profilo | dal fronte, contorno tirato verso il profilo |
| 60, vicino al profilo | dal profilo; lenti dal fronte, strette col coseno | dal profilo |
| 120, poco oltre il profilo | dal profilo, quasi coperto | nuca **dal disegno di spalle**, ciuffo e basetta dal profilo |
| 150, quasi di spalle | solo naso e filo della guancia | dal disegno di spalle |

La nuca stretta come nel profilo fa sembrare la testa schiacciata: da 120 in poi è larga come nel disegno di spalle.

## Montaggio
In `head` della scheda di `gfx drape`: l'immagine, due punti (collo, cima) e `"over": ["collar"]` se la testa è tagliata al collo e il colletto del corpo le sta davanti.

## Controlli
- `sheet.png` mette in fila viste approvate e intermedie per angolo: stessi occhi, stesso naso, stessa larghezza che cambia per gradi.
- Poi il giro completo **in movimento**, a velocità vera: una testa che salta o si stringe si vede solo lì.

## Stato
Provato su un personaggio con occhiali, quattro angoli più gli specchi: teste approvate dall'utente nel gioco; il comando ridà la testa a 30 gradi dello script da cui nasce (differenza massima 1 su 255). Una testa si calcola in circa un secondo; misure e forme sono lavoro a mano, una volta per personaggio.
Non provati: teste asimmetriche, barbe, cappelli a tesa larga, volti che parlano mentre girano.
