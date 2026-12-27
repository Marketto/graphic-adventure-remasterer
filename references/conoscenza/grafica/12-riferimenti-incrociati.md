# Riferimenti incrociati: usare il materiale più dettagliato del gioco

Prima di inventare un dettaglio si cerca dove il gioco lo mostra già: un ritratto dice com'è fatto il volto dello sprite, un primo piano dice cosa c'è sullo scaffale visto da lontano, il fondale intero dice cosa continua ai lati del ravvicinato.

## Fondali: stessa zona a zoom o porzioni diverse

- **Ricerca automatica** (`rstool.py gfx related`): riquadri del ravvicinato cercati a varie scale negli altri fondali, sulla sola struttura (luminanza meno le variazioni lente); devono concordare almeno 5 riquadri su 9 e la correlazione sull'area comune deve essere ≥ 0,6. Misure: 84 fondali in ~40 s, 146 in ~3 min (2 core).
- **Un gioco può non averne.** Su due giochi provati, uno aveva 4 coppie vere (scala 0,4-0,63), l'altro solo varianti della stessa stanza: i suoi due abbinamenti rimasti erano falsi (cornici simili). Per questo ogni relazione nasce `da verificare` e si guarda il foglio.
- **Allargare il ravvicinato con l'intero**: è il risultato migliore, perché le bande sono disegno originale e non inventato. In 2 casi su 4 copriva entrambi i lati, negli altri 2 uno solo: il resto (`.manca.png`) va al metodo locale. La banda viene ingrandita di 1/scala: oltre 2,5x è più morbida del centro.
- **Cosa controllare nelle bande**: sipari, cornici e oggetti in primo piano che nell'intero stanno davanti; possono non avere senso nella scena ravvicinata.
- **Arricchire l'intero con il ravvicinato**: si sostituisce l'area intera, con i toni lenti riportati a quelli dell'intero e un bordo sfumato di 6 px. Mescolare solo i dettagli fini **raddoppia i contorni**: due disegni dello stesso posto non coincidono mai al pixel.
- **Convenzione**: posizioni sui bordi dei pixel, non sui centri. Mezzo pixel di errore a 1x sono 1,5 px a 3x e si vedono sui contorni.
- **Varianti** (stessa inquadratura, porta aperta o chiusa): non servono ad allargare, ma vanno trattate con gli stessi parametri e, dove i pixel 1x coincidono, con la stessa HD.

## Sprite: ritratti e primi piani

- A 3x l'upscaler regge; molto oltre, un volto di 15 px si impasta. Il ritratto dei dialoghi ha lo stesso volto alto 4-5 volte tanto.
- **Incollare la testa del ritratto** funziona solo nella posa in cui il ritratto è disegnato. Per profili e spalle serve un modello che ridisegni guardando il ritratto.
- Il corpo di solito non ha primi piani: per i vestiti si compila la **scheda del personaggio** (tipo, modello, materiale, colore, segni distintivi) guardando tutte le pose, e si ridisegna da lì.
- Ombre e luci calcolate dalla sola sagoma danno un aspetto di plastica: luce e materiali si chiedono insieme al ridisegno, con lo stile scelto.
- **Il rischio è il tremolio**: la coerenza si prova su tutto il ciclo di camminata, non su una posa.
