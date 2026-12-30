# Fase 1: analisi gratuita completa

Dettaglio della skill `remaster-orchestrator`.

Nessuna domanda all'utente: si verifica tutto. Lancia in parallelo (in background):
- `engine-scout` (skill `engine-compat`): identificazione del gioco (ricerca web: sviluppatore,
  editore, anno, piattaforme, motore; se ci sono omonimi chiedi quale, è l'unica domanda
  ammessa), **compatibilità** (motore, supporto in ScummVM, AGS o altro interprete open source,
  versioni, problemi noti; se nessuno lo supporta serve una reimplementazione: dillo e chiedi
  se procedere), `rstool.py engine detect <cartella>` sui file dell'utente (se segnala
  `third_party_links`, collegamenti a siti di terze parti tra i file, chiedi all'utente di
  confermare che i file vengono dalla sua copia: regola «copia propria»), **lavoro esistente**
  (supporto upstream, fork, fan-patch, traduzioni amatoriali, pack HD, i lavori dell'utente nei
  suoi repository privati, documenti e chat; il lavoro di terzi si riusa solo se la licenza lo
  consente), **lingue** ufficiali e amatoriali (`game.languages_original`, `languages.available`,
  `languages.existing_translations`) e **voci esistenti per lingua** (`voice.existing`, es.
  `{"en": true, "it": false}`). Per ogni lingua registra in `languages.available` **cosa esiste
  davvero per l'edizione dell'utente**, meglio in forma strutturata
  (`{"text": "official"|"fan", "voice": false, "edition": "same"|"other", "user_owns": true}`):
  un testo ufficiale solo in un'altra edizione (es. floppy senza voci) o una traduzione
  amatoriale **non** tolgono la traduzione dal piano. Poi estrazione: col dump del Layer se il
  motore è già agganciato, altrimenti **senza Layer** con l'adattatore del repository privato
  (`rstool.py engine extract --adapter <script> --game <cartella> --out analysis/dump`, che valida
  il dump; formato in `tools/remaster_tools/extract.py`, tecnica in
  `references/conoscenza/motore/01-estrazione-senza-layer-motore-non.md`), **inventario** (`rstool.py assets inventory`) e
  **piattaforma di riferimento** (`rstool.py engine reference --platform <piattaforma>`);
- `style-analyst` (skill `style-bible`): stile, palette, autori, ispirazioni, riferimenti
  dell'epoca, `analysis/style-bible.md` e prompt di stile (gli attori servono come riferimento
  di look/epoca/illuminazione, **mai** per dare a un personaggio il volto di una persona reale);
  **opera d'origine sempre verificata** (film, serie, animazione: `style-bible` §1b) con i
  personaggi riconoscibili, l'interprete originale e il doppiatore dell'epoca per ogni lingua di
  destinazione, fonti citate, in `source_work` di `remaster.json`;
- `widescreen-planner` (skill `widescreen`): **proporzione dei pixel, automatica**
  (`rstool.py widescreen aspect-auto --platform P --w W --h H --year Y --evidence <dump>/bg <dump>/obj --record`:
  tabella di piattaforma, modo video e monitor dell'epoca più le forme rotonde misurate nel dump;
  **nessuna domanda** se decide da sola: la decisione e la prova vanno nel riepilogo della Fase
  1d; si chiede, con il foglio di confronto, solo se resta `decided_by: "ask"`) e
  **classificazione 16:9** (`rstool.py widescreen classify ... --par <allungamento deciso>`):
  scorrimento → allargati; interni chiusi → bande vere (pareti continuate); esterni aperti → bande inventate.
- `asset-scout` (tu stesso, gratuito): **censimento d'uso** `rstool.py usage scan <script> --assets <file>
  --syntax <profilo>` (usati, solo commentati, mai usati, doppioni) e **candidati extended**
  (`analysis/extended-candidates.tsv`, classificati come in
  `references/conoscenza/motore/21-contenuti-tagliati-extended.md`). Ogni stima di lavoro e di spesa
  conta solo gli usati (più i commentati se l'utente sceglie la versione extended).

Poi scrivi i **conteggi** in `analysis/conti.json` (campi: `backgrounds`, `bg_pixels`,
`sprite_frames`, `text_lines`, `text_chars`, `voice_lines`, `voice_chars`, `music_tracks`,
`sfx`, `scenes_by_class` (con `scroll-narrow-open`), `manual_pages`, `voice_chars_unique`,
`voice_clips`, `lipsync`, `screen`, `playfield_h`, `pixel_aspect`, `layer_hooked`,
`translate_languages`, `original_voices`, `dub_exists`; i mancanti valgono zero; lingue,
proporzione dei pixel e aggancio del Layer, se mancano, li legge da `remaster.json`) e calcola le stime:
`rstool.py plan estimate analysis/conti.json --record` (tempi, costi e token per voce di lavoro;
coefficienti in `tools/remaster_tools/plan.py`, sovrascrivibili con `--coeffs`). Applica i
default della lingua: se l'utente non ha il gioco nella sua lingua, `languages.translate` la
contiene già (`project set` lo propone da solo).
