# Studio, plan 1 of 6: foundations

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** remove the old code, ship the example project, and build the studio's
foundations: a FastAPI server that opens projects and loads their content
tolerantly, and a Svelte frontend with the Notebook design system, the
workspace, a read-only library, uses / used by and the Problems panel.

**Architecture:** the server (`src/studio/`) is the only place the engine runs;
it holds one open project at a time and answers JSON over HTTP. The frontend
(`studio/`) is a Svelte 5 + TypeScript single-page app built by Vite into
`studio/dist/`, which the server serves. API types are generated from the
server's OpenAPI description. Editing content comes in plan 2; this plan's
library is read-only.

**Tech Stack:** Python 3.14, uv, FastAPI, uvicorn, pydantic 2, pytest; Node
(≥ 22), npm, Svelte 5 (runes), TypeScript (strict), Vite, Vitest, Playwright
(Chromium), svelte-check, ESLint, Prettier, openapi-typescript, openapi-fetch,
Fontsource (Source Serif 4, Source Sans 3, Source Code Pro), Lucide icons.

**Spec:** [2026-12-16-studio-design.md](../specs/2026-12-16-studio-design.md),
stage 1 of its *Suggested stages*. The other five stages get their own plans:
2 editors, 3 scenario editor and presentation, 4 play mode, 5 replays and
batch, 6 guide, packaging and end-to-end hardening.

## Global Constraints

- Branch `studio`, from `dev`. Server code in `src/studio/`, its tests in
  `tests/studio/`; frontend in `studio/` at the repository root.
- Python: imports with the `src.` prefix; checks `uv run ruff check src tests`,
  `uv run ruff format src tests`, `uvx pyright src`, `uv run pytest` (one pytest
  process at a time). Docstrings Google style, never a diary of decisions.
- Frontend: TypeScript strict; npm with `package-lock.json` committed;
  `studio/dist/`, `studio/node_modules/` and Playwright outputs git-ignored.
  Checks: `npm --prefix studio run check` (svelte-check, ESLint, Prettier),
  `npm --prefix studio test` (Vitest), `npm --prefix studio run e2e`
  (Playwright).
- The engine's logic is not touched; the studio never re-implements a rule.
  Additions to the engine are only around it (loading, queries).
- Interface text and new docs in English.
- No hard-coded host, port, paths or localhost assumptions (a Docker image will
  come later): host, port and projects directory are options.
- The interface never shows a traceback. API errors have one JSON shape:
  `{"error": {"message": str, "path": str | null, "field": str | null,
  "details": str | null}}`; `details` (the exception text) only for unexpected
  errors, shown behind a toggle.
- Notebook style: colours from the Notebook block of
  [style.html](../specs/2026-12-16-studio-mockups/style.html) (lines 20–75:
  paper `#f6f2ea`, surface `#fbf8f2`, ink `#24211d`, rules `#ddd5c7` /
  `#cfc5b4`, accent `#c2410c`), Source Serif 4 headings, Source Sans 3 text,
  Source Code Pro numbers and ids; a dark variant of the same character; no
  gradients, glass, heavy shadows, oversized rounded cards or emoji; text
  contrast WCAG AA; everything reachable by keyboard.
- Desktop browsers, 1280 px wide and up, usable at 1024 px.
- No backwards compatibility: old code, formats and docs are deleted.
- Commit at the end of each task with the message given and the trailer the
  session's attribution asks for.

## Review Focus

- A project folder that is empty, has no `content/`, or holds unreadable or
  non-JSON files opens, with every problem listed and nothing crashing; test
  in Task 4.
- A path that does not exist or is not a project (no `project.json`) gives a
  clear error in words, not a 500; test in Task 3.
- Files changed on disk while the studio is open (added, edited, deleted, as by
  a git checkout) are reloaded and the library follows; tests in Task 4 and
  Task 7.
- Duplicate ids or a file name that differs from its id: listed as problems,
  the other definitions still usable and scenarios that do not use them still
  playable; test in Task 4.
- The frontend build is missing: the server still starts, the API works and
  `/` says in words how to build; test in Task 2.

---

### Task 1: The example project, and the old code removed

**Files:**
- Create: `examples/sampler/project.json`,
  `examples/sampler/content/<kind>/<id>.json`
- Modify: `src/engine/content/loading.py` (`DEFAULT_ROOTS`, module docstring)
- Delete: `src/sim/`, `src/content/`, `src/web/`, `src/cli/`,
  `src/describe.py`, `scripts/test_battle.py`, `scripts/run-gui.sh`,
  `content/`, `tests/sim/`, `tests/content/`, `tests/web/`,
  `tests/test_describe.py`, `tests/conftest.py` (it only patches `src.sim`)
- Move to `docs/archive/`: `docs/architecture.md`, `arena.md`,
  `combat-lab.md`, `manual-combat.md`, `mechanics-roadmap.md`, `skills.md`,
  `scenarios.md`, `statuses.md`, `passives.md`, `zones.md`
- Modify: `docs/README.md` (index), `README.md` (no old commands),
  `docs/scratchpad/Note.md` (the "no Node toolchain" rule is reversed: Node is
  needed to develop the studio, not to use the engine)
- Test: `tests/engine/test_example_project.py`

**Interfaces:**
- Produces: `DEFAULT_ROOTS = (ROOT / "examples" / "sampler" / "content",)`;
  the folder `examples/sampler/` as the shape of every project:
  `project.json` + `content/<kind>/<id>.json` (presentation, assets and replays
  come in later plans).
- `project.json` (format of this plan):
  `{"format": 1, "name": "Sampler", "seed": 1}`.

The example content:

- the content of `tests/engine/fixtures/content/` copied as it is (scenarios
  `incendiario`, `break_bar`, `wiegraf` and everything they use);
- the old `content/` converted by meaning to format 2 (see
  `docs/engine/content.md` and the fixtures as models): scenario
  `two_vs_two` and the skills, statuses and passives it or the old library
  had. Where an id exists in both, the fixture's definition wins and the old
  one is dropped. Anything the new format cannot express is dropped and listed
  in the report. An element used by damage (`fire`) gets its file in
  `elements/`.

- [ ] **Step 1: Write the failing test**

```python
# tests/engine/test_example_project.py
from src.engine.battle import Battle
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.controller import play_out

SCENARIOS = {"two_vs_two", "incendiario", "break_bar", "wiegraf"}


def test_the_example_project_loads_without_problems():
    catalog = load_catalog(DEFAULT_ROOTS)
    assert set(catalog.scenarios) == SCENARIOS


def test_every_example_scenario_plays_to_an_outcome():
    catalog = load_catalog(DEFAULT_ROOTS)
    for scenario in sorted(SCENARIOS):
        fight = Battle.create(catalog, scenario, seed=1)
        fight.start()
        assert play_out(fight).reason in {"objective", "turn_limit", "no_one_can_act"}
```

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest tests/engine/test_example_project.py -q`
Expected: FAIL (`DEFAULT_ROOTS` still points to `content/`, old format).

- [ ] **Step 3: Create the example project, point `DEFAULT_ROOTS` at it,
delete and move the old files** listed above. `tests/engine/test_cli.py` keeps
working (it patches `DEFAULT_ROOTS`).

- [ ] **Step 4: Run the whole suite**

Run: `uv run pytest -q`, then ruff and pyright.
Expected: PASS; no file imports `src.sim`, `src.content`, `src.web`,
`src.cli` or `src.describe` (`grep -rn "src\.\(sim\|content\|web\|cli\|describe\)\b" src tests` finds only `src.engine.content`).

- [ ] **Step 5: Commit**

```bash
git add -A examples src tests scripts content docs README.md
git commit -m "feat: the example project replaces the old code and content"
```

---

### Task 2: The server: start, errors, frontend serving

**Files:**
- Create: `src/studio/__init__.py`, `src/studio/__main__.py`,
  `src/studio/app.py`, `src/studio/errors.py`, `src/studio/config.py`,
  `src/studio/openapi.py`
- Test: `tests/studio/__init__.py`, `tests/studio/conftest.py`,
  `tests/studio/test_app.py`
- Docs: `README.md` (running the studio)

**Interfaces:**
- Produces:
  - `Settings(host: str = "127.0.0.1", port: int = 8765, projects_dir: Path,
    frontend_dir: Path, open_browser: bool = True)` (frozen dataclass) in
    `config.py`; `projects_dir` defaults to `~/llgambits-projects`,
    `frontend_dir` to `<repo>/studio/dist`.
  - `create_app(settings: Settings) -> FastAPI` in `app.py`.
  - `StudioError(message: str, *, status: int = 400, path: str | None = None,
    field: str | None = None)` in `errors.py`, turned into the error shape of
    the Global Constraints; any other exception becomes status 500 with
    `message` "Something went wrong" and `details` the exception's text, and
    is logged with its traceback on the server.
  - `uv run python -m src.studio [--host H] [--port P] [--projects-dir DIR]
    [--no-browser]`: creates the projects directory if missing, starts
    uvicorn, opens the browser on `http://<host>:<port>/` unless
    `--no-browser`.
  - `GET /api/health` → `{"status": "ok"}`.
  - `uv run python -m src.studio.openapi` prints the OpenAPI JSON (used by
    the frontend's type generation, Task 5).
  - `/` and every non-`/api` path serve `frontend_dir/index.html` and its
    assets (single-page fallback); with no build there, `/` answers 200 with
    a short HTML page: "The studio's interface is not built. Run: npm --prefix
    studio ci && npm --prefix studio run build".

- [ ] **Step 1: Write the failing tests** (FastAPI `TestClient`; a `client`
fixture in `conftest.py` with a `Settings` on `tmp_path`):
`test_health`, `test_a_studio_error_has_the_error_shape`,
`test_an_unexpected_error_hides_the_traceback` (a test-only route that
raises; the body has `message` "Something went wrong", `details` the text, and
no "Traceback"), `test_without_a_build_the_root_says_how_to_build`,
`test_with_a_build_the_root_and_unknown_paths_serve_the_app` (a fake
`index.html` in `tmp_path`), `test_the_arguments_set_host_port_and_projects_dir`
(the argument parser of `__main__`), `test_the_openapi_description_is_printed`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio -q`
Expected: FAIL (`No module named 'src.studio'`).

- [ ] **Step 3: Implement** the modules above.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/studio -q`, then the full checks.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio README.md
git commit -m "feat(studio): the server starts, serves the interface and reports errors in words"
```

---

### Task 3: Projects: open, create, copy the example, recent

**Files:**
- Create: `src/studio/projects.py`, `src/studio/routes/__init__.py`,
  `src/studio/routes/projects.py`
- Modify: `src/studio/app.py`
- Test: `tests/studio/test_projects.py`

**Interfaces:**
- Consumes: `Settings`, `StudioError`, `create_app` (Task 2); the example
  project (Task 1).
- Produces:
  - `ProjectFile` (pydantic): `format: Literal[1]`, `name: str` (1–80
    characters), `seed: int = 1`; read from and written to `project.json`
    (two-space indentation, final newline).
  - `Workspace` (one per app, `app.state.workspace`): the projects directory,
    the recent list (`<projects_dir>/.studio.json`, at most 10 absolute paths,
    most recent first, missing folders dropped when listed) and the one open
    project (`Project | None`, defined in Task 4; this task stores the path
    and the `ProjectFile`).
  - Routes:
    - `GET /api/projects` → `{"projects_dir": str, "projects": [{"name",
      "path"}], "recent": [{"name", "path"}]}`; `projects` are the folders of
      the projects directory that hold a valid `project.json`, by name.
    - `POST /api/projects` `{"name": str}` → creates
      `<projects_dir>/<slug>/` (lowercase, `[a-z0-9-]`, `-2`, `-3` if taken)
      with `project.json` and an empty `content/`, opens it, returns the
      project summary of Task 4.
    - `POST /api/projects/example` `{"name": str}` → copies
      `examples/sampler/` to a new folder as above, with the given name in its
      `project.json`, and opens it.
    - `POST /api/project/open` `{"path": str}` → opens an existing project.
  - Errors in words (`StudioError`, status 404 or 400): `No folder at <path>`,
    `<path> is not a project: it has no project.json`, `project.json is not
    valid: <field>: <message>`.

- [ ] **Step 1: Write the failing tests**:
`test_creating_a_project_makes_its_folder_and_opens_it`,
`test_two_projects_with_the_same_name_get_different_folders` (`my-game`,
`my-game-2`), `test_copying_the_example_keeps_its_content_and_takes_the_new_name`,
`test_opening_a_missing_folder_says_so`, `test_opening_a_folder_without_project_json_says_so`,
`test_an_invalid_project_json_names_the_field`,
`test_recent_projects_are_most_recent_first_and_forget_missing_folders`,
`test_the_list_shows_the_projects_of_the_projects_directory`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_projects.py -q`
Expected: FAIL (404 on the routes).

- [ ] **Step 3: Implement** `projects.py` and the routes.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/studio -q`, then the full checks.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio
git commit -m "feat(studio): open, create and copy projects, with recent projects"
```

---

### Task 4: Tolerant content loading, uses and problems

**Files:**
- Modify: `src/engine/content/loading.py` (`check_documents`)
- Create: `src/studio/project.py`, `src/studio/routes/content.py`
- Modify: `src/studio/projects.py`, `src/studio/app.py`
- Test: `tests/engine/content/test_loading.py`, `tests/studio/test_content.py`
- Docs: `docs/engine/code-map.md` (the `loading.py` row)

**Interfaces:**
- Consumes: `Workspace` and the routes of Task 3.
- Produces:
  - Engine: `check_documents(documents: Sequence[Document]) ->
    tuple[Catalog, tuple[ContentError, ...]]` returns the catalog of the
    documents that pass levels 1 and 2 and every error of all three levels;
    `build_catalog` becomes "`check_documents`, raising `ContentErrors` if
    there is any error". Behaviour of `build_catalog` unchanged.
  - `Project` in `project.py`: `root: Path`, `file: ProjectFile`,
    `revision: int` (starts at 1), and, rebuilt on each load:
    - `problems: list[Problem]`, `Problem(path: str, kind: str | None,
      id: str | None, field: str, message: str)` with `path` relative to the
      project root (`content/skills/fireball.json`) and `kind` / `id` taken
      from the path;
    - `entries: list[Entry]`, one per content file found (valid or not):
      `Entry(kind: str, id: str, path: str, name: str | None,
      problems: int, playable: bool | None, unplayable_reason: str | None)`;
      `id` is the file stem; `name` the `name` field if readable;
      `playable` only for scenarios;
    - `uses(kind, id) -> list[tuple[str, str]]` and
      `used_by(kind, id) -> list[tuple[str, str]]` over content kinds only,
      from the engine's reference walk (`walk_content` / `walk_scenario` +
      `node_refs`), sorted by kind (order of `KINDS`) then id; empty for a
      definition that did not load.
  - Playability: a scenario is playable when `build_catalog` succeeds on the
    documents of the scenario and of the content it references
    (`referenced_content`, applied to the tolerant catalog); otherwise
    `unplayable_reason` is the first error, as `"<path>: <field>: <message>"`.
  - Change detection: a snapshot of `project.json` and every file under
    `content/` (relative path, modification time in ns, size). `Project.refresh()
    -> bool` reloads when the snapshot differs and then increments `revision`.
    Every `/api/project*`, `/api/library`, `/api/content*` and
    `/api/problems` request calls it first. No thread, no file-watching
    library.
  - Routes:
    - `GET /api/project` → `{"name", "path", "revision", "counts": {kind:
      int}, "problems": int}`;
    - `GET /api/project/revision` → `{"revision": int}`;
    - `GET /api/library` → list of `Entry`;
    - `GET /api/content/{kind}/{id}` → `{"kind", "id", "path", "text": str
      (the file as it is), "data": object | null (parsed JSON, null if it does
      not parse), "problems": [Problem], "uses": [{"kind", "id"}],
      "used_by": [{"kind", "id"}]}`; 404 in words for an unknown one;
    - `GET /api/problems` → list of `Problem`, ordered by path then field.
  - With no open project, these routes answer 409 `No project is open`.

- [ ] **Step 1: Write the failing tests**

Engine (`test_loading.py`):
`test_check_documents_returns_what_loads_and_every_error` (one valid skill,
one with an unknown field, one naming an unknown status: the catalog has the
first and the third, the errors name the second and the third).

Studio (`test_content.py`, each on a copy of the example project in
`tmp_path`):
- `test_the_library_lists_every_file_with_its_problems`;
- `test_a_broken_unrelated_file_leaves_a_scenario_playable` (break a status no
  scenario uses: `two_vs_two` stays playable);
- `test_a_broken_file_a_scenario_uses_makes_it_unplayable_with_the_reason`;
- `test_invalid_json_and_a_wrong_file_name_and_a_duplicate_id_are_problems`;
- `test_an_empty_project_and_one_without_content_open_with_no_entries`;
- `test_uses_and_used_by` (a skill of `incendiario`: used by the scenario's
  unit, and the scenario uses it);
- `test_a_file_changed_added_or_deleted_on_disk_bumps_the_revision` (each
  change bumps it by one; an unchanged project keeps it);
- `test_the_content_view_returns_text_data_and_problems`;
- `test_content_routes_without_an_open_project_say_so`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/engine/content/test_loading.py tests/studio/test_content.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** `check_documents`, `Project` and the routes.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, then ruff and pyright.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src tests docs/engine/code-map.md
git commit -m "feat(studio): tolerant loading, uses, problems and changes on disk"
```

---

### Task 5: The frontend project and the Notebook design system

**Files:**
- Create: `studio/` (Vite + Svelte 5 + TypeScript project): `package.json`,
  `package-lock.json`, `vite.config.ts`, `tsconfig.json`,
  `svelte.config.js`, `eslint.config.js`, `.prettierrc`,
  `playwright.config.ts`, `index.html`, `src/main.ts`, `src/App.svelte`,
  `src/lib/styles/tokens.css`, `src/lib/styles/base.css`,
  `src/lib/theme.ts`, `src/lib/api/client.ts`,
  `src/lib/api/openapi.json`, `src/lib/api/schema.d.ts`,
  `src/lib/ui/` (base components)
- Modify: `.gitignore`
- Test: `studio/src/lib/theme.test.ts`, `tests/studio/test_openapi_file.py`

**Interfaces:**
- Consumes: `/api/health`, `python -m src.studio.openapi` (Task 2).
- Produces:
  - npm scripts: `dev` (Vite dev server proxying `/api` to the studio server
    on `STUDIO_API` or `http://127.0.0.1:8765`), `build` (into `dist/`),
    `gen:api` (`uv run python -m src.studio.openapi > src/lib/api/openapi.json`
    then openapi-typescript into `src/lib/api/schema.d.ts`), `check`
    (openapi-typescript from the committed `openapi.json`, svelte-check,
    ESLint, Prettier check), `test` (Vitest), `e2e` (Playwright, which starts
    `uv run python -m src.studio --no-browser --port 8766 --projects-dir
    <temp dir>` against a fresh build).
  - `client.ts`: an `openapi-fetch` client typed by `schema.d.ts`, and
    `ApiError` carrying the error shape; every call site gets either data or an
    `ApiError`.
  - `tokens.css`: CSS custom properties for colours (light and dark, under
    `:root[data-theme="light"|"dark"]`), the three font families, a type
    scale, spacing (4 px grid), radii (2 px and 4 px only), rules (1 px).
  - `theme.ts`: `type ThemeChoice = "system" | "light" | "dark"`;
    `resolveTheme(choice: ThemeChoice, prefersDark: boolean): "light" | "dark"`;
    `loadThemeChoice(storage: Storage): ThemeChoice` (default `system`, key
    `studio.theme`); `saveThemeChoice(storage, choice)`.
  - `src/lib/ui/`: `Button` (primary, secondary, quiet; disabled with a
    `title` reason), `IconButton`, `TextField`, `Select`, `Tabs`, `Panel`
    (header with small uppercase label), `Badge`, `Dialog`, `Notice`
    (inline message), `Kbd`. Focus rings visible; no component library.
  - `tests/studio/test_openapi_file.py`: the committed
    `studio/src/lib/api/openapi.json` equals the app's current description
    (so API drift fails the Python suite).

- [ ] **Step 1: Scaffold** the project (`npm create vite@latest` with the
`svelte-ts` template, then the dev dependencies above), configure the checks,
and write `theme.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { loadThemeChoice, resolveTheme, saveThemeChoice } from "./theme";

describe("theme", () => {
  it("follows the system unless a theme is chosen", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
  });
  it("remembers the choice and defaults to system", () => {
    const storage = new Map<string, string>();
    const fake = {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => void storage.set(k, v),
    } as unknown as Storage;
    expect(loadThemeChoice(fake)).toBe("system");
    saveThemeChoice(fake, "dark");
    expect(loadThemeChoice(fake)).toBe("dark");
  });
});
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL (`./theme` not found).

- [ ] **Step 3: Implement** tokens, base styles, theme, client and the base
components; `App.svelte` shows a placeholder page using them (replaced in
Task 6). Generate `openapi.json` and `schema.d.ts`.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build && uv run pytest tests/studio -q`
Expected: all pass; `studio/dist/index.html` exists and the server serves it.

- [ ] **Step 5: Commit**

```bash
git add studio .gitignore tests/studio
git commit -m "feat(studio): frontend project with the Notebook design system"
```

---

### Task 6: Project picker and the workspace

**Files:**
- Create: `studio/src/lib/state/` (project, layout, tabs), 
  `studio/src/lib/workspace/` (`ProjectPicker.svelte`, `Workspace.svelte`,
  `TopBar.svelte`, `SplitPane.svelte`, `TabBar.svelte`, `BottomPanel.svelte`,
  `CommandPalette.svelte`), `studio/src/lib/palette.ts`,
  `studio/src/lib/layout.ts`
- Modify: `studio/src/App.svelte`
- Test: `studio/src/lib/palette.test.ts`, `studio/src/lib/layout.test.ts`

**Interfaces:**
- Consumes: the client and the UI components (Task 5); the project routes
  (Tasks 3 and 4).
- Produces:
  - **Project picker** (shown when no project is open): recent projects,
    projects of the projects directory, "New project" (name), "Copy the
    example" (name), "Open a folder" (absolute path field); API errors shown
    in words next to the action.
  - **Workspace:** top bar (project name, Design / Play switch with Play
    disabled and the title "Play mode comes in a later version", theme menu,
    a button for the command palette), left panel, centre tabs, right
    Properties panel, bottom panel with the Problems tab; panels resizable by
    dragging and by keyboard (arrow keys on a focused divider), sizes and
    collapsed state remembered.
  - `layout.ts`: `type Layout = {left: number; right: number; bottom: number;
    leftOpen: boolean; rightOpen: boolean; bottomOpen: boolean}`;
    `DEFAULT_LAYOUT` (left 260, right 320, bottom 220, all open);
    `clampLayout(layout: Layout, width: number, height: number): Layout`
    (side panels between 180 and 40% of the width; bottom between 120 and 50%
    of the height; the centre keeps at least 360 px, shrinking right first,
    then left); `loadLayout(storage)` / `saveLayout(storage, layout)` (key
    `studio.layout`, invalid stored values give the default).
  - **Tabs:** open, focus, close (middle click, Ctrl+W), at most one tab per
    definition; tabs are a list of `{kind, id}` kept per project in
    `sessionStorage`.
  - **Command palette** (Ctrl+K or the button): actions ("Switch theme",
    "Close project", "Show problems") and every library entry ("Open skill
    Fireball"); typing filters, arrows choose, Enter runs, Esc closes.
    `palette.ts`: `score(query: string, text: string): number | null` — null
    when the letters of the query do not appear in order (case-insensitive);
    otherwise higher for a match at the start, at word starts and for
    consecutive letters; `rank<T>(query, items: T[], text: (item: T) =>
    string): T[]` keeps the matches, best first, ties in the given order.

- [ ] **Step 1: Write the failing tests**

```ts
// palette.test.ts
import { describe, expect, it } from "vitest";
import { rank, score } from "./palette";

describe("palette", () => {
  it("matches letters in order only", () => {
    expect(score("fb", "Fireball")).not.toBeNull();
    expect(score("bf", "Fireball")).toBeNull();
  });
  it("prefers starts of words and consecutive letters", () => {
    const items = ["Burning mark", "Open skill Fireball", "Fire"];
    expect(rank("fire", items, (s) => s)).toEqual(["Fire", "Open skill Fireball"]);
  });
});
```

`layout.test.ts`: the defaults; clamping a too-wide right panel at 1280 px;
the centre keeping 360 px at 1024 px (right shrinks first); an invalid stored
value giving the default.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the picker, the workspace, tabs and the palette.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): project picker, workspace, tabs and command palette"
```

---

### Task 7: Library, definition view, uses and problems

**Files:**
- Create: `studio/src/lib/library/` (`LibraryTree.svelte`,
  `DefinitionView.svelte`, `UsesPanel.svelte`, `ProblemsPanel.svelte`,
  `ChangeWatcher.svelte`), `studio/src/lib/library.ts`
- Modify: `studio/src/lib/workspace/Workspace.svelte`
- Create: `studio/e2e/foundations.spec.ts`
- Create: `docs/studio/README.md`, `docs/studio/getting-started.md`,
  `docs/studio/workspace.md`
- Modify: `docs/README.md` (link to the guide)
- Test: `studio/src/lib/library.test.ts`, the e2e spec

**Interfaces:**
- Consumes: `GET /api/library`, `/api/content/{kind}/{id}`, `/api/problems`,
  `/api/project/revision` (Task 4); workspace, tabs and palette (Task 6).
- Produces:
  - **Library** (left panel): the eight kinds in the engine's order
    (the order of `KINDS` in `src/engine/catalog.py`: elements, resources,
    statuses, passives, skills, zones, units, scenarios), each with its count; entries by name (id when there is no
    name) with the id in monospace; a problem marker with the count; scenarios
    marked unplayable with the reason as tooltip; a search field and a "With
    problems" filter; keyboard navigation (arrows, Enter opens).
    `library.ts`: `groupLibrary(entries: Entry[], query: string,
    problemsOnly: boolean): {kind: string; label: string; entries: Entry[]}[]`
    — every kind is present even when empty (count 0), entries sorted by
    display name then id, the query matches name or id (case-insensitive
    substring), `problemsOnly` keeps entries with problems.
  - **Definition view** (a tab, read-only in this plan): header with name, id,
    kind and path; the problems of the file, each with its field path; the
    file's text in monospace with line numbers; the line of a field with a
    problem marked when the field can be found in the text (best effort: the
    key of the last path segment). An "Editing comes in the next version"
    note.
  - **Properties panel:** for the selected definition, uses and used by as
    links that open the other definition.
  - **Problems panel** (bottom): path, field, message; a click opens the
    definition at that field; the tab label shows the count.
  - **Change watcher:** every 2 s while the page is visible, ask
    `/api/project/revision`; when it changes, reload the library, the problems
    and the open tabs, close tabs of files that are gone, and show a quiet
    notice "Files changed on disk: reloaded".
  - The guide (`docs/studio/`): starting the studio (build, run, options),
    projects and the example project, the workspace, the library, problems,
    and the keyboard shortcuts of this plan.

- [ ] **Step 1: Write the failing tests**

`library.test.ts`: all eight kinds present with an empty list; sorting by name
then id; a query on id; `problemsOnly`.

`e2e/foundations.spec.ts` (Playwright, on a fresh projects directory):

```ts
test("a designer opens the example and follows a problem", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Copy the example" }).click();
  await page.getByLabel("Name").fill("My sampler");
  await page.getByRole("button", { name: "Copy" }).click();
  await expect(page.getByRole("tree", { name: "Library" })).toContainText("Scenarios4");
  await page.getByRole("treeitem", { name: /Healing Fire/ }).dblclick();
  await expect(page.getByRole("tab", { name: /Healing Fire/ })).toBeVisible();
  // break a file on disk, as another program would
  await breakFile("my-sampler/content/statuses/burn.json");
  await expect(page.getByRole("tab", { name: /Problems 1/ })).toBeVisible({ timeout: 5000 });
  await page.getByRole("tab", { name: /Problems/ }).click();
  await page.getByRole("row", { name: /burn\.json/ }).click();
  await expect(page.getByRole("tab", { name: /burn/i })).toBeVisible();
});
```

(`breakFile` writes invalid JSON into the file under the test's projects
directory; adapt names and roles to the implementation, keeping the journey.)

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test && npm --prefix studio run e2e`
Expected: FAIL.

- [ ] **Step 3: Implement** the library, the definition view, the panels, the
change watcher, and write the guide pages.

- [ ] **Step 4: Verify everything**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`,
`npm --prefix studio test`, `npm --prefix studio run build`,
`npm --prefix studio run e2e`.
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add studio docs
git commit -m "feat(studio): library, definition view, uses and problems"
```
