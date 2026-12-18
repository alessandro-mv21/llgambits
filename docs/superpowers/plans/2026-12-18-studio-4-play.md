# Studio plan 4 of 6: play mode — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Play a scenario of the open project in the studio: board, turn strip,
commands with reach and preview, details with statistic breakdowns, a nested log,
time travel, controllers per team, dialogue, gridless play and short animations.

**Architecture:** The server holds battle sessions in memory, one engine
`Recorder` each, rebuilt from the seed and the commands for time travel; every
rule, sentence, preview and forecast comes from the engine through
`/api/battles/...`. The browser draws the state the server sends and keeps only
view state (selection, hover, animation).

**Tech Stack:** Python 3.14, FastAPI, pydantic 2; Svelte 5 runes, TypeScript
strict, Vite, vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-16-studio-design.md` (sections *Engine
additions around the logic*, *Play mode*, *Log and inspection*, *Battle graphics
and presentation*, *Keyboard*).

## Global Constraints

- Branch `studio`, which starts from `dev` (plans 1-3 merged). Server code in
  `src/studio/`, tests in `tests/studio/`; engine additions with tests in
  `tests/engine/`; frontend in `studio/`.
- The engine's combat and turn logic is not touched. Engine additions (Task 2)
  are read-only queries, a registry and a public name for an existing helper;
  the whole engine suite stays green with unchanged expectations.
- The studio never re-implements a rule: legality, reasons, reach, areas,
  recipients, hit direction, previews, chances, forecast, narration and
  breakdowns come from the server.
- Python: `src.` imports; Google-style docstrings, never a diary of decisions;
  checks `uv run ruff check src tests`, `uv run ruff format src tests`,
  `uvx pyright src`, `uv run pytest -q` (one pytest process at a time).
- Frontend: checks `npm --prefix studio run check`, `npm --prefix studio test`,
  `npm --prefix studio run build`, `npm --prefix studio run e2e`. API types are
  generated (`npm --prefix studio run gen:api`), committed, and their freshness
  is tested.
- Errors use the existing shape `{"error": {message, path, field, details}}`.
  Every battle request carries `project`; another open project answers 409
  "Another project is open: <name>", as writes do.
- Visible text in English. Docs in English.
- Keyboard in battle (spec): number keys choose skills, M move, E end turn,
  Space step, Z or Backspace undo the last command, Esc cancel the current
  choice, `?` the help overlay.
- Out of this plan (plan 5): saving and opening replays, "replay with changes",
  batch. Where the spec offers them in play mode, this plan shows nothing.

## Review Focus

1. A scenario that stops being playable while a battle on it is open: the
   battle keeps its snapshot and goes on; the stale notice says so (Task 4 test).
2. Undo to command 0, then a different command: the old future is gone and the
   time bar shrinks (Task 3 test `test_new_command_discards_future`).
3. A controller team whose controller raises or loops: "run" stops at the
   engine's cap with the battle interrupted, never hangs the server (Task 3
   test `test_run_stops_when_over`).
4. A gridless scenario: no board, no moves, aims are units (Task 3 test on the
   new example `duel`; Task 6 e2e).
5. Closing or switching the project during a battle: the sessions are dropped
   and the Play screen returns to the setup (Task 5 test).

---

### Task 1: The closest layer decides the token centre

**Files:**
- Modify: `studio/src/lib/presentation/look.ts` (`tokenFor`)
- Test: `studio/src/lib/presentation/look.test.ts`
- Modify: `docs/studio/presentation.md` (the paragraph on overrides)

Rule (approved by the user, Ruling 23 of plan 3): shape and colour still merge
field by field (scenario unit over model over default). The centre — `sprite`,
`icon`, `initials` — comes whole from the first layer, scenario unit then
model, that sets any of the three; inside it, sprite over icon over initials as
today, an unknown sprite or icon counting as unset; `initials` it does not set
are the default ones of the unit's name. No layer setting any of them: no
sprite, no icon, default initials.

- [ ] **Step 1: Write the failing tests** in `look.test.ts`:
  `scenario icon beats model sprite` (model `{sprite: "knight.png"}`, scenario
  unit `{icon: "<a known icon>"}` → `sprite: null`, icon set);
  `scenario initials beat model icon` (→ `icon: null`, `initials: "XY"`);
  `model centre kept when the scenario sets only colour` (model sprite stays,
  colour is the scenario's); `unknown scenario sprite does not fall back to the
  model` (scenario `{sprite: "missing.png"}`, model `{icon: ...}` → no sprite, no
  icon, default initials).
- [ ] **Step 2:** `npm --prefix studio test -- look` → the four fail.
- [ ] **Step 3:** Implement in `tokenFor`; update its doc comment and the
  guide's paragraph (the old "a model's image always wins" text goes).
- [ ] **Step 4:** `npm --prefix studio test` and `npm --prefix studio run check` pass.
- [ ] **Step 5: Commit** `fix(studio): the closest layer decides what a token shows in its centre`.

### Task 2: Engine queries for play: breakdown, controller registry, content of a battle

**Files:**
- Modify: `src/engine/stats.py`, `src/engine/controller.py`, `src/engine/replay.py`
- Test: `tests/engine/test_stat_breakdown.py`, `tests/engine/test_controller.py`, `tests/engine/test_replay.py`
- Modify: `docs/engine/code-map.md` (areas tables), `docs/engine/conditions.md`
  (a short section "Breaking a statistic down" with one numeric example)

**Interfaces — Produces:**
```python
# stats.py
@dataclass(frozen=True)
class StatPart:
    source: str            # "passive:<id>" or "status:<id>"
    op: Literal["add", "mul"]
    value: int             # add: value times the `per` quantity (0 if missing); mul: the percentage
    modifier: ModifierDef  # the modifier itself, so the studio can word it with `describe_modifier`

@dataclass(frozen=True)
class StatBreakdown:
    name: str
    base: int
    parts: list[StatPart]  # only modifiers of this stat whose condition holds, in `_modifiers` order
    unlimited: int         # the value before `stat_limits`
    value: int             # == stat(...)

def stat_breakdown(state, unit_id, name, *, other=None, hit=None) -> StatBreakdown
# stat(...) becomes `return stat_breakdown(...).value`: one walk, so they cannot diverge.

# controller.py
CONTROLLERS: dict[str, Callable[[BattleState], Command]] = {"basic": choose}
def controller_named(name: str) -> Callable[[BattleState], Command]  # KeyError message: "unknown controller: <name>"

# replay.py
def content_of(catalog: Catalog, scenario_id: str) -> dict[str, Any]   # the former `_content_of`, renamed
Recorder.simulate(command: Command) -> Simulation                     # delegates to Battle.simulate
Recorder.commands -> list[Command]                                    # property: the accepted commands, in order
```

- [ ] **Step 1: Write the failing tests:**
  `test_breakdown_matches_stat` (every stat of every unit of the four example
  scenarios at start: `stat_breakdown(...).value == stat(...)`);
  `test_breakdown_lists_sources` (the `incendiario` fixture with `fury` applied:
  one part `source="status:fury"`, its `op` and `value` as in the file);
  `test_breakdown_numeric_example` (base 20, add 5, mul 150, mul 80 → `unlimited
  == 30`, two `mul` parts — build the state as `test_conditions.py` does);
  `test_breakdown_skips_false_conditions`; `test_controller_named_basic`
  (`controller_named("basic") is choose`) and `test_controller_named_unknown`;
  `test_recorder_simulate_leaves_battle` (log length and fingerprint unchanged);
  `test_recorder_commands`.
- [ ] **Step 2:** `uv run pytest -q tests/engine/test_stat_breakdown.py tests/engine/test_controller.py tests/engine/test_replay.py` → new tests fail.
- [ ] **Step 3:** Implement. `_modifiers` yields `(source, modifier)` pairs;
  overflow notes stay exactly where they are. Docs updated.
- [ ] **Step 4:** Full `uv run pytest -q`, ruff, pyright pass.
- [ ] **Step 5: Commit** `feat(engine): statistic breakdown, controller registry and the content of a battle`.

### Task 3: Battle sessions on the server

**Files:**
- Create: `src/studio/battles.py` (sessions), `src/studio/routes/battles.py`
- Modify: `src/studio/app.py` (router), `src/studio/projects.py` (drop sessions on close/switch)
- Create: `examples/sampler/content/scenarios/duel.json` (gridless: no `board`,
  one fighter each side, name "Duel without a grid") and its presentation entry if needed
- Test: `tests/studio/test_battles.py`
- Regenerate: `studio/src/lib/api/openapi.json`, `schema.d.ts`

**Interfaces — Produces** (pydantic models in `routes/battles.py`; all routes
under `/api/battles`, `project` as a query parameter):

| Route | Body | Answer |
|---|---|---|
| `GET /api/controllers` | — | `list[str]` (`["basic"]`) |
| `POST /api/battles` | `{scenario, seed, controllers: {player, opponent}}` (`"manual"` or a registered name) | `BattleView` |
| `GET /api/battles/{id}` | — | `BattleView` |
| `POST /api/battles/{id}/commands` | `{command}` (engine `Command` JSON) | `BattleView`; illegal → 422 with the engine's reason as message |
| `POST /api/battles/{id}/step` | — | `BattleView`: carries out one command: the next stored one if the cursor is before the end, else the controller's of the team in turn; 409 "It is a manual team's turn" if that team is manual |
| `POST /api/battles/{id}/run` | — | `BattleView`: steps until the battle is over or a manual team is due |
| `POST /api/battles/{id}/goto` | `{index}` (0..total) | `BattleView` at that point; the future is kept |
| `DELETE /api/battles/{id}` | — | 204 |

`BattleView`: `id, scenario, seed, controllers, cursor, total, due`
(`"manual" | "controller" | "over"`), `state`, `forecast`, `commands`, `stale`
(Task 4), `log` (Task 4), where:
- `state`: `board` (the scenario's `BoardDef` or null), `units` (`id, name, team,
  model, position, facing, hp, max_hp, status` (`unit_state` value), `resources:
  {id: {value, max}}`, `statuses: [{status, name, turns, charges, source}]`,
  `charging: {skill, name} | null`), `zones: [{zone, name, cell, turns,
  source}]`, `turn: {unit, number, extra, moved, acted} | null`, `battle_turns,
  turn_limit, objectives: [{id, text, active}]` (`text` from
  `describe_objective`)`, variables, outcome: {result, reason, turns,
  objectives} | null`.
- `forecast`: `turn_order(state, 12)` as `[{key, unit, charge_skill}]`
  (`charge:<n>` entries name the charging unit and skill).
- `commands` (empty unless `due == "manual"`): `moves: [{path}]`, `skills:
  [{skill, name, problem, aims: [{aim, target, area, recipients: [{unit,
  direction}]}]}]` (every skill of the unit; `problem` from `skill_problem`,
  aims empty when it has one; `area` from `area_cells`; `direction` from
  `hit_direction` on a grid, else null), `end_turn: [facing | null]`.

Session rules: the session keeps the `Catalog` it started with, the seed, the
full command list and the cursor; going to `index` rebuilds a `Recorder` and
replays the first `index` commands. A new command at a cursor before the end
discards the commands after it. Sessions live in a dict on the app state,
dropped when the project closes or changes; ids are `uuid4().hex`. Starting an
unplayable scenario answers 422 with its `unplayable_reason`.

- [ ] **Step 1: Write the failing tests** (through the HTTP client, sampler
  project as in `test_scenario_units.py`): `test_controllers`;
  `test_create_manual_battle` (`two_vs_two`, seed 7, both manual: `due ==
  "manual"`, `cursor == 0`, legal moves and skills present, forecast first key
  is the turn's unit); `test_command_advances`; `test_illegal_command_422`;
  `test_step_controller_and_manual_409`; `test_run_stops_when_over` (both
  `basic` → `due == "over"`, outcome set, `total == cursor`);
  `test_goto_and_redo` (goto 0 then step replays the stored command: same view
  as before); `test_new_command_discards_future`; `test_disabled_skill_reason`;
  `test_gridless_duel` (no board, no moves, aims have `target` and no `aim`);
  `test_unplayable_scenario_422`; `test_other_project_409`;
  `test_sessions_dropped_on_close`; `test_same_seed_same_battle` (two runs give
  equal views).
- [ ] **Step 2:** `uv run pytest -q tests/studio/test_battles.py` → fail.
- [ ] **Step 3:** Implement; regenerate API types.
- [ ] **Step 4:** Full Python checks; `npm --prefix studio run check`.
- [ ] **Step 5: Commit** `feat(studio): battle sessions with controllers and time travel`.

### Task 4: Log, preview, breakdowns and the stale notice

**Files:**
- Modify: `src/studio/battles.py`, `src/studio/routes/battles.py`
- Test: `tests/studio/test_battle_log.py`
- Regenerate API types

**Interfaces — Produces:**
- `BattleView.log`: `[{index, label, unit, events}]`, one group for the start
  (`index: null`, `label: "Start"`) then one per command up to the cursor;
  `label` is the command in words ("Moves to (3, 2)", "Fireball at (4, 1)",
  "Fireball on Lune", "Ends the turn facing up"). Each event: `{n` (index in the
  battle log)`, kind, text` (`describe(event, names)`)`, cause, subject,
  reaction` (`Event.reaction`, the `n` of the `reaction_fired` it nests under,
  or null)`, log_only` (`kind in LOG_ONLY`)`, data` (JSON-safe dump)`, hit`
  (`{source, target, skill, direction, critical, element, crit_chance,
  dodge_chance}` or null)`}`.
- `BattleView.stale`: true when `content_of(current catalog, scenario)` differs
  from the session's, or the scenario is no longer playable.
- `POST /api/battles/{id}/preview` `{command}` → `{events` (as in the log)`,
  units` (the units of the simulated state, same shape as `state.units`)`}`;
  illegal → 422.
- `GET /api/battles/{id}/units/{unit}/stats` → `[{name, base, parts: [{source,
  name, op, value, text}], unlimited, value}]`, one per statistic of
  `BASE_STATS` plus resistances, `name` of a part being the passive's or
  status's display name and `text` `describe_modifier` of the part's modifier.

- [ ] **Step 1: Write the failing tests:** `test_log_groups_by_command` (after
  two commands: three groups, every log event appears once, in order);
  `test_log_nests_reactions` (`incendiario`: an event whose `reaction` points at
  a `reaction_fired` of the same group); `test_log_only_flag`;
  `test_preview_neutral_dice` (preview twice → equal; battle unchanged; a hit
  event carries `crit_chance` and `dodge_chance`); `test_stats_breakdown_route`
  (values equal the units' stats); `test_stale_after_edit` (edit a skill the
  scenario uses through the content API → `stale` true; the battle still
  steps); `test_stale_when_unplayable` (break the scenario file → stale, battle
  goes on).
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** checks pass.
- [ ] **Step 5: Commit** `feat(studio): battle log, preview, statistic breakdowns and the stale notice`.

### Task 5: The Play screen and the battle board

**Files:**
- Create: `studio/src/lib/play/battle.svelte.ts` (client store for the routes),
  `PlayScreen.svelte`, `PlaySetup.svelte` (scenario, seed, controller per
  team; unplayable scenarios disabled with their reason), `TurnStrip.svelte`,
  `BattleBoard.svelte` (wraps `Board`), `UnitList.svelte` (gridless view: token,
  name, HP bar, statuses, by team)
- Modify: `studio/src/lib/workspace/TopBar.svelte` (Design | Play enabled),
  `studio/src/App.svelte` or the workspace root (mode switch),
  `studio/src/lib/board/Board.svelte` and `studio/src/lib/presentation/Token.svelte`
  (optional `hp: {value, max}`, `badges: ResolvedBadge-with-count[]`, `ko`,
  `charging`, `active`; nothing changes for the scenario editor when absent)
- Test: vitest for the store (`battle.test.ts`, fetch stubbed) and the components

Layout as the spec's diagram: turn strip above the board, command bar below
(Task 6 fills it), right panel (Preview, Details — Task 6), bottom panel with
time bar and log (Task 7). On a token: HP bar, resource pips, status badges
with charges (looks from `badgeFor`), charge ring, KO grey, the acting unit
highlighted. Seed defaults to the project seed. The session is deleted when
the screen leaves Play, the project closes or switches.

- [ ] **Step 1: Write the failing tests:** store `start` posts the setup and
  holds the view; `forget()` deletes the session; `TurnStrip` marks the current
  unit and shows charge entries with the skill name; `Token` draws an HP bar at
  the right width and grey when `ko`; `UnitList` replaces the board when
  `state.board` is null; `PlaySetup` disables an unplayable scenario with its
  reason; project close resets the screen to the setup.
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** frontend checks pass.
- [ ] **Step 5: Commit** `feat(studio): the Play screen, the battle board and the turn strip`.

### Task 6: Commands, targeting, preview and details

**Files:**
- Create: `studio/src/lib/play/CommandBar.svelte`, `targeting.ts` (pure: from
  `commands` and the hovered cell → highlights and the command), `PreviewPanel.svelte`,
  `DetailsPanel.svelte`, `FacingPicker.svelte`
- Test: `targeting.test.ts`, component tests

Behaviour (spec): the bar shows Move (M), each skill (1-9, its name and
`problem` as the disabled reason), End turn (E). Move shows reachable cells;
hovering one shows its path. A skill shows its aims as reach; hovering an aim
shows its area, recipients and, on a grid, "front / side / back" per recipient;
a click carries the command out. Gridless: aims are units in `UnitList`. End
turn opens the facing picker when `end_turn` offers more than one facing (Enter
keeps the current one). Esc cancels the current choice. While a command is
chosen and an aim hovered, the preview panel shows `/preview` (debounced, the
label "Preview", HP changes per unit, each hit with "N% dodge, M% crit" from
its event). Details show the selected unit (statistics with an expandable
breakdown from `/units/{unit}/stats`, statuses with turns, charges and source,
resources, charge in progress) or the selected cell (elevation, zone).

- [ ] **Step 1: Write the failing tests:** `targeting` returns reach cells for a
  skill, area and recipients for a hovered aim, the path for a hovered move,
  nothing for a cell outside the reach; the bar maps keys 1-9/M/E and disables a
  skill with its reason as tooltip; Esc clears the choice; the preview panel
  renders chances from hit events; the facing picker appears only with several
  facings; details expand a breakdown.
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** frontend checks pass.
- [ ] **Step 5: Commit** `feat(studio): commands, targeting, preview and details in play`.

### Task 7: Log, time travel, controls, dialogue and the end of the battle

**Files:**
- Create: `studio/src/lib/play/BattleLog.svelte`, `TimeBar.svelte`,
  `PlayControls.svelte`, `DialoguePanel.svelte`, `BattleSummary.svelte`, `StaleNotice.svelte`
- Test: component tests

Behaviour (spec): log grouped by turn then command, reactions nested by
`reaction`; log-only events hidden by default ("Show log-only events");
filters by unit and by event kind; a click on an event shows its data and
selects its units; a click on a command group goes to the state after it
(`goto`). Time bar: one mark per command, ⏮ ◀ ▶ ⏭ (start, back one, step,
run); Z / Backspace = back one; Space = step. Controls: Run / Pause (the client
steps on a timer while not paused; speed off runs `/run` in one call), speed
off / normal / fast, Restart (same setup, new session). Dialogue events of the
last command show a speech panel over the board (speaker, text); in manual
play a click or Enter dismisses it, in automatic play it advances by itself.
End of battle: summary with result, reason, objectives and turns, and Restart.
Stale: a notice "The content changed since this battle started" with Restart
on the new content.

- [ ] **Step 1: Write the failing tests:** nested rendering of a reaction under
  its event; log-only toggle; unit filter; clicking a group calls `goto` with
  its index; Z and Backspace call `goto(cursor - 1)`, not at 0; pause stops the
  step timer; dialogue waits for a click in manual play; the summary appears
  with the outcome; the stale notice restarts.
- [ ] **Step 2:** run → fail. **Step 3:** implement. **Step 4:** frontend checks pass.
- [ ] **Step 5: Commit** `feat(studio): battle log, time travel, controls, dialogue and summary`.

### Task 8: Animation, help overlay, guide and the play journey

**Files:**
- Create: `studio/src/lib/play/animation.ts` (pure: events of a command →
  timed steps), `studio/src/lib/workspace/HelpOverlay.svelte` (`?`, every
  shortcut of the studio)
- Create: `docs/studio/playing.md`; modify `docs/studio/README.md`,
  `docs/README.md`, `docs/engine/code-map.md` if Task 2 left it short
- Create: `studio/e2e/play.spec.ts`
- Test: `animation.test.ts`

Animation (spec: short, skippable, only for readability): a move steps the
token cell by cell, damage and heal numbers float over the token, a hit
flashes the target; normal 150 ms per step, fast 60 ms, off none; any key or
click skips to the end; `prefers-reduced-motion` means off.

- [ ] **Step 1: Write the failing tests:** `animation` turns a move into one step
  per cell, a hit into flash + number, nothing at speed off; the help overlay
  lists the battle keys. E2E `play.spec.ts`: open the sampler, Play
  `two_vs_two` manual vs basic, choose a skill, see the preview, carry it out,
  undo with Z, run to the end, see the summary; play `duel` (no board).
- [ ] **Step 2:** run → fail. **Step 3:** implement; write the guide (setup,
  the screen, commands and preview, log, time travel, controllers, dialogue,
  shortcuts, how to register a controller in `CONTROLLERS`). Take screenshots
  of the Play screen at 1280 and 1024, light and dark, and fix what looks broken.
- [ ] **Step 4:** all Python and frontend checks pass, e2e included.
- [ ] **Step 5: Commit** `feat(studio): animation, help overlay, play guide and the play journey`.
