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
6. **Si mostra tutto**, difetti compresi, con tempi misurati e stima per il lavoro completo. Poi una domanda sola: **va bene, o vuoi cambiare qualcosa?**
   `project set trial.samples '["..."]' trial.status mostrate`.
7. **Risposta**: `project decide "prove: ..." "motivo"`, poi
   - *da cambiare*: `project set trial.status "da cambiare"`, si corregge la ricetta e si rifanno **gli stessi campioni**, per poter confrontare;
   - *va bene*: ricetta in `trial.recipe`, `project set trial.status approvate`, e si passa al piano;
   - *non ne vale la pena*: l'area si toglie da `goal.areas` e resta com'è.
Un'area aggiunta dopo ha le sue prove: `trial.status` torna `mostrate`. I campioni con servizi a pagamento seguono preventivo e approvazione come ogni spesa.
Il silenzio non è un'approvazione.
