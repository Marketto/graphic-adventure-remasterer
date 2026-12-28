# Sprite HD tramite buffer degli id

- **Chiave di un fotogramma**: CRC32 di larghezza, altezza e pixel decodificati. È indipendente dal file e dalla posizione.
- **Buffer degli id**: i blitter originali (senza maschera, con maschera, scalato) scrivono per ogni pixel `slot<<20 | sx<<10 | sy` in un buffer grande quanto il backbuffer. La composizione campiona lo sprite HD nel pixel sorgente corrispondente.
  - Perché: maschere di priorità, clipping, scala prospettica e occlusione si ereditano gratis dal blitter originale, senza reimplementarli.
- **Due livelli** (sprite in cima e sprite sotto): i bordi semitrasparenti di uno sprite HD si fondono con l'immagine HD dello sprite sotto, non col pixel ingrandito. Evita gli scalini tra testa e corpo che cambiano a ogni fotogramma.
- **Bordi**: l'alpha si ricava dalla maschera originale sfocata (gaussiana σ≈0,65 px), campionata bilineare, con soglia morbida stretta. Gli scalini diventano curve. Dove l'alpha HD è 0 si vede l'HD sottostante. L'alpha dei JPEG si ricostruisce dalla sagoma (bilineare + smoothstep 0,3–0,7).
- **Prospettiva**: uno sprite scalato si ricampiona bilineare nella posizione esatta, invece di ripetere o saltare righe come l'originale. Uno slot per disegno.
- **Ripiego**: se un colore del fotogramma non è mappabile sulla palette corrente, si usa lo sprite originale.
- **Sagoma propria**: un personaggio ridisegnato non ricalca i pixel originali. Al blitter originale si dà il fotogramma riempito dove l'immagine HD disegna (colore del vicino di riga): maschere e occlusione restano ereditate. Senza, il disegno viene ritagliato a scalini.
- **Una palette per stanza** (giochi a 16-32 colori): i colori del personaggio cambiano di poco da una stanza all'altra (misurato: 18 colori su 18 variano, su 69 stanze). Seguire ogni voce produce macchie, rinunciare riporta l'originale quasi ovunque. Funziona tenere i colori HD e moltiplicarli per la luce media della stanza, con gli effetti calcolati solo rispetto all'ingresso in stanza.
- **Cosa c'è sotto il bordo**: se tra personaggio e fondale c'è un oggetto senza versione HD (una tenda, una porta chiusa), fondere con il fondale HD fa vedere attraverso l'oggetto. Va ricordato il pixel che c'era prima di disegnare.
- **Pezzi di fondale dentro gli sprite**: la regola "se lo sprite mostra lo stesso colore del fondale, usa il fondale" buca i personaggi quando i colori sono pochi. Mai applicarla ai personaggi.
- **Cache** in memoria limitata (96 MB). Un'opzione da sviluppatore scarica i fotogrammi visti, per alimentare la pipeline di rimasterizzazione (vedi `fuzz` nel §13).
