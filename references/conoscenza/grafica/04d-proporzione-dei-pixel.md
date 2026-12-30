# Proporzione dei pixel
## Proporzione dei pixel: misurare invece di guardare
Su viste in prospettiva e documenti il foglio a confronto non aiuta. È stata decisiva la misura
di un oggetto rotondo visto dall'alto, diviso tra quattro stanze e ricomposto: larghezza/altezza
1,20-1,23, quindi pixel pensati per un CRT 4:3 (`rstool.py widescreen aspect-measure ... --compose 2x2`).
Oggi la ricerca è automatica (`rstool.py widescreen aspect-auto ... --evidence <dump>/bg <dump>/obj`):
su un gioco medio (~100 fondali e ~1000 oggetti, in meno di un minuto) trova qualche decina di forme
rotonde; scarta quelle più larghe (prospettiva) e più alte (non rotonde) e ne restano una ventina
utili, con la moda vicina a 1,2: decisione automatica uguale a quella misurata a mano. Le forme in prospettiva sono la
maggioranza: conta la distribuzione delle forme frontali, mai la singola forma.

## Errore da non ripetere: la correzione messa per abitudine
In un gioco DOS a 320x200 l'allungamento 1,2 era stato scritto nel motore senza eseguire il controllo. Settimane di disegni HD sono stati fatti e approvati a pixel quadrati, e nel gioco uscivano
più alti del 20%: se n'è accorto l'utente guardando un video. Le immagini fisse mandate per l'approvazione non erano corrette, quindi nessuno poteva vederlo.
- Il controllo, eseguito dopo, diceva il contrario della tabella: 31 forme tonde vicine a 1,0 contro 4 vicine a 1,2 (dischi perfetti, 23x23 e 47x47 pixel).
- Regola: decisione registrata **prima** del primo disegno, stessa proporzione nelle immagini mostrate e nel gioco, verifica su una schermata vera.
- Chiudere il dubbio costa poco se i disegni sono già nella proporzione scelta: basta `pixelAspect` nel motore. Con pixel quadrati le bande del 16:9 si stringono (320x200: da 54 a 18 colonne per lato).
  I file larghi **non si ritagliano**: il Layer mostra solo le colonne che servono e il resto è già pronto per schermi più larghi. Anche entrate e uscite dal bordo seguono la larghezza visibile.
- Dopo il cambio: `aspect-verify` su sorgente **e** schermata vera, poi si rigioca. I difetti trovati nelle bande si ricontrollano: quelli oltre le nuove colonne non si vedono più.
