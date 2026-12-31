# Scene ridisegnate per intero e luce calcolata

## La ricetta, tutta (una stanza a cui manca un passo non è finita)
L'ordine è questo e vale per tutte le altre note, che rimandano qui.
1. **Ridisegno** dell'intera scena, con una descrizione che nomina solo ciò che c'è.
2. **16:9** con lo stesso modello (`widescreen canvas` e `merge`), anche per le stanze a riquadro.
3. **Colori e contenuto** dell'originale: `gfx faithful <risposta del modello alla pagina larga> <riferimento largo>` (`--sigma 0.02 --low .13 --high .2`).
   Il riferimento è l'originale ingrandito con le bande nuove ai lati: lo scrive `widescreen merge … --original <ingrandito>` accanto all'uscita
   (`.ref.png`). Un riferimento 4:3 schiaccerebbe la scena. Con un'immagine già corretta una volta, o con soglie e sigma piccoli, tornano grana e bordi chiari attorno alle linee.
4. **Luci** (`gfx relight`): è il passo che fa la differenza per chi guarda. Prima si elencano le sorgenti che il disegno mostra (insegne, vetrine, lampade,
   finestre, sole), poi si abbassa la luce ambiente e si accendono quelle.
5. **Prova nel gioco** con un personaggio.

I passi si dichiarano nel report (`report set ambientazioni --steps …`, campo `done` di ogni voce): una stanza che ne ha saltato uno resta "in corso" e
non si può approvare per silenzio. È successo: decine di stanze date per finite senza le luci, e l'utente se n'è accorto prima di noi.

**Luci, valori di partenza**, da otto stanze di un solo gioco: si correggono a occhio. Il formato completo è in `references/luci.example.json`:
| Scena | `ambient` | `wet` | altro |
|---|---|---|---|
| strada la sera | .56 .52 .70 | .34-.42 | insegne .5-.9, foschia viola leggera |
| interno con lampade | .46 .49 .60 | .3-.4 se il pavimento è lucido | un fascio sotto ogni lampada (`beams`) |
| pietra, celle | .60 .61 .73 | .10 | luce solo da finestre e torce, `vignette` .45 |
| esterno di giorno | .70 .70 .84 | 0 | sole fuori campo, 2-3 raggi, foschia lontana .2 |

Con pareti chiare le lampade bruciano il disegno: `knee` .75-.88 frena le alte luci. Le maschere di primo piano non si allungano nelle bande.

## Regole

- **Scena intera, non zone.** Correggere solo le zone segnate lascia livelli di dettaglio diversi: i palazzi in fondo restano poveri accanto al primo piano. Un solo ridisegno dell'intera scena uniforma tutto.
- **Contenuto**: il ridisegno cambia anche quello, senza dirlo: volti sui manifesti, scritte, piccoli oggetti, una persona in una
  porta buia. `gfx faithful` tiene il tratto nuovo e riprende dall'originale colori e zone cambiate; poi si guardano le due
  immagini affiancate e ciò che è sfuggito si elenca in `--restore`. Soglie più strette lasciano il tratteggio a chiazze.
- **Colori**: il ridisegno li cambia. Se ne occupa `gfx faithful`; `gfx tone` (forza ~0,7) riporta solo i toni lenti, quando il contenuto è già giusto.
- **Bande 16:9 di scene in prospettiva**: mai specchiare un pezzo di parete o di strada, la fuga risulta sbagliata. Un **edificio** tagliato, invece, si completa rispetto al suo asse (`04a`, "Edifici tagliati dal bordo"). Se la pagina intera (passo 2) non riesce dopo due frasi diverse, si disegna uno **schizzo** che prolunga le linee vere (insegna, trave, lampade allo stesso passo, linea di terra) e lo si fa rifinire insieme al pezzo originale accanto. Una sola banda grigia data al modello senza la scena intera è tornata grigia: gli serve tutta la pagina.
- **Elementi che si ripetono** (lampade, vetrate, scaffali): si continuano in geometria con lo stesso passo e la stessa luce (`04a`, "Elementi che si ripetono").
- **Insegne che proseguono**: stessa tavola, stessa inclinazione, stessa luce e pennellata, non un secondo cartello.
- **Trame ripetute** (cascate, tegole, mattoni): si prolungano nei pixel originali a 1x e poi si ingrandiscono; il modello di riempimento inventa un motivo diverso.
- **Oggetti poco leggibili**: prima di ridisegnarli si chiede all'utente cosa sono. Un quadro con segni scuri è stato scambiato due volte per un testo.
- **Luci dalle maschere del gioco** (`gfx relight`): la zona calpestabile dice dov'è il pavimento, la maschera di profondità cosa sta davanti. Bastano per riflessi sul bagnato, ombre di contatto, lampade e aloni, in circa 1 secondo a scena e senza cambiare il disegno. È la parte più apprezzata nella revisione. Le luci si accendono dove il disegno ha una sorgente.
- **Personaggi** per ultimi, con una leggera tinta della scena e l'ombra a terra.
- **Tempi su CPU a 2 core, 8 GB**: scena 1120x528 ~4 min, posa 432x688 ~2,5 min, foglio 768x640 ~4 min con due riferimenti. Due modelli insieme esauriscono la memoria.
- **Disegno nitido nel pacchetto ma sgranato in gioco**: la stanza ha una tavolozza un po' diversa da quella con cui il disegno è stato
  registrato e il Layer torna all'originale. Va dichiarato in `roomlight.tsv`; `gfx pack-fill` lo fa per tutti i fotogrammi che aggiunge.
- **La descrizione data al modello è un ordine**: se nomina una cosa che nella scena non c'è, il modello la disegna, e bene. Si scrive
  solo ciò che si vede con certezza o che il gioco nomina (etichette, commento della stanza); nel dubbio parole neutre, "stone shape".
