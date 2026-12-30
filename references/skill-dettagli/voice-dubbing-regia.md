# Regia

Dettaglio della skill `voice-dubbing`.

- **Per battuta, non per personaggio**: il tono si ricava dal testo e dal contesto (scena,
  battuta prima e dopo, interlocutore, situazione, carattere del personaggio dalla scheda); mai
  un tag fisso uguale per tutte le battute di un personaggio, mai copiato dal doppiaggio
  originale (per i personaggi del §2b i toni vengono dai riferimenti dell'opera d'origine,
  descritti senza citare la persona).
- Scheda di contesto e proposta: `rstool.py voice direct voice/copione.tsv --out voice/regia.tsv
  --context 2 --cast voice/cast.json [--rules voice/regole-regia.json]`. Per ogni battuta:
  chiave, personaggio, scena, le N battute prima/dopo con chi parla, interlocutore, durata
  stimata e limite (colonna `limit_s` del copione, se c'è) e un `tag` proposto da euristiche
  semplici (puntini, domande, esclamazioni, parole chiave per lingua nel file di regole) con il
  motivo. È solo un punto di partenza: il voice-director **rivede ogni riga** leggendo il
  contesto, toglie i tag inutili e corregge quelli sbagliati. I tag scritti a mano restano
  (`--retag` per riproporli).
- **Tag sobri, al massimo uno per battuta** (il generatore rifiuta righe con più tag); nessun
  tag se la battuta si recita bene da sola. Per le **voci gravi** (`"register": "deep"` nel
  cast) niente tag che alzano energia o registro (`[excited]`, `[shouting]`...) salvo che il
  contesto lo richieda davvero: lo strumento non li propone e lo scrive nel motivo.
- Generazione: `rstool.py voice generate voice/copione.tsv --cast voice/cast.json --direction
  voice/regia.tsv ...` legge colonne `tag` e `recita` della regia e il modello per personaggio
  dal progetto (`--dry-run` mostra crediti e modelli).
- **Testo recitato ≠ sottotitolo** dove la sintesi sbaglierebbe: sigle ("ONU" → "o enne u", "TV" → "tivù"), simboli ("Rossi & Figli" → "Rossi e Figli"),
  numeri, codici ("007" → "zero zero sette"), ore, numeri romani, unità, nomi stranieri in grafia
fonetica, parole tutte maiuscole (la sintesi le compita); punteggiatura pensata per
  l'intonazione. Il sottotitolo a schermo resta quello corretto.
- Continuità: nelle **scene in sequenza** (sottotitoli di filmati) ogni richiesta passa la battuta
  prima e quella dopo dello stesso personaggio (`previous_text` / `next_text`). **Nei dialoghi no**:
  le battute corte copiavano parole da quelle vicine.
- Gli audio tag si mandano solo ai modelli che li recitano (v3/v4); i precedenti li leggono.
