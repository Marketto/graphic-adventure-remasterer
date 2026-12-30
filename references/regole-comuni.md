# Regole comuni (fonte unica)

Valgono per tutte le skill e gli agenti. Le skill le richiamano con una riga e non le ripetono.

1. **Prima l'uso, poi il lavoro.** Prima di elaborare o generare un media (immagine, sprite, effetto, voce, brano) si verifica che il gioco lo usi: `rstool.py usage scan`, poi `usage gate` sul lotto.
   - Priorità: usato, poi usabile (solo in righe commentate, per la versione extended), poi mai usato (non si fa).
   - Nel preventivo lo stato è indicato voce per voce.
2. **Spese solo con approvazione.** ElevenLabs, fal.ai, Gemini e simili: prima una stima gratuita, poi il preventivo, poi l'ok esplicito dell'utente.
   - Ogni chiamata a pagamento si fa una volta sola: su errore ci si ferma e si spiega, senza ritentare da soli.
   - Ogni spesa si registra con `project spend`.
3. **Motore e contenuto separati.** Nel motore vanno solo meccanismi generici: nessuna eccezione per una stanza, una battuta o un oggetto. Le correzioni stanno nei file della patch. I file originali non si toccano.
4. **Stile da preservare.** Alfabeti finti, accenti e parlate dei personaggi, gag nei testi e refusi voluti non si correggono.
5. **Scelte dell'utente su una pagina.** Tra più varianti l'utente sceglie dal report (regola 17; se non si può pubblicare, da una pagina locale: `rstool.py review choose`, o la galleria specifica dell'area come `review gallery` per il 16:9): variante, "altro" o nota per ogni voce, poi incolla in chat il messaggio pronto.
   - Si propone senza sostituire: l'originale o la versione di prima restano tra le scelte.
6. **Chi parla davvero.** Ritratto mostrato, personaggi giocabili, genere ed età della voce: `voice speaker-audit` prima di ogni lotto.
7. **Repository.**
   - Rami e PR verso `main`, mai commit diretti.
   - Prima del commit: `git status` per i file cancellati non voluti (gli hook di `project hooks` bloccano le cancellazioni grandi).
   - La roadmap con emoji (`project roadmap`) si aggiorna nella stessa PR.
   - A "come va?" si risponde con una tabella: voce, stato, avanzamento, tempo stimato.
8. **Dati del gioco privati.** Originali e derivati (sprite, testi, voci, script) solo nel repository privato del gioco. Mai su pagine pubbliche, artifact pubblici, gist o release pubbliche, né su depositi di modelli (Hugging Face), nemmeno privati: lì si scrive solo dopo aver spiegato che cosa e con l'ok esplicito.
9. **L'utente può essere al telefono.** Messaggi brevi, pagine leggere che si aprono su mobile, una domanda alla volta.
10. **Agenti.** Un agente per area indipendente, ciascuno con un budget di token (sotto i 200k). Chi coordina integra, documenta e chiude. Gli agenti non committano da soli.
   - **A tappe.** Ogni turno rilegge tutto il contesto, quindi un agente lungo costa molto più di due corti. A circa 120 turni o al budget di token scrive un file di consegne (`references/templates/consegne.md`) e chiude; il lavoro riparte con un agente nuovo che ha quel file come istruzioni.
   - Si riusa un agente che ha già il contesto giusto; non se ne avvia uno per poche chiamate.
11. **Nel dubbio, si prova l'originale.** Prima di correggere un comportamento strano si controlla cosa fa il gioco originale, sull'emulatore o la VM della sua piattaforma.
   - Il difetto c'è solo nel nostro motore: si corregge.
   - C'è anche nell'originale: è una **miglioria**. Si dichiara come tale, sta dietro un'opzione quando cambia il gioco, e non si presenta mai come correzione di fedeltà.
   - L'originale non si può provare: si scrive "letto negli script" o "non verificato", mai "uguale all'originale".
   - Dettagli: `references/conoscenza/motore/24-difetto-o-originale.md`.
12. **Provato = scritto nel registro.** Un esito vale solo se è in `qa/proofs.tsv` (`rstool.py qa record`), con caso, versione del gioco, esito prima e dopo. Cosa è provato e dove si legge da `rstool.py qa coverage`, mai a memoria. Ciò che manca si dichiara non provato.
13. **Niente numeri magici.** Nel motore ogni valore ha un nome e, accanto, la fonte (misura, script, documentazione). `rstool.py qa magic-numbers <patch>` trova quelli nuovi. Un valore scelto a occhio si dichiara così.
14. **Chi crea, pulisce.** Build di prova, worktree, cloni e registrazioni si tolgono a fine lavoro da chi li ha creati, dopo aver controllato che non contengano modifiche. Restano solo le cartelle di lavoro durature, elencate nel `CLAUDE.md` del repository privato. Non si cancella mai ciò che ha creato qualcun altro senza chiedere.
15. **Generico prima di tutto, e subito nella suite.** Davanti a un problema di un gioco si cerca la soluzione valida per qualsiasi gioco: meccanismo o comando con i dati in un file, non uno script su misura.
   - Il miglioramento si porta nella suite nello stesso lavoro, senza aspettare che l'utente lo chieda: codice, test, skill, nota.
   - Se una soluzione resta specifica, si scrive perché.
   - Un gioco di prova si affronta con la suite com'è; dove non basta si completa la suite, non si prende una scorciatoia da un altro progetto.
16. **Che cos'è un oggetto lo dice il gioco.** Prima di ridisegnare un oggetto o un quadro poco leggibile si cercano nome,
    zona e descrizione nei testi originali: se il gioco lo nomina, vale quello, anche contro una scelta fatta a occhio.
17. **Un report solo, e l'utente segnala solo ciò che non va.** Con le prove nasce il report del progetto (skill
    `remaster-report`); ogni avanzamento ne cambia i dati, non la pagina. Ciò che è solo ingrandito si chiama "ingrandito".
    **Ogni giudizio si chiede lì**, in qualunque fase e anche per un prototipo solo: scelte da toccare (`report ask`), cursore con l'originale, note. Mai una
    domanda in chat con immagini o video sciolti. Se il report non c'è ancora, si crea in quel momento.
18. **I colori di un disegno sono quelli della stanza in cui si vede.** Se uno stesso disegno compare in più stanze, si usa la
    tavolozza di quella normale, non di una schermata speciale citata per prima, e si guarda un foglio di tutti i disegni.
19. **Prima si guarda l'originale, poi si disegna, poi si riconfronta.** Mani, occhi, bocca, oggetti tenuti, scritte: si annotano prima e si
    controllano dopo, con l'originale accanto. Un difetto segnalato dall'utente diventa un controllo automatico e si ripassa **tutto** il già fatto.
20. **La proporzione dei pixel si decide prima di disegnare** (`widescreen aspect-auto --record`), vale uguale nel motore, nei disegni HD e in ogni immagine mostrata all'utente, e si verifica su una
    schermata vera del gioco (`widescreen aspect-verify`). Il motore corregge anche l'HD: si disegna nello spazio corretto (`to-display`, `to-pack`).
21. **Una volta sola.** Quasi tutto il lavoro rifatto nasce da una decisione presa dopo aver cominciato. Prima di un lotto: `rstool.py work ready draw|widen|animate|voice` (si ferma se
    qualcosa è aperto). Poi 2-3 casi **diversi**, visti nel gioco e approvati, e solo dopo il lotto. Quando cambia una decisione si misura che cosa va davvero rifatto
    (`widescreen status`), non si rifà tutto. A fine lotto `rstool.py work sync`: ciò che è fatto è arrivato nel pacchetto e nel repository?
22. **Pochi token.** `rstool.py --brief …` (risposta corta, quella intera in un file); un foglio solo con `review sheet` invece di tante immagini; delle guide si legge la sezione che serve;
    le attese lunghe in un comando solo. Metodo e misure: `references/conoscenza/motore/28-lavoro-una-volta-sola.md`.
23. **Una domanda per volta, con le risposte da selezionare.** Mai due domande nello stesso messaggio né elenchi a cui rispondere scrivendo: da 2 a 4
    risposte brevi, il consiglio per primo, "Altro" sempre possibile. I risultati da giudicare si guardano nel report, poi arriva la domanda.
24. **Un progetto che esiste già ha regole sue, spesso più vecchie.** Prima di lavorarci: `rstool.py start <repository>`. Dice se la suite è indietro e quali righe di `CLAUDE.md`, skill e agenti del
    progetto la contraddicono. Nelle aree scelte vale il metodo della suite; le regole vecchie si mostrano all'utente in una volta sola e si correggono **alla fonte**, se no la sessione dopo le rilegge.
    I gusti dell'utente (stile, colori, gag, spese) restano suoi: si aggiorna il metodo, non la preferenza. Finché il contrasto è aperto `work ready` si ferma.
25. **Gli errori già risolti non si rifanno.** `references/errori-gia-risolti.md` si legge prima di ogni lavoro grafico e si passa, per intero, nelle istruzioni di ogni subagente che disegna.
