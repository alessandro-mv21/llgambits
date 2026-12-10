# Review della specifica del motore

Analisi critica della specifica in `docs/engine/` (documenti 1–10 secondo l'ordine di [coverage.md](../coverage.md)), confrontata con gli obiettivi in [roadmap.md](../../roadmap.md), le decisioni in [Note.md](../../scratchpad/Note.md) e il codice attuale in `src/sim/`.

---

## 1. Sintesi e verdetto generale

Nel complesso la specifica è **solida, coerente e molto ben calibrata sullo scopo del progetto** (strumento di game design + conoscenza chiara per il porting in Godot). Le scelte architetturali portanti reggono alla prova del banco di prova di Fase 1:

- **Unificazione su Eventi → Reazioni → Coda depth-first** ([events-and-reactions.md](../events-and-reactions.md)): sostituire callback ad hoc (`periodic`, `consumed_by`, `on_enter`, `on_stay`, reazioni delle passive, regia) con un unico meccanismo a coda con arresto tramite `origine` è una semplificazione eccellente sia per ragionare sul design sia per riscrivere il motore in Godot.
- **Separazione Vocabolari / Definizioni / Stato** ([data-model.md](../data-model.md)): mantenere le definizioni immutabili e copiare solo lo stato rende banali anteprime, simulazioni dei gambit e porting su `RefCounted` in Godot.
- **Timeline a prontezza intera** ([timeline.md](../timeline.md)) e **modalità senza griglia** ([space.md](../space.md)): coprono tutto il banco di prova (E33, FF Tactics, Undertale) senza complicare il core con tick continui o classi separate.
- **Determinismo e diagnostica**: l'estrazione fissa di tutti e tre i tiri (`schivata`, `roll`, `critico`), il registro delle reazioni bloccate e le impronte nel replay sono scelte da strumento di game design vero.

**Tuttavia, prima di confermare `data-model.md` e passare al codice, emergono alcuni bug di specifica e contraddizioni tra documenti** che conviene risolvere subito su carta per evitare sorprese nell'implementazione o nel porting.

---

## 2. Problemi critici trasversali (da risolvere prima di implementare)

### 2.1 Il ruolo di `other` nelle reazioni delle zone (bug logico)
In [conditions.md](../conditions.md#io-e-laltro) una reazione definisce:
- per una zona, `io` (`bearer`) = chi ha creato la zona;
- `l'altro` (`other`) = «se io l'ho causato, chi lo subisce; se io lo subisco, chi l'ha causato; se non ci sono, chi lo subisce...».

**Problema:** se il mago `A` crea una zona di fuoco (o di cura) e poi **lui stesso** termina il turno su quella zona (`TurnoInChiusura`: `causa = nessuno`, `soggetto = A`):
1. `io` della zona è `A`.
2. `A` è il `soggetto` dell'evento, con `causa = nessuno`.
3. Per la regola «se io lo subisco, chi l'ha causato», `l'altro` diventa **`nessuno`**!
4. Di conseguenza l'effetto della zona diretto a `other` non trova nessun bersaglio: una zona curativa creata dal guaritore non lo curerebbe a fine turno, e una zona di fuoco non brucerebbe chi l'ha lanciata.

**Soluzione consigliata:** distinguere esplicitamente i ruoli nei target/condizioni delle reazioni (o nei trigger delle zone): avere `event_subject` e `event_cause` come destinatari/soggetti espliciti, oppure stabilire che per le **zone** `other` nelle reazioni è sempre il `soggetto` dell'evento (l'unità che entra o chiude il turno sulla cella), mentre `bearer` resta il creatore (eventualmente `None` per zone di scenario) solo per controlli di relazione (`ally`/`enemy`).

### 2.2 Ciclo del turno: ambiguità tra `on_stay`, `AdvanceZones` e `skips_turn`
Tra [events-and-reactions.md](../events-and-reactions.md), [timeline.md](../timeline.md), [resources-and-statuses.md](../resources-and-statuses.md) e il codice attuale (`src/sim/effects.py`) c'è un disallineamento sul termine «zone» e sulla chiusura del turno:
- Oggi `StartTurnEffect` esegue `AdvanceZonesEffect` (scala le durate delle zone), `GainAPEffect`, `periodic`, `AdvanceStatusesEffect`; mentre `ZoneStayEffect` (`on_stay`) sta solo in `EndTurnCommand`.
- `timeline.md` (riga 80 e 88) e `resources-and-statuses.md` (riga 122) scrivono che a inizio turno (anche di un turno saltato) avvengono «periodici, zone, conteggio delle durate». Qui probabilmente si intendeva il conteggio delle durate delle zone (`AdvanceZones`), non `on_stay` (che in `events-and-reactions.md` riga 206 è legato a `TurnoInChiusura`).
- Inoltre: cosa succede su un **turno saltato** (`skips_turn`) o su un **KO/uscita a metà turno**? Se un'unità stordita salta il turno, `TurnoInChiusura` scatta comunque (attivando `on_stay` delle zone sotto di lei) o no? E se un'unità va KO per un contrattacco a metà turno, `on_stay` non deve scattare (oggi non scatta).

**Soluzione consigliata:** fissare in `timeline.md` / `events-and-reactions.md` un diagramma unico del ciclo di vita del turno:
1. `StartTurn`: incremento contatori turni → `AdvanceZones` (durate zone) → recupero `per_turn` delle risorse → `TurnStarted` (scattano i `periodic` degli stati) → controllo `skips_turn` (se vero: emetti `TurnSkipped` e marca il turno come saltato) → `AdvanceStatuses` (durate stati).
2. Se saltato → chiusura turno (decidere esplicitamente se passa per `TurnClosing` / `on_stay` oppure va dritto a `TurnEnded`).
3. Se KO o `uscita` durante il turno → niente `TurnClosing`, si chiude in `conseguenze` con `TurnEnded`.

### 2.3 Trappola `not (hit.tag == reaction)` sui danni indiretti
In [conditions.md](../conditions.md#e-o-non) si nota correttamente che `non (il colpo è da reazione)` è **vera** anche fuori da un colpo (perché i dati mancanti sono falsi e `non` li inverte). Subito dopo, nell'esempio di FF Tactics (`Contrattacco`), si usa proprio `non (il colpo è da reazione)` su una «reazione al danno di un colpo subito».
- Se il trigger ascolta semplicemente l'evento `Danno` (`DamagedEvent`), un danno indiretto da Veleno o Bruciatura ha `colpo = nessuno` → `not (hit.tag == reaction)` vale **`True`** → l'unità contrattacca il proprio veleno!
- È una trappola pericolosissima soprattutto in Fase 4 quando l'LLM genererà regole.

**Soluzione consigliata:** avere un evento/trigger dedicato ai colpi andati a segno (es. `hit_landed` o filtro obbligatorio `kind: "direct"` sul trigger `damage`), invece di affidarsi a una condizione extra `"has_hit"` ricordata a mano dal designer.

### 2.4 Collisione tra [events-and-reactions.md](../events-and-reactions.md) e [hits.md](../hits.md) sul KO durante l'annuncio
- In `events-and-reactions.md` (riga 189): *«se il colpo annunciato non arriva (chi colpisce cade per una reazione all'annuncio), gli effetti delle reazioni all'annuncio restano»* → implica che **se chi colpisce va KO durante `Annuncio`, il colpo si annulla**.
- In `hits.md` (riga 171): *«Fonte KO prima del colpo: il colpo avviene comunque»* e nella fase 3 (`Danno`, righe 36-39) **manca il controllo che il bersaglio (o la fonte) non sia andato KO durante la fase 2 (`Annuncio`)**.

**Soluzione consigliata:**
1. Nella fase 3 (`Danno`) il controllo **`if bersaglio KO → niente`** è obbligatorio (altrimenti un bersaglio ucciso da una reazione a `ColpoInArrivo` subirebbe un secondo danno e un secondo `KOEffect`).
2. Decidere esplicitamente per la fonte: se la fonte cade *prima* della fase 1 (es. `lose_hp` precedente nella stessa skill) o *durante* la fase 2 (`Annuncio`), il colpo in corso si ferma o prosegue? Oggi i due testi si contraddicono.

### 2.5 Reazioni alla fine della battaglia vs `conseguenze`
In [direction.md](../direction.md#casi-limite) (riga 167): *«Reazioni alla fine della battaglia: scattano (un dialogo di vittoria), ma l'esito resta quello deciso»*.
Tuttavia nel ciclo di [events-and-reactions.md](../events-and-reactions.md#il-ciclo) (riga 53) l'esito viene controllato in `conseguenze`, fuori dalla coda degli effetti (e oggi in `src/sim/battle.py` `BattleEndedEvent` viene solo appeso alla lista senza attivare reazioni).

**Soluzione consigliata:** se si vogliono dialoghi o effetti su `BattleEnded`, emettere `BattleEndedEvent` tramite un `EndBattleEffect` che gira nel ciclo delle reazioni *dopo* aver fissato `state.outcome` (e impedendo agli effetti successivi di alterare l'esito già deciso, oppure ammettendo solo effetti cosmetici/dialogo a battaglia chiusa).

### 2.6 Divisione intera con numeri negativi nel porting Godot
In [content.md](../content.md#per-il-porting) (riga 155) si afferma: *«Le divisioni intere arrotondano per difetto. GDScript, come C, tronca verso lo zero... Il motore divide solo numeri non negativi»*.
**Non è vero nel codice attuale:** in `src/sim/modifiers.py` (`apply_modifiers`, riga 153) `value = total * product // 100**multiplications` divide numeri **negativi** ogni volta che una `resistance.<elemento>` ha una debolezza (es. base `0`, malus `-25`, moltiplicatore `×150%` → `-3750 // 100 = -38` in Python vs `-37` in GDScript).

**Soluzione consigliata:** o introdurre esplicitamente un helper `floor_div(a, b)` nella specifica per il porting, oppure vietare moltiplicatori percentuali sulle statistiche che possono scendere sotto zero.

---

## 3. Analisi documento per documento

### 1. [Eventi e reazioni](../events-and-reactions.md)
- **Cosa funziona bene:** il modello a coda depth-first + regola 1 (reazioni tra un passo e l'altro prima dei figli) + regola 2 (fotografia unica sullo stato corrente) + regola 3 (`origine` per impedire cicli infiniti) è pulitissimo e spiegato con esempi chiarissimi.
- **Punti da precisare:**
  1. **Quando si consumano i limiti (`once_per_turn`, `once_per_battle`) e dove nasce `ReactionFiredEvent`:** nel pseudocodice del ciclo non compare quando il limite viene segnato come usato né quando viene emesso `ReactionFiredEvent` (presente nella tabella eventi alla riga 230). Chiarire che il limite si consuma *al momento della valutazione* (subito, mentre si costruisce `nuovi`, così due eventi emessi dallo stesso effetto non fanno scattare due volte una reazione `once_per_turn`) e che `ReactionFiredEvent` / i log delle reazioni bloccate sono eventi di solo registro che **non** attivano altre reazioni.
  2. **Reazioni su stati riapplicati o rimossi e riapplicati:** se uno stato con `once_per_turn` viene riapplicato (o rimosso e riapplicato nello stesso turno), la sua istanza di reazione mantiene il consumo del turno o si azzera? Inoltre, la riapplicazione di uno stato mantiene l'ordine originale di applicazione (come `dict` in Python) o lo sposta in fondo? Va dichiarato per il porting.
  3. **Ordine di reset dei limiti:** `once_per_turn` si azzera a ogni inizio turno di qualsiasi unità (compresi turni extra e saltati), e tra `battle_start` e il turno 1? Va scritto esplicitamente.
  4. **Trigger `"any_event"`:** nell'esempio della regia (riga 136) si usa *«a ogni evento»*, ma nella bozza di `direction.md` non è elencato tra i trigger. Se serve per controllare soglie HP/variabili della regia, va incluso formalmente nel vocabolario.

### 2. [Il colpo](../hits.md)
- **Cosa funziona bene:** l'unificazione della parata dentro `ColpoEvitato`, l'estrazione fissa di `schivata`, `roll`, `critico` per preservare il confronto a parità di seed, la distinzione netta tra colpo e danno indiretto e l'uso di `ColpoInArrivo` per Defensive Mode e Scudi sono ottimi.
- **Punti da precisare:**
  1. **KO di bersaglio/fonte tra fase 2 e fase 3** (vedi §2.4).
  2. **Pulizia di `Colpi in corso` nello stato:** `data-model.md` tiene `Colpi in corso` per `id`. Quando viene rimosso un colpo concluso? Se si svuota troppo presto, eventuali reazioni successive (es. su `KO` causato dal colpo) potrebbero non poter leggere il colpo; se non si svuota mai, gonfia ogni copia dello stato nelle simulazioni. Soluzione pulita: rimuovere il colpo alla fine della catena (o copiarne i dati rilevanti negli eventi).
  3. **Riduzione al 100% vs `minimum: 1`:** nella formula (riga 100), `minimum` (almeno 1) sta *dopo* `reduction`. Quindi una riduzione del 100% farebbe comunque 1 danno (solo `annulla il colpo` fa 0). Se è voluto, conviene dichiararlo esplicitamente nei casi limite.
  4. **Statistiche di `dodge_chance` / `crit_chance` nell'anteprima neutra:** se un'unità ha `dodge_chance = 100` (schivata garantita), l'anteprima con «nessuna schivata» mostrerebbe comunque il danno pieno anziché 0. Decidere se «tiri neutri» forza sempre nessuna schivata o rispetta i casi certi (`0` e `100`).

### 3. [La timeline](../timeline.md)
- **Cosa funziona bene:** passare al modello a prontezza (CT di FF Tactics) in aritmetica intera è la scelta giusta: rende immediati `Rush`/`Slow` nella barra di anteprima e supporta senza trucchi cariche, ritardi, anticipi, turni extra e rinforzi.
- **Punti da precisare:**
  1. **Divisione per 0 con `velocità = 0` (`Stop`):** nel pseudocodice (riga 50) manca il ramo `se velocità == 0 → attesa = ∞` (se `prontezza < soglia`), e va aggiornato il limite di `Stat.SPEED` (oggi `1` in `src/sim/modifiers.py`). Inoltre: se un'unità già a `prontezza >= 1000` riceve `velocità = 0` prima di agire, agisce lo stesso o resta bloccata?
  2. **Spareggio tra due `Cariche`:** al punto 4 dello spareggio (riga 57) c'è «ordine dello scenario», che per una carica non esiste. Serve un ordinamento deterministico (es. ordine di inserimento / ID progressivo della carica).
  3. **Quando sottrarre 1000 alla prontezza dell'unità di turno:** il documento sottrae 1000 *dopo* la fine del turno (riga 61). Questo crea un piccolo attrito: durante tutto il turno attivo l'unità ha ancora `prontezza >= 1000` (strano da mostrare in UI), e l'anteprima della barra deve ricordarsi di sottrarre 1000 all'unità corrente. Sottrarre 1000 **quando la voce viene scelta all'inizio del turno** è matematicamente equivalente per anticipi/ritardi durante il turno e rende più puliti sia la UI sia `preview_turns`.
  4. **Significato di «turno» (`turns_started`, `turn_limit`, obiettivi «sopravvivi N turni»):** oggi ogni turno iniziato di qualsiasi unità (compresi turni extra e turni saltati) incrementa i turni della battaglia. In un gioco a speed asimmetriche o con turni extra, "sopravvivi 10 turni" scorre molto più veloce di "10 round". Va bene mantenere il contatore semplice in Fase 1, ma è bene tenerlo presente per il design degli scenari in Fase 2.
  5. **Sequenza di eventi di una carica e risoluzione in `conseguenze`:** chiarire che in `conseguenze` (tra un comando e il turno successivo) il motore risolve in loop eventuali `Cariche` pronte prima di iniziare il prossimo turno di un'unità, e che al lancio di una carica l'ordine iniziale è `UnitFaced` → `SkillUsed` → pagamento costi → `ChargeStarted`.

### 4. [La regia della battaglia](../direction.md)
- **Cosa funziona bene:** trattare la regia come un portatore senza fonte dentro lo stesso sistema di reazioni, con variabili intere, obiettivi dichiarativi e stati di campo/riserva/uscita è molto elegante. L'esempio di Froggit mostra che Undertale emerge davvero solo dai dati.
- **Punti da precisare:**
  1. **Reazioni alla fine della battaglia** (vedi §2.5).
  2. **Trigger `any_event`** (vedi §1.4).
  3. **Obiettivi di default senza campo `objectives` quando ci sono nemici in riserva:** se uno scenario non definisce `objectives` espliciti e lascia l'ultimo nemico (o un boss) in `reserve`, con i controlli attuali la battaglia rischierebbe di finire vinta al turno 0 o prima di un'ondata di rinforzi. Specificare se gli obiettivi di default contano anche la riserva o solo il campo.
  4. **Distinzione `uscita` per risparmio vs fuga (`reason`):** oggi l'uscita ha un `motivo` sull'evento, ma non sullo stato dell'unità (`data-model.md` ha solo `exited`). Se in futuro servirà sapere *quanti* nemici sono stati risparmiati vs uccisi senza usare variabili manuali, o servirà un campo `exit_reason` o basterà una variabile della regia aggiornata su `UnitExited`. Scelta da confermare.
  5. **Dialoghi anche dalle passive (opzionale):** oggi l'effetto `Dialogo` sta nella sezione regia, ma se fosse un effetto normale del vocabolario, in scenari con più nemici identici (es. due Froggit) la risposta contestuale a un `ACT` potrebbe vivere direttamente sulla passiva del modello di unità invece di duplicare le regole della regia per ogni ID nemico.
  6. **Ponte per Godot (`dialogue_id`):** [roadmap.md](../../roadmap.md) prevede che nel gioco vero i dialoghi siano referenziati per ID verso uno strumento esterno (Dialogue Manager, Ink, Yarn). Aggiungere un campo `id` facoltativo sull'effetto `dialogue` faciliterebbe il ponte senza cambiare nulla nel simulatore.

### 5. [Risorse e stati](../resources-and-statuses.md)
- **Cosa funziona bene:** trasformare gli AP in una risorsa come le altre, aggiungere `charges`, `group` esclusivi e `skips_turn` sugli stati copre perfettamente E33 (macchie, gradi, break, scudi, posture) e Undertale (umore).
- **Punti da precisare:**
  1. **Ordine di pagamento dei costi vs annuncio `SkillUsed`:** alla riga 58 si dice *«I costi si pagano prima degli effetti, subito dopo l'annuncio 'skill usata'»*. Se una reazione a `SkillUsed` (es. della regia o di un nemico) drenasse risorse o mettesse KO chi lancia prima che giri `PayCosts`, cosa succede? (Clamping a 0 come `LoseResource`, o annullamento, oppure `PayCosts` prima di `SkillUsed`?). Oggi `SpendAPEffect` in `src/sim/effects.py` non fa clamp e manderebbe gli AP in negativo.
  2. **Ordine degli eventi nella sostituzione di gruppo (`group`):** quando `ApplyStatusEffect` sostituisce un altro stato dello stesso gruppo, specificare l'ordine esatto (`StatusRemoved(replaced)` prima di `StatusApplied`) così le reazioni vedono una transizione pulita.
  3. **Recupero `per_turn` durante un turno saltato (`skips_turn`):** per come è scritto il flusso, un'unità stordita recupera comunque `per_turn` (es. +1 AP) all'inizio del turno saltato. È una scelta ragionevole (in E33 spesso si guadagna AP comunque), ma va confermata come intenzionale.
  4. **Limiti su `start`, `max` e `per_turn`:** chiarire se `per_turn` può essere negativo (decadimento) e se nello scenario sovrascrivere solo `max` (es. `ap.max = 2` lasciando il default `start = 3`) fa clamp di `start` a `max` (come oggi `config.py`) o produce errore di validazione.
  5. **Livello 2 su stati:** vietare `charges < 1` su `apply_status` e `turns < 1` (se non `null`).

### 6. [Lo spazio](../space.md)
- **Cosa funziona bene:** aggiungere l'altezza senza complicare la distanza Manhattan né i costi di movimento, la formula vettoriale pulita per `fronte/lato/spalle` e l'integrazione degli scenari senza griglia tramite l'assenza di `board` rendono lo spazio minimale ma completo per FF Tactics, Lampmaster, E33 e Undertale.
- **Punti da precisare:**
  1. **Validazione dei cataloghi condivisi in scenari senza griglia:** in Fase 2 gli stessi modelli di unità e le stesse skill possono apparire in scenari con griglia e senza griglia. Va chiarito che in uno scenario senza `board` campi come `movement_range`, `jump`, `range`, `vertical_range`, `vertical`, `facing` vengono **ignorati senza errore**, mentre l'errore di validazione (Livello 3) scatta solo se lo scenario *usa effettivamente* skill con area `ball`/`cross`, effetti sulle celle (`CreateZone`), condizioni su celle/direzione/dislivello, oppure se un comando `EndTurn` invia `facing` senza griglia.
  2. **Skill con area `tutti` (`all`) e `carica` senza griglia:** in [space.md](../space.md#senza-griglia) si dice che senza griglia le skill mirano un'unità, tranne `tutti` che non si mira. Assicurarsi che `aim` nei comandi, nelle cariche (`timeline.md`) e nell'effetto `UsaSkill` delle reazioni supporti tutti e tre i casi (`cella`, `unità` senza griglia, `nessuna mira` per `all`).

### 7. [Modificatori e condizioni](../conditions.md)
- **Cosa funziona bene:** arrotondamento unico delle moltiplicazioni (indipendente dall'ordine), divieto di cicli su `max_hp`, percentuali esatte senza divisioni (`hp * 100 < N * max_hp`) e vocabolario unico condiviso tra modificatori, reazioni, effetti, regia e obiettivi.
- **Punti da precisare:**
  1. **`other` nelle zone** (vedi §2.1).
  2. **`non (colpo da reazione)` su danni indiretti** (vedi §2.3).
  3. **Validazione di zone senza fonte in scenario:** se una zona piazzata dallo scenario (senza creatore, `source = None`) usa condizioni/effetti con `"bearer"` o `"allies"`, va segnalato al caricamento (Livello 3, analogo a `needs_source` già presente in `src/sim/battle.py`).
  4. **Tabella `STAT_LIMITS` aggiornata:** fissare nel documento (o in `data-model.md`) min e max di tutte le statistiche nuove e modificate: in particolare `speed` min `0` (per Stop, oggi `1`), `jump` min `0`, `dodge_chance` `0..100`, `crit_chance` `0..100`, `resistance.<id>` `-100..100` (e risolvere la divisione negativa, vedi §2.6).
  5. **Complessità dello schema condizioni per la Fase 4 (LLM):** alberi ricorsivi arbitrari con `all`/`any`/`not` e 7 forme diverse di nodi e quantità sono ottimi per il motore, ma noti per essere fragili negli output strutturati vincolati degli LLM (come già documentato in [design_recap.md](../../scratchpad/design_recap.md#lezioni-dalla-ricerca)). Non serve cambiarli in Fase 1, ma conviene saperlo prima della Fase 4 (dove per l'LLM converrà probabilmente generare un sottoinsieme piatto/limitato compilato in questo AST).

### 8. [Comandi e legalità](../commands.md)
- **Cosa funziona bene:** la separazione tra validazione pura, risoluzione in effetti, enumerazione deterministica delle mosse legali, domande ipotetiche (`da questa cella, quali mire avrei?`) e separazione del seed dei controller dal seed della battaglia.
- **Punti da precisare:**
  1. **Bug nel controller automatico minimo (righe 93-98):** nella sequenza a 3 regole, se il nemico ha **già agito** senza muoversi (`has_acted = True`, `has_moved = False`, es. attacco a distanza), al passo successivo `Agisci` non trova skill (azione già spesa), quindi `Avvicinati` (*«Altrimenti, se non si è mossa...»*) scatterebbe e lo farebbe camminare inutilmente dopo aver attaccato. Fix: `Avvicinati` deve controllare *se non si è mossa **e non ha ancora agito***.
  2. **Regola `raggiunge qualcosa` vs condizioni `if` sugli effetti:** chiarire esplicitamente che la validità della mira (`aim_reaches_something`) controlla i destinatari dell'area/filtro **senza** valutare le condizioni `"if"` dei singoli effetti — altrimenti `Risparmia` di Undertale non sarebbe legale a `umore = 0` e non attiverebbe mai il dialogo di feedback.
  3. **Fine turno nel laboratorio senza griglia vs nessuna skill legale:** se in uno scenario senza griglia un'unità non può pagare nessuna skill, `Fine turno` deve restare disponibile (non va nascosto se è l'unica mossa rimasta).
  4. **Domande ipotetiche per i gambit:** oltre a *"quali mire avrei con questa skill da questa cella?"*, i gambit (Fase 3) e la UI avranno bisogno anche di *"quali destinatari (unità/celle) colpisce questa mira?"* (per filtri sul bersaglio e per evitare fuoco amico nelle aree).
  5. **Voci `Fine turno` sulla griglia (riga 67):** chiarire *«le 4 direzioni, a partire da quella attuale»* (altrimenti «quella attuale, poi su, giù, sinistra, destra» sembrano 5 voci con un duplicato).

### 9. [Contenuti, replay e fine della battaglia](../content.md)
- **Cosa funziona bene:** validazione a 3 livelli con raccolta di tutti gli errori e percorso preciso del campo, modelli di unità riusabili, replay auto-contenuti con impronte per rilevare regressioni, limiti anti-stallo (`turn_limit` e `MAX_EFFECTS_PER_COMMAND`), generazione dello schema JSON dal codice.
- **Punti da precisare:**
  1. **Impronta iniziale (`begin_battle`):** oltre all'impronta per ogni comando, il replay dovrebbe salvare l'impronta degli eventi emessi all'avvio della battaglia (`battle_start`, primo `TurnStarted`, eventuali periodici iniziali) per coprire anche regressioni sul setup del turno 1.
  2. **Sovrascrittura di `resources` nei modelli di unità:** specificare che nei modelli di unità nello scenario il campo `resources` si fonde chiave per chiave (e campo per campo: `max`, `start`, `per_turn`), come `stats`, invece di sostituire l'intero dizionario come le liste `skills`/`passives`.
  3. **Divisioni intere con numeri negativi** (vedi §2.6).

### 10. [Il modello dei dati](../data-model.md) *(da confermare)*
È una sintesi molto chiara e quasi pronta per la conferma. Prima di approvarlo definitivamente come contratto di implementazione, mancano questi dettagli nelle tabelle e nelle definizioni:

1. **Vocabolari chiusi espliciti:** il testo rimanda ai «tipi di effetto, eventi, trigger, condizioni, quantità» nello strato dei vocabolari, ma né `data-model.md` né `coverage.md` contengono un elenco completo e chiuso di tutti i tipi ammessi dopo le modifiche (es. tutti gli eventi, tutti gli effetti inclusi `UsaSkill`, `RiduciColpo`, `AnnullaColpo`, `AnticipaTurno`, `RitardaTurno`, `TurnoExtra`, `Guadagna/Perdi/ImpostaRisorsa`, `TogliCariche`, `Esci`, `Rinforzo`, `Dialogo`, `Obiettivo`, `Variabile`, `Dai/TogliSkill`).
2. **Campi mancanti nelle istanze:**
   - **Unità** (riga 110): manca `boss: bool` (serve per gli obiettivi predefiniti senza campo `objectives`).
   - **Colpo in corso** (riga 114): manca la definizione del danno (`DamageDef | MaxHpDamageDef`, per sapere potenza/percentuale HP ed elemento) — una skill può avere più effetti di danno, e ciascuno crea un proprio `Colpo`.
   - **Voce di timeline** (riga 113): per la `Carica` serve poter mirare anche un'**unità** (o `None` per area `tutti`) negli scenari senza griglia, non solo una `cella mirata`; inoltre serve un ID progressivo / ordine di creazione per lo spareggio tra cariche simultanee.
   - **Limiti delle reazioni** (riga 100): chiarire come è identificata un'istanza di stato/zona quando viene riapplicata o sostituita.
3. **Destinatari nelle reazioni (`data-model.md` riga 67):** aggiungere `causa dell'evento` e `soggetto dell'evento` (necessari sia per le zone su se stessi sia per le reazioni della regia che vogliono agire sia su chi colpisce sia su chi subisce), e chiarire `usa una skill` nelle reazioni senza griglia (mira l'unità invece della cella).
4. **Semplificazione del ciclo Turno/Colpo/Regia:** integrare le decisioni sui 6 punti trasversali (§2) così che `data-model.md` non lasci ambiguità ai moduli `battle.py`, `effects.py`, `timeline.py`, `damage.py`.

---

## 4. Copertura degli obiettivi (Fase 1 → Fase 4)

### Banco di prova (Fase 1)
- **Lampmaster (E33, griglia):** interamente coperto (`Defensive Mode` via `ColpoInArrivo`, passive esistenti + fasi del boss via regia).
- **E33 avanzato (senza griglia):** coperto (risorse di personaggio, `per` nei modificatori, scudi a cariche, `break` + `skips_turn`, manipolazione prontezza e turni extra, schivata + contrattacco). *Nota di adattamento accettata:* risorse come "le macchie di Lune" saranno modellate come contatori separati per elemento/tipo anziché con un cap condiviso di 4 slot totali, e i consumi condizionali usano effetti con `"if"` — perfettamente adeguato allo strumento.
- **FF Tactics (griglia):** coperto (`elevation`, `jump`, `vertical_range`, `vertical`, `facing` + `fronte/lato/spalle`, cariche su timeline, dialoghi/rinforzi/obiettivi della regia, contrattacco anti-catena). *Nota:* in questa specifica chi carica continua ad avere i suoi turni durante l'attesa (scelta dichiarata in `timeline.md`).
- **Undertale (senza griglia):** coperto (`ACT` come skill senza danno su risorsa `umore`, `Risparmia` come `Esci` condizionato, dialoghi contestuali su `SkillUsed` e `TurnStarted`).

### Gambit (Fase 3) e LLM (Fase 4)
- L'infrastruttura di Fase 1 soddisfa i prerequisiti dichiarati in `roadmap.md`: mosse legali enumerate, query ipotetiche, simulazione senza consumare i dadi reali, replay deterministici, limiti anti-loop.
- Unica attenzione per la Fase 4: la ricorsività libera dell'albero delle condizioni in `conditions.md` richiederà probabilmente un sottoinsieme/schema appiattito lato prompt/structured output dell'LLM, mantenendo invece l'AST completo nel motore.

---

## 5. Decisioni puntuali da confermare prima di implementare

Ecco i punti su cui conviene scegliere una risposta secca prima di aprire il codice:

1. **Zone e `other` (§2.1):** nelle reazioni delle zone (`on_enter`, `on_stay`), confermiamo che `other` (e il destinatario degli effetti della zona) sia sempre il **soggetto dell'evento** (l'unità sulla cella), anche quando coincide con chi ha creato la zona? *(Consigliato: sì, o introdurre esplicitamente `event_subject` / `event_cause` nei destinatari).*
2. **Ciclo del turno e `skips_turn` (§2.2):** quando un'unità salta il turno per `Stordito`, `on_stay` delle zone sotto di lei deve scattare (`TurnClosing`) o saltare insieme alle azioni? *(Consigliato: far scattare `TurnClosing` comunque, perché l'unità è rimasta ferma su quella cella per tutto il turno).*
3. **Trigger per `Danno` da colpo vs indiretto (§2.3):** confermiamo un filtro esplicito sul trigger (`kind: "direct" | "indirect" | "any"` o evento/trigger `hit_landed` separato) in modo che `not (hit.tag == reaction)` non scatti mai sui danni indiretti? *(Consigliato: sì).*
4. **Fonte KO durante `Annuncio` (§2.4):** se chi attacca va KO durante le reazioni a `ColpoInArrivo`, il colpo in corso prosegue (come in `hits.md` per il KO pre-colpo) o si ferma (come suggerito in `events-and-reactions.md`)? *(Consigliato: verificare target KO anche in fase 3; decidere in modo uniforme per la fonte — fermare il colpo se la fonte è KO prima della fase 3 è più intuitivo).*
5. **Reazioni su `BattleEnded` (§2.5):** confermiamo che `BattleEnded` gira come effetto dentro la coda (a esito già fissato e immutabile) per permettere i dialoghi finali della regia? *(Consigliato: sì).*
6. **Prontezza sottratta a inizio vs fine turno (§3.3):** confermiamo di sottrarre 1000 alla prontezza **quando l'unità viene estratta all'inizio del turno** anziché alla fine? *(Consigliato: sì, semplifica UI e `preview_turns`).*
7. **Costi delle skill se drenati durante `SkillUsed` (§3.5):** confermiamo di pagare i costi *prima* di emettere `SkillUsed` (oppure fare clamp a 0 se una reazione li drena nel frattempo)? *(Consigliato: pagare i costi prima di `SkillUsed`, così chi reagisce vede già le risorse spese e non esistono stati con risorse negative).*
8. **Arrotondamento su numeri negativi nel porting (§2.6):** dichiariamo un helper `floor_div` per `apply_modifiers` su statistiche che possono scendere sotto zero (`resistance`)? *(Consigliato: sì).*
