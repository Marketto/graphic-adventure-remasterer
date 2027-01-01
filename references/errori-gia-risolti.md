# Errori già risolti

Si legge **per intero prima di qualunque lavoro grafico**, anche in un progetto che ha già un suo remaster. Ogni riga è costata almeno un rifacimento.

| Se vedi o stai per fare | Causa | Si fa così | Controllo |
|---|---|---|---|
| Personaggi solo ingranditi o ricalcati, chiamati "HD" | ricetta dei soli ingrandimenti | ridisegno dalla scheda di identità, stessi dieci passi per tutti | `gfx pose-card`, foglio con l'originale accanto |
| Volto, trucco o vestito inventati | disegnato dallo sprite piccolo | prima i volti che parlano e i primi piani, poi le figure intere | `gfx closeups-find`, `gfx closeups` |
| Pugni che diventano dita, bocca o oggetti sbagliati | posa non letta | si scrive cosa fanno mani, occhi, bocca **prima**, si ricontrolla dopo | `gfx pose-card read`, `audit` |
| Occhi, rivetti, fili spariti | ingrandimento | si rimettono dall'originale | `gfx details` |
| Colori diversi da una posa all'altra | colori del modello generativo | colori del gioco nelle forme nuove | `gfx pose-card recolour`, `gfx match-colors` |
| Figura troppo bassa, testa o arti di misura sbagliata | si guarda l'altezza totale | si misura ogni segmento | `gfx pose-check`, `gfx heights` |
| Disegno nuovo che «sembra come prima» | sprite ricalcato e colori ridotti alla tavolozza | ricostruire a zone dalla fonte più grande di ogni vista; tinta per materiale, chiari e scuri conservati | originale e nuovo accanto, a schermo intero |
| Viste belle da sole ma di personaggi diversi | ogni vista chiesta per conto suo | spalle dal fronte specchiato, stessa grana e stessi riflessi | `gfx views-check`, tutte le viste insieme |
| Camminata rigida, o un fotogramma generato alla volta | nessuno scheletro | modello 3D completo e animato, disegno sopra (skill `solid-body`) | il solo modello in movimento, approvato prima di disegnare |
| Braccia e mani di cartone che oscillano | pezzi di disegno piatti mossi | modello 3D con gomito, polso e dita che arrivano in ritardo | video a velocità vera |
| Due mani destre, o due sinistre | braccio lontano copiato da quello vicino | mani vere, destra e sinistra, sul modello | pollici ingranditi, in ogni direzione |
| Busto o capelli di gelatina, foglio di carta | il disegno è stirato | busto solido che gira; capelli e vestiti con la guida 3D (`guide`, skill `hair-and-cloth`) | `gfx masses check`, poi si guarda **in movimento** |
| Capelli disegnati dal 3D: tubi, spaghetti, plastica | il 3D usato come disegno | il 3D muove soltanto, il disegno è quello approvato | foglio con il disegno approvato accanto |
| Corpo di cartone stampato che flette | il disegno intero deformato | modello 3D completo sotto, pochi disegni stesi sopra (skill `solid-body`) | `gfx drape`, video |
| Ombre che saltano tra un fotogramma e l'altro | ogni disegno ha le sue | ombre e pieghe dal corpo 3D, linee dal disegno | `gfx solid shade`, `steady` prima e dopo |
| Fluido ma sembra cel shading | guida già inchiostrata a due toni, ombre del 3D rimesse alla fine | manichino di creta, stile dal disegno approvato (tagliato sopra il ginocchio), ombre disegnate | prima, manichino e disegno affiancati |
| La camminata saltella, un tacco o una gamba spariscono | disegni fuori posto, gambe confuse nella guida, ritaglio per distanza | filo e tono sul manichino, aggancio, si toglie solo lo sfondo | `gfx mannequin pin`, `draw_again` vuoto |
| Volto gonfio, statico o diverso a ogni passo | ridisegnato ogni volta | il volto approvato sulla testa 3D, sguardo fermo sulla meta | `gfx solid face` |
| Il volto diventa di un altro mentre il personaggio si gira | teste tra due viste ridisegnate, anche con i riferimenti giusti | parti dei disegni approvati portate dove le mette il giro, niente ridisegno | `gfx turnhead`: `sheet.png` ingrandito, poi il giro in movimento |
| Il modello copia la posa del riferimento | riferimento a figura intera | solo il primo piano del volto | due fotogrammi di prova |
| Braccia che sembrano protesi | arto attaccato sopra al busto, col contorno chiuso e lo spessore di un tubo | spalla fusa col petto (`merge`), braccio rastremato, mano rilassata ridisegnata a parte | la spalla ingrandita, in tre fotogrammi |
| Colore di un vestito finito su un altro | materiali simili cercati ovunque | ogni parte dice i suoi (`only`), un pixel appartiene a un solo materiale | foglio dopo `gfx solid finish` |
| Lettera sulla maglia diversa a ogni passo o al contrario | scritta dal modello, vista specchiata | materiale con `paint`, preso dal solido | la vista specchiata, ingrandita |
| Terzo braccio, oggetto sul polso sbagliato | il modello completa ciò che è nascosto | parole in più solo per quei fotogrammi (`--notes`) | foglio con tutti i fotogrammi |
| Arti strappati nei fotogrammi intermedi | ricavati da quelli vicini guardando solo l'immagine | si stendono i disegni lungo la stoffa del modello 3D, parte per parte | `gfx drape finish`, foglio con tutti i fotogrammi |
| Ore di ridisegno per un ciclo, e pieghe che ballano | ogni posa disegnata | due disegni per vista scelti da `gfx drape plan`, stesi su tutte le pose | `gfx drape steady` |
| Il ridisegno abbassa un braccio piegato o aggiunge una mano | posa poco leggibile, guida 3D liscia | guida a china; altro seme per quelli segnati | `gfx drape check`, poi a occhio |
| Crepe e bordi a zig-zag dentro la chioma o la stoffa | ogni ciocca spostata per conto suo | un solo disegno guidato da tutte le guide, che vicino ai confini si mescolano | `gfx masses check`: `loose_bits` |
| Buchi o macchie dietro braccia e spalle quando i capelli si muovono | corpo e parte sciolta sullo stesso disegno | due disegni interi: corpo completo sotto, parte sciolta completa dove era coperta | `gfx masses blank`, `join` |
| Metà delle pose con le stesse braccia e gambe | il disegno di riferimento mostra un passo, e il modello lo copia | riferimento dalla posa ferma, testa disegnata sulla guida, si parte dalla guida sotto rumore | `gfx mannequin head`, `"start": 0.8` in `gfx redraw` |
| Cintura doppia, una terza mano | il riferimento di stile le mostra a un'altezza diversa dalla guida | riferimento tagliato sopra la cintura: la guida dice già dove stanno | fianchi e mani ingranditi, guida e disegno uno sopra l'altro |
| Capelli senza riflessi, occhi di un altro colore, trucco sbiadito | la testa disegnata è ripassata dal modello | la testa approvata si rimette sopra a fine lavoro | volto ingrandito accanto a quello approvato, scheda riletta voce per voce |
| Gioco schiacciato o stirato | proporzione dei pixel decisa dopo | si decide e si prova nel gioco prima di disegnare | `widescreen aspect-decide`, `aspect-verify` |
| Bande laterali che non continuano la stanza | giudicate in miniatura | pareti dal punto di fuga, giunzioni ingrandite | `widescreen joints`, `wall` |
| Lampade, aste o scaffali che si fermano al vecchio bordo | elementi ripetuti non contati | stesso passo e stessa luce, in geometria nella guida | elenco di ciò che si ripete a ogni bordo |
| Lo stesso errore in ogni tentativo | è nella guida | si corregge la guida, non il seme | guida guardata ingrandita prima di generare |
| Oggetti o veicoli inventati nelle bande | nominati nella richiesta, anche per negarli | si descrive solo ciò che c'è | foglio delle bande |
| Persone e veicoli che spariscono al vecchio bordo | passaggi non cercati | si cercano prima di allargare | `widescreen paths` |
| Acqua, luci o insegne ferme solo ai lati | ciclo di colore non esteso | mappa delle voci che ruotano | `widescreen turn` |
| Tutto rifatto dopo un "non va" | lotto partito prima della prova | 2-3 casi diversi, approvati nel gioco, poi il lotto | `work ready` |
| Fatto ma non si vede nel gioco | mai arrivato nel pacchetto | consegna controllata a fine lotto | `work sync` |
| "Finito" detto su ciò che nessuno ha guardato | controllo solo numerico | si guarda l'immagine ingrandita e si dice cosa non si è provato | registro `qa record` |

Un difetto nuovo segnalato dall'utente diventa una riga qui, un controllo automatico e un ripasso di tutto il già fatto (regola 19).
