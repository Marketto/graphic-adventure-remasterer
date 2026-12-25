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
