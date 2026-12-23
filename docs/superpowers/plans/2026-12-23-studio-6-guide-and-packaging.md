# Studio plan 6 of 6: guide, packaging, end-to-end hardening — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the studio easy to start (one command, or a Docker image),
robust against the inputs and situations a designer meets, usable at 1024 px,
fully documented, and ship the four reference battles of the roadmap's test
bench as example scenarios with recorded replays.

**Architecture:** No new studio features. A start script that builds the interface
when it is missing or older than its sources, and a multi-stage Docker image
that builds the frontend inside the image. A sweep over every API route with
bad input, a lost-session path in the interface, a layout check at 1024 px, one
end-to-end journey from an empty project to a batch, and the guide completed
(shortcuts, troubleshooting, Docker, the examples), with a test that keeps the
shortcuts page in step with the code. The reference battles are content only
(examples/sampler), built in the studio's format from the mechanics listed in
`docs/engine/coverage.md` (*Perimetro*) and the worked examples in the engine
docs; each ships a replay in `examples/sampler/replays/` that a test checks.

**Tech Stack:** Python 3.14, FastAPI, uvicorn; Svelte 5, TypeScript, vitest,
Playwright; Docker (multi-stage: `node` to build, `python` + `uv` to run).

**Spec:** `docs/superpowers/specs/2026-12-16-studio-design.md` (sections
*Goals* 9, *Non-goals* (Docker: host, port, projects folder configurable, no
localhost assumptions; 1280 px, usable at 1024 px), *Architecture* (*Start*),
*Keyboard*, *Errors*, *Tests*, *Documentation*, *Suggested stages* 6; the
example project's scenarios cover grid and gridless play, direction, dialogue
and objectives). Reference battles: `docs/roadmap.md` (*Banco di prova*),
`docs/engine/coverage.md` (*Perimetro*).

## Global Constraints

- Branch `studio` (= `dev` f754eed, plans 1-5 merged). Server `src/studio/`,
  tests `tests/studio/`; frontend `studio/`; guide `docs/studio/`.
- The engine's combat and turn logic is not touched. No new features beyond
  what this plan lists.
- Python: `src.` imports; Google-style docstrings, never a diary of decisions;
  `uv run ruff check src tests`, `uv run ruff format src tests`,
  `uvx pyright src`, `uv run pytest -q` (one pytest process at a time).
- Frontend: `npm --prefix studio run check`, `test`, `build` (no chunk-size
  warning), `e2e`; API types via `gen:api`, committed.
- Errors use `{"error": {message, path, field, details}}`; the interface never
  shows a traceback; unexpected errors read "Something went wrong" with the
  details behind a toggle (spec *Errors*).
- Reference battles are adaptations, not copies; no engine change for them:
  a mechanic the engine cannot express is left out and named in the report
  and the examples page. Content ids follow `ID_PATTERN` (`^[a-z0-9_]+$`);
  names, dialogue and descriptions in English. The existing small example
  scenarios (`incendiario`, `wiegraf`, `break_bar`, `duel`, `two_vs_two`) stay:
  each shows one mechanic in isolation and many tests use them; a reference
  battle may reuse their definitions.
- Visible text and docs in English. Start command stays
  `uv run python -m src.studio` with `--host`, `--port`, `--projects-dir`,
  `--allow-host`, `--no-browser`.

## Review Focus

1. Port already in use at start → one line naming the port and `--port`, exit
   code 1, no traceback (Task 1 test).
2. A clone updated with `git pull` while `studio/dist` is from an older build →
   the start script rebuilds; the server never silently serves an interface
   older than its API (Task 1 test).
3. The server restarted while a battle, replay or batch is open in the tab →
   the interface says the session is gone and offers to start again, never a
   raw "No such battle" (Task 2 test).
4. Malformed JSON, wrong types, unknown ids, path-traversal names (`../x`) on
   any route → a structured 4xx, never a 500 (Task 2 test).
5. A 1024 px wide window → no horizontal scroll of the page, every toolbar
   action reachable (Task 3 test).

---

### Task 1: One-command start and the Docker image

**Files:** Create `scripts/studio.sh`, `Dockerfile`, `.dockerignore`;
modify `src/studio/__main__.py`, `scripts/studio-backend.sh` (usage text only);
test `tests/studio/test_main.py`, `tests/studio/test_start_script.py`.

- [ ] **Step 1: Tests.**
  - `test_port_in_use_is_one_line`: bind a socket on a free port, run
    `main(["--port", str(port), "--no-browser", "--projects-dir", tmp])`; it
    raises `SystemExit(1)` and stderr is exactly one line containing
    `Port <port> is already in use` and `--port`.
  - `test_start_script_rebuilds_an_old_build` (skipped when `bash` or `npm` is
    missing): run `scripts/studio.sh --check-build` against a copy of
    `studio/` whose `dist/index.html` is older than a file in `src/`; it prints
    `Building the interface` and exits 0; with a fresh dist it prints nothing
    about building. (`--check-build` builds when needed and exits without
    starting the server; it exists for this test and for the Docker build.)
- [ ] **Step 2:** `__main__.py`: catch the bind failure (`OSError` with
  `errno.EADDRINUSE`, raised by uvicorn on startup) and exit with the line
  above. `scripts/studio.sh [server options]`: runs
  `scripts/studio-frontend.sh build` when `studio/dist/index.html` is missing or
  older than any file under `studio/src`, `studio/index.html`,
  `studio/package-lock.json`, then `exec`s `scripts/studio-backend.sh "$@"`.
- [ ] **Step 3: Docker.** `Dockerfile`, two stages: `node:22-slim` runs
  `npm ci && npm run build` in `studio/`; the runtime stage on
  `python:3.14-slim` installs `uv`, copies the project and the built
  `studio/dist`, runs `uv sync --frozen --no-dev`, `EXPOSE 8765`,
  `VOLUME /projects`, `CMD ["uv", "run", "python", "-m", "src.studio",
  "--host", "0.0.0.0", "--no-browser", "--projects-dir", "/projects"]`.
  `.dockerignore` excludes `.git`, `node_modules`, `studio/dist`, `.venv`,
  `.superpowers`, caches. Verify by hand:
  `docker build -t llgambits-studio . && docker run --rm -p 8765:8765 -v
  "$PWD/tmp-projects:/projects" llgambits-studio`, then
  `curl -fsS localhost:8765/api/projects` and the page at `/` loads in a
  browser (Playwright screenshot); record the commands and output in the report.
  If the host check refuses the request, document `--allow-host` in the guide
  rather than loosening the check.
- [ ] **Step 4:** all checks. **Commit** `feat(studio): one start command and a
  Docker image`.

### Task 2: Hardening the API and lost sessions

**Files:** Modify routes in `src/studio/routes/` and the frontend stores
(`studio/src/lib/play/battle.svelte.ts`, `studio/src/lib/batch/batch.svelte.ts`,
`studio/src/lib/replays/`) only where the tests find a gap; create
`studio/src/lib/play/SessionLost.svelte`; fold the three `OpenProject`
dependencies into one factory `open_project_for(path: str)` in
`src/studio/routes/deps.py` (plan 5, Ruling 9); test
`tests/studio/test_hardening.py`, vitest next to the stores.

- [ ] **Step 1: Sweep test.** `test_every_route_refuses_bad_input`: read the
  app's OpenAPI description; for every operation with a body send (a) invalid
  JSON, (b) `{}`, (c) each top-level field with a wrong type; for every path
  parameter send an unknown id and `..%2Fx`. Every answer is a 4xx with the
  error shape; none is 500; nothing is written outside the project folder
  (snapshot of the projects dir before/after, only expected files change).
  Parametrise by operation id so a failure names the route.
- [ ] **Step 2:** fix what the sweep finds. Also: the `Sessions` routes give the
  right 409 `path` whatever the parameter order (the factory resolves the
  project once); test it on one battle route.
- [ ] **Step 3: Lost sessions.** A 404 for a battle, replay-changes or batch
  session the server no longer has (server restarted) shows `SessionLost`: "This
  battle is no longer on the server (it restarts empty). Start it again from its
  scenario." with **Back to Design** and, for a battle, **Start again** (same
  scenario, seed, controllers). Batch: "This batch is no longer on the
  server." and the form keeps its setup. Vitest per store with the API stub
  answering 404; one e2e restarting the server is not needed.
- [ ] **Step 4:** all checks. **Commit** `fix(studio): every route refuses bad
  input in words, and lost sessions say so`.

### Task 3: Layout at 1024 px and a visual sweep

**Files:** Create `studio/e2e/layout.spec.ts`; CSS fixes where it finds
overflow.

- [ ] **Step 1: Test.** At 1024x768 and 1280x800, for Design (library, a skill
  editor, the scenario editor with its board), Play (manual battle with a skill
  chosen), the Replays and Batch tabs with results, and Project settings:
  `document.documentElement.scrollWidth <= window.innerWidth`, and the top bar,
  the editor header actions and the Play command bar have no clipped button
  (each button's bounding box lies inside the viewport).
- [ ] **Step 2:** fix the overflows (wrap, shrink, or move into an overflow
  menu where a row cannot fit; never hide an action).
- [ ] **Step 3:** screenshots of each screen above at 1024 and 1280, light and
  dark, looked at; fix what reads badly (clipped text, overlaps, contrast).
  Do not commit these screenshots.
- [ ] **Step 4:** all checks. **Commit** `fix(studio): the studio fits a 1024 px
  window`.

### Task 4: One journey from an empty project

**Files:** Create `studio/e2e/journey.spec.ts`.

- [ ] **Step 1:** one test, from a **new empty project** (not the example):
  create a skill and see a problem while a required field is empty, fix it;
  create a unit model, a team setup and a scenario; place two units on the
  board; play by hand with a preview, undo one command, finish with `basic`
  on both teams; save the replay and check it (Same / Same); edit the skill's
  damage and check again (Current diverges); replay with changes; run a batch
  of 5 and open one battle. Use `helpers.ts`; no sleeps, wait on visible
  state.
- [ ] **Step 2:** fix whatever the journey trips on (a step that needs a
  workaround in the test is a bug to fix, not to script around).
- [ ] **Step 3:** all checks. **Commit** `test(studio): a designer's journey
  from an empty project to a batch`.

### Tasks 5-8: the reference battles

Same shape for each task: **Files** `examples/sampler/content/**` (new
definitions and one scenario), `examples/sampler/replays/<scenario>.json`,
`docs/studio/images/` (one screenshot of the battle in Play); test
`tests/studio/test_examples.py` (shared, each task adds its cases).

- [ ] **Step 1: Tests** in `test_examples.py`: the scenario loads with no
  problem; `check_replay` on its shipped replay against the example's current
  content gives no divergence; the replay reaches the expected outcome and
  passes through each listed mechanic (assert the events: e.g. a
  `dialogue` event with the given line, a reinforcement entering, a charge
  interrupted); a batch of 20 with `basic` on both teams finishes with no
  error and no `interrupted` result. One parametrised test over every replay
  in `examples/sampler/replays/` asserts no divergence, so the example
  project is a regression suite for the engine.
- [ ] **Step 2:** build the content in the studio's format (by hand or through
  the studio), play it in the studio to record the replay (manual commands
  that show every listed mechanic), save it with the Replays tab.
- [ ] **Step 3:** all checks. **Commit** `feat(examples): <battle> as a
  reference scenario`.

| Task | Scenario id | Board | Must show |
|---|---|---|---|
| 5 | `lampmaster` | grid | three party members with their Pictos as passives (*Cannone*: Glass Cannon, Immaculate, Augmented Attack; *Ultima spiaggia*: At Death's Door, Energising Pain, Defensive Mode; *Incendiario*: Burning Mark, Healing Fire, Energising Turn); Defensive Mode reducing an incoming hit for AP (`docs/engine/hits.md`, numeric example); the boss with lamps hit by free aim (`commands.md`), the order of the lamps in a variable, *Sword of Light* charging and interrupted when the lamps fall in the right order (`timeline.md`); a boss phase under a HP threshold (`direction.md`) |
| 6 | `e33_advanced` | gridless | characters' own resources (e.g. Lune's stains, Verso's rank, `resources-and-statuses.md`); turn-order manipulation (Rush, Slow, an extra turn, `timeline.md`); shields as a status with charges and the break bar that makes the enemy skip a turn (`hits.md`, `resources-and-statuses.md` break example); dodge as a hit outcome with a counter-attack |
| 7 | `fft_story` | grid with height | height and facing (side and back dodge modifiers, `hits.md`); spells with a charge time; mid-battle dialogue; reinforcements entering from reserve on turn 4; objectives "Wiegraf KO" to win, "Ramza or Rafa KO" to lose (protect X); the boss phase under 50% (Fury, *Holy Sword*), per `direction.md` example 2 |
| 8 | `undertale_froggit` | gridless | Frisk vs Froggit per `direction.md` example 1: the *mood* resource, Compliment (ACT, no damage), Spare (leaves when mood ≥ 1), the three contextual dialogue reactions, victory with no enemy in the field without a KO |

### Task 9: The guide, completed

**Files:** Create `docs/studio/shortcuts.md`, `docs/studio/troubleshooting.md`,
`docs/studio/examples.md`,
`studio/src/lib/workspace/shortcuts-doc.test.ts`; modify
`docs/studio/README.md` (stale intro: "in the next versions", the LLM line),
`docs/studio/getting-started.md` (`scripts/studio.sh`, Docker),
`docs/studio/workspace.md` and `playing.md` (link to the shortcuts page instead
of repeating the table), `docs/README.md`, root `README.md` if it has a
start section.

- [ ] **Step 1: Test.** `shortcuts-doc.test.ts` reads
  `docs/studio/shortcuts.md` and checks every key and label in
  `SHORTCUT_GROUPS` (`shortcuts.ts`) appears there, group by group, and that the
  page lists no key that `SHORTCUT_GROUPS` lacks.
- [ ] **Step 2:** write `shortcuts.md` from `SHORTCUT_GROUPS` (one table per
  group). `troubleshooting.md`: the interface is not built or is old; port in
  use; "Another project is open"; a broken file in the project; a battle,
  replay or batch lost after a restart; Docker: volume permissions,
  `--allow-host` for a name other than localhost. Each entry: what you see,
  why, what to do. `examples.md`: every scenario of the example project, what
  it shows and which mechanic of the engine it exercises, how to open its
  replay, and the mechanics left out of each reference battle (from the
  Tasks 5-8 reports).
- [ ] **Step 3:** read the whole guide once from `README.md` as a new
  designer: fix stale statements, broken links (check every relative link
  resolves), and repeated content.
- [ ] **Step 4:** all checks. **Commit** `docs(studio): shortcuts,
  troubleshooting, the examples and the start command`.
