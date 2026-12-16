# llgambits

Combattimento tattico a turni su griglia, giocato come un autobattler: il giocatore descrive in linguaggio naturale la strategia di ogni personaggio, un LLM la traduce in regole (stile gambit di FF XII) e la battaglia si risolve da sola.

Questo repository è un simulatore, cioè uno strumento di game design: il gioco vero sarà un progetto separato. Stato attuale: il motore di combattimento (`src/engine/`) è scritto e documentato; il vecchio simulatore con la sua arena web è stato eliminato e la nuova interfaccia, lo studio, è in costruzione. Poi battaglie di esempio, gambit, LLM. Vedi la roadmap.

[Documentazione](docs/README.md) · [Roadmap](docs/roadmap.md) · [Note e decisioni](docs/scratchpad/Note.md)

## Struttura

- `src/engine/` — il motore: regole, battaglia, contenuti, replay, CLI (mappa del codice in `docs/engine/code-map.md`)
- `examples/sampler/` — progetto di esempio: `project.json` e `content/<tipo>/<id>.json` (elementi, risorse, stati, passive, skill, scenari)
- `tests/` — test pytest; `tests/engine/fixtures/` ha gli esempi della specifica come file
- `docs/` — specifica del motore (`engine/`), roadmap, note e decisioni; `archive/` conserva lo storico

## Uso

Richiede [uv](https://docs.astral.sh/uv/) (Python 3.14). Per il solo motore non serve altro; Node servirà per sviluppare lo studio.

```sh
uv sync
uv run python -m src.engine.cli play wiegraf --seed 1   # una battaglia del progetto di esempio
uv run pytest                                           # test
uv run ruff check src tests && uv run ruff format --check src tests
uvx pyright src
```

Senza `--content` la CLI legge `examples/sampler/content`. Le altre opzioni (`--record`, `replay`, `schema`) sono nella [mappa del codice](docs/engine/code-map.md#command-line).

### Running the studio

The studio is a local web server (`src/studio/`) that exposes the engine through an HTTP API and serves the built interface.

```sh
uv run python -m src.studio    # http://127.0.0.1:8765/, opens the browser
uv run python -m src.studio --host H --port P --projects-dir DIR --no-browser
npm --prefix studio ci && npm --prefix studio run build   # builds the interface
```

Without a build the server still starts and `/` says how to build. Projects live in `--projects-dir` (default `~/llgambits-projects`, created if missing). `uv run python -m src.studio.openapi` prints the OpenAPI description.
