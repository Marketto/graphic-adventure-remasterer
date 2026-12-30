---
name: remaster-report
description: Report interattivo del remaster nello stile del gioco: una pagina per personaggi, ambientazioni, oggetti, musiche, doppiaggio, avvio e motore, creata con le prove e poi aggiornata cambiando solo i dati. L'utente segnala solo ciò che non va. Usala per mostrare le prove, a ogni avanzamento da mostrare e quando l'utente chiede a che punto siamo o vuole rivedere tutto insieme.
---

# Report del remaster

Regole trasversali: `${CLAUDE_PLUGIN_ROOT}/references/regole-comuni.md`.

Una sola pagina per tutto il progetto, sempre allo stesso indirizzo. La pagina è fissa, i dati cambiano. Serve a due cose:
far vedere a che punto è ogni parte e raccogliere le correzioni con il minimo sforzo dell'utente.

## Quando nasce
Con le **prove** (Fase 1c dell'orchestratore): è lì che l'utente vede i primi risultati e li giudica. Dopo il piano approvato la stessa pagina
riceve i conteggi di tutto il lavoro. Le sezioni seguono ciò che l'utente ha tenuto in
`remaster.json`; tutto parte "da fare", così si vede subito l'intero lavoro.
```
rstool.py report init --title "<titolo del gioco>" --screens <menu1.png> <menu2.png> --theme report/tema.json
rstool.py report set ambientazioni --goal "<che cosa si farà, in una frase>" --count todo=<n>
```
**Stile.** I colori li propone `--screens` dalle schermate dei menu del gioco. Guarda il risultato e correggilo in `tema.json`:
- `ground` è il fondo, `board` il riquadro delle sezioni, `paper` e `ink` le schede e il testo, `accent` e `second` i dettagli.
  Il comando rifiuta i contrasti illeggibili.
- `display` e `body` sono due caratteri di Google Fonts: scegli quello dei titoli guardando le scritte del gioco.
- `frame` è `line` o `beads` (bordo a perline). `glyphs: true` mette sulle schede un carattere giapponese: solo se il gioco è
  ambientato lì. Un altro motivo (rivetti, pergamena) si aggiunge al modello come nuovo valore di `frame`.

## Come si aggiorna
1. Uno script nel repository del gioco trasforma i file in voci `[{id, name, group, state, note, before, after, audio, n}]`.
   - Una voce è una cosa che l'utente riconosce (una camminata, un ritratto, una stanza), non un fotogramma: i fotogrammi si
     contano con `n` e se ne mostrano fino a quattro affiancati.
   - `made`: che cosa è stato fatto a quell'immagine o a quel suono, in parole ("Ridisegnato", "Ingrandito ×3", "Allargata in 16:9"). La pagina lo scrive su
     ogni voce e lo conta per sezione. Solo ciò che è vero per **quella** versione: un'immagine nuova riparte senza.
   - `before` sempre, se esiste un originale: sulla scheda compare il cursore Originale ↔ Nuovo.
   - I nomi sono nella lingua dell'utente e dicono che cosa si vede. Mai nomi di file.
     Prima si leggono le etichette che il gioco dà a quell'oggetto, poi si guarda il disegno: a occhio si sbaglia.
   - `id` non cambia mai: è l'aggancio delle segnalazioni.
2. `rstool.py report items <sezione> <voci.json>` aggiunge e aggiorna. Se l'immagine o il suono cambia, la voce prende una nuova
   revisione, torna "da guardare" e la vecchia segnalazione risulta risposta. Se non cambia, il giudizio resta.
   Una voce che non serve più si toglie con `rstool.py report remove <sezione> <id>`.
3. `rstool.py report build` prepara la cartella e dice in `publish` e `remove` quali file sono cambiati: si pubblicano **solo
   quelli**, sullo stesso artifact privato, con la funzione database attiva. Poi `rstool.py report published`.

## Menu
La prima schermata è il **riepilogo**: per ogni voce avanzamento, quanti finiti e totale. Il menu apre Scenari, Personaggi, Oggetti, Interfaccia (menu, inventario, fumetti, sottotitoli, etichette, puntatore), Musiche,
Effetti sonori, Avvio e caricamento, Doppiaggio, Motore. Una sezione aggiunta diventa una voce da sola. Un report già creato si adegua con `report add-section <id>` e `report move <da> <a> --group <gruppo>` (o `--ids`): i giudizi restano.
Una sezione vuota si legge "Da decidere": spiega nel `--note` che cosa serve per partire.

`rstool.py report aspect <valore>`: le immagini si mostrano con la proporzione dei pixel del motore. Le schermate, già corrette, hanno `"square": true`.

## Stati
| Stato | Quando |
|---|---|
| `todo` | non c'è ancora niente |
| `doing` | c'è qualcosa di provvisorio che verrà sostituito |
| `enlarged` | è l'originale ingrandito con cura, non ridisegnato: si dichiara sempre |
| `ready` | finito, aspetta l'occhio dell'utente |
| `approved` | approvato dall'utente, mai da te |
| `fix` | segnalato, con la richiesta scritta accanto |

**Passaggi obbligatori.** `report set <sezione> --steps "Ridisegno" "16:9" "Colori" "Luci" "Nel gioco"` fissa la ricetta; ogni voce porta in `done` quelli fatti.
Un'immagine nuova riparte da zero: i passaggi si dichiarano di nuovo. Se ne manca uno la voce resta `doing`, la pagina scrive quale, e la chiusura della revisione non la approva. Si fissano prima di mostrare la prima
voce. Aggiunti dopo, riaprono anche le voci approvate: va detto all'utente.

Per i personaggi: `--steps "Ridisegno" "Viste coerenti" "Posa fedele" "Colori e luce" "Nel gioco"`; "Posa fedele" si dichiara solo con `gfx pose-card audit` in ordine.

## Segnalazioni
Sotto **ogni** immagine c'è una nota sempre aperta, che si salva da sola: da sola è un commento (`comments` di `report notes`: si legge e si risponde, quella voce non si approva in silenzio). L'utente tocca "Non va" per chiedere una correzione e, se vuole, sceglie il motivo. "Ho finito la revisione" approva il resto (`ready` e
`enlarged`), ma solo ciò che la pagina ha mostrato, in quella revisione: `still_to_look_at` elenca le voci che aspettano ancora.
Ciò che è `todo` o `doing` non si approva mai così. Leggi la raccolta `notes` del database e salvala come `[{id, data}]`:
```
rstool.py report notes <note.json>
```
Restituisce che cosa correggere. Se una segnalazione dipende da una causa comune, correggi la causa in tutte le voci.
Se il database non è disponibile, l'utente usa "Copia le segnalazioni" e incolla il testo nella chat.

## Prima di pubblicare
- Guarda un foglio con tutte le immagini nuove: colori di un'altra stanza, bordi, pezzi del disegno accanto. L'utente non deve
  trovare difetti che si vedono a colpo d'occhio.
- Apri la pagina a 390 punti di larghezza e prova un confronto e una segnalazione.
- I materiali sono del gioco: la pagina resta privata.
- In chat: `rstool.py report table`, più ciò che è cambiato e ciò che non è stato provato.
