# Upscaler: modelli provati e scelta

Il confronto si fa su fogli numerati: 0 = originale, 1 = versione attualmente nel gioco, poi i candidati. Ci sono due batterie separate, una di 5 sfondi e una di 5 personaggi, perché il modello migliore per gli sfondi non è necessariamente il migliore per gli sprite. Tutti i modelli sono caricati con `spandrel`, con i pesi dalle release GitHub.

**Modello in uso: Real-ESRGAN anime 6B** (`RealESRGAN_x4plus_anime_6B.pth`, BSD-3-Clause) per fondali, bande, filmati e sprite. APISR, usato in passato, è **escluso**: gli autori destinano i pesi al solo uso accademico. Prima di adottare un modello si legge la licenza dei **pesi**, che può essere diversa da quella del codice; il registro è `references/modelli.json`.

Confronto rifatto su 3 fondali e 2 ritratti 320x200 e 96x93 (CPU a 2 core):

| Modello | Tempo relativo | Esito |
|---|---|---|
| Real-ESRGAN anime 6B | 1 | **Scelto.** Colori fedeli, tratti puliti, retinatura tolta, volti integri |
| APISR RRDB | 1,1 | Tratti più marcati, ma scurisce i contorni e altera colori e volti. Escluso per licenza |
| Real-ESRGAN x4plus | 2,9 | Più grana e dettaglio sui tetti e sul fogliame, contorni meno puliti |
| realesr-general-x4v3 | 0,16 | Vicino al primo; buono per anteprime |
| realesr-animevideov3 | 0,09 | Lascia la retinatura sui volti. Scartato |
| AnimeSharp V3 / V4 | — | Sfocati; il V4 cancella i volti. Scartati |

- **Togliere la retinatura prima dell'upscaler** (sfocatura σ 0,6 e filtro bilaterale) rende i ritratti più lisci, ma cancella dettagli fini come le tegole: solo su volti e ritratti, mai sui fondali.
- **Tempi**: ~70 µs per pixel d'ingresso, ~100 con le sovrapposizioni delle tessere.
- **Riduzione da 4x a 3x** con LANCZOS (BOX per gli sprite), poi JPEG q90 senza sottocampionamento della crominanza (4:4:4). Il 4:2:0 sporca i bordi colorati.
- **Lezione importante.** Sugli sprite le differenze tra modelli erano piccole: le macchie e le ombre scure venivano dal ritocco successivo, non dal modello. Prima di cambiare upscaler bisogna isolare quale passo della pipeline causa il difetto.
