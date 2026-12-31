---
name: solid-body
description: Il metodo per ogni personaggio che si muove (camminate, gesti, azioni). Prima un modello 3D completo di mani, piedi, capelli e vestiti con movimento naturale, poi i fotogrammi disegnati sopra, da ogni angolazione. Il 3D non si vede mai. Usala sempre prima di animare un personaggio, e quando sembra di cartone, le ombre saltano, le mani sono sbagliate, il volto cambia o si gonfia, o l'utente chiede volume, movimento meno rigido, corpo 3D come guida, ombre più fluide, volto uguale al disegno approvato.
---

# Corpo solido sotto al disegno

**Il 3D dice dove sta ogni cosa e come cade la luce. Ciò che si vede è disegnato, tutti i fotogrammi, uno per uno.**
**Si comincia dal modello completo, non dai pezzi di disegno**: corpo unico per tutte le viste, mani destra e sinistra con le dita, scarpe, capelli, vestiti, camminata naturale. L'utente approva il solo modello in movimento
**prima** che si disegni un fotogramma. Requisiti, passaggi e controlli: `${CLAUDE_PLUGIN_ROOT}/references/skill-dettagli/solid-body-modello-completo.md`, da leggere prima di iniziare.
Si parte dai disegni approvati del personaggio (skill `hd-graphics`). Capelli e stoffa sciolti: skill `hair-and-cloth`, sulla stessa testa e lo stesso passo.

## Chi fa che cosa
| Cosa | Da dove viene | Perché |
|---|---|---|
| posa, ingombri, contatto dei piedi | solido (`gfx solid guide`) | ossa vere: bacino e petto girano al contrario, ginocchio, caviglia |
| linee, mani, anatomia, scarpe | modello di ridisegno, su **ogni** fotogramma | i fotogrammi ricavati dai vicini si strappano dove una gamba copre l'altra |
| ombre e pieghe | disegnate: pochi neri pieni e pochi tratti. Dal solido (`gfx solid shade`) solo se lo stile approvato è a tinte sfumate | quelle del solido danno l'effetto cel shading |
| volto | disegno approvato (`gfx solid face`) | ridisegnato ogni volta perde l'espressione |

## Procedura
**Personaggi principali: `gfx mannequin`** (scheda, esempi e lezioni in `solid-body-modello-completo.md`):
1. `fetch`, poi la scheda: stazza del disegno approvato, vestiti, postura, passo già approvato. `guide` disegna tutte le viste.
2. L'utente guarda il manichino che cammina, e quattro passi disegnati lontani tra loro.
3. `gfx redraw` su ogni posa; `cut`, `pin`, `tint`. `draw_again` elenca le pose da rifare.
4. Foglio con tutte le pose, video accanto alla versione prima, poi `gfx pack-frames` e la partita di prova.

**Figure lontane o secondarie, stili a tinte sfumate: `gfx solid`**, una scheda per vista.
I comandi scritti da soli (guide, job, finish...) sono passi di gfx solid in `rstool.py`. Una scheda per vista.
La vista che è lo specchio di un'altra non si ridisegna: si rifinisce lo stesso lavoro e si specchiano i fotogrammi. Se c'è una lettera, la rifinitura si fa con una seconda scheda in cui la lettera è già girata al contrario.
1. **La scheda del corpo.**
   - Il personaggio cammina già con `gfx walk`: `from-walk camminata.json --view front --out corpo.json`. Stessi disegni, articolazioni e passo approvati; se ha occhi e palpebre animati (`head`) li tiene.
   - Altrimenti si scrive da `references/solido.example.json`: parti (busto, testa, gambe, braccia) sulla stessa tela, complete anche dove un'altra le copriva. Di lato la gamba lontana può essere la stessa con `tone` 0,87; **il braccio no**: serve la mano dell'altro lato, o il personaggio ha due mani destre.
   - **Materiali**: `from-walk` ne propone dai colori del disegno; si dà loro un nome e si usano **gli stessi in tutte le viste**, con tinta e ombra del gioco. `folds: true`: le pieghe interne vengono dal solido.
     `only` in ogni parte dice quali materiali ha: senza, una scarpa bianca prende il grigio di una lettera e una mano il marrone della cintura.
     `paint: true`: tutto dal solido, per lettere, stemmi, disegni sulla maglia, che il modello riscrive ogni volta e che nella vista specchiata uscirebbero al contrario.
   - Tutte le voci: testa di `tools/remaster_tools/solid.py`.
2. **La guida**: `guide corpo.json --out guida --only 0 6 12 18`, si guarda ingrandita, si corregge, poi tutti i fotogrammi. Un difetto della guida torna in ogni disegno: correggerla costa minuti, ridisegnare costa ore.
   - Occhi, naso e bocca leggibili: uno scarabocchio o una macchia nel disegno di partenza torna in ogni fotogramma. Si pulisce lì.
   - Orlo di un solo tratto (la parte finisce alla curva dell'orlo, `clip`; coscia dietro, `z` negativo). Piedi sempre distinti (`pass`), stinco non troppo accorciato (`knee`; con il passo di `gfx walk`, il secondo numero di ogni riga di `legs`).
   - Mento e colletto dalla parte giusta tra testa e busto (`clip`, `without`); capelli davanti e dietro senza scalino.
   - Spalla nuda: braccio e petto sono un corpo solo (`merge`), senza linea né ombra che li stacchi. Braccio e mano brutti nel disegno di partenza si ridisegnano da soli prima di fare la guida: due minuti contro ore.
3. **Il lavoro**: `job corpo.json guida --out lavoro/job.json --who "..." --portrait volto.png`.
   - `--who`, in inglese: chi è, che cosa indossa pezzo per pezzo, verso dove cammina, "both arms and both shoes complete". Solo cose vere: una parola in più diventa un disegno in più (una "stripe" diventa due fasce sulle maniche). Di spalle: "seen from behind, no face visible", nessun ritratto. Se il personaggio ha la scheda di `gfx pose-card`, si passa con `--character`.
   - `--portrait`: **solo il primo piano del volto**. Una figura intera come riferimento fa copiare anche la sua posa.
   - `--notes`: parole in più per singoli fotogrammi. Se un braccio passa dietro al corpo: "the other arm is hidden behind the body: do not add another arm"; un bracciale o un guanto si nomina solo dove si vede.
   - Il fondo lo sceglie il comando: bianco, o una tinta lontana dai vestiti se il personaggio porta del bianco.
4. **Il ridisegno**: `rstool.py gfx redraw lavoro/job.json --resume` riparte da dove era. Prima 2 fotogrammi lontani tra loro per ogni vista, si guardano con il passo 5, poi la serie.
5. **La rifinitura**: `finish corpo.json lavoro/job.json --out finiti`: riporta i disegni sulla tela, toglie fondo e firme, mette i colori del gioco, le ombre del solido e il volto approvato.
   - `ok` falso: `off_the_guide` = disegni che non seguono la posa, si rifanno; `weak` = materiali da correggere; `jump` deve scendere da prima a dopo.
   - `face.region` sta 3-5 pixel dentro al viso, così la cucitura cade su pelle liscia. Senza `eyes` o `look` il volto sembra una maschera.
6. **Si guarda**: tutti i fotogrammi in un foglio (dita, scarpe, orlo, oggetti su braccio giusto, arti in più), poi un video con prima e dopo. Si rifanno solo i fotogrammi sbagliati: si cancellano da `raw/` e si riprende.
7. **La posa ferma**: la stessa scheda con `"still": true, "frames": 1`, stessi passi. Senza, il personaggio cambia aspetto quando si ferma.
8. **Nel gioco**: `gfx pack-frames`, poi la partita di prova.

## Se non va
| L'utente dice | Causa | Si cambia |
|---|---|---|
| cartone che si piega o che oscilla | disegni piatti mossi | il modello completo, non un'altra correzione ai pezzi |
| ha due mani destre | braccio lontano copiato dal vicino | mani vere, destra e sinistra |
| nessuno cammina a pugni stretti | mani ricalcate da pochi pixel | mani rilassate, dita semiaperte |
| sembra cel shading, un videogioco in 3D | guida con contorni e ombre nette, o ombre del solido sopra al disegno | manichino di creta senza linee, disegno approvato, dalla testa alla coscia, come stile, ombre lasciate disegnate |
| il viso è gonfio | il modello arrotonda la mascella | contorno più stretto verso il mento, capelli scuri attorno, poi `face` |
| il viso è statico | occhi spalancati e uguali | `face` con gli occhi del disegno approvato, `eyes` compilato |
| la camminata saltella, spariscono pezzi | disegni fuori posto di pochi pixel, ritaglio troppo stretto | `gfx mannequin pin`, poi si ridisegnano quelli elencati |
| la pelle ha un altro colore | tinta del modello di disegno | `gfx mannequin tint` con le tinte misurate sullo sprite originale |
| le ombre saltano | troppi tratteggi e sfumature | poche ombre piene, "no hatching, no dots"; `shade` solo in stili sfumati |
| caviglia tozza, piede staccato | stinco troppo accorciato | `knee` più basso, si ridisegnano solo quei fotogrammi |
| ha tre braccia, o il bracciale cambia polso | il modello completa ciò che non vede | `--notes` su quei fotogrammi |
| la lettera sulla maglia cambia o è al contrario | disegnata dal modello | materiale con `paint` |
| le orecchie o la nuca escono doppie | testa piatta troppo spessa dietro | `back` 0,3 sulla testa |
| due vestiti dello stesso colore si confondono | materiali senza la loro luce | tinta e ombra misurate sul disegno, una per materiale |
| le braccia sembrano protesi | spalla a palla col suo contorno, braccio grosso uguale fino al polso | il busto continua sotto fino alla spalla, `merge` sull'articolazione, `out`; braccio che si assottiglia, mano rilassata |
| manca una scarpa | i piedi si coprono nella guida | `pass` più alto; "both shoes complete and visible" |
| l'orlo ha due righe | sotto al vestito è rimasta pelle nella parte del busto | `clip` alla curva dell'orlo |

Se si corregge la guida si confrontano vecchia e nuova e si ridisegnano solo i fotogrammi cambiati; quelli con un difetto visibile sempre.

## Tempi e limiti
Su un computer senza scheda video: guida e rifinitura pochi secondi a fotogramma, il ridisegno 3-4 minuti. Una vista di 24 fotogrammi è circa un'ora e mezza: si mostra la prima prima di fare le altre.
Mentre il modello disegna non si lancia altro di pesante: raddoppia i tempi. Un solo modello alla volta.
Se si corregge la guida si confrontano vecchia e nuova e si rifanno solo i fotogrammi cambiati davvero, più quelli con un difetto visibile.
Provato: camminate di fronte, di spalle e di lato; vestito corto, jeans larghi, figura magra e figura massiccia. Non ancora provato: cappotto lungo, corpi non umani, corsa e salto (servono pose proprie).
