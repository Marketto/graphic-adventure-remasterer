# Censimento: chi parla

Dettaglio della skill `voice-dubbing`.

Il personaggio **non si deduce mai dal nome della stanza o del file** (le battute di una stanza
chiamata come un personaggio possono essere di una comparsa).
**L'attribuzione dagli script statici è una prima stima**: dove l'attore è un numero riassegnato
da scena a scena o sta in una variabile, la mappa attore → nome per stanza sbaglia in parte
(antagonisti finiti sotto nomi generici). La **conferma** viene dal driver di test, che con il
Layer registra il nome dell'attore nel momento in cui la battuta va a schermo: prima di generare
un capitolo, confronta le due attribuzioni e risolvi le differenze.
1. **Dalla struttura dello script**: file del dialogo e domande → personaggio non giocante;
   risposte, esami degli oggetti → personaggio giocante della stanza (attenzione ai
   travestimenti: alias); commenti di stanza → narratore; un file con due persone → separale
   (es. dal numero del ritratto); stesso personaggio con due nomi → una voce; eccezioni
   verificate a mano in una tabella. Scrivi l'estrattore per il motore (modello:
   un estrattore che legga la struttura dei dialoghi) che produca `voice/script-<lang>.tsv`.
   Trappole viste: un'eccezione manuale vale **solo per la riga indicata** (non per la risposta
   con lo stesso id di domanda); i nomi dei file di dialogo con simboli (`&`) vanno normalizzati
   bene, o un personaggio resta senza voce senza che nessuno se ne accorga; nelle scene animate
   parla chi muove la bocca dopo il comando di testo; il copione si estrae dall'edizione
   dell'utente.
2. **Dall'audio originale**, dove esiste (spesso solo intro/filmati): altezza media e timbro
   (embedding Resemblyzer) di ogni battuta confrontati con i personaggi noti; segnala chi non
   somiglia a nessuno.
3. **Revisione indipendente**: un secondo agente, che non ha preparato il lotto, rilegge
   attribuzioni e indicazioni di regia rispetto alla scena.
4. **Audit prima di ogni lotto**: `rstool.py voice speaker-audit voice/script-<lang>.tsv --cast
   voice/cast.json --voice-dir remaster/voice/<lang> --players A,B,C`. Colonne `shown` (ritratto o
   nome mostrato) e `players` (`*` = zona usabile da chiunque giochi) dall'estrattore. Segnala ritratto
   diverso da chi parla (si corregge con `text/dialogue.tsv`), voce di genere o età incoerente, copie
   mancanti `<chiave>_<personaggio>` per le zone fuori dalle condizioni sul personaggio. Pronuncia di
   nomi e sigle: provino a 2 grafie su una battuta vera. Chi finge un'altra persona la imita con la
   propria voce, in modo palesemente finto (`01e-chi-parla-davvero.md`).
4. All'utente arrivano **solo i casi dubbi**, con l'audio originale da confrontare.
5. Escludi o componi a pezzi (§5b): frasi con valori variabili (`%nome` e simili), messaggi per i tester, testi senza
   lettere. Stessa chiave detta da due personaggi → segnalala.
Scrivi `docs/censimento-voci.md` (personaggi, battute e caratteri per capitolo, varianti dello
stesso personaggio, oggetti parlanti, personaggi in più capitoli → stessa voce).
