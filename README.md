# llgambits

Combattimento tattico a turni su griglia, giocato come un autobattler: il giocatore descrive in linguaggio naturale la strategia di ogni personaggio, un LLM la traduce in regole (stile gambit di FF XII) e la battaglia si risolve da sola.

Stato attuale: prototipo Python del motore di combattimento con controllo manuale da terminale e GUI di debug NiceGUI nel browser. Gambit, traduzione via LLM e porting in Godot arriveranno dopo (vedi `docs/scratchpad/Note.md`).

## Struttura

- `src/sim/` — motore: board, unità, stato, azioni → effetti, timeline, battaglia
- `src/cli/` — input e output da terminale
- `src/gui/` — GUI NiceGUI, sessione di debug e presentazione
- `scripts/` — entry point da terminale
- `tests/` — test pytest
- `docs/scratchpad/` — note di design

## Uso

Richiede [uv](https://docs.astral.sh/uv/) (Python 3.14).

```sh
uv sync
uv run python -m scripts.test_battle   # battaglia manuale: move X Y | attack ID | end
uv run pytest                          # test
uv run ruff check . && uv run ruff format --check src scripts tests
uvx pyright src scripts tests
```

## GUI di debug

Dopo aver clonato la repository:

```sh
uv sync
uv run python -m src.gui.app
```

Si apre **http://127.0.0.1:8080**. Griglia cliccabile, comandi manuali, ispettore,
timeline, registro degli eventi e stato completo. Non servono Node o una build.
Ogni pagina ha una battaglia indipendente; ricaricarla ricomincia lo scenario.

Puoi anche usare `./scripts/run-gui.sh`. **Ctrl+C** ferma il server.
Opzioni: `--port 8081`, `--no-browser`.

[Uso, struttura e verifiche della GUI](docs/gui.md).
