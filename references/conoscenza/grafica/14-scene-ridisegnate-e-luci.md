# Scene ridisegnate per intero e luce calcolata

- **Scena intera, non zone.** Correggere solo le zone segnate lascia livelli di dettaglio diversi: i palazzi in fondo restano poveri accanto al primo piano. Un solo ridisegno dell'intera scena uniforma tutto.
- **Contenuto**: il ridisegno cambia anche quello, senza dirlo: volti sui manifesti, scritte, piccoli oggetti, una persona in una
  porta buia. `gfx faithful` tiene il tratto nuovo e riprende dall'originale colori e zone cambiate; poi si guardano le due
  immagini affiancate e ciò che è sfuggito si elenca in `--restore`. Soglie più strette lasciano il tratteggio a chiazze.
- **Colori**: il ridisegno li cambia. Si tengono linee e dettagli nuovi e si riportano i toni lenti dell'originale (`gfx tone`, forza ~0,7).
- **Bande 16:9 di scene in prospettiva**: mai specchiare un pezzo, la fuga risulta sbagliata. Si disegna uno **schizzo** che prolunga le linee vere (insegna, trave, lampade allo stesso passo, linea di terra) e lo si fa rifinire insieme al pezzo originale accanto. Una banda grigia "da riempire" è tornata grigia.
- **Insegne che proseguono**: stessa tavola, stessa inclinazione, stessa luce e pennellata, non un secondo cartello.
- **Trame ripetute** (cascate, tegole, mattoni): si prolungano nei pixel originali a 1x e poi si ingrandiscono; il modello di riempimento inventa un motivo diverso.
- **Oggetti poco leggibili**: prima di ridisegnarli si chiede all'utente cosa sono. Un quadro con segni scuri è stato scambiato due volte per un testo.
- **Luci dalle maschere del gioco** (`gfx relight`): la zona calpestabile dice dov'è il pavimento, la maschera di profondità cosa sta davanti. Bastano per riflessi sul bagnato, ombre di contatto, lampade e aloni, in circa 1 secondo a scena e senza cambiare il disegno. È la parte più apprezzata nella revisione. Le luci si accendono dove il disegno ha una sorgente.
- **Ordine**: ridisegno → toni → bande → luci → personaggi (con una leggera tinta della scena e l'ombra a terra).
- **Tempi su CPU a 2 core, 8 GB**: scena 1120x528 ~4 min, posa 432x688 ~2,5 min, foglio 768x640 ~4 min con due riferimenti. Due modelli insieme esauriscono la memoria.
- **Disegno nitido nel pacchetto ma sgranato in gioco**: la stanza ha una tavolozza un po' diversa da quella con cui il disegno è stato
  registrato e il Layer torna all'originale. Va dichiarato in `roomlight.tsv`; `gfx pack-fill` lo fa per tutti i fotogrammi che aggiunge.
- **La descrizione data al modello è un ordine**: se nomina una cosa che nella scena non c'è, il modello la disegna, e bene. Si scrive
  solo ciò che si vede con certezza o che il gioco nomina (etichette, commento della stanza); nel dubbio parole neutre, "stone shape".
