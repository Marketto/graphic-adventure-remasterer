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

## Revisione finale di tutto il lavoro
Prima di una consegna si rilegge **l'insieme** delle modifiche, dal commit di partenza alla punta, non solo
l'ultimo diff. Molti difetti nascono tra due modifiche giuste, ciascuna provata da sola.

1. Si cercano: dimenticanze (un caso corretto in un punto e non nel suo gemello, un'altra edizione o
   piattaforma), codice doppio o inutile, effetti di una modifica sull'altra, stato che non viene
   salvato o azzerato.
2. **Ogni sospetto si verifica sul gioco originale prima di toccare il codice.** Ciò che pare strano nel
   motore può essere il comportamento voluto.
3. Prima di togliere codice «inutile» lo si cerca in tutto il progetto, negli script e nei dati, e nella
   storia: `git log -S'<nome>'` dice chi l'ha messo e perché.
4. Le correzioni si provano di nuovo sull'insieme, poi si annotano con `rstool.py qa record`.
5. L'esito è una tabella, anche per i sospetti caduti: così nessuno li riapre.

| Sospetto | Dove | Verifica | Esito |
|---|---|---|---|
| la porta si apre due volte | `door.cpp:40` | provato sull'originale: una volta sola | **difetto**, corretto |
| la musica riparte entrando | `music.cpp:12` | provato sull'originale: riparte | **uguale all'originale** |
| elenco letto due volte | `list.cpp:88` | nessun effetto visibile | **rimandato**: motivo e quando |

## Errori già fatti
- Fermarsi alla prova riuscita dopo la correzione, senza verificare che **prima** fallisse: un caso che
  passava già non dimostra niente (`qa coverage` lo segna "senza regressioni", non "corretto").
- Riprendere una partita da un salvataggio e dare per provato anche ciò che viene prima.
- Dare per verificata sull'originale una cosa solo letta nel codice.
