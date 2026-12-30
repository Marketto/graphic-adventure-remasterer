# Prove prima del piano completo

Dettaglio della skill `remaster-orchestrator`, Fase 1c. Servono a decidere **se il risultato piace**, prima di spendere ore di calcolo.
Vale per un remaster nuovo e per l'aggiornamento di uno esistente.

1. **Campioni**: 2-3 per area scelta, presi tra i casi difficili e diversi (per gli sfondi: un interno pieno di dettagli, una scena con scritte, una scura).
   Una prova sul caso facile non dice niente.
2. **Formato finale**, non un ritaglio comodo: gli sfondi larghi quanto il formato più largo richiesto (20:9 per il telefono, il 16:9 è il centro) e con la
   proporzione dei pixel già corretta nella guida data al modello; alla fine si riportano alle misure del motore.
3. **Ricetta intera**: gli stessi passi che avrà il lavoro completo. Se ne provi due, cambia una cosa per volta.
4. **Nel gioco**, su una copia: con personaggi, scritte e fumetti sopra. È lì che si vede se il nuovo stona con ciò che non è cambiato. Senza motore
   si montano a mano, e lo si dichiara.
5. **Confronto**: originale, versione attuale (se c'è) e nuova, stessa inquadratura, intero e ingrandito. Prima li guardi tu: cose inventate, sparite o cambiate.
6. **Si mostra nel report**, non con immagini sciolte in chat: `report init` se non c'è ancora, poi `report items` con una voce per campione e formato,
   `group` "Prove". `before` è l'originale; per un aggiornamento una seconda voce mette in `before` il remaster attuale. In `note` i difetti che hai
   visto, i tempi misurati e la stima per il lavoro completo. `report build`, pubblicazione privata, link in chat. La domanda
   sta **sulla pagina**, una per campione (`report ask`): **va bene, o vuoi cambiare qualcosa?** Le risposte arrivano con `report notes`; `project next` serve solo se la
   pagina non si può usare.
   `project set trial.samples '["..."]' trial.status mostrate`.
7. **Risposta** (con le segnalazioni toccate sulla pagina, `report notes`): `project decide "prove: ..." "motivo"`, poi
   - *da cambiare*: `project set trial.status "da cambiare"`, si corregge la ricetta e si rifanno **gli stessi campioni**, per poter confrontare;
   - *va bene*: ricetta in `trial.recipe`, `project set trial.status approvate`, e si passa al piano;
   - *non ne vale la pena*: l'area si toglie da `goal.areas` e resta com'è.
## Originale o remaster attuale (solo aggiornamenti)
Si chiede per ogni area scelta che è già rimasterizzata, e la risposta sta in `goal.sources`:
- **originale**: colori, grana e forme dell'autore, nessun difetto ereditato; si rifà tutto e si perdono i ritocchi fatti a mano, da elencare prima di
  chiedere. È il consiglio quando non piace lo stile attuale: un ridisegno partito da un ingrandito a contorni neri ne ha esagerato il tratto.
- **attuale**: tiene correzioni e scelte già approvate ed è più veloce; tiene anche i difetti. È il consiglio per ritocchi, aggiunte e cambi di formato.
- **Parti che nell'originale non esistono** (bande laterali, fotogrammi aggiunti): con `originale` si riprendono dal remaster attuale solo quelle, e
  il ridisegno uniforma l'insieme. Dillo nella domanda.
- **Nel dubbio** le prove si fanno in tutti e due i modi sugli stessi campioni, e l'utente sceglie guardando.
Il confronto dei colori e del contenuto si fa sempre con l'originale, da qualunque materiale si parta.

Un'area aggiunta dopo ha le sue prove: `trial.status` torna `mostrate`. I campioni con servizi a pagamento seguono preventivo e approvazione come ogni spesa.
Il silenzio non è un'approvazione.
