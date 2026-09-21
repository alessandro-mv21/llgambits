# Guida di massima — combattimento a turni + gambit

> Traccia di lavoro, non spec. Da aggiornare man mano.

## Principi

- **Il motore non sa niente di CLI, web o LLM.** Riceve stato + azione, restituisce stato nuovo + lista di eventi. Tutto il resto (stampa CLI, pagina web, un giorno Godot) consuma quegli eventi.
- **Niente random non controllato.** Un solo `random.Random(seed)` passato nello stato. Stesso seed + stessi input → stessa battaglia (test, debug, replay).

## Struttura

```
src/
  config.py
  sim/        # motore
    board.py    # Board, BoardPosition, distance
    unit.py     # BattleUnit
    actions.py  # registro azioni (dopo)
    events.py   # (dopo)
    battle.py   # BattleState + loop (dopo)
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
    speed: int          # iniziativa

@dataclass(frozen=True)
class BattleUnit:       # istanza in battaglia
    id: str
    position: BoardPosition
    team: str
    stats: UnitStats
    current_hp: int

@dataclass
class BattleState:
    board: Board
    units: dict[str, BattleUnit]
    turn_order: list[str]
    current: int
    round: int
    rng: random.Random
```

Niente abilità/status/oggetti finché non servono davvero.

**Definizione vs istanza.** `UnitStats` è com'è fatto "il guerriero" e un giorno si caricherà da JSON; `BattleUnit` è quel guerriero qui, con 12 HP. Le stat non cambiano quasi mai in battaglia, `position` e `current_hp` a ogni turno.

**Stat piatte dentro `UnitStats` per ora.** Sottogruppi (`Health`, `Attack`, ...) diventano value object quando hanno comportamento proprio o si passano interi a una funzione. Segnale per farlo: il gruppo arriva a 2-3 campi e compare la prima funzione che li usa tutti.

**`team`: `str` per ora, `StrEnum` poi.** Le squadre sono un insieme chiuso e noto (`"player"` / `"enemy"`), quindi il tipo giusto è un `StrEnum`: si continua a leggere come stringa e a serializzare in JSON, ma i valori sbagliati saltano fuori subito. Da fare quando serve, non ora.

### 3. Azioni

- Dataclass piccole e **senza metodi**: `Move(unit_id, dest)`, `Attack(unit_id, target_id)`, `Wait(unit_id)`. Sono la registrazione di una scelta, e devono restare serializzabili: il replay è `seed + lista di azioni` e la webapp le manda in JSON.
- Due funzioni separate: `is_legal(state, action) -> bool` e `resolve(state, action) -> list[Effect]`. Separarle serve perché sia la UI manuale sia i gambit chiedono "è possibile?" senza eseguire.
- Lo stato lo tocca solo l'handler dell'effetto: `apply(state, effect) -> (state, list[Event])`. Vedi *Azioni, effetti, eventi*.
- Utile anche `legal_actions(state, unit)`: la UI manuale la usa per mostrare le opzioni, i gambit per filtrare.
- Movimento: **BFS** delle caselle raggiungibili entro `movement_range`, evitando ostacoli e unità.
- Turno stile FFT: **un movimento + un'azione**. PA più avanti.

**Le azioni non stanno nell'unità.** L'unità dichiara *quali* azioni conosce, il motore sa *come* funzionano:

- registro globale `dict[str, ActionDef]` in `actions.py` — chiave `"attack"` / `"move"` / `"wait"`, e l'`ActionDef` porta i dati (costo, portata, bersagli ammessi) più `is_legal` e `apply`;
- sull'unità solo le chiavi: `actions: tuple[str, ...]`.

`legal_actions(state, unit)` = chiavi dell'unità → registro → tieni le legali. Da aggiungere quando esiste la prima unità con un set di azioni diverso dalle altre; finché sono tutte uguali il campo non dice niente.

### 3b. Azioni, effetti, eventi

Il taglio da fare **subito**, perché spostarlo dopo è caro. Il resto (registri, targeting come dati, status) si aggiunge quando serve.

- **Azione** = la scelta: chi fa cosa a chi. Dato puro, serializzabile.
- **Effetto** = cosa succede allo stato: 5 danni, +2 veleno. Handler piccoli e stupidi, **un bersaglio alla volta**.
- **Evento** = resoconto di quello che è successo. Lo consumano UI, log e un giorno i dialoghi.

Non è uno a uno: un'azione può produrre N effetti (più bersagli, danno + status), e un effetto può non venire da nessuna azione (veleno a inizio turno). Se il danno lo applicasse `Attack`, il danno da veleno sarebbe codice diverso che deve restare d'accordo su difese, resistenze, scudi ed eventi.

**Coda, non `for`.** Risolvi gli effetti con un `deque` consumato finché non è vuoto: costa 3 righe oggi e il giorno delle reazioni ("quando vengo colpito contrattacco") un handler accoda senza che il loop sappia niente.

**Da fare ora:** `Move` e `Attack` concretissimi, `Damage` come unico effetto, la coda. Zero registri, zero classi base, zero `ActionDef`.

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
