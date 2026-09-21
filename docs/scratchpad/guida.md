# Guida di massima — combattimento a turni + gambit

> Traccia di lavoro, non spec. Da aggiornare man mano.

## Principi

- **Il motore non sa niente di CLI, web o LLM.** Riceve stato + azione, restituisce stato nuovo + lista di eventi. Tutto il resto (stampa CLI, pagina web, un giorno Godot) consuma quegli eventi.
- **Niente random non controllato.** Un solo `random.Random(seed)` passato nello stato. Stesso seed + stessi input → stessa battaglia (test, debug, replay).

## Struttura

```
src/
  config.py
  sim/        # motore: board, unità, azioni, loop, eventi
  gambits/    # regole + controller che le esegue (dopo)
  web/        # backend web (dopo)
scripts/      # entry point da terminale (battaglia CLI, runner headless)
tests/
```

## Step

### 1. Board

- Griglia `width × height` + caselle bloccate (`set[Pos]`), niente matrice di oggetti.
- `Pos`: dataclass frozen `(x, y)` (o tupla) → usabile come chiave e nei set.
- La board **non contiene le unità**: ogni unità sa dov'è, l'occupazione si ricava dalla lista unità (una sola fonte di verità).
- Funzioni: `in_bounds`, `is_walkable`, `neighbors(pos)`, `distance(a, b)`.
- Da decidere: 4 direzioni + Manhattan (consigliato) vs 8 + Chebyshev.
- Test CLI: stampa ASCII della griglia.

### 2. Unità e stato

```python
@dataclass
class Unit:
    id: str
    team: int
    pos: Pos
    hp: int
    max_hp: int
    move: int      # caselle per turno
    attack: int
    range: int
    speed: int     # iniziativa

@dataclass
class BattleState:
    board: Board
    units: dict[str, Unit]
    turn_order: list[str]
    current: int
    round: int
    rng: random.Random
```

Niente abilità/status/oggetti finché non servono davvero.

### 3. Azioni

- Dataclass piccole: `Move(unit_id, dest)`, `Attack(unit_id, target_id)`, `Wait(unit_id)`.
- Due funzioni separate: `is_legal(state, action) -> bool` e `apply(state, action) -> list[Event]`. Separarle serve perché sia la UI manuale sia i gambit chiedono "è possibile?" senza eseguire.
- Utile anche `legal_actions(state, unit)`: la UI manuale la usa per mostrare le opzioni, i gambit per filtrare.
- Movimento: **BFS** delle caselle raggiungibili entro `move`, evitando ostacoli e unità.
- Turno stile FFT: **un movimento + un'azione**. PA più avanti.

### 4. Eventi

```python
@dataclass
class Moved:   unit_id: str; path: list[Pos]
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
    def decide(self, state: BattleState, unit: Unit) -> list[Action]: ...
```

Loop: unità di turno → controller decide → valida e applica → eventi → fine battaglia? (una squadra eliminata) → prossima. Il loop non sa chi decide.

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
- Movimento: se il bersaglio è fuori portata, avvicinati e attacca se ci arrivi (`decide` restituisce `[Move, Attack]`).
- **Traccia di valutazione:** quale regola è scattata e perché le precedenti no. Serve per il debug e in UI.
- Unità a gambit e unità manuali si possono mescolare: cambia solo il controller.

→ **Traguardo 3:** gambit vs gambit (e vs umano) da CLI e web, con evidenziazione della regola che scatta.

### 8. Runner headless (facoltativo)

`run_battle(setup, seed) -> list[Event]` senza input. 100 battaglie → chi vince, quali regole non scattano mai.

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
