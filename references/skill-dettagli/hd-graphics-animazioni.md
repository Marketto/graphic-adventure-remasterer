# Camminate dallo scheletro: procedura

Dettaglio della skill `hd-graphics`. Lezioni e misure: `../conoscenza/grafica/16-animazioni-con-lo-scheletro.md`.
Prima servono i disegni approvati di profilo, fronte e spalle, con le stesse misure (`hd-graphics-pose-e-luci.md`).

1. **Leggi il gesto**: nei fotogrammi originali di profilo segna gli angoli della gamba vicina, dal passo aperto in poi, e scrivili in `passo.json`
   (`references/passo.example.json`). Ogni personaggio ha il suo: chi è pesante oscilla di più e piega meno, chi è ingobbito ha `spine` più inclinata.
   Controlla nel motore l'ordine dei fotogrammi e quanti passi dura ognuno.
   Poi **ingrandisci i volti di tutti i fotogrammi** e annota pupille, palpebre, sopracciglia, bocca e testa: se cambiano, vanno in `look` (movimento) e
   `head` (vista), partendo da un volto frontale senza pupille.
2. **Profilo**: prepara il disegno senza braccia e gambe (busto, testa e cintura), completando schiena e petto dove gli arti li coprivano. Togli
   anche le scritte: vanno in `mark`.
3. **Descrivi le viste** in `camminata.json` (`references/camminata.example.json`): maschera e articolazioni di ogni arto. Le maschere seguono la linea
   d'inchiostro tra arto e corpo; in alternativa l'arto si prepara come immagine a parte (`"image"` dentro `leg` o `arm`), completato dove era coperto; la maschera della gamba sale sotto la maglia, così la giuntura resta coperta.
4. **Prova veloce**: `rstool.py gfx walk camminata.json --out prova --frames 6`. Guarda le pose affiancate e ingrandite: buchi all'ascella e al cavallo,
   suola, mani tagliate (`cut_at_the_border`).
5. **Ciclo**: `--frames 24`, poi la pagina di confronto con originale, HD con gli stessi fotogrammi e HD fluido, con rallentatore.
6. **Correggi il movimento, non i fotogrammi**: rigido → aumenta `delay`, `bounce`, `turn`; molle → riduci. Una modifica a `passo.json` vale per tutte le direzioni.
7. Dopo l'approvazione: scala finale, sagome e indice degli sprite come per gli altri fotogrammi; pose ben diverse tra loro nel registro di addestramento.

Vale anche per altre azioni che usano gli stessi disegni (salutare, indicare, correre): cambia il file del movimento. Per azioni con altri punti di vista
serve prima un disegno chiave approvato.
