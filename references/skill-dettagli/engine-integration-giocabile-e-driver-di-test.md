# Giocabile dall'inizio alla fine

Dettaglio della skill `engine-integration`.

- Scrivi o porta un driver di test nel motore (attivo solo con una variabile
  d'ambiente): `wait`, `move`, `click`, `rclick`, `key`, `shot`, `loc <stanza> [parte]`,
  `ingame` (clicca finché il gioco torna interattivo: dialoghi, commenti), `poke [doors]`
  (clicca tutte le zone visibili), `zones` (elenca zone e animazioni nel log), `save`/`load`,
  `time`, `quit`. Gestore d'errore che esce invece di aprire il debugger.
- Script sotto Xvfb: `at.sh` (esegue, riassume warning/errori),
  `atgdb.sh` (backtrace sui crash), `sweep.sh <parte>` (visita tutte le stanze),
  `fuzz.sh <parte>` (stanze + tutte le zone; serve anche al dump degli sprite).
- Ogni modifica si prova **in due configurazioni**: originale e remaster (`test.ini`,
  `test_hd.ini`); per il rendering screenshot di almeno una stanza per parte.
- Comandi utili in più (vedi `references/conoscenza/motore/14-driver-di-test-automatico-e.md`): `rtap` (pressione e rilascio nello stesso
  frame, come un tocco), `state`/`flags`/`item` (leggere e impostare lo stato), `scene` (ordine di
  disegno), `gui` (pilotare i menu di ScummVM), `framelog` (con riga `TICK` e contatore `lowres=`),
  `verifyscroll`, `dumpall` (salva tutti gli sprite dichiarati dalla stanza: elenco di ciò che manca
  in HD), `menucount` (menu che si riaprono due volte), `jitter` (mouse tra due fotogrammi),
  `flagparti`. Trappola: `warpMouse` cancella gli eventi del mouse in coda, quindi muovi il
  puntatore solo col primo evento.
- Casi con **atteso numerico** quando si può (`differing=0`, millisecondi `hd=` prima e dopo,
  righe di log attese); un limite del driver (stanza non raggiungibile) si dichiara come tale, non
  come bug.
- Per ogni bug corretto un caso di regressione (file di comandi + atteso nel log o screenshot).
- Scrivi `qa/walkthrough.txt` (soluzione completa in comandi) — ricavala da soluzioni
  pubbliche e verificala passo passo.
- Correggi i crash e gli opcode mancanti; dove serve ricostruisci dal disassemblato
  dell'eseguibile dell'utente (annota l'indirizzo della routine nel commento). Rendi la ricerca
  dei file insensibile alle maiuscole. Togli l'avviso "gioco in test" del launcher solo nel fork.
- **Semantica dei suoni**: verifica quando gli script proseguono dopo un suono (in molti motori i
  comandi legati a una zona sonora partono a fine suono). È ciò che permette alle voci nuove di dettare i
  tempi delle scene.
