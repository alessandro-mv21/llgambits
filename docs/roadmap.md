# Traguardo 2 — combattimento manuale e laboratorio

**Direzione concordata il 25 settembre 2026. Sequenza e contenuti sotto proposti,
da confermare un incremento alla volta.**

## Risultato desiderato

Giocare una battaglia manuale con scelte di danno, sostegno, posizione e tempo;
creare abilità nella GUI usando le primitive disponibili; modificare parametri,
salvare contenuti e scenari, ripetere esperimenti e capire perché è successo
qualcosa. Il laboratorio diventa parte dello sviluppo del motore.

“Motore completo” significa completo per questo insieme di meccaniche e per
questo ciclo di lavoro. Il catalogo potrà continuare a crescere in seguito.

## Stato al 25 settembre 2026

- **2.1 chiuso.** Danno e cura, abilità su file ([formato](skills.md)), editor
  nella scheda Skills, uso in battaglia.
- **2.2 chiuso, tranne il replay.** Scenari su file ([formato](scenarios.md)),
  editor nella scheda Scenarios, abilità assegnate nello scenario. "Ripetere la
  stessa sequenza" (salvare e rigiocare i comandi) passa al 2.6.

## Prossimi passi concordati

1. **Piccoli debiti**, prima di 2.3:
   - ✓ CLI: introduzione generata dai dati (`render_intro`); descrizioni di
     eventi e skill condivise con la GUI in `src/describe.py`; tutto in inglese.
   - ✓ Attacco base: ora è la skill `attack` del catalogo; `attack_range` e
     `AttackCommand` sono stati rimossi. La differenza con le altre skill
     (posizione nella GUI, costi) arriverà con i costi in 2.3.
   - ✓ GUI: il filtro del registro è diventato "Skills only"; tolta la nota
     sulla statistica `attack`, che resta non usata dalla formula del danno.
   - Resta com'è `effects_from_def` con il suo `match`; si riconsidera con i
     destinatari degli effetti (2.4).
2. **2.3 Stati e tempo**, con le regole decise sotto.

## Decisioni per 2.3

- ✓ **Esito nel motore:** squadre fisse `Team.PLAYER`/`Team.OPPONENT`; una
  squadra perde quando sono KO tutti i suoi boss (`boss` nello scenario), o
  tutte le sue unità se non ne ha. Dopo la catena di effetti di un comando,
  `resolve_consequences` controlla prima l'esito (`BattleOutcome`,
  `BattleEndedEvent`; pareggio se perdono entrambe insieme), poi il KO
  dell'attore. A battaglia finita ogni comando è illegale; una battaglia già
  decisa non può iniziare.
- ✓ **KO dell'attore nel proprio turno:** il turno finisce subito, con un
  `TurnEndedEvent`.
- ✓ **Statistiche effettive:** `UnitStats` è la base (`unit.base_stats`), mai
  modificata; il valore effettivo è `unit.stat(Stat.X)`, da `apply_modifiers`
  (addizioni, poi moltiplicazioni percentuali in sequenza, arrotondamento una
  volta sola, limiti per statistica). `OUTGOING_DAMAGE` (danno inflitto) e
  `INCOMING_DAMAGE` (danno ricevuto) hanno base fissa 100 ed esistono solo come
  effetti temporanei; le differenze permanenti di danno andranno su
  una statistica come `DEFENCE`.
- ✓ **Stati:** un'unica `StatusDef` composita (modificatori, effetti periodici,
  `turns`, `consumed_by`), catalogo per ID; al massimo uno stato per tipo
  sull'unità, e riapplicarlo lo sostituisce. Il KO svuota gli stati; un'unità
  KO non ne riceve.
- ✓ **Durata in turni di chi porta lo stato:** all'inizio del suo turno
  (`StartTurnEffect`, anche per il primo turno con `begin_battle`) prima gli
  effetti periodici, poi il conteggio; a 0 lo stato scade. Uno stato con
  `consumed_by` vale per l'evento che lo consuma e poi viene rimosso.
- ✓ **KO all'inizio del turno:** `resolve_consequences` ripete esito e fine
  turno forzata finché l'unità di turno è viva o la battaglia è finita.
- ✓ **Formula del danno:** pipeline di `DamageStep`,
  arrotondando per difetto a ogni passaggio, con minimo 1:
  1. `base`: `ATTACK` effettivo della fonte × `power`% della skill, oppure %
     degli HP massimi del bersaglio (`MaxHpDamageDef`, usato dai veleni);
  2. `defence`: − `DEFENCE` effettiva del bersaglio (sottrattiva, dopo la base),
     solo per i colpi diretti. Posizione provvisoria: probabilmente cambierà;
  3. `multiplier`: il moltiplicatore globale, `OUTGOING_DAMAGE`% della fonte ×
     `INCOMING_DAMAGE`% del bersaglio insieme, arrotondato una volta. Gli
     indiretti usano solo `INCOMING_DAMAGE`.

  Colpi diretti e indiretti hanno formule separate in `damage.py`, per poterle
  cambiare in modo indipendente.

  Ogni colpo ha un `DamageKind`: `DIRECT` (skill) o `INDIRECT` (stati, in
  futuro ambiente). Gli indiretti non scalano con `ATTACK` e ignorano la difesa;
  il Marchio si consuma solo con i colpi diretti ricevuti (`HIT_RECEIVED`), un
  buff al prossimo colpo con quelli inflitti (`HIT_DEALT`). Il gradino (danno 1 quando la difesa supera il
  colpo) è voluto: le contromosse sono contenuti da provare nel laboratorio.
  Casualità, critici ed elementi verranno dopo, come passaggi aggiunti.
- ✓ **Stati nei contenuti:** file in `content/statuses/`, effetto `apply_status`
  nelle skill, scheda Statuses, stati e anteprima del danno nella scheda Battle
  (vedi [Stati](statuses.md)).
- ✓ **HP massimi modificabili:** gli HP attuali non vengono riscalati, solo
  abbassati al nuovo massimo (`HpCappedEvent`).
- **Da fare:** limite di durata della battaglia (tra le ultime cose).
- **Rimandato:** cooldown.

## Decisioni per 2.4

Ordine interno: ostacoli → bersaglio cella (bersaglio scelto distinto dai
destinatari degli effetti) → aree → spinta → percorsi espliciti (possono
slittare al 2.5, dove servono per i pericoli attraversati).

- ✓ **Ostacoli:** celle fisse dello scenario (`board.obstacles`), in `Board`
  perché non cambiano mai; il terreno che cambia in battaglia (superfici del
  2.5) starà in `BattleState`. Non si attraversano e non ci si ferma, non sono
  bersagli e **non bloccano le abilità** (niente linea di vista). Fuori board,
  ripetuti o sotto un'unità sono errori del file; un'unità murata è ammessa.
  Niente ostacoli distruttibili o creati in battaglia nel 2.4. Nella GUI:
  celle tratteggiate in Battle, clic sull'anteprima in Scenarios, `#` nella CLI.
- **Mira e area (2.4b e 2.4c insieme):** nel motore si mira sempre una cella.
  Una sola regola, `TargetingRule(side, max_distance, radius, requires_alive)`:
  - `radius` 0 (skill "su unità", come oggi): i destinatari sono l'unità sulla
    cella mirata, se rispetta `side`.
  - `radius` > 0 (skill ad area): le unità nel rombo attorno alla cella che
    rispettano `side`, quindi il fuoco amico è un dato della skill. In futuro
    anche effetti sulla cella stessa (superfici). Solo il rombo per ora.

  Per il giocatore i due casi si presentano in modo diverso (unità o celle
  evidenziate, secondo il raggio); per il motore sono lo stesso percorso.
  - Destinatari: unità vive nell'area che corrispondono a `side`, calcolate
    **una volta al lancio**; ordine per distanza dal centro, poi y, poi x.
  - Effetti in ordine "per effetto": il primo effetto su tutti i destinatari,
    poi il secondo. Chi va KO non riceve stati (regola già esistente).
  - Legalità in due livelli: le *candidate* sono tutte le celle della board
    entro `max_distance` (`Board.ball`, pura geometria); una candidata è una
    mira valida se ha destinatari, o se la skill ha un effetto che agisce sulla
    cella (nessuno per ora; superfici del 2.5). La logica di ogni tipo di mira
    sta solo nel calcolo dei destinatari, che per una cella senza nulla da
    colpire restituisce `[]`. Vale uguale per celle vuote e ostacoli.
  - Il comando porta sempre una cella (`target_position`), anche per le skill
    "su unità": una cella contiene al massimo un'unità.
  - `TargetSide` diventa un `Flag` (`SELF`, `ALLY`, `ENEMY`, combinabili); nei
    file una lista. Descrive solo il
    rapporto con chi lancia: condizioni sullo stato del bersaglio (HP, stati)
    sono vocabolario dei gambit o effetti condizionali, non filtri della mira.
    Caratteristiche fisse dell'unità (per esempio "volante") invece sì:
    quando serviranno, tag dell'unità e `side` in un filtro comune (tipo
    `UnitFilter`). Non ora.
  - `effects_from_def` resta per destinatario; cambia solo chi la chiama.
  - Passi: prima la rifattorizzazione senza cambiamenti visibili (Flag, comando
    con cella, `candidate_aims` e `recipients` in `targeting.py`), poi
    `radius` nella regola e ciclo su `Board.ball` in `recipients`.

## Incrementi proposti

| Passo | Motore e contenuti | Risultato nella GUI / criterio di uscita |
|---|---|---|
| 2.1 Abilità minime ✓ | Definizione, assegnazione alle unità, uso, danno e cura su un bersaglio | Creare due varianti, cambiare potenza/portata, salvarle e provarle senza modificare Python |
| 2.2 Scenari ✓ (replay in 2.6) | Configurazione validata di board, squadre, unità, statistiche e abilità | Creare, salvare, ricaricare e riavviare un incontro; ripetere la stessa sequenza |
| 2.3 Stati e tempo | Applicazione/rimozione, durata, rinnovo; Guardia e danno periodico come primi casi; cooldown | Vedere origine, valore, durata residua e scadenza; tararli nell'editor |
| 2.4 Spazio | Ostacoli, bersagli cella, aree e spinta; percorsi espliciti prima dei pericoli di attraversamento | Vedere area, percorso e destinazione forzata; provare collisioni e KO |
| 2.5 Interazioni | Una superficie pericolosa e una combo con stato consumabile | Comporre, ad esempio, Marchio + Detonazione e Spinta + Fuoco; leggere la catena di conseguenze |
| 2.6 Consolidamento | Piccolo catalogo, scenari di regressione e riproduzione delle prove | Giocare incontri completi, confrontare varianti e condividere un caso riproducibile |

Nessun passo attende un editor universale. In 2.1 bastano form per i tipi già
supportati; si ampliano insieme al motore. La persistenza minima delle abilità
entra già in 2.1. Il passo 2.2 estende il lavoro agli incontri.

Prima di 2.3 vanno risolti KO dell'attore nel proprio turno e ordine dei tick
(vedi *Decisioni per 2.3*).
Una risorsa aggiuntiva come mana è opzionale: introdurla quando permette una
scelta che il consumo dell'azione e il cooldown non rappresentano bene.
Anche manipolare speed e ritardo richiede una decisione esplicita sulla timeline.

## Catalogo dimostrativo proposto

- Attacco, colpo a distanza e cura: targeting e parametri.
- Guardia e Bruciatura: modificatori e durata.
- Spinta e abilità ad area: posizione e bersagli multipli.
- Marchio e Detonazione: preparazione e consumo di una condizione.
- Creazione di fuoco: interazione con board e movimento.

Non sono dieci classi di azione da implementare. Sono contenuti che dovrebbero
riusare pochi effetti. Nomi, numeri e assegnazioni ai ruoli restano da scegliere.

## Quando possiamo chiudere il traguardo

- [ ] Due squadre giocabili manualmente fino all'esito finale; almeno tre
  loadout con scelte differenti nel catalogo concordato.
- [ ] Dalla GUI si crea un'abilità nuova composta da primitive esistenti,
  si assegna a un'unità, si salva e si usa in una nuova battaglia.
- [ ] Si modificano potenza, portata, durata e cooldown dove supportati;
  gli input incoerenti sono rifiutati con motivi comprensibili.
- [ ] Si crea e ricarica uno scenario con posizioni, statistiche e contenuti.
- [ ] Ogni meccanica concordata ha un caso minimo, un caso limite e una prova
  visibile nel laboratorio. Il registro spiega costi, effetti, KO e scadenze.
- [ ] Una prova si riproduce con scenario, definizioni e comandi salvati;
  le versioni incompatibili sono segnalate.
- [ ] Almeno una partita mostra una scelta utile di sostegno/posizione o
  preparazione, oltre al danno immediato. Se manca, rivedere le regole o lo
  scenario prima di aggiungere altre abilità.

## Metodo per ogni incremento

1. Scrivere la regola, un esempio numerico e i casi limite.
2. Concordare quali parti sono codice e quali dati modificabili.
3. Implementare e verificare nel motore, secondo il percorso di apprendimento.
4. Esporre comandi, parametri, anteprime e risultati nella GUI.
5. Provare uno scenario piccolo; registrare osservazioni e correggere.
6. Aggiornare lo stato delle guide: proposto → implementato.

**Dopo questo traguardo:** gambit, spiegazione delle scelte, LLM, Godot.
Random controller utile ma non bloccante. Campagna, inventario, equipaggiamento,
altezze, facing, multiplayer, editor a nodi, scripting arbitrario, undo completo
e bilanciamento definitivo restano fuori dal perimetro iniziale.
