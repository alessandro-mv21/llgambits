# Storico — guida di massima fino al traguardo 1

> Archiviato il 25 settembre 2026. Contiene passi intermedi e proposte superate.
> Il percorso aggiornato è nelle [note correnti](../scratchpad/Note.md).

> Traccia di lavoro, non spec. Da aggiornare man mano.

## Percorso a lungo termine

Percorso chiarito il 22 settembre 2026. Questo è il riferimento attuale per l'ordine delle fasi; il piano in `design_recap.md` è storico. I dettagli tecnici nelle sezioni successive restano proposte da adattare.

1. **Combattimento manuale in Python abbastanza completo** da provare le scelte tattiche fondamentali. Le meccaniche si aggiungono progressivamente, senza aspettare tutto il contenuto del gioco finale.
2. **Test del combattimento manuale**, con CLI e/o interfaccia grafica essenziale. Conta poter giocare e capire cosa succede; la rifinitura visiva viene dopo.
3. **Implementazione dei gambit**, inizialmente definiti a mano, che scelgono azioni usando le stesse regole del combattimento manuale.
4. **Test dei gambit con interfaccia grafica essenziale**: osservare la battaglia, capire quali regole scattano e correggere la strategia.
5. **Implementazione e prova dell'LLM che traduce il linguaggio naturale in gambit**. Si valida la traduzione su un sistema di regole già funzionante e osservabile.
6. **Riscrittura in Godot**, affidata all'assistente su richiesta dell'utente quando si arriverà a questa fase. Si trasferiscono le regole e i comportamenti verificati; la struttura delle classi può essere ripensata per Godot.
7. **Proseguimento e ampliamento del gioco in Godot**, che diventa l'ambiente principale di sviluppo.

Python è un prototipo per imparare, sviluppare e validare il gioco. Si possono usare classi e librerie Python senza progettare già strutture dati pronte per il porting. Restano utili regole esplicite, separazione tra simulazione e interfaccia, e scenari di test con risultati attesi: serviranno a verificare la riscrittura.

Dopo il passaggio a Godot, il simulatore Python resta vivo come banco di prova: ogni nuova meccanica si sperimenta e si testa lì prima dell'implementazione in Godot. I due motori avranno quindi lo stesso comportamento atteso, ma non devono condividere struttura interna o essere portati riga per riga.

## Dove siamo

**Fatto:** board e BFS, `MoveAction` con `legal_destinations`, `EndTurnAction` / `EndTurnEffect`, timeline con ritardo `BASE_DELAY // speed` (speed intera, scala ~100, validata in `UnitStats`) e `preview_turns` (test anteprima == turni reali), `TurnState` (`unit_id`, `has_moved`, `has_acted`), effetti `SpendMoveEffect` / `SpendActionEffect` separati da `MoveEffect` (spostare un'unità non consuma per forza il suo movimento), `AttackAction` + `legal_targets` (nemici entro `attack_range`, niente fuoco amico) + `DamageEffect` (danno fisso per ora, HP bloccati a 0), `new_battle_state`, `execute_action`, `Controller` + `HumanController` + CLI (`move X Y | attack ID | end`).

**Traguardo 1 raggiunto — battaglia manuale CLI** (24 settembre 2026):

- Coda di effetti con `deque`: `apply` restituisce `(effects, events)`; i figli sono applicati subito dopo il genitore, nell'ordine dichiarato.
- KO: `is_alive` deriva dagli HP, `KOEffect` rimuove l'unità dalla timeline, il corpo resta sulla board come ostacolo e non è più un bersaglio valido.
- `defeated_team()` rileva una squadra interamente KO. CLI e `__str__` mostrano i KO; gli eventi descrivono movimento, danno, KO e fine turno.
- Scenario manuale 2 contro 2 in `scripts/test_battle.py`, verificato fino alla fine anche dall'utente.
- `Battle.run()` contiene il ciclo fino alla sconfitta di una squadra, senza limite di turni. È un generatore: restituisce gli eventi di una singola azione a ogni iterazione e lascia al chiamante il tempo di presentarli. La CLI stampa eventi e stato; `step()` resta disponibile per eseguire una singola azione.

**GUI di debug con NiceGUI** (decisione del 24 settembre 2026):

La CLI resta poco leggibile per le prove tattiche: serve una vista grafica con griglia, unità e HP, turno corrente, comandi manuali, timeline, statistiche e registro degli eventi. La priorità è osservare e capire il motore.

È stato provato un frontend React + TypeScript/Vite con API FastAPI, poi rimosso prima del commit su richiesta dell'utente. Node, npm, build separata e gestione dei due ambienti sono troppo pesanti per questo progetto di debug. Sono stati rimossi frontend, adattatore HTTP, test web, script di avvio e dipendenze dedicate. Motore, CLI, eventi, scenario 2 contro 2 e `Battle.run()` restano il punto di partenza.

**Scelta attuale:** NiceGUI in modalità browser, nel solo ambiente Python gestito da `uv`. Avvio: `uv sync` e `uv run python -m src.gui.app` (oppure `scripts/run-gui.sh`). Nessuna build frontend o toolchain Node richiesta a chi clona la repository.

La GUI vive in `src/gui/` e offre griglia interattiva, ispettore, timeline, risorse del turno, registro per azione e JSON espandibile. Ogni pagina ha una battaglia indipendente; ricaricarla ricomincia lo scenario. Le sessioni e lo storico sono Python senza dipendenze da NiceGUI, mentre selezione, modalità e pannelli appartengono alla vista. Il motore e la CLI sono rimasti invariati. Uso e struttura in `docs/gui.md`.

**Porting futuro:** Python resta il banco di prova per meccaniche, gambit e integrazione LLM. Si preservano separazione delle responsabilità e scenari verificabili; non si progettano contratti NiceGUI o formati di rete per imitare Godot. Nel porting si confronteranno regole e risultati delle stesse sequenze di azioni.

La GUI comunica con il motore tramite azioni ed eventi. `run()` resta adatto ai controller sincroni; l'input grafico non deve bloccarsi sul controller che legge dal terminale. L'utente autorizza un maggiore contributo dell'assistente al codice dell'interfaccia, ma le modifiche alle regole del motore restano da discutere nel percorso di apprendimento.

`RandomController` con seed e prove a velocità diverse restano utili e possono arrivare prima o dopo la GUI, senza bloccarla.

**Da valutare più avanti — KO:**

- **Cura e resurrezione.** Con `is_alive` ricavato dagli HP, una cura su un KO lo resusciterebbe: la cura deve rifiutare i KO, la resurrezione è un effetto a parte con targeting "alleato KO".
- **Tempo di rientro in timeline** dopo la resurrezione: probabilmente tempo corrente + un ritardo, come a inizio battaglia. Oggi il tempo corrente non esiste come campo (è il `next_action_time` di chi è di turno).
- **KO come status**, quando esisteranno gli status: durata, icona, immunità. Eventuale cristallizzazione alla FFT (il corpo sparisce dopo N turni e libera la casella).
- **L'unità di turno che va KO durante il proprio turno** (fuoco, contrattacco): il turno deve passare al successivo. Oggi impossibile.

## Principi

- **Il motore non sa niente di CLI, web o LLM.** Riceve un'azione, muta lo stato (solo tramite effetti) ed emette eventi. Tutto il resto (stampa CLI, pagina web, un giorno Godot) consuma quegli eventi.
- **Niente random non controllato.** Ogni fonte di casualità ha un seed: i controller random hanno il proprio `random.Random(seed)`, e quando il motore avrà casualità sua (crit, mancati) avrà un rng nello stato. Stesso seed + stessi input → stessa battaglia (test, debug, replay).

## Struttura

```
src/
  sim/          # motore
    config.py     # costanti (BOARD_SIZE, ...)
    board.py      # Board, BoardPosition, distance, reachable_positions (BFS)
    unit.py       # UnitStats, BattleUnit
    state.py      # BattleState + interrogazioni semplici + __str__ di debug
    actions.py    # Action (ABC) e sottoclassi, legal_destinations
    effects.py    # Effect (ABC), MoveEffect, EndTurnEffect, ...
    timeline.py   # chi agisce, ritardo dopo un turno, anteprima dei prossimi turni
    battle.py     # new_battle_state, coda degli effetti, orchestratore (step / run)
    events.py     # MovedEvent, DamagedEvent, KOEvent, TurnEndedEvent
  cli/          # presentazione da terminale
  gui/          # NiceGUI: vista di debug e sessione Python
  gambits/      # regole + controller che le esegue (dopo)
scripts/        # entry point da terminale (battaglia CLI, runner headless)
tests/
```

- Un file per concetto, niente `models.py`: è un nome che attira tutto e diventa un file enorme. `BoardPosition` sta in `board.py`, perché board e posizione si usano sempre insieme.
- Import sempre con il prefisso `src.` (`from src.sim.board import ...`), e si lancia con `python -m src.sim.battle`. Un `sim.` senza prefisso passa in pyright (aggiunge `src/` da solo) ma fallisce a runtime. Facoltativo: sistemare il packaging per importare `sim.` ovunque.
- Direzione delle dipendenze: `board` ← `unit` ← `state` ← `timeline` ← `effects` ← `actions` ← `battle`. Lo stato non importa la timeline (import circolare): per questo `new_battle_state` sta in `battle.py`.

## Step

### 1. Board

- `Board` frozen: `width`, `height`. Niente matrice di oggetti.
- `BoardPosition`: dataclass frozen con slots `(x, y)` → usabile come chiave e nei set.
- La board **non contiene le unità**: ogni unità sa dov'è, l'occupazione si ricava dalla lista unità (una sola fonte di verità).
- **4 direzioni ortogonali + distanza di Manhattan.** `distance` è funzione libera, non dipende dalla board.
- Ostacoli: **non** un `blocked` sulla board, ma entità nello stato, come le unità (vedi *Ostacoli ed entità*). La board resta solo geometria; un eventuale tipo di terreno (erba/acqua) sarà una proprietà della casella.
- Funzioni: `in_bounds`, `neighbours(pos)` (già filtrate da `in_bounds`), `distance(a, b)`.

**`reachable_positions(board, start, max_steps, blocked) -> dict[BoardPosition, int]`** — BFS, casella → passi per arrivarci.

- Coda FIFO con `collections.deque` (`popleft` è O(1), `list.pop(0)` è O(n)). Esplorando a strati, la prima volta che raggiungi una casella è anche la strada più corta.
- Si segna come visitato **quando si mette in coda**, non quando si toglie.
- La partenza è nel risultato a distanza 0; è chi chiama a decidere se restare fermi conta.
- `blocked: AbstractSet[BoardPosition] = frozenset()`: accetta sia `set` sia `frozenset`, e il default immutabile evita la trappola dell'argomento mutabile.
- Pura geometria: non sa cosa sia un'unità, i blocchi li calcola chi chiama.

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
```

Niente abilità/status/oggetti finché non servono davvero.

**Definizione vs istanza.** `UnitStats` è com'è fatto "il guerriero" e un giorno si caricherà da JSON; `BattleUnit` è quel guerriero qui, con 12 HP. Le stat non cambiano quasi mai in battaglia, `position` e `current_hp` a ogni turno.

**Mutabile / immutabile.** `BattleState` e `BattleUnit` sono mutabili: gli effetti modificano i campi direttamente (`unit.position = ...`, `unit.current_hp -= ...`), niente `replace`. Frozen restano le cose che non cambiano in battaglia (`UnitStats`, `Board`, `BoardPosition`) e i messaggi (azioni, effetti, eventi). La regola che conta è un'altra: **lo stato lo mutano solo gli effetti**. Il determinismo viene dal seed, non dall'immutabilità.

**Cosa sta nello stato: criterio della durata di vita.** Posizione e HP vivono per tutta la battaglia, per unità → `BattleUnit`. I tempi della timeline pure, ma stanno in un dict a parte perché l'anteprima ne copia solo quello. `has_moved` vive per **un solo turno** e non è di un'unità ma del turno in corso → un campo dello stato, non N flag sulle unità. I campi del turno restano piatti finché non arriva `has_acted`; lì si raggruppano in un `Turn`, così un turno nuovo parte pulito da solo (`state.turn = Turn(...)`).

**Lo stato contiene dati e interrogazioni semplici** (`get_unit_from_id`, `get_unit_at_position`; poi `occupied_positions`, `living(team)`), non le regole di gioco: quelle stanno in azioni, effetti e timeline.

**Stat piatte dentro `UnitStats` per ora.** Sottogruppi (`Health`, `Attack`, ...) diventano value object quando hanno comportamento proprio o si passano interi a una funzione. Segnale: il gruppo arriva a 2-3 campi e compare la prima funzione che li usa tutti.

**`team`: `str` per ora, `StrEnum` poi.** Le squadre sono un insieme chiuso, quindi il tipo giusto è uno `StrEnum`: si legge e si serializza come stringa, ma i valori sbagliati saltano fuori subito.

**`__str__` di debug.** `print(state)` mostra la griglia (una lettera per unità) e sotto la legenda con squadra, HP, posizione, prossimo tempo e chi è di turno. È una vista di debug: la render per il giocatore sta in `src/cli/`. Il `__repr__` resta quello della dataclass.

### 3. Azioni

**Command pattern.** Ogni azione è una classe che porta i propri dati e sa validarsi e dire quali effetti produce. Insieme **aperto**: niente union da allungare, aggiungere un'azione = una classe nuova.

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

- `ABC` + `@abstractmethod`: una sottoclasse che non implementa `_is_legal` e `resolve` non si può istanziare. Serve `ABC`: senza, `@abstractmethod` a runtime non fa niente. Il controllo scatta all'istanziazione e non guarda la firma (quella la controlla pyright).
- **Template method**: `is_legal` sta nella base e fa i controlli comuni a tutte le azioni ("è il tuo turno?"), poi delega a `_is_legal` quelli specifici (`has_moved` e destinazione per il movimento). Un'azione nuova non può dimenticare il controllo del turno. `@final` fa segnalare a pyright chi sovrascrive `is_legal`. Da rivedere solo se nascerà un'azione eseguibile fuori turno (le reazioni no: sono effetti, non azioni).
- `kw_only=True`: evita il problema dei default nei campi ereditati, e `MoveAction(actor_id=..., target_position=...)` si legge meglio. Ogni sottoclasse vuole il **suo** decoratore `@dataclass(frozen=True, kw_only=True)`.
- Serializzabili lo stesso (i metodi non finiscono nel JSON): il replay è `seed + lista di azioni` e la webapp le manda in JSON.
- `is_legal` e `resolve` separati perché UI e gambit chiedono "è possibile?" senza eseguire.

Azioni attuali: `MoveAction` (legale se non ti sei ancora mosso e la destinazione è raggiungibile) ed `EndTurnAction` (sempre legale nel tuo turno, chiude il turno; è anche il "resto fermo").

**Due regole:**

- **`resolve` non muta lo stato**: legge e restituisce effetti. A mutare sono solo gli effetti.
- **L'azione non muta sé stessa**: resta frozen, è la registrazione di una scelta.

**Le regole riusabili sono funzioni libere, accanto all'azione.** `legal_destinations(state, unit_id) -> dict[BoardPosition, int]` mette insieme geometria (`reachable_positions`) e fatti (dove stanno le unità), toglie la casella di partenza, e la usano `MoveAction.is_legal`, la UI (caselle da colorare) e i gambit ("avvicinati"). Una sola funzione → UI e motore non possono divergere. Stesso schema per l'attacco con `legal_targets`. Non come metodi di `BattleState`, che diventerebbe il posto di tutte le regole. Il calcolo dei blocchi oggi è dentro `legal_destinations`; va in `state.occupied_positions()` quando servirà altrove (rocce, piazzamento iniziale).

**Metodi vs registro.** Metodi sulla classe per *cosa fa* una cosa; registro (`dict[str, type[...]]`) solo per *trovare la classe da un nome*, quando il tipo arriva da una stringa nei dati (`{"type": "damage"}` nel JSON delle abilità, condizioni dei gambit). Le azioni oggi le costruisce il codice, quindi niente registro.

**Le azioni non stanno nell'unità.** Quando esisterà la prima unità con un set di azioni diverso dalle altre, sull'unità andranno solo i nomi di quelle che conosce; finché sono tutte uguali non serve.

**Il turno.** Un turno = **un movimento + un'azione**. PA più avanti. Il controller decide **un'azione alla volta** e l'orchestratore richiama finché il turno non è chiuso: serve alla UI manuale (muoviti, guarda, poi scegli chi attaccare), e i gambit rivalutano le regole sullo stato nuovo, il che è anche più corretto. Chi agisce e quando lo decide la timeline.

**Il danno (prossimo).** La formula sta in `resolve` dell'attacco (`amount = attacker.stats.attack` per ora); l'effetto `Damage` fa sottrazione, clamp a zero, morte. Difese e resistenze andranno nell'effetto, perché valgono per ogni sorgente di danno.

### 3b. Azioni, effetti, eventi

Il taglio da fare **subito**, perché spostarlo dopo è caro. Il resto (registri, targeting come dati, status) si aggiunge quando serve.

| | Tempo | Movimento | Attacco |
|---|---|---|---|
| **Azione** | intenzione | "u1 vuole andare in (3,1)" | "u1 vuole attaccare u2" |
| **Effetto** | ordine | "sposta u1 in (3,1)" | "togli 5 HP a u2" |
| **Evento** | passato | "u1 si è mosso da (1,1) a (3,1)" | "u2 ha perso 5 HP, ne ha 3" |

- **Azione** = la scelta. Frozen e serializzabile. `resolve` **decide** cosa succede (bersagli, quantità, quali effetti): qui stanno le regole di gioco, ma non muta niente.
- **Effetto** = l'ordine da eseguire. `apply(state)` è **l'unico punto che muta lo stato**, in modo meccanico e senza validare (la legalità l'ha già controllata l'azione). Porta esplicitamente il suo bersaglio (`unit_id`), non lo deduce dallo stato. Riceve lo stato in `apply`, non alla costruzione. Piccolo e stupido, **un bersaglio alla volta**, riusabile da sorgenti diverse (un `MoveEffect` lo producono il movimento, uno spintone, un teletrasporto).
- **Evento** = resoconto di quello che è successo. Lo consumano UI, log e un giorno i dialoghi; nessuno lo legge per cambiare lo stato (niente event sourcing).

Nomi: `MoveAction` → `MoveEffect` → `Moved`.

Effetti attuali: `MoveEffect` (sposta, `has_moved = True`) ed `EndTurnEffect` (avanza il tempo di chi ha finito, sceglie il prossimo dalla timeline, azzera `has_moved`). Per ora `apply` restituisce `None`; diventerà `list[Event]` con gli eventi.

Non è uno a uno: un'azione può produrre N effetti (più bersagli, danno + status), e un effetto può non venire da nessuna azione (veleno a inizio turno). Se il danno lo applicasse l'attacco, il danno da veleno sarebbe codice diverso che deve restare d'accordo su difese, resistenze, scudi ed eventi.

**Coda, non `for`.** Risolvi gli effetti con un `deque` consumato finché non è vuoto: costa 3 righe e il giorno delle reazioni ("quando vengo colpito contrattacco") un effetto accoda senza che il loop sappia niente.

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

Pipeline: valida (costo, cooldown, status) → risolvi il `targeting` in una lista di unità → espandi effetti × bersagli nella coda → consuma la coda (ogni effetto muta lo stato ed emette eventi) → eventi alla UI.

Punti che contano:

- **Targeting e filtri sono separati.** I bersagli dell'abilità sono tutti i nemici; `has_tag: humanoid` si applica **in fase di espansione**, non dentro l'effetto del veleno, che resta stupido.
- **`damage` è l'effetto con più logica del gioco** (potenza, difesa, resistenze, scudi, crit). Averne uno solo è il motivo per cui veleno, attacco base e fulmine ereditano gratis le stesse regole.
- **"Al turno dopo solo l'attacco base" è uno status, non un flag.** Come status ha durata, si vede in UI, una cura lo toglie, un'immunità lo previene, e la regola sta in un posto solo: `is_legal` («hai `exhausted` → solo azioni con tag `basic`»). UI e gambit non ne sanno niente perché chiedono `is_legal`. In generale: **gli status sono il meccanismo con cui il passato limita il futuro**.
- **I tag** (`humanoid`, `basic`, `spell`, `fire`) sono il modo standard per far dialogare contenuti scritti in momenti diversi. Costo: sono stringhe, un refuso non dà errore — prima o poi serve un validatore al caricamento.
- **La varietà vive nei dati, non nelle classi**: le azioni restano poche (muoviti, usa un'abilità, usa un oggetto, fine turno) e l'attacco base finirà probabilmente per essere un'abilità.

Costo reale dell'esempio, partendo da un motore con danno e status: `element` + resistenze = codice nell'effetto `damage`; `humanoid` = un campo + un filtro; `exhausted` = una riga in `is_legal` + il tag `basic`; tutto il resto = zero codice. Ma *"danno dimezzato per ogni nemico oltre il primo"* è un effetto nuovo, perché è logica: **niente `if` dentro i dati**.

**Pydantic: ai confini, non nel motore.** Serve dove entrano o escono dati (JSON delle unità, gambit, API web, output dell'LLM). Nel motore costerebbe validazione inutile a ogni oggetto creato (la BFS ne crea centinaia) e una dipendenza esterna nel cuore del gioco. Le dataclass si validano e serializzano lo stesso con `pydantic.TypeAdapter`, senza duplicare le classi. Per le azioni in JSON servirà un campo `kind: Literal["move"]` per distinguerle.

### 4. Eventi

```python
@dataclass(frozen=True)
class Moved:   unit_id: str; path: list[BoardPosition]
@dataclass(frozen=True)
class Damaged: unit_id: str; amount: int; hp_left: int
@dataclass(frozen=True)
class Died:    unit_id: str
# TurnStarted, BattleEnded, ...
```

Gli eventi sono un resoconto: lo stato cambia solo in `apply`. La CLI stampa eventi, non ispeziona lo stato. Il percorso per `Moved` si ottiene facendo tenere alla BFS anche "da quale casella sono arrivato qui".

### 5. Orchestratore e controller

```python
class Controller(Protocol):
    def decide(self, state: BattleState, unit_id: str) -> Action: ...

class Battle:
    def __init__(self, state: BattleState, controllers: dict[str, Controller]): ...  # per squadra
    def step(self) -> None: ...
    def run(self) -> None: ...
```

- **`step()`** esegue **una** azione: unità di turno (`state.current_unit_id`) → il controller della sua squadra decide → `is_legal` (se no: eccezione, un controller automatico che propone mosse illegali è un bug) → `resolve` → effetti in coda → (poi) eventi.
- **`run()`** chiama `step()` finché una squadra non è tutta KO. Niente pareggi per limite di turni. Da valutare per il runner headless: un tetto di sicurezza (come `MAX_EFFECTS_PER_ACTION`) che segnala come errore una battaglia che non finisce, per esempio due strategie che non attaccano mai.
- `step()` separato perché CLI e web manuale vogliono fermarsi dopo ogni passo. Il loop non sa chi decide.

Primi controller:

- `RandomController`: il proprio `random.Random(seed)`; se non si è mosso e ha destinazioni ne sceglie una (dalle chiavi **ordinate**, per non dipendere dall'ordine di inserimento), altrimenti `EndTurnAction`.
- `HumanController`: input da terminale; è lui a richiedere finché l'input non è legale.

→ **Traguardo 1:** battaglia manuale giocabile da CLI.

### 6. Battaglia manuale in webapp

Prima dei gambit, la stessa battaglia manuale giocabile dal browser (vedi nota in fondo).

- Backend **FastAPI**, frontend HTML + JS puro.
- Stato lato server senza sessioni: il client manda `setup + seed + lista di azioni finora`, il server rigioca tutto, applica la nuova azione e restituisce eventi + azioni legali per il passo successivo. Funziona perché il sim è deterministico, ed è la stessa cosa che serve per il replay.
- La barra dei prossimi turni (stile FFX) da `preview_turns`.
- Ordine: griglia statica → click su unità mostra caselle raggiungibili → movimento/attacco → animazione degli eventi.

→ **Traguardo 2:** battaglia manuale giocabile dal browser.

### 7. Gambit

```python
@dataclass
class Gambit:
    conditions: list[Condition]   # quando (su sé / campo)
    target: TargetSpec            # su chi
    action: str                   # "attack", "end_turn", ...

@dataclass
class TargetSpec:
    side: str                     # "enemy" | "ally" | "self"
    filters: list[Filter]         # es. hp_below(50%), in_range
    pick: str                     # "nearest" | "lowest_hp" | ...
```

- `GambitController` implementa `Controller`: scorre la lista, **vince la prima regola applicabile** (condizioni vere, almeno un bersaglio valido, azione legale). L'ultima è un fallback.
- Condizioni, filtri e `pick` in **registri** `dict[str, funzione]`: arrivano da dati per nome, quindi qui il registro serve.
- I gambit sono **dati** (dict/JSON) parsati in dataclass: un giorno l'LLM produrrà quel JSON, quindi il formato è il contratto.
- Movimento: se il bersaglio è fuori portata, avvicinati e attacca se ci arrivi: alla prima chiamata `decide` restituisce il movimento, alla seconda rivaluta le regole e restituisce l'attacco.
- **Traccia di valutazione:** quale regola è scattata e perché le precedenti no. Serve per il debug e in UI.
- Unità a gambit e unità manuali si possono mescolare: cambia solo il controller.

→ **Traguardo 3:** gambit vs gambit (e vs umano) da CLI e web, con evidenziazione della regola che scatta.

### 8. Runner headless (facoltativo)

`run_battle(setup, seed) -> list[Event]` senza input. 100 battaglie → chi vince, quali regole non scattano mai.

## Timeline

**Timeline stile FFX, non round.** La velocità decide *quanto spesso* agisci, non solo l'ordine: un'unità veloce può agire due volte di fila. Il round non esiste; l'unità atomica è il **turno di un'unità**.

- Stato: `next_action_time: dict[str, int]`. Il prossimo turno va all'unità col tempo minimo; parità risolte in modo deterministico con la chiave `(tempo, -speed, id)` (Python confronta le tuple elemento per elemento).
- **L'unità di turno si salva (`current_unit_id`), non si ricava dal minimo.** Con Haste/Slow/Delay un'altra unità può diventare il minimo *durante* il turno di qualcuno: se fosse ricavata, il turno cambierebbe mano a metà. La timeline decide chi *inizia* il prossimo turno; lo fa solo `EndTurnEffect` (e `new_battle_state` per il primo).
- `new_battle_state(board, units)`: tempi iniziali = `turn_delay` di ciascuno (come se avessero appena finito un turno), poi il primo di turno dalla timeline. Nessuno costruisce lo stato a mano.
- Dopo il turno il tempo avanza di `turn_delay(unit) = BASE_DELAY // speed`. **Interi, non float**: con i float due arrivi "simultanei" differiscono per arrotondamento e l'ordine diventa un caso. `BASE_DELAY` grande (es. 10000).
- **Anteprima dei prossimi N turni** (la barra di FFX): `preview_turns` simula in avanti su una *copia* dei tempi. Anteprima e battaglia usano la **stessa** funzione per scegliere il prossimo (`_earliest_unit_id`) e la stessa `turn_delay`, altrimenti la UI mente. Test principale: anteprima dei prossimi N == N turni reali.
- Il round-based è un caso particolare: stesso avanzamento per tutti, velocità solo come ordine di partenza.
- Conseguenze: durate degli status in turni di chi le subisce; fine battaglia solo per KO di una squadra; un'unità morta va tolta anche da `next_action_time`.
- Dopo: costo diverso per azione (attacco pesante = più attesa) → `turn_delay` prende anche l'azione. Da fare con le abilità.
- Dopo, con i buff: **speed cambiata durante l'attesa.** Oggi cambiare la speed non tocca il `next_action_time` già calcolato, quindi il buff vale dal ritardo successivo. Alternativa: riscalare l'attesa rimasta, `now + ceil(restante × vecchia_speed / nuova_speed)` (come in `mobile-agents`); il buff agisce subito e un'unità buffata a metà attesa può giocare due volte di fila appena attivato. Le stat base restano immutabili: il buff è un modificatore su `BattleUnit`, con una `effective_speed(unit)` usata da ritardo e spareggi.
  - FFX: il contatore di un'unità è `tick speed × rank dell'azione × stato` (Haste ½, normale 1, Slow 2), quindi Haste dimezza i tick che seguono ogni azione. **Da verificare** se ricalcola anche il contatore già in corso al momento del cast. Riferimento: *Stat Mechanics FAQ* di SinirothX su GameFAQs. Ritardare il turno di un nemico è una cosa a parte (Delay Attack / Delay Buster), non un effetto della speed.

## Ostacoli ed entità

Criterio: **la cosa occupa la casella o è la casella?**

- Roccia, barile, torretta → **occupano** la casella (un'unità non ci sta), possono avere HP, essere distrutti o spinti: sono **entità**, allo stesso livello delle unità.
- Erba, acqua, fango → **sono** la casella (un'unità ci sta sopra), nessun HP, non bersagliabili: proprietà della **board**.

Conseguenze: la board è solo geometria; l'occupazione si ricava da tutte le entità allo stesso modo (una roccia blocca come un nemico); una roccia distruttibile viene quasi gratis.

Da evitare: una `Entity` generica con venti campi opzionali (`team=None`, `speed=0`). Meglio tipi separati nello stesso stato — `units` e `obstacles`, con al massimo una base comune `id` / `position` / `blocks_movement` — e passare a entità con componenti (ECS) solo se rocce e unità finiscono per condividere davvero il comportamento.

## Fuori per ora

PA, abilità, status, aree, reazioni, costi diversi per azione, altezze, alleati attraversabili. Entrano quando il gioco base funziona e ne senti la mancanza.

## Strumenti e test

- `uv run ruff check src`, `uv run ruff format src`, `uvx pyright src`.
- `uv run pytest` (limitato a `tests/` da `testpaths`). Scenari minimi (board 5×5, due o tre unità), il sim è puro e deterministico. Primi casi: BFS (rombo di `2r(r+1)+1` caselle, angolo, unità che blocca), regole del turno, anteprima == turni reali, a speed doppia il doppio dei turni.

## Nota: perché manuale prima dei gambit

- Costringe a costruire bene `is_legal` e le funzioni tipo `legal_destinations`, che i gambit riusano uguali.
- Il gioco si prova "a mano" e si capisce se il combattimento base è interessante, indipendentemente dalle regole automatiche.
- La UI manuale (caselle raggiungibili, portata, bersagli) è quasi tutta riusabile per visualizzare i gambit.
- Costo: il web manuale è interattivo, mentre una battaglia a gambit è solo un replay. Il rigioco da `seed + azioni` tiene il server senza stato e riduce il costo.
- Rischio: rifinire troppo la UX manuale, che nel gioco finale sarà secondaria. Basta che sia usabile.
