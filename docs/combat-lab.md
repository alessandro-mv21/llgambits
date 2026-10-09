# Laboratorio grafico ed editor

**Proposta per il traguardo 2.** Per avviare la GUI già disponibile vedere
[arena.md](arena.md). Oggi non esistono editor, salvataggi o anteprima degli effetti.

## Ciclo di lavoro

**Crea o duplica → modifica → valida → salva → prova → osserva → confronta.**

L'editor lavora su una bozza. Gli errori vengono mostrati accanto ai campi;
finché la bozza non è valida non diventa un contenuto utilizzabile. Una modifica
salvata si usa in una nuova partita, con reset esplicito dello scenario.
Le definizioni della partita aperta restano quelle caricate all'avvio.

## Viste da aggiungere progressivamente

| Vista | Informazioni e operazioni |
|---|---|
| Catalogo | Elenco, creazione, duplicazione, modifica e riferimenti alle abilità |
| Editor abilità | Targeting, portata, costi, lista ordinata effetti con parametri; riepilogo leggibile |
| Editor stati | Comportamenti supportati, durata e politica di riapplicazione, quando implementati |
| Scenario | Dimensioni, squadre, unità/posizioni/statistiche, abilità assegnate; poi ostacoli e superfici |
| Battaglia | Comandi disponibili e motivi di indisponibilità, scelta bersaglio e anteprima, conferma/annulla |
| Ispettore e registro | Stato iniziale/finale, costi, effetti, origine degli stati, tick, KO e timeline |

Partire con form e liste riordinabili. Un editor a nodi non serve per una
sequenza corta di effetti. Presentare solo opzioni realmente supportate;
campi avanzati possono essere espandibili senza nascondere i dati diagnostici.

La selezione di un bersaglio o la modifica di una bozza non esegue l'azione.
L'annullamento non spende risorse. La conferma invia il comando e il motore
lo valida sullo stato corrente, anche se era valido al momento dell'anteprima.

## Anteprima e osservabilità

Per ogni skill mostrare portata, destinatari, costo e risultato previsto dove
calcolabile. Le query e le formule appartengono al motore. Per conseguenze
composte si potrà eseguire il comando su una copia isolata dello stato, senza
alterare la partita, gli ID o l'eventuale generatore casuale reale.

Non mostrare come certo ciò che dipende da azioni future: l'ordine previsto
delle attivazioni può cambiare con KO, stati e scelte successive. Un'anteprima
parziale deve dire cosa include. Se arriverà casualità, decidere se mostrare
intervalli/probabilità o un risultato determinato da uno stato RNG copiato.

Il registro deve raggruppare per comando: attore, abilità e versione, selezione,
costi, conseguenze e valori effettivi. Quando arrivano catene complesse,
collegare effetti figli alla causa: “Movimento → ingresso nel fuoco → danno → KO”.
I testi leggibili restano nella presentazione; i fatti strutturati nel motore.

## Salvare e riprodurre una prova

Obiettivo entro fine traguardo:

- Scenario iniziale completo, comprese definizioni utilizzate e assegnazioni.
- Versione del formato e delle regole/contenuti; seed se c'è casualità.
- Sequenza dei comandi validi eseguiti e risultati attesi per i casi di regressione.
- Possibilità di ricaricare e ripetere la prova dall'inizio.

Un semplice ID della skill non basta se la sua definizione può essere modificata
successivamente. Conservare una copia dei contenuti usati, o riferimenti a
revisioni immutabili realmente disponibili. I formati sconosciuti e i riferimenti
mancanti vanno rifiutati con un messaggio; eventuali migrazioni sono esplicite.

Inizialmente bastano reset e ripetizione dei comandi. Undo, modifica libera
degli HP durante una partita e avanzamento per singolo effetto sono estensioni
successive: introdurrebbero ulteriori modi di cambiare o sospendere lo stato.

## Come provare una nuova meccanica

1. Scenario minimo: poche unità, condizioni che isolano l'effetto.
2. Variante del solo parametro studiato, mantenendo lo stesso stato iniziale.
3. Caso limite: KO, bordo, durata scaduta, costo insufficiente o bersaglio invalido.
4. Partita più ampia per capire se crea una scelta utile.

Scheda di playtest: domanda → configurazione → comandi → risultato atteso →
risultato osservato → decisione. Per esempio: “Un'area con fuoco amico
costringe a separare gli alleati senza rendere inutile l'attacco singolo?” La GUI agevola il confronto;
non occorre introdurre subito statistiche aggregate o ottimizzazione automatica.

Test del motore per legalità, ordine, casi limite e invarianti; test della
sessione per isolamento, reset e contenuti fissati alla partita; pochi test
browser per creazione/salvataggio/uso e selezione/annullamento. Ogni funzionalità
va anche letta e provata nell'interfaccia, oltre a verificare i dati prodotti.
