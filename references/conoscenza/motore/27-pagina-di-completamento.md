# Pagina di completamento

Risponde a "quanto manca perché il gioco sia completo nel motore?" con un numero di cui si vede l'origine.

- `rstool.py qa progress <dati.json> --out pagina.html` stampa la tabella per la chat e scrive la pagina: un file solo, senza script né risorse esterne. Con `--repo proprietario/nome` legge lo stato vero delle PR e avvisa se i dati sono rimasti indietro.
- I dati stanno nel repository privato del gioco. Formato: `references/progress.example.json` (gioco inventato).

## Il calcolo
- Ogni **voce** è una funzione che il giocatore nota (stanze, dialoghi, salvataggi...), con un **peso**: 3 indispensabile, 2 importante, 1 utile, 0.5 dettaglio.
- Per ogni versione le **quote** sommano a 100: `before` (c'era già), il numero di una PR, `doing`, `missing`. Una PR aperta conta come "in attesa"; una chiusa senza unirla torna "in corso". Con `-` la voce non esiste in quella versione e non pesa.
- Il totale è la media semplice delle versioni.
- "Fatto" comprende anche ciò che è in attesa o in corso: le fasi si riportano sempre accanto al numero.

## Il codice del motore, per autore
Facoltativo: risponde a "chi ha scritto il motore?" nella stessa tabella e nella stessa pagina.

1. Nei dati si aggiunge `code`: `stats` (file dei numeri, accanto ai dati), `aliases` (firme diverse della stessa persona → un nome solo), `authors` (persone da mostrare, nell'ordine voluto, con il riassunto a mano di funzioni `features` e correzioni `fixes`). Senza `authors` compaiono le dieci con più righe; le altre sono sommate.
2. `rstool.py qa authors <clone> --dir engines/<nome> --tip <ramo> --waiting <N> --pr <numero> --data <dati.json>` calcola i numeri. Serve la storia completa. `N` è il numero di commit della PR ancora da unire: `gh pr view <numero> --json commits -q '.commits|length'`. Se la PR contiene merge, prima va resa lineare: si torna indietro di `N` commit dalla punta.
3. Poi `qa progress` come sempre. Con `--repo` avvisa se la PR è cambiata dopo il calcolo.

Le misure sono due: codice già unito e codice con la PR. Senza commit in attesa coincidono e la colonna è una sola.

### Come si leggono i numeri
- **Una riga è di chi l'ha toccata per ultimo** (`git blame -w -M -C`: spazi, spostamenti e copie non contano). Chi ha scritto la prima versione può avere poche righe.
- **Un riordino gonfia** le righe di chi lo fa e toglie quelle degli altri, senza funzioni nuove.
- **Modifiche inserite per conto d'altri**: se il commit porta la firma di chi l'ha inserito, il merito va scritto nel riassunto a mano.
- **Periodi diversi**: i commit contano dal primo giorno, le righe sono solo quelle presenti oggi. Non si dividono tra loro.
- I commit «solo sul motore» toccano solo la sua cartella; quelli «generali» sono adattamenti a tutto il progetto che passano anche di lì.
- Funzioni, correzioni e riordino sono dedotti dalle parole del titolo: indicativi. Il conteggio vero è il riassunto a mano.

### Rispetto delle persone
- Il rapporto resta **privato**, con i suoi dati: contiene nomi veri. Si pubblica solo se l'utente lo decide.
- Niente classifiche di merito: righe e commit non misurano né il valore né la fatica. Il riassunto dice cosa ha fatto ognuno, non chi vale di più.

## Regole
- È una **stima**: si dice il margine, e ogni voce ha una `source` (commit, prova, riga di codice).
- Una quota sale solo per un lavoro fatto e provato (`rstool.py qa coverage`), non perché il codice è scritto.
- Trovare un difetto nuovo può far **scendere** il numero: si aggiunge la quota `missing` e lo si dice.
- I disegni sono dati (una lettera = un pixel) e si fanno **nuovi**, sul tema del gioco: mai ricalcati dalla sua grafica.
- Prima di pubblicarla o mandarla, guardarla a larghezza di telefono e di computer.
