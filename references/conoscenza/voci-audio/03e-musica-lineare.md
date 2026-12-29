# Musica lineare: riorchestrazione e ibrido con il CD

Vale per brani suonati per intero o in ciclo (tracce CD, MIDI lineari). Per la musica MIDI dinamica
(il motore salta, ripete, cambia i volumi) vale la strategia "orchestra" (`03b`); la tabella in fondo
dice cosa si riusa.

- **Inventario prima di tutto**: brani citati dagli script (usati davvero, `usage scan`), solo CD, solo MIDI o tutti e due, varianti con lo stesso nome in parti diverse. Il MIDI è spesso un arrangiamento 2-8 volte più lungo del CD.
- **Strade che di solito non convincono**:
  - render General MIDI semplice;
  - filtri sul CD finito (EQ, exciter, riverbero, stereo allargato);
  - campioni senza loop, che lasciano mancare le note lunghe;
  - tappeto aggiunto sotto il CD senza la stessa sala.

  La lezione: si lavora sulle note del MIDI, non sullo stereo finito.
- **Riorchestrazione con campioni veri** (librerie libere, per esempio VSCO-2 CE in CC0, rese con sfizz):
  - strati di dinamica e CC1/CC11;
  - inizio del campione dove l'inviluppo raggiunge ~30% del picco;
  - note legate su una traccia separata;
  - altezze verificate con l'autocorrelazione, perché alcune librerie nominano il Do centrale un'ottava sotto.
- **Ruoli dei canali**:
  - la melodia è il canale che sta più spesso sopra gli altri, poi il più forte e il più denso (non il più acuto in media: quello sceglie i controcanti);
  - un canale di pianoforte si divide per registro;
  - il metro si ricava dalle ripetizioni.
- **Non inventare note**:
  - ogni nota aggiunta è una nota del brano nello stesso istante, al massimo spostata di ottava, e lo spostamento vale per tutta la frase;
  - una riserva raccoglie le note che nessuno strato usa.
- **MIDI senza strumenti assegnati** (nessun program change): le note sono esatte, i timbri li sceglie il remaster. `rstool.py audio midi-arrange <mid> --parts <json> --out <mid>` dà a ogni traccia uno o più strumenti, solo raddoppi e ottave, e conta note mancanti ed estranee (devono essere 0).
- **Ripassata con un modello locale** (ACE-Step 1.5, pesi MIT, `acestep.cpp` su CPU), sopra il rendering a campioni, mai al suo posto:
  - la modalità cover normale ricompone il brano (note riconosciute vicine al caso): scartata;
  - si usa la cover sui latenti dell'audio di partenza (`cover-nofsq`), con lo stesso audio come sorgente e come riferimento;
  - forza 1,0 = quasi solo timbro più brillante; 0,75 approvata su una prova breve, poi **bocciata sui brani: suona ancora MIDI**; 0,5 = si allontana troppo e non piace;
  - il rendering come riferimento del suono è la causa principale: `--mode cover` lo toglie e lascia gli strumenti alla descrizione (`--bpm` e `--key` dalle note). Somiglianza delle armonie misurata su un brano, senza riferimento: forza 1,0 = 0,97; 0,8 = 0,85; 0,6 = 0,54; 0,4 = 0,50; caso = 0,35. Sotto 0,8 il tema si perde;
  - comando: `rstool.py audio restyle <rendering> --engine <ace-synth> --models <pesi> --caption "..." --out <file>`; taglia i brani lunghi in pezzi da 24 s, riporta ogni pezzo a tempo e livello della sorgente e li unisce in dissolvenza;
  - prima 24 s per brano da far approvare (strumenti e forza), poi i brani interi;
  - controllo: `rstool.py audio notes-heard <mid> <rendering a campioni> <versioni...>`; cali fino al 15% per traccia accettati (all'ascolto: -10% approvato, -46% bocciato);
  - costo: ~4 min per 24 s su 2 core (il programma parte con un solo thread: va impostato);
  - il giudizio finale è d'ascolto, a pari LUFS, con un file per versione: su telefono un video unico può non comparire.
- **Se "suona ancora MIDI", il problema è prima del modello**: suoni generici, dinamica piatta, nessun ambiente. Una ripassata fedele li conserva; una libera cambia canzone (giudizi d'ascolto su sei versioni). Strada approvata su un brano (band più ripassata a forza 0,9: "sembra una band vera"): `rstool.py audio band <mid> <json> --sampler <sfizz_render> --out <wav>`:
  - servono entrambi i passi: la band da sola è stata giudicata ancora MIDI, la ripassata sopra un rendering MIDI anche; la ripassata sopra la band è stata approvata;
  - i battiti si seguono con tutte le tracce, non solo col basso: nei tratti rarefatti il basso da solo fa slittare la griglia di mezzo battito; chi suonava può accelerare (misurato un +12%): la seconda passata (`refine`) segue la deriva. Prova: gli accordi cadono sempre sullo stesso battito della misura fino in fondo;
  - note originali suonate da strumenti veri registrati (raccolte SFZ, molte CC0: controllare la licenza di ognuna);
  - il tempo si misura dalle note (tutte le tracce insieme), non dall'intestazione del file, che può essere falsa; poi si riconoscono griglia (dritta o shuffle) e giri;
  - ogni tasto dello strumento viene provato: le raccolte tacciono senza avvisi sui tasti mancanti; le frasi fuori estensione si spostano intere di ottava;
  - i campioni scaricati da git possono arrivare rovinati (attributi che trattano l'audio come testo): le note diventano fruscio. Il comando lo controlla e si ferma; rimedio in `audio_band.damaged`;
  - prima di consegnare, ogni strumento da solo (`--only`): energia sopra 5 kHz e fondo; un "suono sporco" si trova così, non nel missaggio;
  - **prima di suonare il primo brano si scrive la tavolozza di tutti**: uno strumento protagonista diverso per personaggio o luogo. Scelti uno alla volta, finiscono per avere tutti lo stesso solista (bocciato all'ascolto);
  - registrazioni sciolte senza programma SFZ: `audio_band.sfz_from_recordings` lo crea e misura ottava e intonazione, perché i nomi dei file possono essere sbagliati (trovato: tutti un'ottava sotto);
  - strumento raro senza registrazioni libere: un parente stretto più la descrizione al modello, e lo si dice all'utente. Le raccolte con "licenza sconosciuta" non si usano;
  - la batteria aggiunta va dichiarata all'utente; ripassata del modello solo dopo, con la band come sorgente e riferimento (forza 0,9).
- **Strumenti di stile solo come raddoppi**:
  - coro sulle note lunghe dei passaggi densi;
  - tremolo di uno strumento popolare a pizzico sulla melodia;
  - percussioni a inizio frase;
  - sempre una variante "misurata" e una "piena".

  Campioni rari ritagliati da registrazioni di accordi solo se tutte le loro note suonano già nel brano.
- **Equilibrio preso dall'originale**:
  - livello di ogni traccia rispetto alla melodia misurato su un render GM traccia per traccia;
  - variazione nel tempo entro ±6 dB, lisciata;
  - intervalli per ruolo (melodia +3/+6 dB, basso e controcanti −9/−3).

  Il problema che risolve: "sembrano due melodie sovrapposte".
- **Melodia in primo piano**: mediana melodia − accompagnamento ≥ +3 dB. Altrimenti EQ −3 dB a ~2,4 kHz e ducking leggero dell'accompagnamento. Se la soglia non è raggiunta, la verifica fallisce.
- **Ibrido con il CD** (spesso la scelta finale):
  1. CD separato con Demucs (~2× il tempo reale su CPU);
  2. il CD fa da corpo, l'orchestra va sotto a ~−6 dB;
  3. stessa sala a convoluzione (risposte all'impulso libere, crediti CC BY).
- **Allineamento CD ↔ MIDI**:
  - rapporto di tempo contro un render GM: sotto un punteggio minimo l'arrangiamento è diverso e il CD non si usa;
  - ritardo dai picchi del flusso spettrale (±6 s), deciso dal cromagramma;
  - copie del CD in fila se il MIDI è più lungo, cercate attorno alla fine della musica e non della traccia.
  - Errori tipici: segno del ritardo invertito, copia agganciata a una frase ripetuta.
- **Ciclo senza salti**: la coda dopo la fine del giro (sala, rilasci) si somma all'inizio.
- **Brani che sono effetti** (sirene, allarmi): si rifanno come l'effetto vero, seguendo nota e pitch bend.
- **Verifiche per brano**, con numeri:
  - note originali senza corrispondenza: 0;
  - note aggiunte fuori dal brano: 0;
  - nessun buco;
  - note tenute che non si spengono;
  - nessuna saturazione;
  - livello e true peak;
  - somma mono.

  Calcoli a blocchi e in float32, per contenere la memoria.
- **Confronto d'ascolto**:
  - versioni sullo stesso passaggio forte, 15-40 s, allo stesso LUFS, ognuna annunciata da una voce di sintesi ("Versione C");
  - una tabella spiega le versioni a parole;
  - lettere nuove a ogni serie e un diario delle bocciature.
- **"Suoni a caso, stonati" con le note giuste** (difetto segnalato all'ascolto): quasi sempre è il *quando*, non il *quale*.
  - Gli abbellimenti brevissimi (sotto 0,07 s) allungati dallo strumento o spostati sulla griglia da soli diventano note
    estranee: `audio band` li lega alla nota principale.
  - Gli accordi tenuti oltre il cambio del basso stonano: `hold_beats` li chiude sulla battuta.
  - Le frasi veloci agganciate a una griglia larga si accavallano: `slots` e `tighten` si regolano per parte.
  - Prima di cambiare le note si contano questi tre casi nel brano.
- **Lungo silenzio prima della ripetizione** (tracce originali fatte così): è una scelta dell'utente. Per suonare di continuo il
  periodo è un numero intero di battute, quella dopo l'ultima suonata: l'accordo finale sfuma sotto la ripresa. Si misura il
  battito sull'audio finito, non sul MIDI, e si controlla che inizio e ripresa cadano sullo stesso tempo.
  Se il giro è corto, `audio chain` alterna più esecuzioni già approvate dello stesso brano.
- **Lotti** nell'ordine del gioco, raggruppati per carattere. Stima: 0,5-1 h per brano.
- **Interruttore nel motore**: Remastered (brano rimasterizzato → CD → MIDI) / Originale (CD → MIDI), con effetto immediato.
- **Licenze**: ogni campione CC BY va nei crediti del pacchetto.

| Tecnica | Lineare | MIDI dinamica |
|---|---|---|
| inventario, non inventare note, verifica dei timbri, confronto annunciato, licenze, brani-effetto | sì | sì |
| ibrido con il CD, allineamento, rendering in file, equilibrio nel tempo, coda del ciclo | sì | no (il MIDI resta al motore) |
