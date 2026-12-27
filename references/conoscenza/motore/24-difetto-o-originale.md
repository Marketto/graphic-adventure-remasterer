# Difetto nostro o comportamento dell'originale?

Problema risolto: scene "corrette" che invece erano volute dagli autori, e difetti veri lasciati lì
perché sembravano dell'originale.

## Come si decide
| Il problema si vede... | È | Cosa si fa |
|---|---|---|
| solo nel nostro motore | un difetto | si corregge e si aggiunge un caso di regressione |
| anche nell'originale | una miglioria | la decide l'utente; si dichiara e, se cambia il gioco, ha un'opzione |
| nell'originale di una sola piattaforma | una differenza tra edizioni | si segue l'edizione dei file dell'utente |
| non si riesce a riprodurre l'originale | non verificato | si scrive così, con ciò che si è letto negli script |

## Come si prova l'originale
1. Stessa edizione (lingua, floppy o CD) sull'emulatore o la VM indicati da
   `rstool.py engine reference --platform <piattaforma>`.
2. Si arriva alla scena **giocando**, o da un salvataggio fatto giocando. Oggetti e stati messi a mano
   creano situazioni che il gioco vero non raggiunge.
3. Si ripete l'azione sospetta anche nella situazione normale: se fallisce pure lì, il problema è la
   prova e non il gioco.
4. Si annotano emulatore, impostazioni, edizione e passi.

## Codice usato da più giochi
Se il motore fa girare più titoli o più edizioni, una modifica al codice comune si prova su tutti, anche
dove non ci si aspetta effetti. Se per uno mancano i file, si dichiara.

## Errori già fatti
- Fermarsi alla prova riuscita dopo la correzione, senza verificare che **prima** fallisse: un caso che
  passava già non dimostra niente (`qa coverage` lo segna "senza regressioni", non "corretto").
- Riprendere una partita da un salvataggio e dare per provato anche ciò che viene prima.
- Dare per verificata sull'originale una cosa solo letta nel codice.
