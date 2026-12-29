# Partita completa automatica

Problema risolto: le prove stanza per stanza (`sweep`, `fuzz`) erano verdi, ma il gioco si bloccava a metà.
I blocchi nascono dallo stato accumulato giocando, che un salto di stanza non ricrea.

## Principio
- **Un percorso, molti ambienti.** Il percorso è un file di testo scritto con i nomi degli script del gioco.
  Un **adattatore** per ambiente (remaster, originale emulato, telefono) traduce i passi in clic e legge lo stato.
- **Solo mosse da giocatore.** Mai stanze, oggetti o variabili messi da fuori.
- **Ogni passo ha una verifica** (stanza, oggetto, variabile). Ci si ferma al primo passo fallito: ciò che segue
  sarebbe giudicato da uno stato sbagliato.
- **La partita intera a velocità vera è la prova.** Ripresa da un capitolo e orologio accelerato servono solo
  mentre si scrive il percorso; `play run` dichiara la ripresa nel risultato.

## Comandi
```
rstool.py play check percorsi/parte1.txt --adapter tools/test/adattatore_remaster.py
rstool.py play run percorsi/parte1.txt percorsi/parte2.txt --adapter tools/test/adattatore_remaster.py --out qa/play/remaster
rstool.py play run percorsi/parte1.txt percorsi/parte2.txt --adapter tools/test/adattatore_originale.py --out qa/play/originale
rstool.py play compare qa/play/originale qa/play/remaster
rstool.py play variants varianti/*.txt --adapter tools/test/adattatore_remaster.py --out qa/play/varianti
```
Il formato del percorso e delle varianti è descritto in testa a `tools/remaster_tools/playthrough.py`; il modello
di adattatore è `references/templates/progetto-privato/tools/test/adattatore_esempio.py`.

## Remaster: il pilota è già nel Layer
Il motore con il Remaster Layer ha un pilota (`engines/remaster/playdriver.h`) che dorme finché non c'è la variabile `REMASTER_PLAY`. Legge i
comandi da un file che cresce, muove **solo il mouse** e risponde sul log. Al motore del gioco si aggiunge una classe `Host` con due
risposte: lo stato (stanza, personaggio, inventario, flag, zone accese, dialogo) e «dove si clicca per…» (`find`, `route`, `findinv`,
`findanswer`, `findchar`, `save`, `load`). L'adattatore è pronto, `remaster_tools/layerplayer.py`: nel repository privato resta una sottoclasse
con menu, codici e finale del gioco.
```
rstool.py play run prove/percorsi/*.txt --adapter prove/giocatore.py --out qa/play/remaster --option scummvm=<eseguibile> \
  --option game=<cartella> --option display=:99 --option rooms=1
rstool.py play coverage qa/play/remaster --places prove/stanze.txt     # stanze in cui nessuna partita è mai entrata
```
- `rooms=1` fotografa ogni stanza la prima volta: è anche il controllo di tutti gli sfondi con personaggi e fumetti veri.
- La pazienza si conta in **letture dell'input**, non in secondi: con il computer carico il gioco rallenta e una prova a tempo fallisce per niente.
- Una partita che si ferma dice il passo, lo stato e l'ultima schermata. Prima di dare la colpa al remaster si rigioca **senza pacchetto** e, se si
  ferma lì, sull'originale emulato: difetto nostro, del motore o del gioco (`24-difetto-o-originale.md`).
- **Giocando storie o parti di fila** escono difetti che una alla volta non mostrano: personaggio rimasto nascosto, contatori mai azzerati, nomi troncati.
- Schermo virtuale spento: il motore resta fermo senza un messaggio. Si controlla prima che risponda.

## L'originale, su qualunque piattaforma
L'emulatore o la VM li indica `rstool.py engine reference --platform <piattaforma>`. L'adattatore cambia solo in
due punti: come si avvia e come si legge lo stato.

| Lettura dello stato | Quando | Note |
|---|---|---|
| memoria dell'emulatore, in **sola lettura** | si conoscono gli indirizzi (simboli, disassemblato, ricerca per differenze) | la più precisa; indirizzi ricavati da uno script, mai scritti a mano senza fonte |
| file scritti dal gioco (salvataggi, log) | il gioco salva spesso | basta per i capitoli, non per ogni passo |
| immagine dello schermo | sempre | riconosce stanza e finestre da zone fisse; prima si toglie la correzione dell'aspetto |
| occhio dell'utente | ultima possibilità | si dichiara nel registro |

- La copia del gioco è temporanea: l'originale può scrivere nei propri file.
- Il pulsante va tenuto premuto qualche centesimo: i giochi d'epoca leggono il mouse una volta per passo e un
  clic istantaneo si perde (`inputs.X11Input` lo fa da solo).
- Se l'emulatore non fa girare il gioco (ROM o sistema mancanti), quella piattaforma resta "non provata".
- `play compare` elenca i passi in cui lo stato differisce. Una differenza non è per forza un difetto: vedi
  `24-difetto-o-originale.md`.

## Varianti: come gioca una persona
Una variante gioca il percorso lineare fino a un punto, poi fa altro. Quelle che hanno trovato difetti:
- stessi passi in **ordine diverso**, o un po' per visita invece che tutti insieme;
- **azione ripetuta** dopo che ha già avuto effetto, o oggetto rimesso a posto e ripreso;
- **clic su un'uscita mentre il personaggio cammina** verso un oggetto;
- minigiochi persi apposta;
- salvataggio e caricamento **a metà scena**, dal menu del gioco, non solo a inizio capitolo.

## Telefono: dito e mouse sono diversi
Con `inputs.AdbInput` gli stessi passi diventano tocchi veri su un telefono o un emulatore Android. Differenze che
il mouse non mostra: il puntatore non passa sopra gli oggetti prima del clic, il tasto destro è una pressione lunga,
il dito copre ciò che tocca. L'app di prova ha identificativo e salvataggi propri, separati da quelli dell'utente.

## Audio e memoria
- **Audio**: il driver `disk` di SDL (`SDL_AUDIODRIVER=disk`) scrive ciò che si sentirebbe; `rstool.py qa audio-level`
  ne misura il volume, anche in una sola banda di frequenze. Si misura almeno a volume zero, medio e massimo: una
  musica muta e un'opzione senza effetto danno entrambe un numero solo.
- **Memoria**: motore compilato con `-fsanitize=leak`, breve sessione con cambi di stanza, uscita regolare, poi
  `rstool.py qa leaks <log>`. Un processo ucciso non stampa il rapporto: nessun rapporto non vuol dire nessuna perdita.
- **Memoria, controllo completo**: valgrind trova anche accessi non validi e valori mai inizializzati.

## Valgrind in breve
1. Motore compilato con i simboli (`-g`, meglio `-O1`) e **senza** `-fsanitize`: i due strumenti non convivono.
2. `valgrind --leak-check=full --track-origins=yes --show-leak-kinds=definite,indirect --errors-for-leak-kinds=definite --log-file=vg.log <motore> <gioco>`
3. Giro tipo: avvio, qualche cambio di stanza, salvataggio, caricamento, uscita **normale** dal menu. È lento (decine di volte): scene brevi, attese lunghe nel driver.
4. `rstool.py qa leaks vg.log`: fallisce per accessi non validi (`invalid`), valori non inizializzati (`uninitialised`), memoria persa (`bytes`) o processo morto (`killed_by`). Senza riepilogo finale dà errore: il giro va rifatto.
5. Se una perdita c'è, si ripete il giro sul motore senza la modifica: dice se è nuova.

- **Senza installarlo**: si estraggono i pacchetti di valgrind e dei simboli di libc in una cartella (`dpkg -x <pacchetto> <cartella>`), poi `VALGRIND_LIB=<cartella>/usr/libexec/valgrind` e l'opzione `--extra-debuginfo-path=<cartella>/usr/lib/debug`.
- **Falsi allarmi visti**, riportati a parte senza far fallire:
  - `mismatched_free` («Mismatched free / delete»), se il programma definisce proprie `new` e `delete`;
  - `possibly_lost`, nelle librerie audio di sistema.

  Si spiegano uno per uno guardando chi ha chiesto la memoria. Non si sopprimono alla cieca: un `delete` al posto di `delete[]` è un difetto vero.
