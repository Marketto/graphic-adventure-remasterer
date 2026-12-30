# Pipeline deterministica degli sprite

Dettaglio della skill `hd-graphics`. È la **base ingrandita**, non la consegna: la consegna è il ridisegno (`hd-graphics-pose-e-luci.md`).

- Pipeline (`gfx.remaster_sprite`), quella che ha funzionato meglio in pratica:
  1. riquadro utile; i colori fuori sagoma si allargano da quelli di bordo, così il colore
     trasparente non entra nell'upscaler;
  2. upscaler (Real-ESRGAN anime 6B) a 4x e riduzione BOX; senza modello, Scale2x/3x sugli indici;
  3. **contorno smussato**: la sagoma è il livello 0,5 della maschera originale sfocata
     (σ = 0,65 px a 1x, lo stesso campo dell'alpha del motore), con antialiasing;
  4. **inchiostro**: dove il bordo originale è scuro (luminanza sotto ~0,6 volte l'interno) si
     ridipinge lungo il bordo smussato una fascia spessa come il contorno originale (misurato in
     px a 1x, di solito ~1, × scala), con antialiasing e nel colore del contorno originale;
     linee interne e colori restano quelli dell'upscaler. `--no-ink` per confrontare;
  5. **colori fuori sagoma riempiti** allargando quelli di bordo (box blur a raggi 2-16): niente
     frange scure dove l'alpha sfuma.
  Formato: **PNG** con l'alpha, l'unico che il Layer comune usa per gli sprite. Limite del Layer
  comune: disegna i pixel HD di uno sprite solo dentro i blocchi dei pixel originali dello
  sprite, quindi la sfumatura che esce dalla sagoma originale viene tagliata e un JPEG (senza
  alpha) torna a scalini. Per contorni pienamente morbidi serve un aggancio nel motore che
  ricostruisca l'alpha dalla maschera originale anche nei blocchi vicini (come nel progetto di
  riferimento); solo allora `--format jpg` ha senso.
- Una resa "cinematografica" calcolata dalla sagoma (ombra cel-shading, luce di bordo) era stata
  approvata e poi **abbandonata**: creava ombre e macchie scure. Prima di cambiare modello,
  isola quale passo della pipeline causa il difetto (prova `--no-ink`, poi senza `--model`).
