# Pagina di completamento

Risponde a "quanto manca perché il gioco sia completo nel motore?" con un numero di cui si vede l'origine.

- `rstool.py qa progress <dati.json> --out pagina.html` stampa la tabella per la chat e scrive la pagina: un file solo, senza script né risorse esterne. Con `--repo proprietario/nome` legge lo stato vero delle PR e avvisa se i dati sono rimasti indietro.
- I dati stanno nel repository privato del gioco. Formato: `references/progress.example.json` (gioco inventato).

## Il calcolo
- Ogni **voce** è una funzione che il giocatore nota (stanze, dialoghi, salvataggi...), con un **peso**: 3 indispensabile, 2 importante, 1 utile, 0.5 dettaglio.
- Per ogni versione le **quote** sommano a 100: `before` (c'era già), il numero di una PR, `doing`, `missing`. Una PR aperta conta come "in attesa"; una chiusa senza unirla torna "in corso". Con `-` la voce non esiste in quella versione e non pesa.
- Il totale è la media semplice delle versioni.
- "Fatto" comprende anche ciò che è in attesa o in corso: le fasi si riportano sempre accanto al numero.

## Regole
- È una **stima**: si dice il margine, e ogni voce ha una `source` (commit, prova, riga di codice).
- Una quota sale solo per un lavoro fatto e provato (`rstool.py qa coverage`), non perché il codice è scritto.
- Trovare un difetto nuovo può far **scendere** il numero: si aggiunge la quota `missing` e lo si dice.
- I disegni sono dati (una lettera = un pixel) e si fanno **nuovi**, sul tema del gioco: mai ricalcati dalla sua grafica.
- Prima di pubblicarla o mandarla, guardarla a larghezza di telefono e di computer.
