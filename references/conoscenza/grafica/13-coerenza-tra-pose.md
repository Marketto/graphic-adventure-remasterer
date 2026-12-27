# Coerenza del personaggio tra pose: stessa mano, stesse misure, stesse scritte

Ricavato da sei giri di revisione su due personaggi. Procedura: `../../skill-dettagli/hd-graphics-pose-e-luci.md`.

- **Un foglio, un modello.** Fronte e profilo fatti con metodi o modelli diversi sembrano di due autori, anche se ognuno è bello. Incollare un volto su un corpo già disegnato dà una "testa appiccicata". Fronte e profilo nascono nello stesso foglio (768x640), poi ogni posa nuova si disegna con il fronte approvato come riferimento.
- **L'altezza totale non si confronta.** A passo aperto o con gli arti flessi una figura è naturalmente più bassa. Allungarla per farla tornare alta come il fronte ha prodotto gambe più lunghe del 4-8%. Si misura ogni segmento tra le articolazioni; l'altezza viene dalla posa. Controprova: nel gioco la stessa posa era al 97% del fronte, il disegno corretto è risultato al 96%.
- **Gli errori si nascondono negli arti.** A occhio il profilo sembrava giusto, e un avambraccio era una volta e mezza quello del fronte. Tolleranza usata: 6%, vicina all'errore di chi segna le articolazioni a mano.
- **Rapporti tra personaggi**: si misurano sui fotogrammi originali, tutti nella stessa posa ferma, con un personaggio di riferimento. Un pixel su 60 vale l'1,6%: differenze più piccole non sono informazione. Controllare anche il rapporto tra le teste.
- **Postura e segni distintivi valgono da ogni lato** (gobba, ciuffo, cicatrice): il modello li perde di profilo se la guida non li mostra. Si guardano gli sprite originali di quella vista e si disegnano nella guida.
- **Scritte e disegni sui vestiti**: messi a mano sembrano adesivi. Un busto 3D misurato (larghezze dal fronte, profondità dal profilo) con il disegno di fronte come texture dà lo scorcio giusto. L'angolo si ricava da un segno sull'asse, come la fibbia. Poi una passata di ridisegno aggiunge contorno e pieghe.
- **La guida conta più del prompt.** Una guida approssimativa ma con posizioni e misure giuste viene ripulita bene; una zona lasciata vuota da riempire resta vuota o viene inventata.
- **Il modello cambia cose non richieste**: colori dei vestiti, posa di un braccio, medaglioni con il ritratto copiato dal riferimento. Dopo ogni passata si confronta con la guida, si riprendono da lì le parti cambiate e si riportano i colori alla posa approvata.
- **Colori: si somma, non si moltiplica.** Un guadagno calcolato su un canale vicino a zero (il blu dei capelli rossi) tinge di viola tutte le linee.
