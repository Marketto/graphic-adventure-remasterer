# Tempi calibrati su DOSBox

Regola generalizzata: il confronto si fa sulla **piattaforma di destinazione** dell'originale,
con la soluzione affidabile più vicina (DOSBox per DOS, macchina virtuale d'epoca o Wine per
Windows, emulatori cycle-exact per Amiga, Atari ST, Mac...). Le misure sotto
valgono come metodo per qualunque piattaforma.

## Riprodurre la velocità dell'hardware d'epoca
Vale per ogni piattaforma; l'obiettivo è la velocità che il giocatore vedeva **sulla macchina consigliata all'uscita**, non la più lenta che faceva partire il gioco né la più veloce emulabile.
1. **Quale macchina**: requisiti consigliati su scatola e manuale, anno, piattaforma. Si annota la fonte.
2. **Emulatore impostato come quella macchina**: per DOS `rstool.py engine dosbox-cycles 486dx2-66` dà i cicli di partenza (indicativi: DOSBox non è esatto al ciclo), per Amiga modello, PAL o NTSC e modo cycle-exact, per le altre `rstool.py engine reference --platform <p>`.
3. **Dipende dalla macchina?** Le stesse scene su una più lenta, su quella scelta e su una più veloce: `rstool.py engine machine-speed 386dx-33=a.json 486dx2-66=b.json pentium-60=c.json --target 486dx2-66`. Se cambia, i passi sono quelli della macchina scelta; se non cambia, comanda lo schermo o un timer.
4. **Quale orologio**: `rstool.py engine cadence --platform amiga-pal --step-ms 99` → 5 campi PAL, 100 ms. Si usa il valore esatto dell'orologio, non la misura. Se due orologi spiegano lo stesso passo, decide il codice dell'originale.
5. **Passo fisso nel motore**, con un nome e la fonte accanto. Se le edizioni hanno velocità diverse (tipico tra DOS e Amiga) ognuna tiene la sua; un'opzione può offrire l'altra, con l'originale come predefinita.
6. **Senza misura possibile** (emulatore o ROM mancanti): si dichiara la stima e resta tra le cose da verificare.

La logica avanza a passi fissi anche se il disegno rallenta: un fotogramma perso non deve allungare la scena. Dopo una pausa lunga (finestra spostata, app in secondo piano) non si recuperano i passi persi.

## Un caso misurato (DOS)
- **Il gioco DOS non ha un timer**: ogni passo disegna e poi aspetta due ritracce verticali. La durata di un passo è quindi 2 ritracce + il tempo di disegno, limitato dalle porte VGA e non dalla CPU (identico a 40k e a 120k cicli in DOSBox).
- **Misura**: si registra DOSBox su Xvfb con `ffmpeg -f x11grab -framerate 60` e si contano i fotogrammi tra due cambi (7–8 fotogrammi a 60 fps = ~128 ms). Il mouse si pilota con `xdotool` (`autolock=false`). Valori trovati: da ~43 ms senza animazioni fino a ~160 ms con molte figure grandi.
- **Modello**: la durata del passo si stima dall'area dei fotogrammi animati a schermo, interpolando i punti misurati e arrotondando a ritracce intere (70 Hz). Un'opzione forza un valore fisso.
  - Problema risolto: a 33 ms fissi il gioco andava fino a 4 volte più veloce dell'originale.
  - Confronto ottenuto: durata di una sequenza animata entro il 2% dell'originale.
- **Logica e disegno separati**: la logica avanza ogni passo; lo schermo e l'input vanno a 30 fps (60 a scelta).
  - Nei fotogrammi intermedi gli sprite vanno rimessi nella lista di disegno, altrimenti sfarfallano.
- **Movimento fluido**: tra due passi ogni animazione si disegna a metà strada tra la posizione precedente e la nuova (un passo di ritardo; il fotogramma cambia come prima). I salti grandi (>48x32 px) non si ammorbidiscono, perché sono teletrasporti.
- **Cursore a ~120 Hz**: mentre aspetta il fotogramma il motore legge gli eventi, li rimette in coda nello stesso ordine e ridisegna solo il puntatore.
- **Suoni che comandano gli script**: i comandi legati a una zona sonora partono **quando il suono finisce**, come nell'originale. Gli effetti in loop si fermano allo scaricamento della stanza.
- **Attese bloccate**: se uno script aspetta la fine di una voce e il backend audio non la segnala, un clic o un tasto la interrompe e lo script prosegue.
