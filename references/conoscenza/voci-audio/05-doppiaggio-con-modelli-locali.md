# Doppiaggio con modelli locali: stato al 28/12/2026

Ricerca su schede e classifiche, più **una prova d'ascolto in italiano** (sotto). Da rileggere prima di un doppiaggio: il settore cambia ogni mese.

- **Riferimento**: Eleven v4 (tag tra parentesi quadre per emozione, volume, pause, reazioni). Artificial Analysis Speech Arena, dicembre 2026: ~1345 punti.
- **Le classifiche non misurano l'italiano**: servono a scegliere chi provare, non a decidere.

| Modello | Licenza dei pesi | Italiano | Regia | Memoria | Giudizio |
|---|---|---|---|---|---|
| VoxCPM2 (2B) | Apache-2.0 | sì | descrizione della voce e stile tra parentesi, anche su voce clonata | ~8 GB video; GGUF 0,9-3 GB + 2 GB | **primo da provare**: voce per personaggio + stile per battuta |
| Qwen3-TTS (1,7B) | Apache-2.0 | sì | istruzioni in linguaggio naturale: VoiceDesign e 9 voci preimpostate; la versione che clona è a parte | ~1 GB GGUF + 0,45 GB | **secondo da provare**; verificare la regia sulla voce clonata |
| Fish Audio Drama 3 (35B, 3B attivi) | Fish Community: commerciale limitato; alcuni codec hanno una licenza di sola ricerca | 83 lingue, italiano da confermare | tag inline, fino a 16 personaggi | 22-40 GB | il più vicino a v4 (~1280), ma pesante |
| Breeze TTS 2 | non commerciale, uscite comprese | non dichiarato | direzione della voce | ~8-14 GB, solo NVIDIA | escluso |
| ZONOS3-Small | Apache-2.0 | da confermare | tag per risate, pause, pronuncia | 40-73 GB | troppo grande; non ancora rifinito |
| Chatterbox | MIT | sì | sola intensità | ~4 GB | abbandonato ad agosto 2026 |
| XTTS v2, F5-TTS | non commerciale | — | — | — | esclusi |

**Prova d'ascolto (28/12/2026, sei battute, due personaggi, giudizio dell'utente)**: nessuno dei due sostituisce il servizio a pagamento.

| Modello | Giudizio | Testo riconosciuto | Costo sul solo processore (2 core) |
|---|---|---|---|
| Eleven v4 | riferimento | corretto | ~50 crediti a battuta |
| VoxCPM2 | tra una voce robotica e un cronista sportivo | corretto | 25-90 s a battuta |
| Qwen3-TTS VoiceDesign, descrizioni in inglese | più naturale, ma accento straniero ed enfasi esagerata | corretto | 25-60 s a battuta |
| Secondo giro: Qwen3-TTS, descrizioni in italiano, con e senza legami scritti | 1 versione buona su 17 (una battuta commossa); Eleven v4 6 su 6 | corretto | 35-75 s a battuta |

- La trascrizione automatica approva anche voci bocciate all'ascolto: controlla le parole, non la recitazione né l'accento.
- Descrivere voce e regia **nella lingua della battuta** e con intensità misurata: le descrizioni in inglese con toni forti riducono l'enfasi ma l'accento straniero resta.
- **Le parole vanno legate nella frase**: un modello può dire bene ogni parola e suonare straniero. Con i modelli che leggono solo testo semplice l'alfabeto fonetico non serve: i legami si scrivono nel testo mandato alla voce, mai in quello a schermo. `rstool.py voice phrase "<battuta>"` applica le regole della lingua (italiano: raddoppiamento, "più ggrande"; tabelle in `phrase.py`, una per lingua). Non raddoppiare "qu" (letto male). Va confrontato ogni volta con la versione senza: con Qwen3-TTS **non ha aiutato** (accento uguale, parole troppo scandite): da riprovare solo su un modello che già pronuncia bene.
- Emozioni come "complice" o "spaccone" possono suonare losche o da ubriaco: descrivere anche il ritmo e la limpidezza della voce.
- **Poca memoria** (VoxCPM2 in 6 GB): costruire i livelli senza pesi (`device='meta'`), agganciarli al file con `assign=True`, copiarne in memoria circa metà, cache del contesto a 2048. Con tutti i pesi letti dal file la cache del disco non basta e ogni passo è 7 volte più lento.

**Metodo di prova** (prima di cambiare fornitore):
1. sei battute diverse per emozione: neutra, sarcastica, arrabbiata, sussurrata, esitante, con risata; almeno due personaggi;
2. stessa voce per tutte le battute dello stesso personaggio: si inventa la voce una volta, poi si clona quel campione con le indicazioni di stile;
3. ascolto a pari LUFS con `rstool.py review listen <json>`: una pagina da pubblicare in privato, con giudizio, difetti e nota per versione (dal telefono i file sciolti sono scomodi);
4. misure: trascrizione automatica uguale al copione, durata entro il tempo a schermo, somiglianza della voce tra battute;
5. criteri dell'utente: intonazione, enfasi, accento italiano senza cadenza straniera, stabilità del personaggio.

**Soluzione mista** possibile: protagonisti e scene forti con il servizio a pagamento, comparse e descrizioni in locale. Mai due fornitori per lo stesso personaggio.
Le voci si inventano da una descrizione: mai clonare una persona reale senza il suo consenso.

**Addestrare un modello proprio**: le uscite di ElevenLabs non si possono usare. La Prohibited Use Policy (elevenlabs.io/use-policy, letta il 28/12/2026) vieta di addestrare o migliorare modelli di IA con il servizio o con le sue uscite, anche solo inserendole in una raccolta di dati. Fonti possibili: raccolte di parlato con licenza adatta (controllarla per ognuna), oppure registrazioni di una persona consenziente. Leggere sempre la stessa clausola prima di usare qualunque servizio come maestro.

Traccia per un adattamento lecito (fonti lette il 28/12/2026, nessun addestramento ancora provato):
- base: VoxCPM2, Apache-2.0, con adattamento leggero (LoRA) documentato: ~20 GB di memoria video, contro ~40 dell'addestramento completo; 5-50 brani audio per una voce, 50-500 per uno stile;
- accento: Multilingual LibriSpeech italiano (CC BY 4.0, ~280 ore di audiolibri di lettori volontari): lettura, non recitazione;
- emozione: Emozionalmente (CC BY 4.0, 6.902 brani di 431 attori dilettanti, 7 emozioni) ma 18 sole frasi, 16 kHz e microfoni di casa: può abbassare la qualità;
- la recitazione da doppiaggio non è coperta: serve una persona consenziente;
- si parte da una prova piccola, con le stesse sei battute e la stessa pagina d'ascolto; si continua solo se l'accento migliora.
