# Constraints binding every task

Copied verbatim from the plan (docs/superpowers/plans/2026-12-10-motore.md), section Global Constraints:

## Global Constraints

- Codice in `src/engine/`, test in `tests/engine/`; nessun import da
  `src.sim`, `src.content`, `src.web`, `src.cli`, `src.describe`.
- Import sempre con il prefisso `src.` (`from src.engine.dice import Pcg32`);
  moduli lanciati con `uv run python -m src.engine.<modulo>`.
- Controlli a fine compito: `uv run ruff check src tests/engine`,
  `uv run ruff format src tests/engine`, `uvx pyright src`, `uv run pytest`.
- Docstring Google style, descrittive ed esaustive; mai il diario delle
  decisioni. Testi visibili di CLI ed errori in inglese; documentazione in
  inglese (dal 12 dic; i documenti già scritti restano in italiano e si
  traducono in seguito: si scrive in inglese solo ciò che si crea o si riscrive).
- Tutto è intero: nessun `float` nel motore. Le divisioni sono `//` di
  Python, che arrotonda per difetto anche con i negativi (−3750 // 100 = −38).
- Ogni ordine è definito: unità nell'ordine dello scenario, poi la riserva;
  celle per distanza, poi y, poi x; mai l'ordine di iterazione di un `set`.
- Ogni numero casuale viene dai dadi della battaglia; chi decide (controller,
  anteprima) non li usa mai.
- Costanti del codice (`src/engine/constants.py`): soglia della timeline
  1000; roll da 95 a 105; critico ×250%; tetto di 1000 effetti per comando;
  tetto di 100 comandi per turno; limite predefinito di 1000 turni; versione
  del formato dei file 2.
- Statistiche predefinite: `jump` 2, `dodge_chance` 0, `crit_chance` 10,
  `outgoing_damage` e `incoming_damage` 100, resistenze 0. Limiti: `max_hp`
  ≥ 1; `attack`, `defence`, `movement_range`, `jump`, `speed`,
  `outgoing_damage`, `incoming_damage` ≥ 0; `dodge_chance` e `crit_chance`
  0–100; `resistance.<id>` −100…100.
- Id dei contenuti: `^[a-z0-9_]+$`; il file si chiama come l'id; gli id delle
  unità di uno scenario non possono essere `bearer`, `other`, `cause`,
  `subject`.
- Niente retrocompatibilità e niente test che non verificano una regola: un
  test o un campo che non serve più si toglie.
- Commit: uno per compito, sul branch `engine`, con il messaggio indicato e la
  riga `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`. Autorizzati
  dall'utente il 10 dicembre per questo branch; niente merge; il push lo fa solo il controllore (R12).

## Conventions for this execution

- Docstrings and code comments are in English, Google style: descriptive and
  complete, never a diary of decisions ("we changed X to Y").
- The plan text is in Italian; "Compito N" means "Task N". Test code blocks in
  a brief are the requirements: copy their values exactly (`ruff format` may
  reflow them, that is fine). If a test and a rule in the brief disagree, say
  so in your report instead of silently changing either.
- The spec the plan implements is in docs/engine/ (index: coverage.md). Read
  the part you need when a brief points at it or leaves something open.
- Content models: discriminator fields (`type` of effects, `quantity` of
  quantities, `format`, `id`) have no default; only command models default
  `type` to their own value.
- Never modify the old code (src/sim, src/content, src/web, src/cli,
  src/describe.py) or its tests, and never `git add` files outside your task.
- Run before committing: `uv run ruff check src tests/engine`,
  `uv run ruff format src/engine tests/engine`, `uvx pyright src`,
  `uv run pytest` (old and new tests must all pass).
- Commit on the current branch (`engine`) with the message given in the task,
  followed by a blank line and:
  `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`
  Never push (the controller pushes, per R12), merge, switch branches or rewrite history.

## Review scope (richiesta dell'utente, 12 dic)

Ogni reviewer, oltre a conformità alla specifica, bug e modi di fallire, giudica:
- la **logica e il design** dell'implementazione: algoritmo più semplice possibile e corretto, niente ridondanze o fragilità, il codice si legge come la regola che implementa (serve a chi lo riscrive in un altro linguaggio), nomi e forme dei dati, niente duplicati o codice morto o troppo generale;
- la **pulizia**: docstring accurate, commenti utili (non rumore né diario delle decisioni), struttura, leggibilità dei test;
- la **forza dei test**: ogni regola della specifica deve far fallire almeno un test se viene tolta o invertita (mutazioni in memoria).

## Divisione intera portabile (R14)

Il motore è la specifica per riscrivere il gioco in Godot (GDScript/C# troncano verso zero, Python arrotonda per difetto). Dove serve l'arrotondamento per eccesso di a/b con a, b > 0 scrivere `(a + b - 1) // b`, mai `-(-a // b)`. Se una divisione può avere un operando negativo, dirlo nel docstring e fissare nella specifica la regola di arrotondamento scelta (con un esempio numerico).

## Eventi (Task 9)

Un `Event` è immutabile per contratto e si condivide tra le copie dello stato (`__deepcopy__` restituisce `self`). Chi emette un evento costruisce `data` nuovo (con liste/dizionari propri) e non muta mai più un valore già emesso, né quello di un evento del log.

## Language of working notes (12 Dec)

New ledger entries (`progress.md`), rulings and notes are written in English from here on. Existing Italian lines are left as they are. The plan text (the source of the task briefs) stays in Italian and is not translated during execution: briefs are generated from it, and its code identifiers and test values must not change.

## Memory safety when running mutants and tests (12 Dec, the machine ran out of memory)

A mutant that removes a loop guard or the effect cap can loop forever while the log or the queue grows without bound, and the kernel then kills the whole session. Always:
- run mutants one at a time (never in parallel), each in its own subprocess, under `ulimit -v 2000000` (2 GB) and `timeout 60`;
- treat a timeout or a memory error as "killed" (record it as such);
- run a single pytest process (no `-n`/xdist) and never leave background pytest, mutation or watch processes running when you report;
- never print or read the full output of a runaway run: pipe it to `tail -n 30`.
