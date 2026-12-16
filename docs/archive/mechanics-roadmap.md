# Meccaniche — vocabolario e decisioni

**Proposta per il traguardo 2.** I soli comportamenti già disponibili sono quelli
del [combattimento attuale](manual-combat.md). Ordine dei lavori nella [roadmap](roadmap.md).

## Azione, effetto, evento

- **Azione:** intenzione completa da validare, ad esempio usare Cura su Pluto.
- **Effetto:** operazione del motore, ad esempio recuperare HP al bersaglio.
- **Evento:** fatto osservato, ad esempio Pluto ha recuperato 2 HP ed è a 4/4.

Una skill può produrre più effetti, e ogni effetto zero o più eventi e figli.
Il numero di eventi non deve coincidere con quello degli effetti. Gli eventi
non sono blocchi che l'autore dispone per programmare l'abilità.

## Catalogo iniziale proposto

I nomi nuovi sono indicativi. Aggiungere solo le primitive richieste dal passo
che stiamo implementando.

| Categoria | Già presente | Estensione proposta |
|---|---|---|
| Comandi | `MoveCommand`, `UseSkillCommand`, `EndTurnCommand` | Selezione bersaglio oltre all'unità singola |
| Movimento | `MoveCommand` con percorso esplicito, un `MoveEffect` per passo | Costo di movimento per cella con le zone (2.5); movimento forzato rimandato |
| HP | `DamageEffect`, `KOEffect` | Cura; modificatori del danno quando arriva Guardia |
| Risorse | `SpendMoveEffect`, `SpendActionEffect` | Avvio cooldown; eventuale consumo risorsa aggiuntiva |
| Stati | — | Applicazione, rimozione, scadenza e consumo di uno stato |
| Board | — | Creazione/rimozione superficie; ostacoli iniziali nello scenario |
| Tempo | `EndTurnEffect` | Tick e scadenze; speed/ritardo solo dopo averne definito la semantica |

Eventi nuovi utili: cura effettiva e HP residui; stato applicato/rinnovato/rimosso
con motivo; cooldown avviato/scaduto; movimento forzato e collisione;
superficie creata/rimossa; conclusione della battaglia. Non è necessario
aggiungerli tutti all'inizio. Costi ed effetti devono restare leggibili nel
registro anche quando un effetto interno non emette un evento dedicato.

## Set di regole da discutere per primo

Proposta per 2.1:

| Aspetto | Proposta iniziale | Caso da verificare |
|---|---|---|
| Economia del turno | Una skill consuma `has_acted` e il suo `cost_ap`; movimento separato; a inizio turno si recuperano `ap_per_turn` AP fino a `max_ap`, prima dei periodici | Seconda skill rifiutata senza modifiche; skill troppo cara rifiutata |
| Danno | Importo intero non negativo configurabile; scaling da statistiche in un passo successivo | Danno oltre HP residui, valore zero, valore negativo invalido |
| Cura | Alleato vivo, includendo sé; cap a max HP; KO escluso | Cura eccedente, alleato a HP pieni, nemico e KO |
| Cura a HP pieni | Proposta: comando illegale se la skill contiene soltanto cura | Nessuna spesa dell'azione |
| Portata | Manhattan, bersaglio singolo, niente linea di vista inizialmente | Fuori portata e bordo |
| Assegnazione | Catalogo condiviso; ogni unità possiede un elenco esplicito di abilità | Skill esistente ma non posseduta |

Il caso di una skill composta con cura e altri effetti non va rifiutato soltanto
perché la cura da sola sarebbe inutile: la legalità deve descrivere l'intero
comando. Da decidere prima di abilitare quella composizione.

## Decisioni necessarie ai passi successivi

### Bersagli e ordine

Distinguere bersaglio scelto (unità/cella/sé) da destinatari degli effetti.
Per un'area decidere forma, centro, inclusione del centro e fuoco amico.
Stabilire se i destinatari sono fissati al lancio o ricalcolati dopo una spinta;
usare un ordine deterministico quando si applica a più unità.

La coda attuale risolve i figli prima del prossimo effetto originario. Quindi
un danno letale risolve il KO prima del successivo effetto della skill.
Definire esplicitamente cosa succede se quel successivo effetto richiede un
bersaglio vivo: saltarlo, usare una posizione memorizzata o rifiutare quella
composizione in fase di authoring. Non usare la cura come resurrezione implicita.

### Durate, cooldown e modificatori

“Due turni” è ambiguo: indicare di quale unità, a inizio o fine attivazione,
e se conta quella in corso. Ogni stato deve dichiarare momento del tick,
scadenza e politica di riapplicazione (rinnovo, sostituzione o accumulo).
Iniziare con poche politiche supportate e mostrare solo quelle nell'editor.

Per esempio, se scegliamo Bruciatura a fine delle prossime due attivazioni,
scrivere una sequenza applicazione → primo tick → secondo tick → rimozione;
aggiungere il caso di applicazione durante il turno del bersaglio. È un esempio
da concordare, non una durata già fissata nel gioco.

Cooldown: definire esattamente quando diminuisce e quando la skill torna
disponibile. Un valore “1” deve avere un esempio che ne renda inequivocabile
l'effetto. Speed: decidere separatamente se modifica il tempo già pianificato
e come si torna alla velocità normale. La timeline attuale non risolve queste scelte.

### Posizione e ambiente

Camminare, essere spinti e teletrasportarsi possono condividere una mutazione
di posizione ma hanno legalità e conseguenze differenti. Una spinta non spende
il movimento del bersaglio. Definire comportamento contro bordo, muro o unità;
il danno da collisione è una scelta di design, non implicito nella spinta.

Prima del fuoco sul percorso serve sapere quali celle si attraversano e in
quale ordine. Decidere se l'ingresso causa danno, stato o entrambi, e se conta
anche quando forzato. Fermare il percorso in caso di KO richiede gestione del
turno dell'attore. Tenere distinta la superficie della cella da un'entità
occupante: una roccia distruttibile potrà richiedere un modello diverso dal muro.

### Esito e costi

Proposta: validare tutto l'input prima di applicare effetti, pagare una sola
volta per uso, risolvere tutta la catena e poi determinare l'esito. Documentare
come trattare KO dell'attore, morte di entrambe le squadre e selezione del
prossimo attore quando la timeline è vuota. Prima di danni periodici questi
casi devono avere regole e test: oggi `defeated_team()` restituisce una sola squadra.

## Scheda da compilare per ogni nuova meccanica

1. Scelta tattica che rende possibile, esempio e controesempio.
2. Input e condizioni di legalità; cosa viene consumato e quando.
3. Effetti ordinati, figli, modifiche allo stato ed eventi osservabili.
4. Bersagli, KO, durata, riapplicazione e interazioni con meccaniche esistenti.
5. Parametri modificabili nell'editor e loro vincoli.
6. Scenario minimo, risultato atteso e caso limite.
7. Informazioni mostrate prima e dopo il comando nella GUI.

Esempio futuro: Marchio si applica a un nemico; Detonazione lo consuma una volta
e provoca un effetto aggiuntivo. Prima di implementare scegliere proprietario
del Marchio, scadenza, ordine consumo/danno/area, e comportamento dopo KO.
Questo introduce una condizione circoscritta e verificabile; un linguaggio
generico di condizioni e reazioni può aspettare necessità concrete.
