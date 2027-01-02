---
name: solid-body
description: Il metodo per ogni personaggio che si muove (camminate, gesti, azioni). Prima un modello 3D completo di mani, piedi, capelli e vestiti con movimento naturale, poi pochi disegni chiave stesi sul modello in ogni posa e da ogni angolazione. Il 3D non si vede mai. Usala sempre prima di animare un personaggio, e quando sembra di cartone, le ombre saltano, le mani sono sbagliate, il volto cambia o si gonfia, o l'utente chiede volume, movimento meno rigido, corpo 3D come guida, ombre più fluide, volto uguale al disegno approvato.
---

# Corpo solido sotto al disegno

**Il 3D dice dove sta ogni cosa. Ciò che si vede è disegno.**
**Si comincia dal modello completo, non dai pezzi di disegno**: corpo unico per tutte le viste, mani destra e sinistra con le dita, scarpe, capelli, vestiti, camminata naturale. L'utente approva il solo modello in movimento
**prima** che si disegni un fotogramma. Requisiti, passaggi e controlli: `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/solid-body-modello-completo.md`, da leggere prima di iniziare.
Si parte dai disegni approvati del personaggio (skill `hd-graphics`). Capelli e stoffa sciolti: skill `hair-and-cloth`, sulla stessa testa e lo stesso passo.

**Passo e sosta coerenti**: in ogni direzione si cammina con le braccia che oscillano e ci si ferma nella stessa posa propria del personaggio. Prima la tabella di tutti i fotogrammi originali; se sono incoerenti **si chiede**, non si copia (dettaglio: "Passo e sosta").

## Chi fa che cosa
| Cosa | Da dove viene | Perché |
|---|---|---|
| posa, ingombri, contorni, contatto dei piedi | modello 3D | uguali in ogni fotogramma, nessun arto in più |
| pieghe, tratteggio, mani, scarpe | **pochi disegni** del modello di ridisegno, stesi lungo la stoffa (`gfx drape`) | un punto della manica ha sempre lo stesso disegno: niente sfarfallio |
| tinte | colori approvati, tessuto per tessuto | il ridisegno le sposta ogni volta |
| volto e capelli | disegno approvato, agganciato all'osso della testa; tra due viste, parti dei disegni approvati (`gfx turnhead`) | ridisegnato perde l'espressione e la somiglianza |
| zone che nessun disegno mostra | la guida a china | mai inventate, mai buchi |

## Due strade per il disegno
| | `gfx drape` | `gfx mannequin` |
|---|---|---|
| Che cosa si disegna | due pose per vista, stese lungo la stoffa nelle altre | ogni posa |
| Serve | modello costruito pezzo per pezzo, Blender | una scheda: corpo libero MakeHuman, vestiti e capelli descritti |
| Forte in | fermezza (niente sfarfallio), rotazioni, poche ore di disegno | tratto vivo, muscoli, pieghe che cambiano col passo; tre personaggi già nel gioco |
| Costo | costruire il modello | 45-50 minuti per vista su CPU, 10-15 pose da rifare |

Si sceglie una volta per gioco, su un personaggio, e l'utente giudica le due camminate a velocità vera. Poi la stessa per tutti.

**`gfx mannequin`**: `fetch` e scheda → `guide` → posa ferma disegnata e approvata → `head` → `redraw` con `"start": 0.8` → `cut`, `pin`, `tint` → foglio delle pose, video, `pack-frames`. Scheda ed errori: `solid-body-modello-completo.md`.

## Procedura con `gfx drape`
Comandi `rstool.py gfx ...`. Scheda: `references/drape.example.json`; tutte le voci in testa a `tools/remaster_tools/drape.py`.
1. **Modello e movimento**, approvati prima di disegnare (dettaglio sopra). `mocap camminata.bvh --save cicli` ricava il ciclo chiuso da una cattura vera.
2. **Le passate**: `tools/blender/passes.py body.npz walk.npz views.json passes` con il Python di Blender: per ogni pixel di ogni posa, quale pezzo è, dove sta sulla stoffa, come è girato.
   `THREADS=2` e più processi con `--only`, uno per vista o gruppo di pose.
3. **Quali pose disegnare**: `drape plan scheda.json`. Di solito due per vista bastano: aggiungerne altre sei copre solo 1-3 punti in più.
4. **La guida**: `drape guide scheda.json guide`. Si guarda ingrandita: contorni a china e colori piatti. Un difetto qui torna in ogni disegno.
5. **Il lavoro**: `drape job scheda.json guide --out lavoro/job.json --only front:3 ... --with riferimenti.json`. Riferimenti: guida, disegno approvato di quella vista, fotogramma del gioco della stessa fase. **Mai più di tre.**
6. **Il ridisegno**: `redraw lavoro/job.json --resume`; con una scheda video, anche da 3 GB, `--card <cartella di stable-diffusion.cpp>`.
7. **Il controllo**: `drape check scheda.json` dice quali parti non sono dove le ha il modello. Mano, braccio o gamba segnati, o `outside`: altro seme (`--seed`); se sbaglia due volte, è la posa: `drape plan scheda.json --avoid front:12` ne sceglie un'altra. Risvolti, orli e suole segnati da soli: si tiene, li dà un altro disegno o la guida.
   Poi si guarda ogni disegno: dita, mani in più, scarpe.
8. **Tutto il ciclo**: `drape finish scheda.json --out finiti` (secondi, non ore), poi `drape steady scheda.json finiti`: i picchi sono i punti da guardare per primi.
9. **Si guarda in movimento**, a velocità vera, accanto all'originale, tutte le viste insieme. Una correzione al modello, ai colori o alla testa si rifà dal passo 8 senza ridisegnare, finché la posa dei disegni non cambia.
10. **Pose ferme, gesti, azioni**: stesso modello, stessi disegni; si aggiunge un disegno solo per ciò che `plan` dà scoperto. Poi `gfx pack-frames` e la partita di prova.

**Rotazioni e viste intermedie** (il personaggio si gira, cammina in diagonale): in `views` la vista nuova prende la stoffa dalle due vicine con `from`, senza disegni suoi; la testa si compone con `gfx turnhead` dai disegni approvati
di fronte, profilo e spalle, **mai ridisegnata**. Come: `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/solid-body-rotazioni.md`.

Figure lontane o secondarie, senza modello completo: `gfx solid`, una scheda per vista (`${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/solid-body-scheda-per-vista.md`).

## Se non va
Con il modello completo (`gfx drape`):

| Si vede | Causa | Si cambia |
|---|---|---|
| il ridisegno cambia posa, testa o braccia | la guida è una resa 3D liscia | guida a china (`drape guide`) |
| una seconda testa nel disegno | un primo piano del volto tra i riferimenti | si toglie: il volto c'è già nel disegno approvato |
| memoria della scheda video esaurita | quattro riferimenti, o `--vram` basso | tre al massimo, 2,36 GB su una scheda da 3 |
| una manica cambia pieghe di colpo | cambia il disegno da cui viene | un solo ordine per tutto il ciclo (`keys`) |
| macchie di un altro tessuto, briciole d'inchiostro | parte disegnata altrove | tinta e ombra giuste in `cloths`; `plain` per polsini e risvolti |
| grigi che virano al verde o al marrone | il ridisegno | in `cloths` tinta neutra: resta solo la luce |
| mentre si gira sembra un'altra persona | testa intermedia ridisegnata | `gfx turnhead`, parti dei disegni approvati |
| testa schiacciata vista da dietro | nuca presa dal profilo | nuca dal disegno di spalle, larga come lì |
| lettera sulla maglia scurita o a rovescio | presa come stoffa | un riquadro in `free` |

Con le schede per vista (`gfx solid`):

| L'utente dice | Causa | Si cambia |
|---|---|---|
| cartone che si piega o che oscilla | disegni piatti mossi | il modello completo, non un'altra correzione ai pezzi |
| ha due mani destre | braccio lontano copiato dal vicino | mani vere, destra e sinistra |
| nessuno cammina a pugni stretti | mani ricalcate da pochi pixel | mani rilassate, dita semiaperte |
| sembra un videogioco in 3D | si vede la guida | si ridisegna sopra; se il problema torna, modello completo e `gfx drape` |
| il viso è gonfio | il modello arrotonda la mascella | contorno più stretto verso il mento, capelli scuri attorno, poi `face` |
| il viso è statico | occhi spalancati e uguali | `face` con gli occhi del disegno approvato, `eyes` compilato |
| le ombre saltano | ogni disegno ha le sue | poche ombre piene, "no hatching, no dots"; `shade` solo in stili sfumati |
| sembra cel shading | guida con linee e ombre nette, o ombre del solido sopra al disegno | manichino di creta, disegno approvato come stile, ombre lasciate disegnate |
| la camminata saltella, spariscono pezzi | disegni fuori posto di pochi pixel | `gfx mannequin pin`, poi si ridisegnano quelli elencati |
| la pelle ha un altro colore | tinta del modello di disegno | `gfx mannequin tint`, tinte misurate sullo sprite |
| caviglia tozza, piede staccato | stinco troppo accorciato | `knee` più basso, si ridisegnano solo quei fotogrammi |
| di fronte cammina con le mani ferme, o si ferma in modo diverso a seconda del lato | incoerenza dell'originale ricopiata | si chiede; `line` e `above` nelle viste, `stand` con la sua `posture` |
| di fronte incrocia le gambe a rovescio | il modello tiene davanti sempre la stessa | `gfx mannequin legs`, mezzo ciclo dopo allo specchio |
| cammina e gira troppo la testa, o solo da un lato | angolo dell'originale a 8 pose ricopiato | `gfx glance`, circa 12°, stessa fase in ogni vista |
| ha tre braccia, o il bracciale cambia polso | il modello completa ciò che non vede | `--notes` su quei fotogrammi |
| la lettera sulla maglia cambia o è al contrario | disegnata dal modello | materiale con `paint` |
| le orecchie o la nuca escono doppie | testa piatta troppo spessa dietro | `back` 0,3 sulla testa |
| due vestiti dello stesso colore si confondono | materiali senza la loro luce | tinta e ombra misurate sul disegno, una per materiale |
| le braccia sembrano protesi | spalla a palla col suo contorno, braccio grosso uguale fino al polso | il busto continua sotto fino alla spalla, `merge` sull'articolazione, `out`; braccio che si assottiglia, mano rilassata |
| manca una scarpa | i piedi si coprono nella guida | `pass` più alto; "both shoes complete and visible" |
| l'orlo ha due righe | sotto al vestito è rimasta pelle nella parte del busto | `clip` alla curva dell'orlo |

## Tempi e limiti
Misurati su un personaggio, 72 pose (24 per tre viste; la quarta è lo specchio), 16 processori e una scheda video da 3 GB: passate un minuto e mezzo, guide 30 secondi, **6 disegni circa 30 minuti (5 l'uno) invece delle 6 ore di 72**,
montaggio 15 secondi. Si mettano in conto gli scarti: circa un disegno su cinque non tiene la posa, soprattutto con una suola verso chi guarda o un braccio piegato di spalle. Il costo vero è il modello; ogni movimento in più costa minuti. Mentre si disegna non si lancia altro di pesante.
Provato con `drape`: una camminata, figura magra con maglia e pantaloni. Con `mannequin`: tre personaggi, quattro viste, nel gioco, anche con vestito corto. **Non ancora provato**: cappotti lunghi, corpi non umani, corsa e salto; una figura asimmetrica non può usare `mirror`.
