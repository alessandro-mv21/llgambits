# Studio, plan 3 of 6: scenario editor and presentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a scenario is built on a board (size, elevation, obstacles, zones,
units placed and turned, teams) or as two rows of cards without a grid, with
each unit showing what it inherits from its model and what it overrides; and a
project decides how its units, statuses, elements and zones look, in a
`presentation.json` the engine never reads.

**Architecture:** the engine gains one read-only query: where each value of a
scenario unit comes from, computed by the same merge as the unit itself. The
server gains the resolved units of a scenario, a validated
`presentation.json` with save and rename support, project settings (team
colours) and project images (`assets/`). The frontend gains a vendored icon
set, presentation primitives (token, badge, cell), an SVG board reusable by
play mode (plan 4), the scenario editor's board tools, the scenario outline
and the Presentation tab.

**Tech Stack:** as plan 2 (Python 3.14, uv, FastAPI, pydantic 2, pytest;
Svelte 5, TypeScript strict, Vite, Vitest, Playwright, json-schema-to-typescript).

**Spec:** [2026-12-16-studio-design.md](../specs/2026-12-16-studio-design.md),
stage 3 of *Suggested stages*, with *Scenario editor*, *Battle graphics and
presentation* (animation, HP bars, resource pips, status badges on tokens and
the turn highlight are play mode, plan 4), *Projects* (`presentation.json`,
`assets/`, team colours) and *The workspace* (the scenario outline in the left
panel). Plan 2:
[2026-12-16-studio-2-editors.md](2026-12-16-studio-2-editors.md) and its ledger
[../ledger/2026-12-16-studio-2-editors/progress.md](../ledger/2026-12-16-studio-2-editors/progress.md)
(its two parked findings are Task 1).

## Global Constraints

- Branch `studio` (plan 2 not merged yet). Server code in `src/studio/`, tests
  in `tests/studio/`; engine additions in `src/engine/content/` with tests in
  `tests/engine/`; frontend in `studio/`.
- The engine's combat and turn logic is not touched. The one engine addition
  is a read-only query built on the existing unit merge. The studio never
  re-implements a rule: validity, sentences, references and merged units come
  from the server. Presentation is the studio's own and is resolved in the
  browser.
- Python: imports with the `src.` prefix; Google-style docstrings, never a
  diary of decisions; checks `uv run ruff check src tests`,
  `uv run ruff format src tests`, `uvx pyright src`, `uv run pytest -q` (one
  pytest process at a time).
- Frontend: TypeScript strict; checks `npm --prefix studio run check`,
  `npm --prefix studio test`, `npm --prefix studio run build`,
  `npm --prefix studio run e2e`. API, content and presentation types are
  generated, never hand-written; generated files are committed and their
  freshness is tested.
- Every write request carries `project`; a write for another project answers
  409 "Another project is open: <name>". A write that replaces a file carries
  `base_hash`; a different file on disk answers 409 "<path> changed on disk"
  unless `force` is true. Every write response carries the new `revision`, and
  the client calls `project.sync(revision)`.
- Content files are always written by the engine's writer; `presentation.json`
  and `project.json` by the same layout (`format_document`'s layout rules:
  two-space indentation, objects on one line when they fit in 88 columns,
  final newline).
- Board edits are content edits of the open scenario: they go through its
  editor, so they autosave, appear in Problems and undo; one stroke or one
  drag is one undo step.
- Undo and redo live in the browser, per editor (the Presentation tab is an
  editor); library operations are not in any history.
- Interface text and new docs in English. Notebook style through the tokens;
  no gradients, glass, heavy shadows, oversized rounded cards or emoji; radii
  2/4 px; text contrast WCAG AA, non-text contrast (token fills, team rings,
  zone overlays) at least 3:1 against the board in every theme and accent;
  team shown by pattern as well as colour (solid ring for the player, dashed
  for the opponent); everything reachable by keyboard, the board included;
  desktop 1280 px and up, usable at 1024 px.
- The interface never shows a traceback; errors in words, with the location
  and a way to act.
- Commit at the end of each task with the message given and the trailer the
  session's attribution asks for.

## Review Focus

- Shrinking a board that has obstacles, zones, elevation and units outside the
  new size: what goes is said in a note, nothing else changes, and one undo
  restores everything (Task 9 test `resize_is_one_step_and_says_what_it_drops`).
- A scenario unit whose model is missing or broken: the units view still lists
  it with the problem in words, the board still draws it with a default look
  (Task 3 test `a_unit_with_a_missing_model_is_listed_with_its_problem`, Task 9
  test `a_unit_without_a_model_is_drawn`).
- A `presentation.json` edited by hand with errors, unknown ids or a sprite
  that does not exist: the project opens, the problems are listed, broken
  entries fall back to defaults, a missing sprite falls back to the icon or the
  initials (Task 4 test `a_broken_presentation_file_still_opens`, Task 7 test
  `a missing sprite falls back`).
- Renaming or deleting a unit model, status, element or zone that has a look:
  rename moves the look with it in the same all-or-nothing operation; delete
  leaves the look listed under "Not used", and restore brings it back (Task 4
  test `rename_moves_the_look`, Task 11 test `an orphan look is listed as not used`).
- An image that is not an image, too large, or oddly named: refused in words
  before anything is written (Task 5 tests `an_image_that_is_not_an_image_is_refused`,
  `a_name_outside_the_rule_is_refused`).

---

### Task 1: Plan 2 follow-ups

**Files:**
- Modify: `src/studio/writes.py` (`_TRASH_NAME`), `studio/src/lib/workspace/Workspace.svelte`
  and `TopBar.svelte` (close project, switch project),
  `studio/src/lib/editor/editor.svelte.ts` (`#rewriteExpected`),
  `studio/src/lib/kinds.ts` (label of `units`)
- Test: `tests/studio/test_library_ops.py`, `studio/src/lib/workspace/Workspace.editing.test.ts`,
  `studio/src/lib/editor/Editor.test.ts`

**Interfaces:**
- Trash entries: the stem may hold any character but `/`, `\` and NUL, and is
  neither `.` nor `..`; the timestamp still splits at the last `--`.
- Closing the project (top bar, palette) and opening another one first flush
  every editor, then, if any is still unsaved (`error` or `conflict`), ask in
  one dialog that names them: "Keep the project open" (default focus) and
  "Close and lose the changes". The tab-close dialog of plan 2 is the model.
- `#rewriteExpected` is consumed only by a reload whose file hash differs from
  the editor's base hash.
- The kind `units` reads "unit model" / "Unit models" everywhere in the
  interface, as in the spec and the server's messages.

- [ ] **Step 1: Write the failing tests**:
`test_a_backslash_or_dot_stem_cannot_leave_the_trash` (restore of
`..\\x--20261217T101500Z.json`, `.--20261217T101500Z.json` and a NUL stem
answers 404 and touches nothing); `closing the project with a stuck editor asks
first` (both choices; nothing asked when all is saved); `switching project with
a stuck editor asks first`; `an unrelated revision does not consume the
expected rewrite` (a revision with the same hash arrives before the rewrite:
the rewrite still starts a fresh history); the library tree shows "Unit models".

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_library_ops.py -q && npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the four changes.

- [ ] **Step 4: Verify**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check && npm --prefix studio test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio
git commit -m "fix(studio): safer trash names, closing a project never drops edits silently"
```

---

### Task 2: Where a unit's values come from (engine)

**Files:**
- Modify: `src/engine/content/units.py`
- Test: `tests/engine/content/test_units.py`
- Docs: `docs/engine/content.md` (section "Where a unit's values come from"),
  `docs/engine/code-map.md`

**Interfaces:**
- `Source = Literal["scenario", "model", "every_unit", "default"]`.
- `explain_unit(catalog: Catalog, unit: ScenarioUnit) -> UnitExplanation`, a
  frozen dataclass with `resolved: ResolvedUnit | None`, `sources: dict[str, Source]`
  and `problems: tuple[UnitProblem, ...]`. Keys of `sources`: `name`,
  `stats.<stat>`, `stats.resistances.<element>`, `skills`, `passives`,
  `resources.<id>.max`, `resources.<id>.start`, `resources.<id>.per_turn`,
  `hp`, `readiness`, `facing`, `boss`. `every_unit` marks the fields of a
  resource that comes from a resource with `all_units` and that neither the
  model nor the scenario replaces; `default` marks a value nobody gives (`hp`
  unhurt, `readiness` 0, `facing` toward the nearest enemy, `boss` false, a
  statistic's default).
- `merge_unit` is rebuilt on the same layered merge as `explain_unit` (one
  walk over the layers produces both values and sources), so the two cannot
  disagree; `resolve_unit` keeps its behaviour.

- [ ] **Step 1: Write the failing tests**:

```python
def test_a_patched_statistic_comes_from_the_scenario():
    # model goblin: max_hp 60, attack 12; the scenario unit gives max_hp 80
    explanation = explain_unit(catalog, goblin_with_max_hp_80)
    assert explanation.resolved.stats.max_hp == 80
    assert explanation.sources["stats.max_hp"] == "scenario"
    assert explanation.sources["stats.attack"] == "model"

def test_a_resource_every_unit_has(): ...       # ap: "every_unit" for its three fields
def test_a_scenario_resource_patch_is_field_by_field(): ...  # start "scenario", max "model"
def test_skills_given_by_the_scenario_replace_the_list(): ...  # "skills": "scenario"
def test_values_nobody_gives_are_defaults(): ...  # hp, readiness, facing, boss
def test_a_missing_model_is_a_problem_not_an_error(): ...  # resolved None, one problem
def test_merge_and_explain_agree_on_every_example_unit(): ...  # every unit of every example scenario
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/engine/content/test_units.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the layered merge, `explain_unit`, and the docs
section (rules, the goblin example, one row per source).

- [ ] **Step 4: Verify**

Run: `uv run pytest -q`, ruff, pyright.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): where each value of a scenario unit comes from"
```

---

### Task 3: The units of a scenario (server)

**Files:**
- Create: `src/studio/routes/scenarios.py`,
  `examples/sampler/content/units/fighter.json`
- Modify: `src/studio/app.py`, the generated API files,
  `examples/sampler/content/scenarios/two_vs_two.json`
- Test: `tests/studio/test_scenario_units.py`, `tests/engine/test_example_project.py`

**Interfaces:**
- Consumes: `explain_unit` (Task 2).
- The example project gets its first unit model, `fighter` ("Fighter"): the
  statistics the four units of Close quarters share (`max_hp` 100, `attack`
  20, `defence` 5, `speed` 100, `movement_range` 2) and the skills
  `attack`, `guard`, `heal_half`. The four units become instances of it that
  keep their own `name` and `skills`; their resolved units are unchanged (a
  test compares them with `resolve_unit` before and after), so the battle is
  the same. Written by the engine's writer.
- Produces: `GET /api/content/scenarios/{id}/units` →
  `{units: UnitView[], reserve: UnitView[], revision}`, where `UnitView` is
  `{index, id, name, team, model: str | null, position: [x, y] | null,
  facing: str | null, values: {path: value}, sources: {path: Source},
  problems: string[]}`. Each entry of `units` and `reserve` is read alone from
  the scenario file as it is on disk (like the sentences: an entry that does
  not validate gives empty `values` and its validation messages), so a broken
  unit never hides the others. 404 for a scenario that does not exist.

- [ ] **Step 1: Write the failing tests** (copy of the example project):
`test_the_units_of_close_quarters_with_their_sources` (Pippo: attack "model",
skills "scenario", hp "default");
`test_close_quarters_resolves_as_before`;
`a_unit_with_a_missing_model_is_listed_with_its_problem`;
`a_unit_that_does_not_validate_keeps_the_others`; `the_reserve_is_listed_apart`;
`an_unknown_scenario_is_404`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_scenario_units.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the route on the request's single state; regenerate
the API files.

- [ ] **Step 4: Verify**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio/src/lib/api
git commit -m "feat(studio): the units of a scenario, with where each value comes from"
```

---

### Task 4: The presentation file (server)

**Files:**
- Create: `src/studio/presentation.py`, `src/studio/routes/presentation.py`
- Modify: `src/studio/project.py` (snapshot and state), `src/studio/writes.py`
  (rename), `src/studio/schemas.py` (the schemas file gains `presentation`),
  the generated API and content files
- Test: `tests/studio/test_presentation.py`

**Interfaces:**
- `presentation.py` (pydantic, strict, `extra="forbid"`; `Colour` is a string
  `#rrggbb`, lower case):
  - `TokenLook`: `shape: Literal["circle", "square", "diamond", "hexagon", "triangle"] | None`,
    `colour: Colour | None`, `icon: str | None` (a name of the icon set,
    Task 6), `initials: str | None` (1–3 characters), `sprite: str | None`
    (an image of `assets/`); every field optional, None means "the default".
  - `BadgeLook`: `colour`, `label` (1–4 characters), `icon`, all optional.
  - `ZoneLook`: `colour`, `pattern: Literal["plain", "hatch", "dots", "grid"] | None`,
    `icon`, all optional.
  - `PresentationFile`: `format: Literal[1]`, `units: dict[Id, TokenLook]`
    (by unit model), `scenario_units: dict[Id, dict[Id, TokenLook]]` (by
    scenario, then scenario unit), `statuses`, `elements`: `dict[Id, BadgeLook]`,
    `zones: dict[Id, ZoneLook]`; all default empty.
- A missing `presentation.json` is an empty presentation. The file is part of
  the change snapshot and of `ProjectState` (`presentation`, its `text` and
  `hash`, and its problems, listed in Problems with path `presentation.json`).
  A file that does not validate keeps the entries that do, read one by one.
- `GET /api/presentation` → `{data, hash, problems, revision}`;
  `PUT /api/presentation` `{project, base_hash, data, force}` → the same with
  the new hash; written atomically with the content layout; a `data` that does
  not validate is still written and listed in Problems, like content.
- Rename of a unit model, status, element, zone or scenario (the last for
  `scenario_units`) moves its key in `presentation.json` inside the same
  all-or-nothing operation, and the dry run lists `presentation.json` among
  the files that change. Delete leaves the key. A scenario unit's id is edited
  in the scenario's form, not renamed: its old look becomes "Not used"
  (Task 11).
- The schemas file gains `"presentation": <schema of PresentationFile>`, and
  `types.d.ts` its type.

- [ ] **Step 1: Write the failing tests**: `test_no_file_is_an_empty_presentation`;
`test_save_and_read_back` (hash, revision, layout); `test_a_stale_hash_is_a_conflict`;
`a_broken_presentation_file_still_opens` (one bad entry, unknown key, wrong
colour: the project opens, problems name the paths, good entries kept);
`rename_moves_the_look` (statuses/burn → scorch; the dry run lists
`presentation.json`; a failure on the content side leaves the presentation as
it was); `delete_keeps_the_look`; `an_external_edit_bumps_the_revision`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_presentation.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the model, the state, the routes, the rename hook;
regenerate the API files and the schemas file.

- [ ] **Step 4: Verify**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio/src/lib
git commit -m "feat(studio): presentation.json, saved and renamed with the content"
```

---

### Task 5: Project settings and images (server)

**Files:**
- Create: `src/studio/routes/assets.py`
- Modify: `src/studio/project.py` (`ProjectFile`, snapshot),
  `src/studio/routes/projects.py` (settings), `src/studio/app.py`,
  `examples/sampler/project.json`, the generated API files
- Test: `tests/studio/test_settings.py`, `tests/studio/test_assets.py`

**Interfaces:**
- `ProjectFile` gains `team_colours: TeamColours` with `player` and
  `opponent` (`Colour`), defaults chosen so both reach 3:1 against the light
  and the dark `--paper` of `studio/src/lib/styles/tokens.css` (the test reads
  the two values from that file); Task 7 checks them against the board too.
- `PUT /api/project/settings` `{project, name, seed, team_colours}` → writes
  `project.json` atomically, answers the project summary plus `revision`.
- Images live in `assets/`: names `[a-z0-9_-]{1,64}\.(png|jpg|jpeg|webp)`;
  at most 2 MiB; the bytes must start like the format the name says.
  - `GET /api/assets` → `[{name, size}]` sorted by name;
  - `GET /api/assets/{name}` → the bytes with their content type,
    `X-Content-Type-Options: nosniff`, `Cache-Control: no-cache`;
  - `PUT /api/assets/{name}?project=<path>&replace=<bool>` with the raw image
    as body and its content type → `{name, size, revision}`; 409 "An image
    named <name> exists" unless `replace`; 400 for a bad name, a wrong
    content type or bytes, 413 above 2 MiB.
  - `assets/` is part of the change snapshot.

- [ ] **Step 1: Write the failing tests**: settings saved and read back;
settings for another project refused; `an_image_round_trips`;
`an_image_that_is_not_an_image_is_refused`; `a_name_outside_the_rule_is_refused`
(`../x.png`, `x.svg`, `X.png`); `a_large_image_is_refused`;
`an_existing_image_needs_replace`; `a_new_image_bumps_the_revision`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_settings.py tests/studio/test_assets.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement**; regenerate the API files.

- [ ] **Step 4: Verify**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio/src/lib/api examples
git commit -m "feat(studio): team colours in the project settings, and project images"
```

---

### Task 6: The icon set

**Files:**
- Create: `studio/scripts/fetch-icons.mjs`, `studio/scripts/icons.list`,
  `studio/src/lib/presentation/icons.json`, `studio/src/lib/presentation/Icon.svelte`
- Modify: `studio/package.json` (`fetch:icons`)
- Test: `studio/src/lib/presentation/icons.test.ts`, `Icon.test.ts`

**Interfaces:**
- `icons.list`: one `author/name` of the game-icons.net repository per line
  (about 60: weapons, armour, magic, elements, creatures, status effects,
  terrain), chosen to cover unit models, statuses, elements and zones.
- `fetch-icons.mjs` downloads each SVG from the game-icons repository on
  GitHub at one pinned commit, keeps only the path data of the icon (drops the
  background square), refuses anything but SVG path data, and writes
  `icons.json` as `{name: {path, author}}` (the name without the author),
  sorted. The output is committed; the script is run by hand.
- `Icon.svelte` props `name`, `size`, `label?`: draws the path in a 512 viewBox
  with `currentColor`; `aria-hidden` without a label.
- Credits (CC BY 3.0, the authors, the site) go in `docs/studio/presentation.md`
  (Task 12) and in a "Credits" dialog reachable from the palette.

- [ ] **Step 1: Write the failing tests**: every entry of `icons.list` is in
`icons.json`; every `path` is only path commands and numbers; every entry has
an author; `Icon` renders the path and its label.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the script, run it once, commit its output; the
component; the Credits dialog and its palette action.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): a curated set of game icons, credited"
```

---

### Task 7: Presentation in the browser

**Files:**
- Create: `studio/src/lib/presentation/` (`look.ts`, `presentation.svelte.ts`,
  `Token.svelte`, `Badge.svelte`)
- Modify: `studio/src/lib/palette.ts` and `tokens.css` (token colours, board
  colours, zone patterns)
- Test: `look.test.ts`, `Token.test.ts`, `Badge.test.ts`, `studio/src/lib/accent.test.ts`
  (contrast of the new colours)

**Interfaces:**
- Consumes: `GET /api/presentation` (Task 4), team colours (Task 5), icons
  (Task 6), the library entries.
- `palette.ts` gains `TOKEN_COLOURS` (eight fills) and the board surfaces of
  each theme; each fill reaches 3:1 against both boards.
- `look.ts`:
  - `defaultToken(model: {id: string; name: string}, index: number): Required<TokenLook>`:
    shape from `index` through the five shapes, colour from a stable hash of
    the id over `TOKEN_COLOURS`, initials from the name (first letters of the
    first two words, upper case), no icon, no sprite;
  - `tokenFor(file, scenario: string | null, unit: {id; model: string | null; name}, models): Required<TokenLook>`:
    the scenario unit's look over the model's look over the default, field by
    field; a sprite that is not among the project images is dropped;
  - `badgeFor(kind: "statuses" | "elements", id, name, file)`, `zoneFor(id, name, file)`
    with defaults (label from the name, colour from the hash);
  - `inkOn(colour: string): string`: the ink (light or dark text colour of the
    palette) that reaches 4.5:1 on `colour`.
- `presentation.svelte.ts`: loads and keeps the file, its hash and problems;
  reloads on revision; exposes the resolved looks.
- `Token.svelte` props `look`, `team`, `teamColours`, `facing?`, `size`,
  `label`: the shape filled, the icon or the initials (or the sprite image
  clipped to the shape), a ring in the team colour, solid for `player`,
  dashed for `opponent`, a notch toward `facing`; `role="img"` with the label.
- `Badge.svelte` props `look`, `text?`: a small rectangle (radius 2) with the
  label or icon in `inkOn(colour)`.

- [ ] **Step 1: Write the failing tests**: defaults are stable and differ
between neighbours; scenario over model over default, field by field;
`a missing sprite falls back` to the icon, then the initials; `inkOn` reaches
4.5:1 on every token colour; every `TOKEN_COLOURS` fill and the default team
colours reach 3:1 on both boards; the player ring is solid and the opponent's
dashed (component test reads the stroke dash).

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the palette additions, `look.ts`, the store, the
components.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): tokens, badges and the presentation store"
```

---

### Task 8: The board

**Files:**
- Create: `studio/src/lib/board/` (`geometry.ts`, `Board.svelte`)
- Test: `geometry.test.ts`, `Board.test.ts`

**Interfaces:**
- Consumes: Task 7 (`Token`, looks, zone looks), the scenario's `board`.
- `geometry.ts`: `cellAt(point, layout): Cell | null`, `cellRect(cell, layout)`,
  `layoutFor(width, height, available: {w, h}): Layout` (square cells, 24 to
  64 px, centred), `elevationTint(value, max): number` (0–1, for the tint),
  `neighbour(cell, direction, width, height): Cell | null`.
- `Board.svelte` (SVG; reused by play mode): props `board` (the engine's
  `BoardDef`), `tokens: {key, cell, look, team, facing, label}[]`, `zoneLooks`,
  `highlights: {cells, kind}[]` (kinds `reach`, `area`, `selection`, `problem`),
  `cursor: Cell | null`, and callbacks `oncell(cell, event)`,
  `ondragstart(key)`, `ondrop(key, cell)`, `oncursor(cell)`. It draws cells
  with the elevation tint and number, obstacles solid, zones with their colour,
  pattern and icon, tokens, highlights; it is one tab stop (`role="grid"`,
  rows and `gridcell`s with names such as "3, 2, elevation 1, obstacle"); the
  arrow keys move the cursor, Enter and Space act on it.

- [ ] **Step 1: Write the failing tests**: geometry round trips (cell → rect →
`cellAt`), clamping of the cell size, `neighbour` at the edges; the board draws
an elevation number and an obstacle; the arrow keys move the cursor and stop at
the edges; Enter calls `oncell`; a drag from a token to a cell calls `ondrop`;
each cell has a name in words.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the geometry and the board.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): an SVG board with keyboard navigation"
```

---

### Task 9: Building a scenario on the board

**Files:**
- Create: `studio/src/lib/scenario/` (`edit.ts`, `ScenarioBoard.svelte`,
  `BoardTools.svelte`, `UnitCards.svelte`)
- Modify: `studio/src/lib/editor/Editor.svelte` and `editor.svelte.ts`
  (`edit(next, group?)`: an explicit undo group), `layouts.ts` (scenarios show
  the board or the cards above their lists)
- Test: `edit.test.ts`, `ScenarioBoard.test.ts`, `UnitCards.test.ts`

**Interfaces:**
- Consumes: Task 8 (`Board`), Task 7 (looks), Task 3 (`UnitView` for names and
  models), `EditorState`.
- `edit.ts` (pure, on the raw scenario data; each returns new data and, where
  something is dropped, what was):
  - `resizeBoard(data, width, height) -> {data, dropped: {obstacles, zones}}`:
    elevation reshaped (new cells 0), obstacles and zones outside dropped,
    unit positions kept (the engine reports a unit left outside);
  - `paintElevation(data, cells, value)`: creates `elevation` on the first
    non-zero value and removes it when every cell is 0;
  - `toggleObstacle(data, cell)`, `placeZone(data, cell, zone, turns | null)`
    (placing the same zone again removes it), `moveUnit(data, list, index, cell | null)`,
    `turnUnit(data, list, index, facing | null)`, `setTeam(data, list, index, team)`;
  - `removeBoard(data)` (drops `board` and every `position`),
    `addBoard(data, width = 8, height = 6)`.
- `BoardTools`: tools Select, Elevation (value 0–9, keys 0–9), Obstacle, Zone
  (zone choice and turns), size fields; one tool active; Escape back to Select.
- `ScenarioBoard`: the board of the open scenario with its tokens; a stroke
  (pointer down to up, or a key held) is one undo group; dragging a token or
  Enter-then-Enter with the keyboard moves a unit; the selected unit shows a
  facing handle (a click on it turns the unit a quarter clockwise) and
  Shift+arrow turns it; T switches its team; units with no position wait in a
  tray "Not on the board" to be placed; selecting a unit selects its entry
  (Properties shows its form).
- A switch "Board" on the scenario: off asks first ("Remove the board? The
  positions, elevation, obstacles and zones are dropped.") and is undoable;
  on adds an 8×6 board with every unit in the tray. Without a board,
  `UnitCards` shows the units as two rows of cards, player then opponent, with
  their tokens and the reserve apart.

- [ ] **Step 1: Write the failing tests**: `edit.ts` (each function on the
example's scenarios; `resize_is_one_step_and_says_what_it_drops` at component
level: a smaller size drops two obstacles and a zone, the note says so, one
Ctrl+Z restores them; elevation removed when all zeros); a paint stroke over
four cells is one undo step; dragging a unit to a cell saves its position;
keyboard placement of a tray unit; Shift+ArrowLeft turns it left, a click on
the handle turns it a quarter clockwise, T switches its team;
`a_unit_without_a_model_is_drawn`; switching the board off asks, then shows two
rows of cards.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the edits, the tools, the board view, the cards
and the switch; scenarios open with the board above their lists.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): build a scenario on the board, or without one"
```

---

### Task 10: Scenario units and the scenario outline

**Files:**
- Create: `studio/src/lib/scenario/UnitSources.svelte`,
  `studio/src/lib/scenario/ScenarioOutline.svelte`
- Modify: `studio/src/lib/editor/EditorProperties.svelte` (a unit entry shows
  its sources above its form), `studio/src/lib/library/UsesPanel.svelte`
  (problem markers), `studio/src/lib/workspace/Workspace.svelte` (the outline
  in the left panel when a scenario is the active tab)
- Test: `UnitSources.test.ts`, `ScenarioOutline.test.ts`, `UsesPanel.test.ts`

**Interfaces:**
- Consumes: Task 3 (`UnitView`, refetched on revision).
- `UnitSources`: for the selected unit of `units` or `reserve`, a table of
  name, statistics, resistances, skills, passives, resources, starting HP,
  readiness, facing and boss: the value, and its source as a quiet label
  ("from the model", "set here", "every unit has it", "default"); a value set
  here that the model also gives has "Use the model's" (removes the override
  through the editor, one undo step); the unit's problems in words; its token
  with an "Edit look" link (opens the Presentation tab at that unit, Task 11).
- `ScenarioOutline` (left panel, under the library, while a scenario is the
  active tab): its units (team, name; a click selects the unit and shows it on
  the board), objectives (text, result), direction (one line per reaction,
  its sentence) and the content it uses with problem markers; each line opens
  or selects what it names.
- `UsesPanel` marks each used definition that has problems, with the count,
  and a click opens it.

- [ ] **Step 1: Write the failing tests**: Close quarters' Pippo shows its
skills "set here", its attack "from the model" and boss "default"; "Use the model's" removes the override
and one Ctrl+Z restores it; a unit with a missing model shows its problem;
the outline lists units, objectives and direction of Incendiario and selects a
unit on click; a used definition with a problem is marked.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the sources table, the outline and the markers.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): inherited and overridden unit values, and the scenario outline"
```

---

### Task 11: The Presentation tab and the project settings

**Files:**
- Create: `studio/src/lib/presentation/` (`PresentationEditor.svelte`,
  `presentationEditor.svelte.ts`, `LookControls.svelte`, `IconPicker.svelte`,
  `ImagePicker.svelte`), `studio/src/lib/workspace/ProjectSettings.svelte`
- Modify: `studio/src/lib/state/tabs.svelte.ts` (a tab that is not a
  definition: `{kind: "presentation"}`), `Workspace.svelte`, `TopBar.svelte`,
  the palette actions, `EditorHeader.svelte` (the look of unit models,
  statuses, elements and zones, with "Edit look")
- Test: `PresentationEditor.test.ts`, `ProjectSettings.test.ts`,
  `ImagePicker.test.ts`

**Interfaces:**
- Consumes: Tasks 4–7; `History` and `createAutosave` of plan 2.
- The Presentation tab (palette "Edit presentation", the "Edit look" links)
  edits `presentation.json` with its own history and autosave and the same
  conflict banner as a content editor ("Load the file" / "Keep my version").
  Sections: Teams (the team colours, saved in the project settings), Unit
  models, Scenario units (grouped by scenario), Statuses, Elements, Zones,
  and "Not used" (looks whose id is not in the project, with Remove). Each row:
  the preview, then `LookControls` (shape, colour with its contrast shown and
  a warning under 3:1, icon through `IconPicker` with search, initials or
  label, pattern for zones, image through `ImagePicker`) and "Use the default"
  for each field set. An "Edit look" link opens the tab scrolled to its row
  with the first control focused.
- `ImagePicker`: the project images as thumbnails, and "Add image…" (a file
  input; the server's refusal shown in words).
- `ProjectSettings` (top bar, on the project name; palette "Project
  settings"): name, seed, team colours; saved with `PUT /api/project/settings`.

- [ ] **Step 1: Write the failing tests**: changing a unit model's shape saves
`presentation.json` once after the delay and Ctrl+Z restores it; "Use the
default" removes the field; `an orphan look is listed as not used` and Remove
deletes it; a colour under 3:1 shows the warning; adding an image refused by
the server shows its message; the settings dialog saves the team colours and
the board's rings change.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the tab, the controls, the pickers, the settings
dialog and the header previews.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): the presentation tab and the project settings"
```

---

### Task 12: The scenario journeys and the guide

**Files:**
- Create: `studio/e2e/scenario.spec.ts`, `docs/studio/scenario-editor.md`,
  `docs/studio/presentation.md`
- Modify: `docs/studio/README.md`, `docs/studio/workspace.md` (shortcuts:
  tools 0–9, Shift+arrows, T, Enter to pick up and drop, Escape),
  `docs/studio/editors.md`, `docs/README.md`
- Test: the e2e spec

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Write the failing journeys** (fresh projects directory, copy of
the example):

```ts
test("a designer builds a board", async ({ page }) => {
  // open Close quarters; paint elevation 2 on three cells, add an obstacle,
  // place a zone for 2 turns; move a unit by dragging and another with the
  // keyboard; turn it; the file on disk holds all of it; one Ctrl+Z undoes
  // the last stroke only
});
test("a unit shows what it inherits", async ({ page }) => {
  // open Close quarters; select Pippo: attack "from the model"; set attack
  // here, the label changes; "Use the model's" brings it back
});
test("a battle without a grid", async ({ page }) => {
  // switch the board off on Close quarters, confirm: two rows of cards;
  // Ctrl+Z brings the board back with every unit in place
});
test("the look of a unit model", async ({ page }) => {
  // Presentation tab: give a unit model a hexagon and an icon; the board of
  // a scenario that uses it shows the hexagon; presentation.json holds it
});
test("team colours", async ({ page }) => {
  // project settings: change the opponent colour; rings change; project.json holds it
});
```

- [ ] **Step 2: Run them to verify they fail where the behaviour is missing**

Run: `npm --prefix studio run e2e`
Expected: any failure points at a real gap; fix it in the owning code.

- [ ] **Step 3: Write the guide pages**: `scenario-editor.md` (the board and its
tools, units and their sources, reserve, variables, objectives, turn limit,
direction and dialogue, the outline, battles without a grid);
`presentation.md` (tokens, team rings, cells and zones, badges, images, the
Presentation tab, defaults, the icon credits); update the shortcuts table.

- [ ] **Step 4: Verify everything**

Run: `uv run pytest -q`, ruff, format, pyright, `npm --prefix studio run check`,
`npm --prefix studio test`, `npm --prefix studio run build`,
`npm --prefix studio run e2e`.
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add studio docs
git commit -m "test(studio): the scenario journeys, and the scenario and presentation guides"
```
