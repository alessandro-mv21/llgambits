# llgambits

Combattimento tattico a turni su griglia, giocato come un autobattler: il giocatore descrive in linguaggio naturale la strategia di ogni personaggio, un LLM la traduce in regole (stile gambit di FF XII) e la battaglia si risolve da sola.

Questo repository è un simulatore, cioè uno strumento di game design: il gioco vero sarà un progetto separato. Stato attuale: motore di combattimento con abilità, stati, passive, zone e scenari configurabili, con un'arena web e un'officina per creare e provare i contenuti. In corso la fase 1 (revisione e completamento del motore, narrativa, nuova UI); poi battaglie di esempio, gambit, LLM. Vedi la roadmap.

[Documentazione](docs/README.md) · [Roadmap](docs/roadmap.md) · [Note e decisioni](docs/scratchpad/Note.md)

## Struttura

- `src/sim/` — motore: board, unità, stato, comandi → effetti, timeline, battaglia
- `src/content/` — formati dei file di contenuto (abilità, scenari) e avvio degli scenari
- `content/` — contenuti del progetto in JSON; `user/` (non versionata) per quelli creati dall'editor
- `src/cli/` — input e output da terminale
- `src/web/` — arena web animata, audio, officina e server Python
- `scripts/` — entry point da terminale
- `tests/` — test pytest
- `docs/` — guide correnti, proposte di design e note; `archive/` conserva lo storico

## Uso

Richiede [uv](https://docs.astral.sh/uv/) (Python 3.14).

```sh
uv sync
uv run python -m scripts.test_battle   # battaglia manuale: move X Y | attack ID | skill SKILL_ID ID | end
uv run pytest                          # test
uv run ruff check . && uv run ruff format --check src scripts tests
uvx pyright src scripts tests
```

## Arena e officina

```sh
uv sync
./scripts/run-gui.sh
# oppure: uv run python -m src.web.app
```

Si apre **http://127.0.0.1:8080**: campo isometrico, animazioni, audio attivabile,
comandi manuali, ispezione e cronaca della battaglia. L’officina permette di
creare, modificare, importare ed esportare abilità, stati, zone e scenari.
La presentazione non dipende dai contenuti di esempio.

Non servono Node o una build frontend. Ogni pagina ha una battaglia indipendente;
i contenuti salvati in `user/` restano disponibili. **Ctrl+C** ferma il server.
Opzioni: `--port 8081`, `--no-browser`, `--host 0.0.0.0` per una rete fidata.

[Guida della webapp, condivisione e verifiche](docs/arena.md).
