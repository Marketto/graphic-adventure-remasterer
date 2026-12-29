# Un modello su misura: dalle revisioni all'addestramento

Stato: metodo di raccolta provato, addestramento **ancora da provare**. I numeri con ~ sono indicazioni di partenza, non misure.

## Raccolta: la revisione è già il materiale
- Pagina privata con originale, versione nuova e versione precedente sovrapposte da un cursore; l'utente tocca il punto, sceglie il tipo di difetto, scrive due parole, dà un giudizio. Le note diventano regole scritte e le immagini approvate diventano esempi.
- Ogni giro mostra cosa è stato corretto e cosa resta. Ciò che l'utente segna "mi piace" non si tocca.
- Per ogni immagine approvata si conservano: originale, guida, risultato, prompt, seme, modello, note. Le bocciate con il motivo servono come controprova.
- **Registro**: `gfx train-set lista.json --out <cartella privata>` (`references/addestramento.example.json`) divide per stile e per personaggio, tiene da
  parte le immagini di prova, separa le bocciate con il motivo, toglie i doppioni e dice se i diritti permettono di pubblicare.
- **Didascalie**: descrivono cosa si vede (vista, posa, vestiti, luce), non il giudizio. Ciò che deve restare fisso nel personaggio si lega alla parola chiave e
  non si ripete; ciò che può cambiare (vista, posa, scena) si scrive.
- **Lo scheletro moltiplica i dati buoni**: con `gfx walk` un personaggio approvato in tre viste dà decine di pose con misure, volto e colori identici.
  Bastano 8-12 pose ben diverse: fotogrammi vicini sono quasi copie e insegnano una posa, non il personaggio.
- **Le bocciature diventano controlli**, prima ancora che dati: proporzioni (`gfx pose-check`), lettere sui vestiti, ciuffi e postura da ogni lato, stesso autore tra le viste.
  Il modello addestrato si prova proprio su questi punti.
- **Forse non serve**: se scheletro, proiezioni e ridisegno guidato bastano per i personaggi, il LoRA del personaggio si può saltare. Il primo da provare è quello di stile, per i fondali.
- ~20-40 immagini per lo stile, ~15-20 per personaggio. Una parte delle scene resta **fuori** dall'addestramento per il confronto finale.

## Addestramento
- **Maestro e allievo**: un modello grande con più riferimenti crea poche immagini coerenti da far approvare; un LoRA le insegna al modello che si userà su tutto il gioco.
- Base consigliata: FLUX.2 klein **base** 4B (Apache-2.0, non distillata, fatta per l'addestramento). Requisiti dichiarati dagli autori per il LoRA: scheda da **12 GB** e 32 GB di RAM (docs.bfl.ai, letto il 29/12/2026). Si allena sulla base e si usa sulla versione veloce a 4 passi, la stessa dei ridisegni. Alternativa leggera: un derivato di SD 1.5, con le condizioni OpenRAIL da riportare.
- **Scheda grafica**: con 3 GB di memoria video l'addestramento non è praticabile. Si usa una GPU online, gratuita o a noleggio con preventivo approvato; il materiale del gioco va solo su una macchina che l'utente controlla, mai su un deposito di modelli.
- Due LoRA separati: **stile** (inchiostro, luci, livello di dettaglio) e **personaggio**. Lo stile può servire ad altri giochi, il personaggio no.
- Si tiene solo se batte il modello di partenza su scene mai viste, con gli stessi controlli (segmenti, colori, giudizio dell'utente).

- **Quando**: dopo che l'utente ha approvato stanze passate per **tutta** la ricetta. Allenare su stanze senza luci insegna proprio il difetto.
- **Scheda**: `gfx model-card <cartella> --name … --out README.md` scrive la scheda, dice se il materiale basta e se si può pubblicare.
- **Modelli usati**: `rstool.py models list` (scelti e scartati, con il motivo) e `models updates` (cosa è cambiato alla fonte, licenze prima).

## Pubblicazione
**Un deposito di modelli vale come un repository pubblico**: niente dati personali, niente materiale o nomi protetti da diritto d'autore, anche se è
segnato privato. Prima di scriverci qualcosa si spiega all'utente che cosa, dove e perché, e si aspetta il suo ok.
Un LoRA addestrato su un gioco può riprodurne personaggi e sfondi: va trattato come un asset derivato, non come codice.

| Cosa | Dove |
|---|---|
| LoRA del personaggio, dati di addestramento, immagini approvate | repository privato del gioco e computer dell'utente; **mai su Hugging Face, nemmeno in un deposito privato** |
| LoRA di stile addestrato anche su materiale del gioco | come sopra: deriva dal gioco |
| LoRA di stile addestrato solo su immagini proprie o libere | pubblicabile con licenza e scheda, dopo l'ok esplicito dell'utente sull'elenco dei file |
| Pesi del modello di base | mai ricaricati: si indica la fonte |

- Prima di pubblicare: licenza della base (`../../modelli.json`), licenza di **ogni** immagine usata, prova di memorizzazione (prompt generici e nomi del gioco non devono far uscire personaggi o scene), scheda con dati, limiti e usi vietati.
- Una licenza del gioco che vieta la vendita non è compatibile con una licenza dei pesi che la permette: in quel caso i pesi restano privati o hanno condizioni altrettanto strette. Nel dubbio si chiede agli autori.
- Pubblicare è una scelta dell'utente, mai automatica. Le chiavi del servizio restano nelle variabili d'ambiente.
