# Bande 16:9: generazione
**Regola.** Prima il modello locale che continua la scena (qui sotto); LaMa a 1x, quilting e ricette (`04b-bande-16-9-controlli-e-ricette.md`)
per bande strette, rette da prolungare o macchine senza quel modello. L'outpainting a pagamento (fal.ai) **non si propone**: si usa se
l'utente lo chiede, con preventivo e approvazione per ogni lotto.

## Modello locale che continua la scena (prima scelta, gratis)
Un modello che modifica immagini seguendo istruzioni (FLUX.2 klein 4B, Apache-2.0) riceve la scena al suo posto su una pagina larga, con il
resto in grigio (`widescreen canvas`), e la dipinge fino ai bordi. `widescreen merge` tiene al centro il disegno approvato e prende dal modello solo la
parte nuova, con spostamento e colori corretti sulla zona che le due immagini hanno in comune. Su CPU a 2 core: ~4 minuti a 1088x512. Provato finora su 8 stanze di un gioco (strade, interni, un parco, riquadri su nero).
- **Stanze a riquadro su nero** (`--vignette`): si dipinge anche sopra e sotto; soffitti, pareti e pavimenti seguono la prospettiva.
- **Descrizione**: che cosa c'è fuori dal bordo, lato per lato, con le parole di ciò che si vede già ("la stessa parete liscia"). Se manca, il modello
  inventa un altro materiale; se è troppo lunga ridisegna anche il centro (`try_again`, con il motivo in `why`): in quel caso si dice meno. `same_scene` confronta i contorni: 0,64-0,95 nelle prime sette stanze, circa 0 con un'altra scena. Vale la regola di sempre: ciò che si nomina compare.
- **Luogo ed epoca** degli edifici che continuano la strada vanno detti ("palazzi moderni di una città giapponese, cemento e vetro"): senza, il modello
  aggiunge case generiche di un altro paese, ben disegnate e fuori posto.
- **Da guardare**: scritte nuove senza senso, porte e persone inventate, pareti laterali che chiudono una sala larga. Si rifà con una frase più precisa.
- LaMa, quilting e ricette restano per bande strette e rette da prolungare; i servizi a pagamento solo se l'utente li chiede.

**Proporzione dei pixel.** Gli esempi qui usano pixel quadrati (es. 640x400: 36 px per lato)
perché quell'arte non era pensata per pixel allungati. La correzione dell'aspetto si fa solo
se il gioco era concepito per un monitor che li allungava: si decide da data di uscita,
piattaforma di destinazione, monitor dell'epoca e origine dell'arte (disegnata su quel monitor o
digitalizzata a pixel quadrati), e si verifica guardando oggetti tondi affiancati.

## Edifici tagliati dal bordo: prima il centro, poi la metà mancante
Richiesta dell'utente, 30/12/2026, dopo una piazza in cui il modello aveva allungato due palazzi fino al bordo inventando finestre e vetri: «prima identificare il centro di ogni edificio
che va completato, poi completarlo in modo speculare». Un edificio tagliato quasi sempre mostra già il suo centro: quindi si sa anche dove **finisce**.
1. **Elenco**: gli edifici tagliati, uno per uno. Ognuno ha il suo asse; mai un asse solo per tutta la scena.
2. **Asse**: `widescreen axis <scena> --box …` sulla parte con porta, insegna, tettoia o finestre. Ciò che si ripete (finestre, schermi in fila) dà più candidati alla stessa distanza: vince quello che
   coincide con la porta o con il centro della tettoia. Punteggio sotto 0,3: si controlla a occhio.
3. **Fine dell'edificio**: il contorno visibile ribaltato sull'asse. Il lato più vicino a chi guarda si allarga (`scale` 1,05-1,15). Oltre la fine: cielo e terra, non altri palazzi.
4. **Bozza**: `widescreen mirror <scena> --side N --spec simmetria.json --size LxA` (`references/simmetria.example.json`). Ribalta i pixel veri; `once` toglie ciò che è unico (insegne, cassette, persone).
   Reticoli e cornici che al bordo non combaciano si tracciano con `line`: devono partire dai punti in cui la linea vera esce dal quadro. In prospettiva una cornice prosegue con la **sua** pendenza e finisce alla
   larghezza simmetrica: si ribalta la larghezza, non la fuga.
5. **Gemelli**: se la facciata intera è simmetrica (due torri, due ali), dall'altro lato va la copia dell'ala che si vede (`axis`, `at`, `scale`), non una inventata.
6. **Si guarda la bozza**, poi il modello la rifinisce tutta insieme, con la scena al centro; `widescreen merge` e `joints` come sempre. La descrizione dice che l'edificio finisce.
Non vale per pareti di stanze e strade in fuga: lì `vanish` e `wall`. Oggetti tagliati dal bordo (un monitor, un tavolino) seguono la stessa idea: prima che cos'è e com'è fatto, poi la forma completa disegnata in
geometria nella bozza; lasciati al modello diventano un oggetto diverso.

## Elementi che si ripetono: contare, misurare, continuare
Due bocciature nella stessa revisione: una pensilina con i faretti solo nella parte vecchia, e una vetrata a rombi con le aste spezzate nella parte nuova.
1. **Elenco di ciò che si ripete** vicino a ogni bordo: lampade, aste, scaffali, piastrelle, merli, finestre. Si guarda anche **l'ultima colonna di pixel**: un fascio di luce o mezzo oggetto tagliato dice dove comincia il prossimo.
2. **Passo e grandezza** dagli elementi già disegnati: in prospettiva crescono (o calano) dello stesso rapporto, tra un elemento e l'altro e tra le loro distanze. Con due elementi e un bordo il rapporto è già noto.
3. **Reticoli**: si segnano gli incroci veri, si continua ogni asta come curva che passa per i suoi incroci, e solo dopo si colorano le caselle rispettando l'alternanza. Mai aste tracciate a occhio una per una.
4. **Luce compresa**: ogni lampada aggiunta ha fascio, alone e riflesso come le altre; il fianco nuovo di un edificio è in ombra se la luce viene dall'altra parte; l'ombra a terra continua.
5. **La guida si corregge, non il seme.** Il modello rifinisce fedelmente anche gli errori: un'asta spezzata nella bozza resta spezzata in tutti i tentativi.
6. **Giunta** lungo una linea del disegno (un'asta, uno spigolo), mai in mezzo a una superficie liscia. Se l'allineamento automatico tra risposta e originale ha una correlazione sotto 0,7 non si applica: sfoca.

**Stessa scena in più capitoli**: prima di disegnare si confrontano gli originali pixel per pixel. Se sono uguali il disegno è uno solo e va in tutti; correggerne uno solo li fa divergere.

## LaMa direttamente sull'HD (scartato)
Lavorando sull'HD, LaMa (big-lama TorchScript, ~200 MB) produce bande molto sfocate.

## LaMa a 1x più upscaler
Problema risolto: LaMa sbaglia meno la composizione se lavora alla risoluzione nativa. LaMa ricostruisce la banda (e px per lato) a 1x. L'upscaler porta poi a 3x la striscia con 24 px di contesto dell'originale, sfumata su 24 px verso il centro HD. Il centro non viene mai toccato.

## Image quilting guidato da LaMa
Problema: LaMa indovina la disposizione (dove vanno cielo, muro, prato) ma dipinge liscio, con un effetto da "schizzo" su un fondale dipinto a mano.
Soluzione (Efros & Freeman 2001, nella variante "texture transfer"): la banda si ricompone a tessere di 12 px con 4 px di sovrapposizione, a partire dal bordo verso l'esterno. Per ogni tessera si sceglie la patch dello stesso sfondo che:
- continua bene ciò che c'è già;
- ha i colori che LaMa ha messo in quel punto;
- viene da un'altezza simile nell'immagine;
- è stata usata poche volte.

Le tessere si uniscono lungo il taglio di minima differenza. Ogni pixel della banda è quindi un pixel dipinto dall'artista. Dove nessuna patch combacia (un oggetto tagliato dal bordo) resta il colore di LaMa.

## Gemini (outpainting con prompt)
Il centro HD viene messo su una tela 16:9 con bande grigie piatte, e il prompt chiede di dipingere solo le aree grigie nello stesso stile, senza persone, testi o loghi. Dalla risposta si tiene solo la banda:
- **Allineamento:** si cerca scala e spostamento del centro restituito, con scala da 0,97 a 1,03 e ±6 px su una copia ridotta a 1/4, perché il modello sposta o ridimensiona leggermente l'immagine.
- **Raccordo dei colori:** per ogni riga si calcola lo scarto di colore su 18 px dentro l'originale, lo si smussa in verticale (finestra di 61 righe) e lo si fa svanire allontanandosi dalla cucitura.
- **Sfumatura** su 24 px.

Costo: circa 0,134 $ a immagine a 2K. Rimasto come alternativa più costosa.

## fal.ai: FLUX.1 Fill pro (scelto), Kontext pro, Qwen Image Edit
- **Confronto su 9 sfondi x 3 modelli, circa 1,2 $.**
  - **Fill pro:** è vero outpainting con maschera (il centro non viene toccato) e allinea bene, con scarto 1-10.
  - **Kontext pro e Qwen:** sono modifiche guidate dell'intera immagine, cambiano l'inquadratura (scarto fino a 100) e lasciano bande scure o sfocate. Scartati.
- **Prezzi indicativi:** Fill pro ~0,05 $, Kontext pro ~0,04 $, Qwen 0,03-0,045 $ a immagine.
- **Riduzione dei costi:** la tela si manda a metà della risoluzione HD, cioè 1,5x l'originale, che basta per bande strette (qualche decina di pixel a 1x). Con `sync_mode` le immagini non restano nello storico del servizio.
- **Passata completa: circa 100 stanze, meno di 200 immagini, meno di 10 $.** Circa due terzi delle stanze sono state accettate con le bande Fill, le altre sono tornate al ripiego, soprattutto stanze buie e a scorrimento.
- **Prompt:** descrive un fondale dipinto, finito e a colori, chiedendo di continuare pareti, pavimenti, cieli e oggetti tagliati dal bordo. Include esplicitamente "not a sketch, not line art, no white paper, no people, no text, no signature, no logos". Se i bordi sono scuri si aggiunge una frase "scena buia", perché in quei casi il modello disegnava schizzi bianchi su carta.

## Bande larghe (telefoni, 20:9)
- **Una chiamata per lato**, con mezzo disegno di contesto: su una tela quasi vuota il modello ricopia la scena
  accanto a sé stessa. Lati della tela multipli di 32 e sotto un megapixel, altrimenti il servizio arrotonda e
  sposta il disegno. `fal-estimate` e `extend --fal` lo fanno da soli; il budget conta le **immagini**, non le scene.
- Il prompt descrive ciò che si vuole vedere. Un elenco di divieti funziona male: il modello può prendere le parole
  per richieste.
- **Si riparte sempre dal confine del disegno originale**, mai da una banda 16:9 già inventata: gli errori si sommano.
- **Si continua ciò che c'è**: niente edifici, figure o porte nuove. Pareti, binari, cornici e pavimenti si prolungano
  con le ricette (`rows`, `shift`, `vanish`), non con il modello.

## Scene tagliate in una forma su nero, e scene fatte di pezzi
- Una scena disegnata dentro un trapezio o un riquadro su nero si dipinge per intero, non solo nelle bande: persone e veicoli attraversavano già il nero.
- Prima si guarda come il gioco la **compone**. In un parco il fondale aveva solo alberi e cielo: siepi, sentiero e prato erano oggetti. Allargando il fondale da solo, il modello ha inventato un piazzale in
  prospettiva sotto gli alberi. Composta la scena e continuata per righe con `widescreen repeat`, venti stanze sono andate a posto con tre fondali, in secondi.
- Il passo si misura (`repeat` senza `period`): pali, rocce e guardrail ogni 204 pixel, mezzeria ogni 145. Fasce con passi diversi si danno separate.
- Le punte finali degli oggetti si sfumano nell'alpha dello sprite HD; il fondale sotto ha già la continuazione.
- L'acqua e le insegne animate ruotando i colori della tavolozza si muovono sul disegno HD (il Layer applica a ogni punto la variazione del suo colore); nelle bande serve la mappa `<scena>.wide.turn` (`widescreen turn`), altrimenti restano ferme e si vede lo stacco. Le voci che ruotano si leggono dai dati del gioco; la mappa si guarda sempre colorata sopra la scena: il colore dell'acqua può stare anche in cielo o su un muro, e allora si indica la zona.
- L'elenco delle scene che restano 4:3 si controlla con i nomi del gioco: una stanza «di prova» era una stanza vera della storia, e se n'è accorto solo il foglio di tutte le stanze visitate.
- Nel motore: il nero non dice niente di una dissolvenza (resta nero), quindi quelle zone seguono ciò che fa il resto della scena.
- **Una striscia stretta su nero** (un vicolo largo metà schermo): il modello ha incollato due strade ai lati, e in miniatura era passata. L'ha vista l'utente. `widescreen joints` cerca la giunzione dove il disegno
  finisce davvero, non al bordo dello schermo, e confronta il salto con quello che c'è intorno; sopra 2 si ingrandisce. Una giunzione su un pilastro può dare un falso allarme: decide l'occhio.
- **Pareti**: le assi e i mattoni dicono il punto di fuga e il passo; con quelli la parete si disegna fino al bordo e combacia riga per riga. La parete più vicina a chi guarda va un po' più scura.
