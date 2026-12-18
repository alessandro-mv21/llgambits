# Studio plan 5 of 6: replays, regression, replay with changes, batch — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Save and open replays, check them against their own and the current
content, replay a battle on changed content, and run batches of automatic
battles with statistics.

**Architecture:** Replays are the engine's format in the project's `replays/`
folder. Opening a replay, or a battle of a batch, is an ordinary battle session
whose stored future is the recorded commands, so the Play screen, time travel
and the log work unchanged. Batches run in worker processes fed with the
scenario's content (`content_of`), report progress by server-sent events, and
keep their results in memory.

**Tech Stack:** Python 3.14, FastAPI (`StreamingResponse` for SSE),
`concurrent.futures.ProcessPoolExecutor`; Svelte 5 runes, TypeScript strict,
`EventSource`, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-16-studio-design.md` (sections
*Projects* (`replays/`), *The workspace* (bottom panel: Problems, Replays,
Batch; in Play: Log, Replays, Batch), *Replays*, *Batch simulation*, *Play mode*
(end of battle: save replay, replay with changes; content snapshot notice)).

## Global Constraints

- Branch `studio` (= `dev`, plans 1-4 merged). Server in `src/studio/`, tests in
  `tests/studio/`; engine additions with tests in `tests/engine/`; frontend in
  `studio/`.
- The engine's combat and turn logic is not touched; engine changes are
  read-only helpers. The studio never re-implements a rule: checks,
  divergences, events and statistics come from engine runs.
- Python: `src.` imports; Google-style docstrings, never a diary of decisions;
  `uv run ruff check src tests`, `uv run ruff format src tests`,
  `uvx pyright src`, `uv run pytest -q` (one pytest process at a time).
- Frontend: `npm --prefix studio run check`, `test`, `build`, `e2e`; the build
  prints no chunk-size warning; API types generated with `gen:api`, committed.
- Errors use `{"error": {message, path, field, details}}`; every request
  carries `project` (409 "Another project is open: <name>" otherwise); file
  writes are atomic like the content writes (`src/studio/writes.py`).
- Replay names follow the content id rule (`ID_PATTERN` = `^[a-z0-9_]+$`), file
  `replays/<name>.json`, written with the engine's `save_replay`.
- Visible text and docs in English. Controllers are fixed at the start of a
  battle (user decision, 18 Dec): no controller switching mid-battle.

## Review Focus

1. A replay file that is not a replay, or whose content no longer loads: listed
   with its problem, never a 500 (Task 3 test `test_broken_replay_listed`).
2. A replay whose scenario was deleted or broken in the project: "current
   content" says so, "own content" still checks (Task 3
   `test_check_without_scenario`).
3. Divergence at the start (a unit's stats changed): index `null`, replay with
   changes shows the start events and opens at cursor 0 (Task 3
   `test_changes_at_start`).
4. Cancel a batch halfway, then start another of the same scenario: workers
   stop, the old results are replaced, no orphan process (Task 4
   `test_cancel_then_restart`).
5. Closing or switching the project during a batch: the batch is cancelled and
   its results dropped (Task 4 `test_batch_dropped_on_close`).

---

### Task 1: The Play screen loads on demand

**Files:** Modify `studio/src/lib/workspace/Workspace.svelte` (import
`PlayScreen` dynamically), `studio/vite.config.ts` only if a manual chunk is
needed; tests that import `PlayScreen` directly stay as they are.

- [ ] **Step 1:** `npm --prefix studio run build` → note the warning and the
  main chunk size (635 kB on 18 Dec).
- [ ] **Step 2:** Load the Play screen with `{#await import("../play/PlayScreen.svelte")}`
  (or an equivalent lazy component) on first entry to Play, with a short
  "Loading…" placeholder; the battle store stays where it is.
- [ ] **Step 3:** Build again → no warning, main chunk below 600 kB; frontend
  check, test and e2e pass.
- [ ] **Step 4: Commit** `perf(studio): the Play screen loads when it is first opened`.

### Task 2: Engine helpers for replays

**Files:** Modify `src/engine/replay.py`; tests in `tests/engine/test_replay.py`;
docs `docs/engine/code-map.md`, the replay section of `docs/engine/content.md`.

**Interfaces — Produces:**
```python
def catalog_of(content: dict[str, Any]) -> Catalog       # the former `_catalog_of`, renamed
def check_replay(replay: Replay, catalog: Catalog | None = None) -> Divergence | None
# catalog None: the replay's own content (today's behaviour).
# Given: the scenario id is replay.content["scenario"]["id"]; raises KeyError
# "unknown scenario: <id>" if the catalog has no such scenario.
def replay_scenario(replay: Replay) -> str                # the scenario id of a replay
```

- [ ] **Step 1: Failing tests:** `test_check_on_own_content_unchanged` (existing
  behaviour via the default); `test_check_on_changed_catalog` (record
  `two_vs_two` seed 7 with `basic`, then a catalog where a skill's power
  differs → a `Divergence` with an index); `test_check_on_same_catalog` → None;
  `test_check_unknown_scenario`; `test_catalog_of_public`.
- [ ] **Step 2:** run → fail. **Step 3:** implement; docs. **Step 4:** full
  Python checks.
- [ ] **Step 5: Commit** `feat(engine): check a replay against another catalog`.

### Task 3: Replays on the server

**Files:** Create `src/studio/replays.py`, `src/studio/routes/replays.py`;
modify `src/studio/battles.py` (a session can start with stored commands and
carries an `origin`), `src/studio/routes/battles.py`, `src/studio/app.py`,
`src/studio/writes.py` (trash for replays); tests `tests/studio/test_replays.py`;
regenerate API types.

**Interfaces — Produces** (all with `project` as a query parameter):

| Route | Answer |
|---|---|
| `GET /api/replays` | `[{name, scenario, scenario_name, seed, commands, outcome, problem}]`, sorted by name; `problem` set (and the rest null) for a file that does not read as a replay |
| `PUT /api/replays/{name}?replace=` body `{battle}` | saves the session's battle up to its cursor (`Recorder.replay()` of the session); 409 "<name> already exists" unless `replace`; 422 for a bad name |
| `DELETE /api/replays/{name}` | moves the file to `.trash/replays/` the way `move_to_trash` names it |
| `POST /api/replays/{name}/open` | `BattleView` of a new session on the replay's own content (`catalog_of`), both teams manual, the recorded commands stored, cursor 0, `origin: "Replay <name>"` |
| `POST /api/replays/{name}/check` | `{own: Check, current: Check}` |
| `POST /api/replays/check` | `[{name, own, current}]` for every replay |
| `POST /api/replays/{name}/changes` | `Changes` for the replay |
| `POST /api/battles/{id}/changes` | `Changes` for the session's battle up to its cursor |

- `Check`: `{status: "same" | "diverges" | "error", index, reason, message}`:
  `index` null for the start; `reason` `"events"` or `"refused"` (with the
  engine's refusal in `message`); `"error"` with the problem in `message`
  (content that does not load, scenario missing or unplayable in the project).
- `Changes`: `{index, refused, old_events, new_events, battle}` — `old_events`
  and `new_events` are the log events (same shape as the log) of the first
  differing command (or of the start), on the replay's content and on the
  current one; `refused` the reason when the current content refuses it;
  `battle` a new session on the current content holding the recorded commands
  up to the first refused one, its cursor at `index` (0 for the start),
  `origin: "Replay with changes"`. No divergence → `index` null, `refused` null,
  both event lists empty, `battle` at the end.
- `BattleView.origin: str | None` (null for a battle started from the setup).

- [ ] **Step 1: Failing tests:** `test_save_and_list`; `test_save_exists_409`
  and `replace`; `test_bad_name_422`; `test_broken_replay_listed`;
  `test_delete_to_trash`; `test_open_replays_stored_commands` (open → `total`
  = recorded commands, `cursor` 0; `run` reaches the recorded outcome);
  `test_check_same_both`; `test_check_after_edit` (edit a used skill through the
  content API → own `same`, current `diverges` with an index);
  `test_check_without_scenario`; `test_check_all`; `test_changes_after_edit`
  (old and new events differ; the battle's cursor is the index);
  `test_changes_at_start`; `test_changes_refused`; `test_battle_changes`.
- [ ] **Step 2:** run → fail. **Step 3:** implement; regenerate types.
  **Step 4:** Python checks and `npm --prefix studio run check`.
- [ ] **Step 5: Commit** `feat(studio): replays, their checks and replay with changes`.

### Task 4: Batches on the server

**Files:** Create `src/studio/batch.py` (worker and statistics),
`src/studio/routes/batches.py`; modify `src/studio/app.py`,
`src/studio/projects.py` (cancel and drop on project open); tests
`tests/studio/test_batches.py`; regenerate API types.

**Interfaces — Produces:**

| Route | Body / answer |
|---|---|
| `POST /api/batches` | `{scenario, seeds: {first, count}, controllers: {player, opponent}}` (registered controllers only, `count` 1..1000) → `{id}`; a running or finished batch of the same scenario is cancelled and replaced |
| `GET /api/batches/{id}/events` | `text/event-stream`: `progress` events `{done, total}`, then one `finished` (`{cancelled}`) |
| `GET /api/batches/{id}` | `BatchView`: `{id, scenario, seeds, controllers, done, total, running, cancelled, summary, battles}` |
| `DELETE /api/batches/{id}` | cancels (pending battles are not run), keeps what finished |
| `GET /api/batches/{id}/export` | the `BatchView` as a JSON attachment `batch-<scenario>.json` |
| `POST /api/batches/{id}/battles/{seed}/open` | `BattleView` of that battle opened as a replay (`origin: "Batch <scenario>, seed <seed>"`) |

- Worker: `run_battle(content: dict, scenario: str, seed: int, controllers:
  dict[str, str]) -> BattleResult` builds `catalog_of(content)`, plays with
  `Recorder` and the controller of the team in turn until over, and returns
  `{seed, result, reason, turns, objectives, damage_dealt: {unit: n},
  damage_taken: {unit: n}, damage_by_skill: {skill: n}, kos: {unit: n},
  replay}` from the events: `damage` events (`cause` deals, `subject` takes,
  `hit.skill` or `"other"` without a hit), `knocked_out` events (`subject`).
  The pool uses the `spawn` context, `max(1, cpu_count - 1)` workers.
- `summary`: `{results: {victory, draw, defeat, interrupted}` (percent, one
  decimal)`, turns: {mean, counts: {turns: battles}}, damage_dealt,
  damage_taken, damage_by_skill` (means per battle)`, kos` (means)`,
  objectives: {id: battles}}`; unit keys are unit ids with a `names` map.
  `battles`: `[{seed, result, reason, turns}]` in seed order.

- [ ] **Step 1: Failing tests:** `test_run_battle_deterministic` (same seed,
  same result) and its statistics against a hand count of the events of one
  battle; `test_batch_runs_and_summarises` (10 battles of `two_vs_two`, both
  `basic`: percentages sum to 100, `battles` has 10 seeds); `test_events_stream`
  (progress up to total, then finished); `test_manual_controller_422`;
  `test_cancel_then_restart`; `test_same_scenario_replaces`; `test_export`;
  `test_open_battle_of_batch`; `test_batch_dropped_on_close`.
- [ ] **Step 2:** run → fail. **Step 3:** implement; regenerate types.
  **Step 4:** Python checks.
- [ ] **Step 5: Commit** `feat(studio): batch simulation in worker processes`.

### Task 5: Replays in the studio

**Files:** Create `studio/src/lib/replays/` (`replays.svelte.ts` store,
`ReplaysPanel.svelte`, `ChangesView.svelte`, `SaveReplayDialog.svelte`); modify
the bottom panel (tabs Problems, Replays, Batch in Design; Log, Replays, Batch
in Play), `PlayScreen.svelte`/`BattleSummary.svelte`/`StaleNotice.svelte`/
`PlayControls.svelte`; component tests.

Behaviour: Replays tab lists the files (name, scenario, seed, commands,
outcome; a broken file shows its problem), with Open, Check, Delete (confirm)
and "Check all"; the check results are two columns, *Own content* and *Current
content*, each "Same", "Diverges at command n (events differ | refused:
<reason>)", "At the start", or the error message. Open goes to Play on the
replay's session (the header shows `origin`). Save replay (in the controls and
in the summary) asks a name (default `<scenario>_<seed>`), offers Replace on
409. "Replay with changes" (in the stale notice, in the summary and on a
diverging current-content check) shows `ChangesView`: the old and new events of
the first differing command side by side (or "No differences"), the refusal
when there is one, and "Keep playing" that takes the battle to Play.

- [ ] **Step 1: Failing tests:** list with a broken file; check all fills both
  columns; save offers Replace on 409; changes view shows both lists and Keep
  playing switches the battle; the stale notice offers Replay with changes;
  bottom panel tabs in both modes.
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** frontend checks.
- [ ] **Step 5: Commit** `feat(studio): the replays panel, saving replays and replay with changes`.

### Task 6: Batch in the studio

**Files:** Create `studio/src/lib/batch/` (`batch.svelte.ts` store with
`EventSource`, `BatchPanel.svelte`, `BatchResults.svelte`); component tests.

Behaviour: settings (scenario, first seed and count, controller per team, only
registered controllers), Run, a progress bar with Cancel; the note "Results are
only as good as the controllers. Today only `basic` exists, and it is minimal."
Results: results in percent as a bar, turns mean and a small bar chart of the
distribution, tables of damage dealt and taken per unit, damage per skill, KOs
per unit, objectives reached, the list of battles (seed, result, reason,
turns) each with Open (to Play, as a replay), Export JSON (download). The
stream closes on finished, on Cancel and when the panel unmounts.

- [ ] **Step 1: Failing tests** (EventSource and fetch stubbed): progress
  updates the bar; finished loads the results; Cancel sends DELETE; Open goes
  to Play; the tables render the summary; manual is not offered.
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** frontend checks.
- [ ] **Step 5: Commit** `feat(studio): the batch panel and its results`.

### Task 7: Guides and journeys

**Files:** Create `docs/studio/replays.md`, `docs/studio/batch.md`; modify
`docs/studio/README.md`, `docs/README.md`, `docs/studio/playing.md` (save
replay, replay with changes); create `studio/e2e/replays.spec.ts`,
`studio/e2e/batch.spec.ts`.

- [ ] **Step 1:** E2E: play `two_vs_two` a few commands, save a replay, check it
  (both Same), edit a skill it uses, check again (Current diverges), Replay with
  changes, Keep playing; run a batch of 5 on `two_vs_two`, see results, open a
  battle.
- [ ] **Step 2:** Guides for a designer: what a replay is (seed, commands,
  copied content), the two check columns and what each tells, replay with
  changes, batch settings, every statistic and how it is counted, the
  controller caveat. Screenshots of the Replays and Batch tabs at 1280x800,
  light and dark, looked at and fixed.
- [ ] **Step 3:** all checks, e2e included.
- [ ] **Step 4: Commit** `docs(studio): replays and batch guides, and their journeys`.
