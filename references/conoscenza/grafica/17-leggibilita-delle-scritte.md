# Leggibilità di etichette e sottotitoli

Font fedele e font leggibile sono due lavori diversi: dopo l'HD dei glifi (`07-font.md`) le scritte sopra le immagini si rivalutano **per intero**,
e il miglioramento **lo propone l'agente**, senza aspettare che l'utente lo chieda. È gratuito. "Com'è ora" resta sempre tra le scelte.

## Quando
- Appena c'è una schermata HD con le scritte vere, prima di dichiarare finiti i font. Si ripassa se cambiano font, scala, lingua o sfondi.
- Un tipo di scritta alla volta: etichette delle zone, nomi degli oggetti, azioni o verbi, sottotitoli, fumetti. Hanno sfondi e tempi di lettura diversi.

## Che cosa si rivaluta (tutto, non solo il colore)
| Voce | Da guardare | Punto di partenza |
|---|---|---|
| Font | lettere che si confondono (D/O, I/l, È/é), accenti, peso; uno più leggibile per i sottotitoli, dello stesso stile | quello scelto in `07-font.md` |
| Riempimento | contrasto con il bordo e con la fascia; tinta piena o sfumatura leggera dall'alto in basso | colore dell'originale |
| Bordo | colore opposto al riempimento, spessore: troppo sottile sparisce sul telefono, troppo spesso chiude i vuoti delle lettere | spessore dell'originale × scala |
| Stacco dallo sfondo | ombra morbida, fascia scura (anche sfumata ai lati) dietro i sottotitoli | nessuno per le etichette, fascia per i sottotitoli |
| **Spazio tra lettere** | con il bordo spesso le lettere vicine si toccano o si coprono; troppo largo, le parole si sfaldano | prove a 0, +3% e +6% dell'altezza della riga |
| **Spazio tra parole** | deve restare nettamente più largo di quello tra lettere | si ritocca insieme al precedente |
| **Spazio tra righe** | accenti delle maiuscole, discendenti, bordo e ombra di una riga non toccano l'altra; le righe si leggono come un blocco solo | prove a 1,0, 1,15 e 1,3 volte l'altezza della riga |
| Dimensione e riquadro | lettura alla distanza e alla misura vere, margine dal bordo dello schermo | dimensione dell'originale × scala |

I valori di partenza sono scelti a occhio: servono a preparare le prove, decide il confronto. Per il contrasto c'è una soglia pubblica (WCAG 2.x, 1.4.3):
almeno 4,5:1, 3:1 per i caratteri grandi. Si misura tra riempimento e ciò che gli sta attorno (bordo o fascia), non con la media dello sfondo.

## Come si propone
1. **Schermate vere, sfondi difficili**: per ogni tipo almeno una scena chiara, una scura e una piena di dettagli, con la frase più lunga, una su due righe e
   una con maiuscole accentate, nella lingua che occupa più spazio.
2. **Prima la spaziatura, poi il colore.** Spazio tra lettere e tra righe si scelgono a parità di colore; solo dopo si prova lo stile. Cambiando tutto insieme non si
   capisce che cosa ha migliorato la lettura.
3. **2-3 varianti più "com'è ora"**, disegnate sulle schermate con l'atlante vero e le stesse misure del motore. Controllo: ridisegnare lo stile attuale e
   confrontarlo con la schermata; se non coincide, le prove non sono attendibili.
4. Si guardano anche **alla misura del telefono** (larghezza di circa 400 px): lì cadono i bordi sottili e le lettere troppo strette.
5. L'agente consiglia una variante per tipo e dice perché; l'utente sceglie dalla pagina (`rstool.py review choose`) e può mescolare.
6. Il motore si tocca solo dopo la scelta. Poi si confronta la schermata del gioco con la prova approvata.

## Nel motore
- **Spazio tra lettere** = avanzamento dei glifi nell'atlante: si cambia il dato, non il codice. Dopo, rifare `text check`: le righe lunghe possono non entrare più.
  Meglio togliere spaziatura alla sola riga lunga che comprimere le lettere.
- **Spazio tra righe**: se è il gioco a posizionare ogni riga, cambiare l'altezza nell'atlante non basta. Serve un meccanismo generico con il valore nella patch, e
  vanno rifatti altezza del riquadro, fascia e zona cliccabile delle risposte.
- **Ombra**: sfocata una volta sola al caricamento, un'immagine per glifo. Si disegnano prima tutte le ombre e poi tutte le lettere, altrimenti l'ombra di una
  lettera sporca quella accanto.
- **Palette**: riempimento, bordo e ombra scendono insieme nelle dissolvenze e diventano grigi nella vista in grigio, seguendo la voce di palette del testo.
- **Area da ridisegnare**: comprende ombra e fascia, altrimenti restano tracce quando la scritta si sposta. La fascia è una sola, larga quanto la riga più lunga.
- La modalità originale resta com'è.

## Da non fare
- Correggere un alfabeto stilizzato voluto in nome della leggibilità: si lavora su spazio, bordo e stacco, le forme restano.
- Giudicare le varianti ingrandite o su sfondo uniforme: in gioco si leggono piccole e sopra un disegno.
- Un solo stile imposto a tutto: i sottotitoli si leggono per secondi, un'etichetta in un colpo d'occhio.
