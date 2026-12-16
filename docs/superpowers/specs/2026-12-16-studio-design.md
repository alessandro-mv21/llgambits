# llgambits Studio: design

Agreed with the user on 16 December 2026, in conversation. It replaces the old
web interface (`src/web`, "arena e officina") and is the second plan announced
at the end of the [engine plan](../plans/2026-12-10-motore.md#piani-successivi).
It comes after the short [engine phase](2026-12-16-engine-revive-design.md)
(revive, KO aim without a grid, open points), which is the last change to the
logic of combat and turns.

## Intent

The project is a game design tool, not the game ([roadmap](../../roadmap.md)).
The engine in `src/engine/` is complete; what is missing is the tool around it:
a place where a designer builds battle scenarios and everything they use, plays
them, inspects what happened and why, and tests changes.

The user wants it **complete and production ready**, and usable for other use
cases than their own project: after this step the engine plus the studio should
be a general tool for designing turn-based tactical combat. For the user's own
project, later work (gambits, an LLM writing gambits) will only act on
**controllers**.

What success looks like:

- The four reference battles of the roadmap (Lampmaster, an advanced E33
  battle, an FF Tactics battle, an Undertale battle) can be built and played
  entirely from the studio, without editing JSON by hand.
- Every field of every content kind can be edited with a form; every error the
  engine finds is shown where it is, in words.
- A change to the content can be tested against a battle already played (same
  seed, same commands) and the studio shows where the battle diverges.
- The interface is clear, calm and readable; the old one was confusing.

The four reference battles themselves are built in the third plan (roadmap),
not here. This plan proves that they *can* be built with:

- a completeness test: every property of every content schema has a form
  control in the studio, so no field needs hand-written JSON;
- the end-to-end journeys listed under *Tests*;
- the example project, whose scenarios cover grid and gridless play,
  direction, dialogue and objectives.

The mockups approved in the conversation are in
[2026-12-16-studio-mockups/](2026-12-16-studio-mockups/) (`layout.html`,
`play-screen.html`, `editor.html`, `style.html`). They are fragments that were
shown inside a frame, so opened alone they lack its theme; they are the visual
reference for structure and style, not pixel specifications.

## Goals

1. Projects on disk and a library of all content, with references.
2. Form editors for the eight content kinds, built around readable sentences.
3. A visual scenario editor (board, units, reserve, objectives, variables,
   direction, dialogue), with and without a grid.
4. Play mode: manual or automatic per team, preview, time travel.
5. Inspection: a structured log with cause and reaction chains, unit details
   with statistics broken down by modifier.
6. Replays: save, open, check, "replay with changes", a regression panel.
7. Batch simulation with aggregated statistics.
8. Minimal but clear battle graphics with per-project customisation.
9. Production quality: no tracebacks, autosave with undo, keyboard shortcuts,
   automated tests including end-to-end tests in a browser, a user guide.

## Non-goals

- Changing the logic of combat and turns (after the engine phase). The studio
  may add code *around* the engine: read-only queries, serialisation, file
  writing, descriptions, a controller registry. It never re-implements a rule.
- Gambits and LLM features (phases 3 and 4); the controller slot per team is
  where they will plug in.
- Accounts, multi-user editing, a hosted service. A Docker image is a likely
  later step: nothing in the design may prevent it (host, port and projects
  directory are configurable; no hard-coded paths or localhost assumptions).
- Elaborate graphics, an isometric view, sound, game-like animation.
- Mobile layouts. Target: desktop browsers, 1280 px wide and up, usable at
  1024 px.
- Translations: the interface text is in English.
- A node editor for content.

## Anti-goals

These would make it a failure even if it technically works:

- An interface as confusing as the old one: panels everywhere, unclear state,
  actions with no visible result.
- The generic "vibe-coded web app" look: gradients, glass effects, huge rounded
  cards, emoji icons, the default component-library look.
- A UI that decides rules itself (legality, reach, damage, order). The engine
  decides; the UI shows.
- A form that lets the user write content the engine refuses without saying
  where and why.
- Losing work: every edit is saved and can be undone.

## Constraints

- Python 3.14 with `uv`; the engine in `src/engine/` is the only rules
  implementation. Imports use the `src.` prefix.
- No backwards compatibility: the old code, the old content format and the old
  interface are deleted (list below).
- Docs written in English; existing Italian docs stay until translated.
- Engine and studio stay deterministic: same seed, same commands, same battle.
- The engine's existing checks stay: `uv run ruff check src tests`,
  `uv run ruff format src tests`, `uvx pyright src`, `uv run pytest`; the
  frontend adds its own (type check, lint, unit tests, browser tests).

## Approaches

### Technology (chosen: B)

- **A. All Python, pages rendered by the server** (FastAPI, templates, HTMX).
  No JavaScript build and a trivial Docker image, but nested editors with live
  validation, a draggable board, undo/redo and time travel live in the browser
  and become fragile with HTMX.
- **B. A TypeScript single-page app (Svelte, built with Vite), with FastAPI as
  API and file server.** *Chosen.* The standard for a rich tool: form types
  are generated from the engine's JSON schemas, so editors and format cannot
  drift; real browser tests. Cost: Node is needed to *develop* the interface
  (not to use it). This reverses the old rule "no Node toolchain" in
  `docs/scratchpad/Note.md`, which is updated.
- **C. Like B without a build step** (ES modules loaded directly). Keeps "no
  Node", but without TypeScript an application of this size breaks more and
  costs more to maintain.

### Layout of the application (chosen: A with the flow of C)

- **A. One workspace, like an IDE or Figma:** library on the left, editors or
  board in the centre (tabs), properties on the right, log and problems at the
  bottom; "Design" and "Play" change the panels, not the screen.
- **B. Separate sections with tabs on top** (Library, Scenarios, Battle,
  Replays, Batch): simple, but going from a battle to the skill that caused
  something means changing page.
- **C. Centred on the scenario:** opening a scenario shows its units and the
  content it uses; Play turns the same screen into the battle.
- *Chosen:* the workspace of A, where an open scenario also lists what it uses
  (from C), and Play keeps the same board and swaps only the panels.

### Play screen (chosen: B)

- A. Side panels, very dense, tool-like.
- **B. Map in the centre, turn order in a strip above it, commands in a bar
  below it** (like a tactics game), details and preview on the right, log with
  a time bar at the bottom. *Chosen:* who acts, what it can do and what will
  happen are all around the map, where the eye already is.

### Editing nested content (chosen: C)

- A. A classic nested form (collapsible cards, condition groups): complete but
  long and hard to read.
- B. Sentences with clickable parts: compact, crowded when there are many
  fields.
- **C. Sentences in the centre, full form on the right.** *Chosen:* each entry
  (effect, reaction, modifier, objective…) reads as a sentence in the centre and
  can be reordered by dragging; the selected one is edited with all its fields
  in the Properties panel, errors next to the fields, JSON at hand. The same
  sentences are reused in the log and the preview.

### Visual style (chosen: "Notebook")

Three directions were shown on the same piece of the play screen: *Notebook*
(warm paper, serif headings, monospaced numbers, one vermilion accent),
*Instrument* (dark graphite, amber accent), *Swiss* (black and white, thick
rules, cobalt). *Chosen: Notebook*, with a dark variant of the same character.

## Design

### Architecture

- **Server:** a Python package `src/studio/` (FastAPI, uvicorn). It owns
  projects on disk, loads and validates content with the engine, holds battle
  sessions in memory, runs batch jobs, and serves the built frontend. It is the
  only place where the engine runs: validation, content sentences, legal
  commands, previews, narration and replays all come from it, so the frontend
  never duplicates a rule.
- **Frontend:** a Svelte + TypeScript project in `studio/` at the repository
  root, built with Vite into a folder the server serves. Types for content come
  from the engine's JSON schemas (`all_schemas()`), types for the API from the
  server's OpenAPI description, both generated, never hand-written.
- **Communication:** JSON over HTTP; batch progress is pushed with
  server-sent events. Single user: no authentication, sessions in memory, lost
  on restart (projects are on disk, so nothing that matters is lost).
- **Start:** one command (`uv run python -m src.studio`, options for host,
  port, projects directory, `--no-browser`) opens the browser on the studio.
  The built frontend is not committed; a script builds it, and the server says
  clearly what to do when the build is missing. Running from a clone therefore
  needs Node once, to build; no wheel, release archive or CI pipeline is part of
  this plan. The later Docker image will build the frontend inside the image.

### Engine additions around the logic

Allowed by the constraint because none changes a rule:

- A read-only query that breaks a statistic down (base value, then each
  modifier with its source and contribution, then the result), computed by the
  same code as the statistic itself so the two cannot diverge.
- A controller registry: a name for each controller; today only `basic`
  (`choose`). Gambits will register here. In this plan controllers are
  registered in code, take no settings and are not loaded from outside the
  repository; phase 3 extends the registry when gambits need data.
- Descriptions of every content field (help text shown in the forms), carried
  into the JSON schemas.
- Readable sentences for content (an effect entry, a reaction, a condition, a
  modifier, a skill summary), in Python next to the event narration, so the CLI
  and the studio share them.
- Writing content back to files in a stable, readable form (only the fields
  that differ from the defaults, keys in schema order, two-space indentation,
  final newline), so diffs in git stay small.

### Projects

- A project is a folder:
  - `project.json`: name, team colours, default seed and other studio settings;
  - `content/<kind>/<id>.json`: the content, one definition per file, in the
    format the engine loads;
  - `presentation.json`: how things look (below), never read by the engine;
  - `assets/`: images used as sprites;
  - `replays/`: saved replays.
- The studio opens a folder, creates a new project, or copies the example
  project. It remembers recent projects.
- The repository ships one **example project**: the old `content/` converted to
  the new format, plus the scenarios of the engine's test fixtures
  (Incendiario, break bar, Wiegraf).
- **Tolerant loading:** a project with broken files still opens. Every problem
  is listed; a scenario can be played when everything it uses (directly or
  indirectly) is valid, even if unrelated files are broken. Files changed on
  disk by other programs (for example a git checkout) are noticed and reloaded,
  with a warning if an open editor had unsaved local state.

### The workspace

Top bar: project name, **Design / Play** switch, command palette (Ctrl+K: open
any content, run any action), and the Play button of the open scenario.

| Area | Design | Play |
|---|---|---|
| Left | **Library:** a tree by kind with counts, search and filters; new, duplicate, rename, delete | Hidden, or the units of the battle |
| Centre | **Tabs:** content editors and the scenario board | The battle (below) |
| Right | **Properties** of what is selected | Preview and details |
| Bottom | **Problems**, Replays, Batch | **Log** with the time bar, Replays, Batch |

Opening a scenario also shows, in the left panel, its units, the content it
uses and its direction rules and objectives.

### Library

- Every definition of the project, grouped by the eight kinds: elements,
  resources, statuses, passives, skills, zones, unit models, scenarios.
- **Uses / used by** for each definition (from the engine's reference walk).
- **Rename** changes the id and updates every reference in the project;
  replays keep their own copy of the content and are not touched.
- **Delete** shows who uses the definition first and refuses while it is used,
  unless the user removes the uses.
- **Duplicate** creates a copy with a new id.
- **Problems panel:** every error of the project (file, field path, message);
  a click opens the editor on that field.

### Content editors

One editor per kind, all built on the same pieces:

- **Header:** name, id, description, "used by", and the one-line summary
  sentence ("Deals 100 fire damage to enemies in a radius of 1 within 4 cells.
  Costs 2 AP.").
- **Centre:** the lists of the definition (effects, reactions, modifiers,
  costs, objectives, direction rules…) as sentences, reorderable by dragging,
  with add, duplicate and delete.
- **Right:** the full form of the selection: every field, with the help text
  from the schema, choices limited to what exists (statuses, skills,
  resources… from the project), the errors from the engine next to each field,
  and a JSON view of the same part that can also be edited.
- **Structured widgets:**
  - a condition builder: groups (all / any / not) and rows (quantity,
    comparison, value; has status; unit state; relation; hit filter);
  - a trigger picker: event, role, then only the filters that event supports;
  - recipients: `to`, sides, alive;
  - area and reach with a small grid preview;
  - numbers with their unit shown (percent, turns, cells).
- **Validation on every change**, by the engine's real loader (not only the
  schema), so cross-file problems appear as soon as they exist.
- **Saving:** automatic, shortly after each change. Undo and redo per editor,
  kept in the browser for the session (a reload starts a new history; the file
  on disk is always the latest state, and git is the long-term history). A
  file with errors is still saved and appears in Problems.
- **Library operations are not part of the editor history.** Rename first
  lists the files it will change and asks to confirm; renaming back is just
  another rename. Delete moves the file to a `.trash/` folder in the project,
  from which a Trash view restores it.

### Scenario editor

- **Board** (when the scenario has a grid): size, elevation painted with a
  brush and shown as tint plus number, obstacles, board zones (with duration),
  units placed by dragging, facing set by a handle, team chosen per unit.
- **Without a grid:** a switch removes the board; units are shown as two rows
  of cards, one per team.
- **Units:** a scenario unit starts from a unit model; the form shows which
  values are inherited and which are overridden (statistics, skills, passives,
  resources, starting HP, readiness, boss). The **reserve** is a list of units
  that can enter later.
- **Variables, objectives** (result, text, condition, active), **turn limit**.
- **Direction:** the battle's own reactions, edited like any reaction list;
  dialogue lines are edited inside their `dialogue` effects (speaker, text).
- **Uses:** the panel of content the scenario uses, with problems highlighted.

### Battle graphics and presentation

All of it lives in `presentation.json`, which the studio validates with its own
schema and the engine never reads.

- **Unit tokens:** shape (circle, square, diamond, hexagon, triangle), colour
  and an icon or initials, set per unit model and overridable per scenario
  unit; or a sprite image from `assets/`. Defaults are generated so that a new
  project already looks clear.
- **Team:** a ring around the token in the team colour, **solid for the
  player's team, dashed for the opponents**, so the team reads even when a
  token's colour is close to a team colour and for colour-blind users. Team
  colours are a project setting.
- On and around the token: a facing notch, an HP bar, resource pips, status
  badges with charge counts, a ring for a charge in progress; KO units grey.
  The unit whose turn it is has its own highlight.
- **Cells:** elevation as tint and number; obstacles solid; zones as overlays
  with colour, pattern and icon per zone kind.
- **Statuses and elements:** a colour and a short label or icon each, used in
  badges, damage numbers and the log.
- **Icons:** a curated set of game icons (for example from game-icons.net,
  CC BY 3.0, credited in the studio).
- **Animation:** short and skippable, only to make events readable (a step, a
  damage number, a flash on a hit); speed off / normal / fast.

### Play mode

Layout as chosen (B):

```
┌ Design | Play ───────── Seed 7 · Player: Manual ▾ · Opponent: basic ▾ ┐
│ [Maelle●] [Lampmaster +3] [Lune +5] [◌ Fireball +6] … Turn 4/100 │ Preview      │
│                                                                    │ Lampmaster   │
│                         board                                      │  −48 (24% dodge, 10% crit)
│                                                                    │ Lune −31     │
│  [M Move] [1 Fireball · 2 AP] [2 Guard] [3 Overload] [E End turn]  │ Details …    │
├────────────────────────────────────────────────────────────────────┴──────────────┤
│ ⏮ ◀ ▶ ⏭ ×2 │ time bar ▮▮▮▮▮▮▮▮| │ Log                                            │
└───────────────────────────────────────────────────────────────────────────────────┘
```

- **Turn strip:** the coming turns from the engine's forecast, charges
  included; the current unit highlighted.
- **Commands:** the legal commands of the acting unit as a bar with
  shortcuts. Commands that cannot be used now are shown disabled, with the
  engine's reason. Choosing a skill shows its reach on the board; hovering a
  cell shows the area, the recipients and, where it matters, front / side /
  back. Moving shows the reachable cells and the path. End turn asks for a
  facing when it matters.
- **Preview** (right panel): the engine's simulation of the chosen command on
  a copy, with neutral dice (no dodge, no critical), the chances of dodge and
  critical next to each hit (taken from the hit events of the simulation, which
  carry them after the engine phase, never recomputed by the studio), and a
  clear "preview" label.
- **Details** (right panel): the selected unit or cell: statistics with their
  breakdown, statuses (duration, charges, source), resources, charges in
  progress, the zone on the cell.
- **Controllers per team:** Manual, or any registered controller. Controls:
  step one command, run to the end, pause, animation speed; seed chosen at the
  start; restart.
- **Time travel:** undo and the time bar go back to any earlier command by
  replaying the commands from the start (exact, because the engine is
  deterministic). Playing a different command from there discards the old
  future, unless it was saved as a replay. The granularity is the command:
  the events inside a command are shown with their values, not as separate
  states.
- **Dialogue:** `dialogue` events appear as a speech panel over the board
  (speaker, text); in manual play they wait for a click, in automatic play
  they advance by themselves.
- **End of battle:** a summary with the result, the reason, the objectives and
  the turns, and the actions save replay, restart, replay with changes.
- **Content snapshot:** a battle keeps the content it started with. When the
  content changes during a battle, a notice offers **replay with changes**.

### Log and inspection

- The log is grouped by turn, then by command; the events caused by a command
  are listed under it, and each reaction is nested under the event it answers,
  with the events its effects produced nested under the reaction. This uses the
  `origin` that the engine phase adds to every event.
- Each line is the engine's narration; a click shows the event's data and
  selects the units involved on the board.
- Filters by unit and by event kind; the log-only events (reaction fired or
  blocked, skipped effects, numeric overflow, failed entry) are hidden by
  default and can be shown.
- Selecting a command in the log moves the board to the state after it.

### Replays

- **Save** the current battle as a replay in `replays/` (the engine's format:
  seed, the content used, the commands with their fingerprints, the outcome).
- **Open** a replay: play it back step by step on its own content.
- **Check**, for one replay or all of them (the regression panel), in two
  columns:
  - *on its own content* (the content copied into the replay): says whether the
    engine still produces the same battle. It catches engine changes, so after
    the engine phase it is normally all green.
  - *on the current content* of the project: says which saved battles a
    content change affects. Each replay is either identical, or diverges at
    command *n*: its events differ, or the new content refuses the command,
    with the reason. A content tweak is expected to turn some of these red;
    that is the information the designer wants.

  Checks run on demand (a button), not after every save.
- **Replay with changes:** run the replay's seed and commands on the current
  content of the project. The studio shows the first command whose events
  differ (or that the new content refuses), the old and new events of that
  command side by side, and from there the user can keep playing on the new
  content.

### Batch simulation

- Settings: scenario, number of battles or a seed range, controller per team.
- Runs on the server without blocking the interface (separate processes),
  with progress and cancel; results stay in memory until the next batch of the
  same scenario, and can be exported as JSON.
- Results:
  - wins, draws and defeats in percent;
  - turns (mean and distribution);
  - damage dealt and taken per unit and per skill;
  - KOs per unit;
  - objectives reached;
  - the list of battles, each openable as a replay.
- Useful only as far as the controllers are: today `basic` is minimal, and the
  panel says so.

### Visual style: Notebook

- Light theme: warm paper background, dark ink text, thin rules, serif headings
  (Source Serif 4), a humanist sans for text (Source Sans 3), monospaced
  numbers (Source Code Pro), one vermilion accent for what is active or
  important. The fonts are bundled, so the studio works offline.
- Dark theme with the same character (charcoal paper, warm ink), chosen by the
  system setting or by hand.
- Dense but airy panels, clear hierarchy, small uppercase labels; no
  gradients, glass, heavy shadows, oversized rounded cards or emoji.
- Accessible: contrast that passes WCAG AA for text, keyboard navigation
  everywhere, team shown by pattern as well as colour.

### Keyboard

Ctrl+K command palette; Ctrl+Z / Ctrl+Shift+Z undo and redo in editors; in
battle the number keys choose skills, M move, E end turn, Space step, Z or
Backspace undo the last command, Esc cancel the current choice. The full list
is in the guide and in a help overlay (`?`).

### Errors

The interface never shows a traceback. Errors from the server come with a
message in words, the content location when there is one, and a way to act
(open the file, retry). Unexpected server errors are logged on the server and
shown as "something went wrong" with the details hidden behind a toggle.

### Deleting the old code

Removed: `src/sim`, `src/content`, `src/web`, `src/cli`, `src/describe.py`,
`scripts/test_battle.py`, `scripts/run-gui.sh`, `content/` (replaced by the
example project), the tests of the old code (`tests/sim`, `tests/content`,
`tests/web`, `tests/test_describe.py`), and the docs that describe them
(`architecture.md`, `arena.md`, `combat-lab.md`, `manual-combat.md`,
`mechanics-roadmap.md`, `skills.md`, `scenarios.md`, `statuses.md`,
`passives.md`, `zones.md`), moved to `docs/archive/` or deleted, with the docs
index updated.

The git-ignored `user/` folder (old-format content of the user) was deleted on
16 December at the user's request; `content/` and `user/` stop being the
engine's default content roots
(`DEFAULT_ROOTS` in `src/engine/content/loading.py`): the studio and the CLI
load a project folder, and the default becomes the example project's content.

### Tests

- Server: pytest, through the HTTP API, for projects, content editing and
  rename, tolerant loading, battles, previews, time travel, replays and batch.
- Frontend: unit tests for the logic that lives in the browser (undo history,
  form state, board geometry), and end-to-end tests in a real browser
  (Playwright) for the main journeys: create a project, edit a skill and see an
  error, build a scenario on the board, play a battle with preview and undo,
  save and check a replay, replay with changes, run a batch.
- The engine's suite stays green throughout.

### Documentation

A user guide in English (`docs/studio/`): getting started, the workspace, each
editor, playing, replays, batch, presentation, shortcuts, and how to register a
controller. The engine docs gain the added queries and the controller
registry.

## Suggested stages

The work is large; the plan may split it into stages, each usable on its own:

1. Foundations: old code removed, example project, server with projects,
   content and tolerant loading, frontend skeleton with the Notebook design
   system, the workspace, library and problems.
2. Editors: the form system, sentences, the eight kinds (scenario board
   excluded), JSON view, undo and autosave, rename and references.
3. Scenario editor and presentation.
4. Play mode: sessions, board, commands, preview, log, time travel,
   controllers, dialogue, gridless view, animation.
5. Replays, regression, replay with changes, batch simulation.
6. Guide, packaging, end-to-end hardening.

## Left to the builder

- The exact API routes and payloads, the internal structure of the Svelte
  application, the state management, the component library choices within the
  Notebook style (no generic UI kit look), and the board renderer (SVG is the
  expected choice).
- The exact token shapes and default colour generation, the icon subset, the
  animation timings.
- The wording of sentences and messages, within the rules above.
- How the server finds the content a scenario uses when unrelated files are
  broken, and how file watching is done.
- How batch statistics are computed from the events.
