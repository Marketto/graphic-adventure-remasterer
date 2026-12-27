# Un modello su misura: dalle revisioni all'addestramento

Stato: metodo di raccolta provato, addestramento **ancora da provare**. I numeri con ~ sono indicazioni di partenza, non misure.

## Raccolta: la revisione è già il materiale
- Pagina privata con originale, versione nuova e versione precedente sovrapposte da un cursore; l'utente tocca il punto, sceglie il tipo di difetto, scrive due parole, dà un giudizio. Le note diventano regole scritte e le immagini approvate diventano esempi.
- Ogni giro mostra cosa è stato corretto e cosa resta. Ciò che l'utente segna "mi piace" non si tocca.
- Per ogni immagine approvata si conservano: originale, guida, risultato, prompt, seme, modello, note. Le bocciate con il motivo servono come controprova.
- ~20-40 immagini per lo stile, ~15-20 per personaggio. Una parte delle scene resta **fuori** dall'addestramento per il confronto finale.

## Addestramento
- **Maestro e allievo**: un modello grande con più riferimenti crea poche immagini coerenti da far approvare; un LoRA le insegna al modello che si userà su tutto il gioco.
- Base consigliata: FLUX.2 klein **base** 4B (Apache-2.0, non distillata, fatta per l'addestramento). Per la sola inferenza la scheda indica ~13 GB di memoria video; l'addestramento va provato sulla scheda disponibile. Alternativa leggera: un derivato di SD 1.5, con le condizioni OpenRAIL da riportare.
- Due LoRA separati: **stile** (inchiostro, luci, livello di dettaglio) e **personaggio**. Lo stile può servire ad altri giochi, il personaggio no.
- Si tiene solo se batte il modello di partenza su scene mai viste, con gli stessi controlli (segmenti, colori, giudizio dell'utente).

## Pubblicazione
Un LoRA addestrato su un gioco può riprodurne personaggi e sfondi: va trattato come un asset derivato, non come codice.

| Cosa | Dove |
|---|---|
| LoRA del personaggio, dati di addestramento, immagini approvate | deposito **privato** (Hugging Face privato o repository privato del gioco) |
| LoRA di stile addestrato anche su materiale del gioco | privato, finché non si verifica che non ne riproduca il contenuto e che la licenza del gioco lo consenta |
| LoRA di stile addestrato solo su immagini proprie o libere | pubblicabile, con licenza e scheda |
| Pesi del modello di base | mai ricaricati: si indica la fonte |

- Prima di pubblicare: licenza della base (`../../modelli.json`), licenza di **ogni** immagine usata, prova di memorizzazione (prompt generici e nomi del gioco non devono far uscire personaggi o scene), scheda con dati, limiti e usi vietati.
- Una licenza del gioco che vieta la vendita non è compatibile con una licenza dei pesi che la permette: in quel caso i pesi restano privati o hanno condizioni altrettanto strette. Nel dubbio si chiede agli autori.
- Pubblicare è una scelta dell'utente, mai automatica. Le chiavi del servizio restano nelle variabili d'ambiente.
