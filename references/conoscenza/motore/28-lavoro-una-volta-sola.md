# Lavoro fatto una volta sola
## Da dove è venuto il lavoro rifatto
| Che cosa si è rifatto | Perché | Che cosa lo evita oggi |
|---|---|---|
| Disegni mostrati e approvati, poi più alti del 20% nel gioco | proporzione dei pixel decisa dopo | `work ready draw`, `widescreen aspect-verify` |
| Decine di stanze riaperte | mancavano 16:9 o luci, ma erano "finite" | passaggi obbligatori del report |
| Bande con un muro dove passano le persone | percorsi guardati dopo | `widescreen paths`, frase nella richiesta |
| Mani, volti e trucco sbagliati | nessuna scheda prima di disegnare | `gfx pose-card` |
| Camminate rifatte cinque volte | viste ferme animate prima dell'ok, corpo stirato invece che ruotato | `work ready animate`, busto solido |
| Dieci stanze pronte e mai arrivate nel repository | la copia guardava una sola delle due destinazioni | `work sync` |
| Trentatré bande che sembravano da rifare dopo un cambio di finestra | nessuna misura | `widescreen status`: zero da rifare |

## Ordine che costa meno
1. Decisioni che toccano **tutto** (proporzione, finestra, stile, scala), poi quelle di un'area, poi quelle di un disegno.
2. Prima i controlli che costano secondi (geometria, percorsi, uso, file mancanti), poi un caso, poi 2-3 casi diversi nel gioco, poi il lotto.
3. Un difetto segnalato: si cerca la **causa** e si controlla tutto il già fatto con un comando, si rifanno solo i casi che lo hanno.
4. I disegni si fanno alla misura più larga utile: ritagliare è gratis, allargare no.
5. Generazioni lente: un modello pesante alla volta, in sottofondo, ripartibile (salta ciò che c'è già). Nel frattempo si fa il lavoro che non usa il processore.

## Token
- Il costo è contesto riletto a ogni turno: contano i turni e ciò che resta in vista, non solo la risposta. Più comandi indipendenti nello stesso turno.
- `rstool.py --brief <comando>`: elenchi e testi tagliati, risposta completa in `.tmp/rstool/ultima.json`, da interrogare solo se serve.
- Immagini: `review sheet` con i nomi e solo la parte che conta (`--crop`). Un foglio da 20 stanze costa quanto una o due immagini singole.
- Le skill tengono ciò che serve sempre; il resto sta in `references/skill-dettagli/` e si legge solo nel caso indicato. Un test tiene ogni `SKILL.md` sotto i 12 KB.
- Codice usa e getta ripetuto due volte = manca un comando: si aggiunge alla suite.
