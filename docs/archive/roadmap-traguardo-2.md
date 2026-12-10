# Traguardo 2 — combattimento manuale e laboratorio

> **Archiviata il 9 dicembre 2026.** Piano e decisioni dei traguardi 1–2 fino al
> 13 ottobre 2026. Le decisioni marcate ✓ descrivono ancora il motore, finché la
> revisione della fase 1 non le riassorbe nella specifica. Piano corrente:
> [roadmap](../roadmap.md).

**Direzione concordata il 25 settembre 2026. Sequenza e contenuti sotto proposti,
da confermare un incremento alla volta.**

## Risultato desiderato

Giocare una battaglia manuale con scelte di danno, sostegno, posizione e tempo;
creare abilità nella GUI usando le primitive disponibili; modificare parametri,
salvare contenuti e scenari, ripetere esperimenti e capire perché è successo
qualcosa. Il laboratorio diventa parte dello sviluppo del motore.

“Motore completo” significa completo per questo insieme di meccaniche e per
questo ciclo di lavoro. Il catalogo potrà continuare a crescere in seguito.

L'obiettivo è il **motore**, non il game design: ogni incremento aggiunge
meccaniche (primitive del motore e loro supporto in file ed editor). Le abilità
nominate qui, come Marchio + Detonazione o il Fuoco, sono **esempi** di ciò che
il motore deve permettere di comporre comodamente dal laboratorio, non
contenuti da realizzare. Un incremento è chiuso quando l'esempio si può
costruire, non quando esiste nel catalogo.

## Stato al 6 ottobre 2026

- **2.1 chiuso.** Danno e cura, abilità su file ([formato](../skills.md)), editor
  nella scheda Skills, uso in battaglia.
- **2.2 chiuso, tranne il replay.** Scenari su file ([formato](../scenarios.md)),
  editor nella scheda Scenarios, abilità assegnate nello scenario. "Ripetere la
  stessa sequenza" (salvare e rigiocare i comandi) passa al 2.6.
- **2.3 chiuso, tranne il cooldown** (rimandato). Stati, inizio turno, formula
  del danno, stati come contenuti; vedi *Decisioni per 2.3*.
- **2.4 chiuso.** Ostacoli, mira su cella, aree; la spinta è rimandata. Vedi
  *Decisioni per 2.4*.
- **Punti azione (2 ottobre).** Costo in AP delle skill, `max_ap` fisso,
  `ap_per_turn` modificabile dagli stati e recuperato a inizio turno prima dei
  periodici, effetto `gain_ap`; `has_acted` resta.
- **Rimozione di stati (6 ottobre).** Effetto `remove_status`: toglie uno stato
  al bersaglio con motivo `consumed`, nulla se non ce l'ha; vale anche nei
  periodici. Il catalogo rifiuta gli stati sconosciuti anche nei periodici.
- **2.5 chiuso nel motore (6 ottobre).** Percorsi espliciti e zone (Z1-Z4):
  vedi *Decisioni per 2.5* e [Zone](../zones.md).
- **Elementi e resistenze (7 ottobre).** `element` sugli effetti di danno
  (`physical`, `fire`, `ice`, `lightning`, `wind`), una resistenza per
  elemento non fisico come stat. Decisioni: il fisico è ridotto solo da
  `DEFENCE` (che è la sua resistenza, oggi sottrattiva), gli altri elementi
  solo dalla loro resistenza, nel passaggio `element`, anche per gli
  indiretti; resistenza 100 lascia comunque il minimo di 1 e il colpo conta
  come colpo; `DamagedEvent` riporta l'elemento. Vedi
  [Elementi](../skills.md#elementi).
- **Roll e critici (7 ottobre).** Solo per i colpi diretti. Roll uniforme tra
  `ROLL_MIN` e `ROLL_MAX` %, critico con probabilità `CRIT_CHANCE` (stat
  0-100, base `crit_chance` in `UnitStats`, default `DEFAULT_CRIT_CHANCE`) che
  moltiplica per `CRIT_MULTIPLIER` %; parametri in `config.py`, valori
  provvisori. I tiri vengono da `BattleState.dice` (`Dice`, creato dal seed,
  `DEFAULT_SEED` se non indicato): stesso seed e stessi comandi danno la stessa
  battaglia, e una copia dello stato ha dadi propri. `compute_damage` riceve i
  tiri già estratti (`DamageRoll`) e resta senza casualità; li estrae
  `DamageEffect` con `draw_roll`. L'anteprima della GUI chiama il motore con
  roll centrale, minimo e massimo, senza critico: "−15 13–16".
- **Destinatario degli effetti e perdita di HP (7 ottobre).** `recipient`
  (`targets`/`self`) su ogni effetto non di cella, solo nelle skill: `self`
  va a chi usa la skill una volta sola e non rende valida una mira. Nuovo
  effetto `lose_hp` (`LoseHpDef`, % degli HP massimi): non è danno, non conta
  come colpo, può mandare KO. Il prezzo in HP di una skill è `lose_hp` con
  `recipient: self`, non un campo della skill; se manda KO chi la usa, il
  resto della skill si applica comunque. Vedi
  [Destinatario](../skills.md#destinatario).

## Prossimi passi concordati

1. **2.5 Interazioni**: meccaniche del motore che reagiscono tra loro. Ogni
   punto va prima deciso (se aggiungerlo, regola, esempio numerico, casi
   limite):
   1. ✓ percorsi espliciti: il movimento attraversa celle in ordine, e il
      motore sa quali;
   2. ✓ celle con effetti (zone): terreno che cambia in battaglia, creato da
      skill o presente nello scenario, con durata ed effetti su chi entra o
      sosta (esempio: il fuoco sul percorso);
   3. ~~condizioni sugli stati~~: rimandate (vedi *Rimandati*); fatta solo la
      rimozione esplicita (`remove_status`).
2. **2.6 Consolidamento:** catalogo a incontri tematici, scenari di
   regressione, replay dei comandi, limite di durata della battaglia, test del
   browser da aggiornare.
3. Poi i gambit (vedi il [percorso a lungo termine](../scratchpad/Note.md)).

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
- ✓ **Destinatari per effetto (9 ottobre):** `TargetingRule` ed
  `EffectRecipient` sono stati sostituiti. La skill ha `max_distance` (dove si
  mira) e `area` (le celle attorno alla mira); ogni effetto è uno
  `SkillEffect(on, effect)`, con `on` tra `UnitsInArea(side, requires_alive)`,
  `SkillUser` e `CellsInArea`. `EffectDef` dice solo cosa fa. Una mira è
  valida se almeno un effetto non `user` vi ha un destinatario. Vocabolario:
  mira (`aim`), area, destinatari; `TargetSide` → `Relation`,
  `target_position` → `aim`. Vedi [Abilità](../skills.md#destinatari).
- ✓ **Durata sull'effetto (9 ottobre):** `turns` è uscito da `StatusDef` e
  `ZoneDef` ed è passato su `ApplyStatusDef`, `CreateZoneDef` (obbligatorio,
  `null` per nessun limite) e sulle zone dello scenario (`ZonePlacement`,
  facoltativo). Riapplicare uno stato tiene la durata maggiore tra i turni
  rimasti e quelli nuovi; una zona nuova sostituisce la vecchia, durata
  compresa. Vedi [Stati](../statuses.md) e [Zone](../zones.md).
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
     solo per i colpi diretti fisici. Posizione provvisoria: probabilmente
     cambierà. Per gli altri elementi, al suo posto (anche negli indiretti),
     `element`: − la resistenza del bersaglio all'elemento, in percentuale;
  3. `roll`: × il roll estratto, tra `ROLL_MIN` e `ROLL_MAX` %; solo diretti;
  4. `multiplier`: il moltiplicatore globale, `OUTGOING_DAMAGE`% della fonte ×
     `INCOMING_DAMAGE`% del bersaglio insieme, arrotondato una volta. Gli
     indiretti usano solo `INCOMING_DAMAGE`;
  5. `crit`: × `CRIT_MULTIPLIER` %, solo per i colpi diretti critici.

  Colpi diretti e indiretti hanno formule separate in `damage.py`, per poterle
  cambiare in modo indipendente.

  Ogni colpo ha un `DamageKind`: `DIRECT` (skill) o `INDIRECT` (stati, in
  futuro ambiente). Gli indiretti non scalano con `ATTACK` e ignorano la difesa;
  il Marchio si consuma solo con i colpi diretti ricevuti (`HIT_RECEIVED`), un
  buff al prossimo colpo con quelli inflitti (`HIT_DEALT`). Il gradino (danno 1 quando la difesa supera il
  colpo) è voluto: le contromosse sono contenuti da provare nel laboratorio.
  Elementi, roll e critici sono stati aggiunti il 7 ottobre come passaggi.
- ✓ **Stati nei contenuti:** file in `content/statuses/`, effetto `apply_status`
  nelle skill, scheda Statuses, stati e anteprima del danno nella scheda Battle
  (vedi [Stati](../statuses.md)).
- ✓ **HP massimi modificabili:** gli HP attuali non vengono riscalati, solo
  abbassati al nuovo massimo (`HpCappedEvent`).
- **Da fare:** limite di durata della battaglia (tra le ultime cose).
- **Rimandato:** cooldown (vedi *Rimandati*).

## Decisioni per 2.4

**2.4 chiuso il 29 settembre 2026** con ostacoli, mira su cella e aree. Il
movimento forzato (spinta) è rimandato a dopo il traguardo (vedi *Rimandati*);
i percorsi espliciti passano al 2.5, dove servono per le superfici attraversate.

- ✓ **Ostacoli:** celle fisse dello scenario (`board.obstacles`), in `Board`
  perché non cambiano mai; il terreno che cambia in battaglia (superfici del
  2.5) starà in `BattleState`. Non si attraversano e non ci si ferma, non sono
  bersagli e **non bloccano le abilità** (niente linea di vista). Fuori board,
  ripetuti o sotto un'unità sono errori del file; un'unità murata è ammessa.
  Niente ostacoli distruttibili o creati in battaglia nel 2.4. Nella GUI:
  celle tratteggiate in Battle, clic sull'anteprima in Scenarios, `#` nella CLI.
- **Mira e area (2.4b e 2.4c insieme):** nel motore si mira sempre una cella.
  ✓ Una sola regola, `TargetingRule(side, max_distance, requires_alive,
  targeting_area)`; l'area (`TargetingArea`) ha una forma e un raggio:
  - `point` (predefinita, raggio 0, skill "su unità", come prima): i
    destinatari sono l'unità sulla cella mirata, se rispetta `side`.
  - `ball` (rombo) e `cross` (riga e colonna), raggio ≥ 1: le unità nell'area
    che rispettano `side`, quindi il fuoco amico è un dato della skill. In
    futuro anche effetti sulla cella stessa (superfici).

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
  - ✓ Fatto in due passi: rifattorizzazione (Flag, comando con cella,
    `candidate_aims`/`recipients`/`valid_aims`), poi aree (`area_cells`,
    `Board.ball`/`Board.cross`). Nel laboratorio: forma e raggio nell'editor,
    anteprima dell'area e dei danni al passaggio del mouse, skill `blast`.

## Decisioni per 2.5

Ordine: prima i percorsi espliciti, poi le zone (celle con effetti), che li
usano per l'entrata e il costo di movimento.

- **Percorsi (decisi il 6 ottobre):** `MoveCommand` porta il percorso, le celle
  attraversate in ordine dalla prima dopo la partenza alla destinazione.
  Celle adiacenti in sequenza, dentro la board, senza ostacoli né unità, senza
  ripetizioni (partenza compresa), lunghezza ≤ `MOVEMENT_RANGE`. Il motore
  offre il percorso più corto con parità deterministica come default per GUI e
  CLI; la GUI permette di cambiarlo. Il movimento si applica un passo alla
  volta, con un `MovedEvent` per passo; un'unità KO a metà percorso si ferma lì.
- ✓ **Z4 fatto il 6 ottobre:** `CellEffectDef`/`CreateZoneDef`, applicati a
  ogni cella libera dell'area nell'ordine della skill; la zona nuova
  sostituisce la vecchia e fa scattare `on_enter` su chi c'è sopra (anche KO,
  ogni effetto decide); mire valide anche su celle vuote per le skill con
  effetti di cella; effetti di cella ammessi solo nelle skill.
- ✓ **Z3 fatto il 6 ottobre:** `Board.shortest_path` e `reachable_positions`
  condividono una ricerca Dijkstra con costi per cella; `targeting.move_costs`
  e `path_cost`; `MoveCommand` confronta il costo con `MOVEMENT_RANGE`.
- ✓ **Z2 fatto il 6 ottobre:** `MoveEffect` restituisce come figli gli
  `on_enter` della cella in cui entra; un KO ferma il percorso lì.
- ✓ **Z1 fatto il 6 ottobre:** `ZoneDef`/`Zone`, `state.zones`, conteggio a
  ogni inizio turno (`AdvanceZonesEffect`), `ZoneStayEffect` dopo gli stati,
  zone senza fonte nello scenario, scheda Zones, pennello negli scenari; vedi
  [Zone](../zones.md). La zona tiene i turni rimasti (`remaining_turns`) invece di
  una scadenza assoluta, con la stessa regola.
- ✓ **Percorsi fatti il 6 ottobre** (`MoveCommand.to`, un `MoveEffect` per
  passo, anteprima e scia animata nella GUI).
- **Zone (decise il 6 ottobre), in quattro passi:** Z1 definizione, stato,
  orologio, scadenza, `on_stay`, zone nello scenario; Z2 `on_enter` lungo il
  percorso; Z3 `move_cost` con Dijkstra; Z4 creazione da skill.
  - `ZoneDef(id, name, on_enter, on_stay, turns, move_cost)` come contenuto,
    gemello di `StatusDef`; effetti = gli stessi `EffectDef`, applicati come
    indiretti.
  - `state.zones` per cella: una zona per cella, la nuova sostituisce la
    vecchia, niente zone sugli ostacoli. Crearla sotto un'unità non conta come
    entrata.
  - **Orologio:** contatore dei turni iniziati; una zona con `turns: 3` creata
    nel turno N sparisce all'inizio del turno N+3. I tick restano solo per la
    timeline.
  - **Inizio turno:** zone scadute, AP, periodici degli stati, conteggio degli
    stati, `on_stay` della zona sotto l'unità. *Cambiato il 12 ottobre:
    `on_stay` agisce a fine turno (`EndTurnCommand` → `ZoneStayEffect`,
    `EndingTurnEffect`; il turno passa in `resolve_consequences`), così chi
    viene preso da una zona nuova può uscirne; vedi [Zone](../zones.md).*
  - **Entrata:** gli `on_enter` sono figli del `MoveEffect` del passo; tre
    celle di fuoco, tre colpi; un KO ferma il percorso.
  - **Costo:** somma dei `move_cost` delle celle in cui si entra ≤
    `MOVEMENT_RANGE`; percorso e destinazioni passano insieme a Dijkstra.
  - **Creazione:** effetto di cella `CreateZoneDef` su ogni cella dell'area;
    mira valida se colpisce qualcuno o crea qualcosa.
  - **Fonte (A):** il creatore, anche se poi va KO; le zone dello scenario non
    hanno fonte e il caricamento rifiuta gli effetti che ne richiedono una
    (`damage`, stati con `damage` periodico).

## Rimandati

Fuori dal percorso attuale, da riprendere alla fine del traguardo o dopo:

- **Movimento forzato (spinta):** collisioni con bordo, ostacoli e unità, KO,
  destinatari ricalcolati o no dopo lo spostamento. Non serve ora.
- **Cooldown.**
- **Forma `line`:** linea dritta che parte da chi usa la skill in una delle
  quattro direzioni, con campi dedicati (lunghezza…). Nel motore una mira per
  direzione (per esempio la cella adiacente), così le scelte distinte restano
  quattro; nella GUI il clic su qualunque cella della direzione vale come quella
  mira, e l'anteprima mostra l'intera linea.
- **Filtro per caratteristiche dell'unità** (tag come "volante", `UnitFilter`).
- **Condizioni sugli stati:** una skill che reagisce a uno stato specifico
  (Detonazione che fa di più sui marcati). Un Marchio generico si compone già:
  `incoming_damage` +100 e `consumed_by: hit_received`. Se servirà, decisi il
  6 ottobre: condizione sul singolo effetto (non sulla legalità della skill),
  `StatusCondition(subject TARGET/ACTOR, status_id)` vera per uno stato di
  chiunque, valutata in `apply()`; colpo potenziato con `bonus_power` e
  `bonus_condition` in `DamageDef`, non un secondo colpo. Da decidere: evento
  per una condizione falsa, step `BONUS` nel dettaglio del danno.
- **Stati multipli** (stack o istanze dello stesso stato): oggi uno per tipo,
  la riapplicazione sostituisce. L'unico caso sensato visto finora sono i danni
  periodici cumulabili (due veleni).

## Incrementi proposti

| Passo | Motore e contenuti | Risultato nella GUI / criterio di uscita |
|---|---|---|
| 2.1 Abilità minime ✓ | Definizione, assegnazione alle unità, uso, danno e cura su un bersaglio | Creare due varianti, cambiare potenza/portata, salvarle e provarle senza modificare Python |
| 2.2 Scenari ✓ (replay in 2.6) | Configurazione validata di board, squadre, unità, statistiche e abilità | Creare, salvare, ricaricare e riavviare un incontro; ripetere la stessa sequenza |
| 2.3 Stati e tempo | Applicazione/rimozione, durata, rinnovo; Guardia e danno periodico come primi casi; cooldown | Vedere origine, valore, durata residua e scadenza; tararli nell'editor |
| 2.4 Spazio ✓ | Ostacoli, mira su cella, aree (punto, rombo, croce) | Vedere ostacoli, mire e area colpita; provare fuoco amico |
| 2.5 Interazioni | Percorsi espliciti; celle con effetti; rimozione esplicita di stati ✓ | Poter comporre dal laboratorio, per esempio, Fuoco sul percorso o Marchio + Detonazione; leggere la catena di conseguenze |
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
- Abilità ad area: posizione e bersagli multipli, fuoco amico.
- Marchio e Detonazione: preparazione e consumo di una condizione.
- Creazione di fuoco: interazione con board e movimento.

Non sono dieci classi di azione da implementare, né contenuti da realizzare
ora: sono prove che il motore permette di comporli riusando pochi effetti.
Nomi, numeri e assegnazioni ai ruoli restano da scegliere.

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
