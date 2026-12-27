# Caricamenti veloci e segnale di attesa

Prima si misura, poi si accelera, e solo ciò che resta si copre con un segnale.

## Misurare
- `rstool.py engine loading <log>` legge i tempi scritti dal Layer (`--debuglevel=1`): prima visita e ritorno separati, stanze più lente, immagini decodificate due volte. `--before <log di prima>` confronta le stesse stanze.
- Se il motore del gioco scrive anche `Remaster: scene <scena> shown after <N> ms` (dal clic al primo fotogramma della stanza nuova) si usa quello: è ciò che vede il giocatore.
- Con il PC carico i tempi assoluti non valgono: si alternano giri prima e dopo e si guardano le mediane.
- Web e telefono si misurano a parte: la decodifica delle immagini pesa molto di più che sul PC.

## Accelerare
- **Una sola immagine per stanza**: il fondale allargato contiene già quello normale. Il Layer decodifica solo l'allargato e ne usa il centro; li legge entrambi solo se sono disegni diversi (scritte tradotte nel fondale normale e non nell'allargato).
- **Ultime tre stanze in memoria**: tornare indietro non decodifica nulla. Si contano i MB: a 3x una stanza larga ne occupa 10-20.
- **Una sola conversione dei pixel**, nel formato finale; niente copie intermedie.
- **Cartella elencata una volta**: con migliaia di sprite, cercare un file rileggendo l'elenco costa più dell'immagine, soprattutto sul web.
- Gli strati lunghi (paesaggi, maschere) si ritagliano alle righe usate e si condividono tra i gruppi che li ripetono.
- Ogni passo deve dare **la stessa immagine**: schermate prima e dopo uguali pixel per pixel.

## Non far arrivare i clic alla stanza sbagliata
Con la stanza vecchia ferma sullo schermo il giocatore clicca di nuovo, e quel clic arriva alla stanza nuova: esce subito, o chiude il primo commento. Clic, tasti e apertura del menu si scartano dall'inizio del caricamento a circa 250 ms dopo la fine; i movimenti del puntatore passano. Il browser consegna in ritardo i clic fatti mentre il motore occupava la pagina: prima di riaprire si cede il controllo una volta e si svuota la coda.

## Il segnale, nello stile del gioco
Modello: `tools/remaster_tools/templates/launcher/waiting.js`. Si sceglie una volta per gioco, dalla guida di stile:

| Stile | Quando |
|---|---|
| `curtain` (sipario) | commedia, teatro, farsa |
| `slide` (scorrimento) | fumetto, viaggio, pagine |
| `iris` (cerchio che si chiude) | cartone animato, cinema muto |
| `fade` (dissolvenza) | toni sobri, horror, giallo |

- Se l'originale ha già una sua transizione tra le stanze, si riprende quella.
- **Attesa prevista lunga** (600 ms o più): la transizione parte subito. **Breve**: solo un piccolo segno vicino all'ultimo tocco. **Mai vista**: la transizione dopo 300 ms.
- La previsione è costo della stanza × coefficiente del dispositivo, imparato dai tempi reali. I coefficienti sono due, sfondo e resto, perché i dispositivi dividono il lavoro in modo diverso.
- Se la previsione sbaglia e una stanza «breve» supera 800 ms, la transizione scende lo stesso.
- Si animano solo `transform` e `opacity`, con ritardi CSS: si muovono anche mentre il motore occupa la pagina. Con *riduci movimento* resta la dissolvenza.
