# Guida di massima — combattimento a turni + gambit

> Traccia di lavoro, non spec. Da aggiornare man mano.

## Principi

- **Il motore non sa niente di CLI, web o LLM.** Riceve stato + azione, restituisce stato nuovo + lista di eventi. Tutto il resto (stampa CLI, pagina web, un giorno Godot) consuma quegli eventi.
- **Niente random non controllato.** Un solo `random.Random(seed)` passato nello stato. Stesso seed + stessi input → stessa battaglia (test, debug, replay).

## Struttura

```
src/
  sim/        # motore
    config.py   # costanti (BOARD_SIZE, ...)
    board.py    # Board, BoardPosition, distance
    unit.py     # UnitStats, BattleUnit
    state.py    # BattleState + helper di lettura
    actions.py  # Action (ABC) e sottoclassi
    effects.py  # Damage, ...
    events.py   # Damaged, Died, ...
    timeline.py # chi agisce ora, ritardo dopo un turno, anteprima dei prossimi turni
    battle.py   # new_battle_state, coda degli effetti, orchestratore (step / run)
  gambits/    # regole + controller che le esegue (dopo)
  web/        # backend web (dopo)
scripts/      # entry point da terminale (battaglia CLI, runner headless)
tests/
```

Un file per concetto, niente `models.py`: è un nome che attira tutto e diventa un file enorme. `BoardPosition` sta in `board.py`, perché board e posizione si usano sempre insieme.

## Step

### 1. Board

- `Board` frozen: `width`, `height`. Niente matrice di oggetti.
- `BoardPosition`: dataclass frozen con slots `(x, y)` → usabile come chiave e nei set.
- La board **non contiene le unità**: ogni unità sa dov'è, l'occupazione si ricava dalla lista unità (una sola fonte di verità).
- Scelto: **4 direzioni ortogonali + distanza di Manhattan** (`distance` è funzione libera, non dipende dalla board).
- Ostacoli: **non** un `blocked` sulla board, ma entità nello stato, come le unità (vedi *Ostacoli ed entità*). La board resta solo geometria; un eventuale tipo di terreno (erba/acqua) invece sarà una proprietà della casella.
- Funzioni: `in_bounds`, `neighbors(pos)` (filtrate da `in_bounds`), `distance(a, b)`.
- Test CLI: stampa ASCII della griglia.

### 2. Unità e stato

```python
@dataclass(frozen=True)
class UnitStats:        # definizione ("il guerriero"), immutabile, condivisibile
    max_hp: int
    movement_range: int
    attack: int
    speed: int          # frequenza dei turni (timeline), > 0

@dataclass
class BattleUnit:       # istanza in battaglia, mutabile
    id: str
    position: BoardPosition
    team: str
    stats: UnitStats
    current_hp: int

@dataclass
class BattleState:
    board: Board
    units: dict[str, BattleUnit]
    next_action_time: dict[str, int]  # timeline: quando toccherà a ciascuna unità
    current_unit_id: str              # di chi è il turno in corso (salvato, non ricavato)
    has_moved: bool                   # stato del turno in corso
    rng: random.Random
```

Niente abilità/status/oggetti finché non servono davvero.

**Definizione vs istanza.** `UnitStats` è com'è fatto "il guerriero" e un giorno si caricherà da JSON; `BattleUnit` è quel guerriero qui, con 12 HP. Le stat non cambiano quasi mai in battaglia, `position` e `current_hp` a ogni turno.

**Stat piatte dentro `UnitStats` per ora.** Sottogruppi (`Health`, `Attack`, ...) diventano value object quando hanno comportamento proprio o si passano interi a una funzione. Segnale per farlo: il gruppo arriva a 2-3 campi e compare la prima funzione che li usa tutti.

**`team`: `str` per ora, `StrEnum` poi.** Le squadre sono un insieme chiuso e noto (`"player"` / `"enemy"`), quindi il tipo giusto è un `StrEnum`: si continua a leggere come stringa e a serializzare in JSON, ma i valori sbagliati saltano fuori subito. Da fare quando serve, non ora.

### 3. Azioni

**Scelto: Command pattern.** Ogni azione è una classe che porta i propri dati e sa validarsi e risolversi. Insieme **aperto**: niente union da allungare, aggiungere un'azione = una classe nuova.

```python
@dataclass(frozen=True, kw_only=True)
class Action(ABC):
    actor_id: str

    @final
    def is_legal(self, state: BattleState) -> bool:
        return self.actor_id == state.current_unit_id and self._is_legal(state)

    @abstractmethod
    def _is_legal(self, state: BattleState) -> bool: ...

    @abstractmethod
    def resolve(self, state: BattleState) -> list[Effect]: ...


@dataclass(frozen=True, kw_only=True)
class MoveAction(Action):
    target_position: BoardPosition
    ...
```

- `ABC` + `@abstractmethod`: una sottoclasse che non implementa `_is_legal` e `resolve` non si può istanziare.
- **Template method**: `is_legal` sta nella base e fa i controlli comuni a tutte le azioni ("è il tuo turno?"), poi delega a `_is_legal` per quelli specifici (`has_moved` e destinazione per il movimento). Così un'azione nuova non può dimenticare il controllo del turno. `@final` fa segnalare a pyright chi prova a sovrascrivere `is_legal`. Da rivedere solo se nascerà un'azione eseguibile fuori turno (le reazioni no: sono effetti, non azioni).
- `kw_only=True`: evita il problema dei default nei campi ereditati, e `MoveAction(actor_id=..., destination=...)` si legge meglio.
- Ogni sottoclasse vuole il **suo** `@dataclass(frozen=True, kw_only=True)`, altrimenti i campi nuovi non entrano nel costruttore.
- Sono serializzabili lo stesso (i metodi non finiscono nel JSON): il replay è `seed + lista di azioni` e la webapp le manda in JSON.
- `is_legal` e `resolve` separati perché UI e gambit chiedono "è possibile?" senza eseguire.
- Utile anche `legal_actions(state, unit)`: la UI manuale la usa per mostrare le opzioni, i gambit per filtrare. `is_legal` va implementato interrogando le stesse funzioni (`legal_moves`, `legal_targets`), così UI e motore non possono divergere.
- Movimento: **BFS** delle caselle raggiungibili entro `movement_range`, evitando le caselle in `state.occupied()`.

Due regole che valgono comunque:

- **`resolve` non muta lo stato**: legge e restituisce effetti. A mutare sono solo gli effetti (vedi *Azioni, effetti, eventi*).
- **L'azione non muta sé stessa**: resta frozen, è la registrazione di una scelta.

**Metodi vs registro.** Metodi sulla classe per *cosa fa* una cosa; registro (`dict[str, type[...]]`) solo per *trovare la classe da un nome*, quando il tipo arriva da una stringa nei dati (`{"type": "damage"}` nel JSON delle abilità, condizioni dei gambit). Le azioni oggi le costruisce il codice, quindi niente registro per ora.

**Le azioni non stanno nell'unità.** Quando esisterà la prima unità con un set di azioni diverso dalle altre, sull'unità andranno solo i nomi di quelle che conosce; finché sono tutte uguali non serve.

#### Stato e turno

- **`BattleState` e `BattleUnit` mutabili.** Gli effetti modificano i campi direttamente (`unit.position = ...`, `unit.current_hp -= ...`), niente `replace`. Frozen restano le cose che non cambiano in battaglia (`UnitStats`, `Board`, `BoardPosition`) e i messaggi (azioni, effetti, eventi). Resta la regola: **lo stato lo mutano solo gli effetti**. Il determinismo viene dal seed, non dall'immutabilità.
- Helper di sola lettura su `BattleState`: `unit_at(pos)`, `occupied()`, `living(team)`.
- **Il controller decide un'azione alla volta**: `decide(state, unit) -> Action`, e il loop richiama finché il turno non è finito. Serve alla UI manuale (muoviti, guarda, poi scegli chi attaccare); i gambit rivalutano le regole sullo stato nuovo, il che è anche più corretto. Lo stato del turno in corso (`current_unit_id`, `has_moved`, poi `has_acted`) sta in `BattleState`, come campi piatti; si raggruppano in un oggetto `Turn` quando arriva `has_acted`.
- Un turno (attivazione) = **un movimento + un'azione**. PA più avanti. Chi agisce e quando lo decide la timeline, vedi *Timeline*.
- La formula del danno sta in `resolve` dell'attacco (`amount = attacker.stats.attack` per ora); l'effetto `Damage` fa sottrazione, clamp a zero ed emette `Damaged` / `Died`. Difese e resistenze andranno nell'effetto, perché valgono per ogni sorgente di danno.

Ordine: `BattleState` + helper → BFS `legal_destinations` → `MoveAction` → timeline + `EndTurn` → `battle.py` (coda, `step`, `run`) → `RandomController` + render ASCII → poi attacco, `Damage`, morte.

### 3b. Azioni, effetti, eventi

Il taglio da fare **subito**, perché spostarlo dopo è caro. Il resto (registri, targeting come dati, status) si aggiunge quando serve.

| | Tempo | Movimento | Attacco |
|---|---|---|---|
| **Azione** | intenzione | "u1 vuole andare in (3,1)" | "u1 vuole attaccare u2" |
| **Effetto** | ordine | "sposta u1 in (3,1)" | "togli 5 HP a u2" |
| **Evento** | passato | "u1 si è mosso da (1,1) a (3,1)" | "u2 ha perso 5 HP, ne ha 3" |

- **Azione** = la scelta. Frozen e serializzabile. `resolve` **decide** cosa succede (bersagli, quantità, quali effetti): qui stanno le regole di gioco, ma non muta niente.
- **Effetto** = l'ordine da eseguire. `apply` è **l'unico punto che muta lo stato**, in modo meccanico e senza validare (la legalità l'ha già controllata l'azione). Piccolo e stupido, **un bersaglio alla volta**, riusabile da sorgenti diverse (un `MoveEffect` lo producono il movimento, uno spintone, un teletrasporto).
- **Evento** = resoconto di quello che è successo. Lo consumano UI, log e un giorno i dialoghi; nessuno lo legge per cambiare lo stato (niente event sourcing).

Nomi: `MoveAction` → `MoveEffect` → `Moved`.

Non è uno a uno: un'azione può produrre N effetti (più bersagli, danno + status), e un effetto può non venire da nessuna azione (veleno a inizio turno). Se il danno lo applicasse `Attack`, il danno da veleno sarebbe codice diverso che deve restare d'accordo su difese, resistenze, scudi ed eventi.

**Coda, non `for`.** Risolvi gli effetti con un `deque` consumato finché non è vuoto: costa 3 righe oggi e il giorno delle reazioni ("quando vengo colpito contrattacco") un handler accoda senza che il loop sappia niente.

**Da fare ora:** `MoveAction`, `AttackAction`, `WaitAction` concretissime, `Damage` come unico effetto, la coda. Nessun registro.

#### Banco di prova

Un'abilità inventata, apposta complicata: *danni alti da fulmine a tutti i nemici, veleno solo agli umanoidi; al turno dopo solo l'attacco base.* In un motore maturo è **una riga di dati**:

```json
{
  "id": "thunderstorm",
  "cost": { "ap": 2 },
  "targeting": { "shape": "all", "side": "enemy" },
  "effects": [
    { "type": "damage", "power": 40, "element": "lightning" },
    { "type": "apply_status", "status": "poison", "duration": 3,
      "filter": { "has_tag": "humanoid" } }
  ],
  "self_effects": [
    { "type": "apply_status", "status": "exhausted", "duration": 1 }
  ]
}
```

Pipeline: valida (costo, cooldown, status) → risolvi il `targeting` in una lista di unità → espandi effetti × bersagli nella coda → consuma la coda (ogni handler muta lo stato ed emette eventi) → eventi alla UI.

Punti che contano:

- **Targeting e filtri sono separati.** I bersagli dell'abilità sono tutti i nemici; `has_tag: humanoid` si applica **in fase di espansione**, non dentro l'handler del veleno, che resta idiota.
- **`damage` è l'handler con più logica del gioco** (potenza, difesa, resistenze, scudi, crit). Averne uno solo è il motivo per cui veleno, attacco base e fulmine ereditano gratis le stesse regole.
- **"Al turno dopo solo l'attacco base" è uno status, non un flag.** Come status ha durata, si vede in UI, una cura lo toglie, un'immunità lo previene, e la regola sta in un posto solo: `is_legal` («hai `exhausted` → solo azioni con tag `basic`»). UI e gambit non ne sanno niente perché chiedono `legal_actions`. In generale: **gli status sono il meccanismo con cui il passato limita il futuro**.
- **I tag** (`humanoid`, `basic`, `spell`, `fire`) sono il modo standard per far dialogare contenuti scritti in momenti diversi. Costo: sono stringhe, un refuso non dà errore — prima o poi serve un validatore al caricamento.

Costo reale dell'esempio, partendo da un motore con danno e status: `element` + resistenze = codice nell'handler `damage`; `humanoid` = un campo + un filtro; `exhausted` = una riga in `is_legal` + il tag `basic`; tutto il resto = zero codice. Ma *"danno dimezzato per ogni nemico oltre il primo"* è un handler nuovo, perché è logica: **niente `if` dentro i dati**.

### 4. Eventi

```python
@dataclass
class Moved:   unit_id: str; path: list[BoardPosition]
@dataclass
class Damaged: unit_id: str; amount: int; hp_left: int
@dataclass
class Died:    unit_id: str
# TurnStarted, BattleEnded, ...
```

Gli eventi sono un resoconto: lo stato cambia solo in `apply`. La CLI stampa eventi, non ispeziona lo stato.

### 5. Loop e controller

```python
class Controller(Protocol):
    def decide(self, state: BattleState, unit: BattleUnit) -> Action: ...
```

Loop: `step()` = unità di turno (dalla timeline) → controller decide **un'azione** → `is_legal` (se no: eccezione, un controller che propone mosse illegali è un bug) → `resolve` → effetti in coda → eventi. `run()` chiama `step()` finché la battaglia non è finita: una squadra eliminata, oppure un limite di attivazioni (pareggio; garantisce che ogni battaglia termini, serve al runner headless). `step()` separato perché CLI e web manuale vogliono fermarsi dopo ogni passo. Il loop non sa chi decide.

Primi controller: `RandomController` (per vedere girare il loop) e `HumanController` (input da terminale).

→ **Traguardo 1:** battaglia manuale giocabile da CLI.

### 6. Battaglia manuale in webapp

Prima dei gambit, la stessa battaglia manuale giocabile dal browser (vedi nota sotto).

- Backend **FastAPI**, frontend HTML + JS puro.
- Stato lato server senza sessioni: il client manda `setup + seed + lista di azioni finora`, il server rigioca tutto, applica la nuova azione e restituisce eventi + `legal_actions` per il turno successivo. Funziona perché il sim è deterministico, ed è la stessa cosa che serve per il replay.
- Ordine: griglia statica → click su unità mostra caselle raggiungibili → movimento/attacco → animazione degli eventi.

→ **Traguardo 2:** battaglia manuale giocabile dal browser.

### 7. Gambit

```python
@dataclass
class Gambit:
    conditions: list[Condition]   # quando (su sé / campo)
    target: TargetSpec            # su chi
    action: str                   # "attack", "wait", ...

@dataclass
class TargetSpec:
    side: str                     # "enemy" | "ally" | "self"
    filters: list[Filter]         # es. hp_below(50%), in_range
    pick: str                     # "nearest" | "lowest_hp" | ...
```

- `GambitController` implementa `Controller`: scorre la lista, **vince la prima regola applicabile** (condizioni vere, almeno un bersaglio valido, azione legale). L'ultima è un fallback.
- Condizioni, filtri e `pick` in **registri** `dict[str, funzione]`: un filtro nuovo = una funzione nuova.
- I gambit sono **dati** (dict/JSON) parsati in dataclass: un giorno l'LLM produrrà quel JSON, quindi il formato è il contratto.
- Movimento: se il bersaglio è fuori portata, avvicinati e attacca se ci arrivi: alla prima chiamata `decide` restituisce il movimento, alla seconda rivaluta le regole e restituisce l'attacco.
- **Traccia di valutazione:** quale regola è scattata e perché le precedenti no. Serve per il debug e in UI.
- Unità a gambit e unità manuali si possono mescolare: cambia solo il controller.

→ **Traguardo 3:** gambit vs gambit (e vs umano) da CLI e web, con evidenziazione della regola che scatta.

### 8. Runner headless (facoltativo)

`run_battle(setup, seed) -> list[Event]` senza input. 100 battaglie → chi vince, quali regole non scattano mai.

## Timeline

**Scelto: timeline stile FFX, non round.** La velocità decide *quanto spesso* agisci, non solo l'ordine: un'unità veloce può agire due volte di fila. Il round non esiste; l'unità atomica è l'**attivazione** (il turno di un'unità).

- Stato: `next_action_time: dict[str, int]`. Il prossimo turno va all'unità col tempo minimo; parità risolte in modo deterministico (speed più alta, poi `id`).
- **L'unità di turno si salva (`current_unit_id`), non si ricava dal minimo.** Con Haste/Slow/Delay un'altra unità può diventare il minimo *durante* il turno di qualcuno: se fosse ricavata, il turno cambierebbe mano a metà. La timeline decide chi *inizia* il prossimo turno; lo fa solo `EndTurnEffect` (e `new_battle_state` per il primo).
- `new_battle_state(board, units)`: tempi iniziali = `turn_delay` di ciascuno (come se avessero appena finito un turno), poi il primo di turno dalla timeline. Nessuno costruisce lo stato a mano.
- Dopo l'attivazione il suo tempo avanza di `turn_delay(unit) = BASE_DELAY // speed`. **Interi, non float**: con i float due arrivi "simultanei" differiscono per arrotondamento e l'ordine diventa un caso. `BASE_DELAY` grande (es. 10000).
- L'avanzamento lo fa un effetto (`EndTurnEffect`): anche qui solo gli effetti mutano lo stato.
- **Anteprima dei prossimi N turni** (la barra di FFX): si simula in avanti su una *copia* dei tempi. Anteprima e battaglia vera devono usare le **stesse** funzioni (chi è il prossimo, quanto avanza), altrimenti la UI mente.
- Il round-based è un caso particolare: stesso avanzamento per tutti, velocità solo come ordine di partenza.
- Conseguenze: durate degli status in attivazioni di chi le subisce; fine battaglia per limite di attivazioni, non di round.
- Dopo: costo diverso per azione (attacco pesante = più attesa) → `turn_delay` prende anche l'azione. Da fare con le abilità.

## Ostacoli ed entità

Criterio: **la cosa occupa la casella o è la casella?**

- Roccia, barile, torretta → **occupano** la casella (un'unità non ci sta), possono avere HP, essere distrutti o spinti: sono **entità**, allo stesso livello delle unità.
- Erba, acqua, fango → **sono** la casella (un'unità ci sta sopra), nessun HP, non bersagliabili: proprietà della **board**.

Conseguenze: la board è solo geometria; l'occupazione si ricava da tutte le entità allo stesso modo (una roccia blocca come un nemico); una roccia distruttibile viene quasi gratis.

Da evitare: una `Entity` generica con venti campi opzionali (`team=None`, `speed=0`). Meglio tipi separati nello stesso stato — `units` e `obstacles`, con al massimo una base comune `id` / `position` / `blocks_movement` — e passare a entità con componenti (ECS) solo se rocce e unità finiscono per condividere davvero il comportamento.

## Fuori per ora

PA, abilità, status, aree, reazioni, iniziativa dinamica, altezze. Entrano quando il gioco base funziona e ne senti la mancanza.

## Test

`pytest` dallo step 1, scenari minimi (board 5×5, due unità). Il sim è puro e deterministico, quindi facile da testare.

## Nota: perché manuale prima dei gambit

- Costringe a costruire bene `legal_actions` e `is_legal`, che i gambit riusano uguali.
- Il gioco si prova "a mano" e si capisce se il combattimento base è interessante, indipendentemente dalle regole automatiche.
- La UI manuale (caselle raggiungibili, portata, bersagli) è quasi tutta riusabile per visualizzare i gambit.
- Costo: il web manuale è interattivo, mentre una battaglia a gambit è solo un replay. Il rigioco da `seed + azioni` tiene il server senza stato e riduce il costo.
- Rischio: rifinire troppo la UX manuale, che nel gioco finale sarà secondaria. Basta che sia usabile.
