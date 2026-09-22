# llgambits

Combattimento tattico a turni su griglia, giocato come un autobattler: il giocatore descrive in linguaggio naturale la strategia di ogni personaggio, un LLM la traduce in regole (stile gambit di FF XII) e la battaglia si risolve da sola.

Stato attuale: prototipo Python del motore di combattimento con controllo manuale da terminale. Gambit, traduzione via LLM e porting in Godot arriveranno dopo (vedi `docs/scratchpad/Note.md`).

## Struttura

- `src/sim/` — motore: board, unità, stato, azioni → effetti, timeline, battaglia
- `src/cli/` — input e output da terminale
- `scripts/` — entry point da terminale
- `tests/` — test pytest
- `docs/scratchpad/` — note di design

## Uso

Richiede [uv](https://docs.astral.sh/uv/) (Python 3.14).

```sh
uv sync
uv run python -m scripts.test_battle   # battaglia manuale: move X Y | end
uv run pytest                          # test
uv run ruff check . && uv run ruff format --check src scripts tests
uvx pyright src scripts tests
```
