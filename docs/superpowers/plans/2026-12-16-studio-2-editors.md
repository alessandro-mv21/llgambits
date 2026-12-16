# Studio, plan 2 of 6: editors

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** every field of every content kind can be edited in the studio with a
form built around readable sentences, saved automatically, undone, renamed,
duplicated, deleted and restored, with the engine's errors next to the field
they are about; plus a choice of accent colour.

**Architecture:** the engine gains four things around its logic: field
descriptions and annotations in its JSON schemas, readable sentences for
content, a stable writer for content files and a reference rewriter. The
server gains write routes (save, new, duplicate, rename, delete, trash) that
carry the project they target and the version of the file they replace, behind
a Host check. The frontend gains a schema-driven form system with structured
widgets, one editor shell for the eight kinds (the scenario board comes in
plan 3), undo/redo and autosave in the browser.

**Tech Stack:** as plan 1 (Python 3.14, uv, FastAPI, pydantic 2, pytest;
Svelte 5, TypeScript strict, Vite, Vitest, Playwright), plus
`json-schema-to-typescript` for the content types.

**Spec:** [2026-12-16-studio-design.md](../specs/2026-12-16-studio-design.md),
stage 2 of *Suggested stages* (Editors), with *Engine additions around the
logic* (descriptions, sentences, writing back), *Library* (rename, delete,
duplicate) and *Content editors*. Plan 1:
[2026-12-16-studio-1-foundations.md](2026-12-16-studio-1-foundations.md) and
its ledger
[../ledger/2026-12-16-studio-1-foundations/progress.md](../ledger/2026-12-16-studio-1-foundations/progress.md)
(the recommendations of its final review are taken up here).

## Global Constraints

- Branch `studio`, from `dev`. Server code in `src/studio/`, tests in
  `tests/studio/`; engine additions in `src/engine/content/` with tests in
  `tests/engine/`; frontend in `studio/`.
- The engine's combat and turn logic is not touched. Engine additions are
  descriptions, annotations, sentences, writing and reference rewriting; none
  decides a rule. The studio never re-implements a rule: validity, sentences
  and references come from the server.
- Python: imports with the `src.` prefix; Google-style docstrings, never a
  diary of decisions; checks `uv run ruff check src tests`,
  `uv run ruff format src tests`, `uvx pyright src`, `uv run pytest -q` (one
  pytest process at a time).
- Frontend: TypeScript strict; checks `npm --prefix studio run check`,
  `npm --prefix studio test`, `npm --prefix studio run build`,
  `npm --prefix studio run e2e`. API and content types are generated, never
  hand-written; generated files are committed and their freshness is tested.
- Every write request carries `project` (the absolute path of the project it
  targets, as `GET /api/project` gives it); a write for another project answers
  409 "Another project is open: <name>". A write that replaces a file carries
  `base_hash` (the hash the client last read); a different file on disk answers
  409 "<path> changed on disk" unless `force` is true. Every write response
  carries the new `revision`, and the client takes it as known, so its own
  saves are never announced as changes on disk.
- Content files are always written by the engine's writer (Task 3): valid
  content in canonical form, invalid content as given; a file with errors is
  still saved and listed in Problems.
- The `id` of a definition is never edited in a form: it changes only through
  Rename, which renames the file and updates the references.
- Undo and redo live in the browser, per editor, for the session; library
  operations (new, duplicate, rename, delete, restore) are not in an editor's
  history.
- Interface text and new docs in English. Notebook style through the tokens;
  no gradients, glass, heavy shadows, oversized rounded cards or emoji; radii
  2/4 px; text contrast WCAG AA in every theme and accent; everything reachable
  by keyboard; desktop 1280 px and up, usable at 1024 px.
- The interface never shows a traceback; errors in words, with the location
  and a way to act.
- Commit at the end of each task with the message given and the trailer the
  session's attribution asks for.

## Review Focus

- A file changed on disk while its editor is open (git checkout, another
  program): the studio never overwrites it silently; it reloads when nothing
  local is pending, and otherwise shows a conflict with "Load the file" and
  "Keep my version"; tests in Task 4 and Task 9.
- An edit the engine refuses (a negative distance, an unknown status, a
  half-filled entry): saved as typed, the error next to the field and in
  Problems, the sentence of that entry shown as incomplete; JSON that does not
  parse in the JSON view is never saved, the parse error shown there; tests in
  Task 4, Task 7 and Task 9.
- Rename when some files that name the id cannot be read: those files are
  listed as not updated before confirming, and a failure while writing leaves
  every file as it was; test in Task 5.
- Leaving right after an edit (closing the tab, reloading the page, closing
  the editor) loses nothing: pending saves are flushed; test in Task 11.
- A browser tab left open on another project, or an old revision, cannot write
  into the open project; tests in Task 4 and Task 5.

---

### Task 1: Schema descriptions and annotations

**Files:**
- Modify: `src/engine/content/schema.py`, docstrings in `src/engine/defs/*.py`
  (Attributes sections only, where a field lacks one),
  `src/engine/defs/reactions.py` (`EVENT_FILTERS`)
- Test: `tests/engine/content/test_schema.py`
- Docs: `docs/engine/content.md` (a section "Schemas for tools"),
  `docs/engine/code-map.md`

**Interfaces:**
- Produces, in every schema `schema_for` returns for a content kind (top level
  and every `$defs` entry):
  - `description` of an object: the first paragraph of the model's docstring;
  - `description` of each property: its entry in the model's `Attributes:`
    section (wrapped lines joined with spaces), looked up through the base
    classes, by Python name (`if_` documents `if`);
  - `x-refers-to` on a property whose value is an id (or a list of ids, or the
    keys of a map) that names something: one of the content kinds of `KINDS`,
    `who` (a unit by id or `bearer`/`other`/`cause`/`subject`), `unit` (a unit
    of the scenario by id), `variables`, `objectives` (of the scenario) or
    `stats` (a statistic name, `resistance.<element>` included);
  - `x-unit` on a number that has one: `percent`, `turns` or `cells`.
- `EVENT_FILTERS: Mapping[str, frozenset[str]]` in `src/engine/defs/reactions.py`:
  for each event of `TRIGGER_EVENTS`, the optional fields of `TriggerDef`
  (`role`, `cause`, `subject`, `target`, `skill`, `status`, `resource`,
  `reason`, `outcome`) that can match it, from the data its events carry and
  the existing rules (`role` not for `hit_dealt` and `hit_taken`, `target` only
  for `skill_used`, `outcome` only for `hit_concluded`). Documentation only:
  the validators keep their own checks.
- `FREE_IDS`: the id properties that name nothing (the definition's own `id`,
  a scenario unit's `id`, a variable's name, an objective's `id`, a status
  `group`, a trigger `reason`), as `(model name, property)` pairs, kept next to
  the annotations.

- [ ] **Step 1: Write the failing tests**

```python
def test_every_property_of_every_content_schema_has_a_description(): ...
    # walks top level and $defs of schema_for(kind) for kind in KINDS;
    # asserts each object and each property has a non-empty description

def test_a_property_description_is_its_attributes_entry():
    damage = schema_for("skills")["$defs"]["DamageEffect"]
    assert damage["description"] == (
        "Damages a unit. In a skill it is a hit, anywhere else indirect damage."
    )
    assert damage["properties"]["power"]["description"] == (
        "Percentage of the attack of the source."
    )
    assert "Attributes:" not in json.dumps(schema_for("skills"))

def test_every_id_property_refers_to_something_or_is_free(): ...
    # each string property with the id pattern (or array of them, or map keyed
    # by them) has x-refers-to, or is in FREE_IDS

def test_the_annotations_agree_with_the_reference_walk(): ...
    # for every Ref that refs.walk_content / walk_scenario + node_refs find in
    # the example project and the engine fixtures, the property at Ref.field
    # carries x-refers-to == Ref.kind ("stats" for a resistance.<element>)

def test_numbers_with_a_unit():
    skills = schema_for("skills")
    assert skills["properties"]["max_distance"]["x-unit"] == "cells"
    assert skills["$defs"]["DamageEffect"]["properties"]["power"]["x-unit"] == "percent"
    # plus: every property named *percent, power, chance, *_chance → percent;
    # radius, max_distance, vertical, vertical_range, movement_range, jump → cells;
    # turns → turns

def test_event_filters_cover_what_events_carry(): ...
    # plays every example scenario with play_out; for each event of a kind in
    # TRIGGER_EVENTS, every filter whose data key (skill, status, resource,
    # reason; target for skill_used; outcome for hit_concluded) is present is
    # in EVENT_FILTERS[kind]; hit_dealt/hit_taken checked through the damage
    # events that come from a hit
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/engine/content/test_schema.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the descriptions and annotations in `schema_for`
(one place, for instance a `GenerateJsonSchema` subclass or a post-pass over
the models), the missing Attributes entries, `EVENT_FILTERS`, `FREE_IDS`, and
the docs section.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, ruff, pyright.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): descriptions and annotations in the content schemas"
```

---

### Task 2: Content sentences

**Files:**
- Create: `src/engine/content/sentences.py`
- Modify: `src/engine/cli.py` (a `describe` command)
- Test: `tests/engine/content/test_sentences.py`, `tests/engine/test_cli.py`
- Docs: `docs/engine/content.md` (section "Sentences"), `docs/engine/commands.md`
  or the CLI doc that lists commands, `docs/engine/code-map.md`

**Interfaces:**
- `Namer = Callable[[str, str], str]`: kind and id → display name.
  `catalog_namer(catalog: Catalog) -> Namer` (the `name` of the content, else
  the id). For `who`, the reserved words give "the bearer", "the other",
  "the cause", "the subject"; a unit id gives the id, unless the caller wraps
  the namer with the names of a scenario's units
  (`with_units(name: Namer, scenario: ScenarioDef) -> Namer`).
- `describe_effect_entry(entry: SkillEffectEntry | ReactionEffectEntry, name: Namer) -> str`
- `describe_reaction(reaction: ReactionDef, name: Namer) -> str`
- `describe_condition(condition: Condition, name: Namer) -> str` (a clause,
  used inside the others)
- `describe_modifier(modifier: ModifierDef, name: Namer) -> str`
- `describe_cost(cost: Cost, name: Namer) -> str`
- `describe_objective(objective: ObjectiveDef, name: Namer) -> str`
- `describe_unit(unit: ScenarioUnit, name: Namer) -> str` (scenario units and
  reserve)
- `summarize(definition: ContentDef, name: Namer) -> str`: one or two
  sentences for any of the eight kinds.
- `ENTRY_LISTS: Mapping[str, tuple[str, ...]]`: for each kind, the top-level
  list fields described entry by entry (skills: `effects`, `costs`; statuses
  and passives: `modifiers`, `reactions`; zones: `reactions`; scenarios:
  `units`, `reserve`, `objectives`, `direction`; the others: none).
- `describe_entries(kind: str, data: Mapping[str, object], name: Namer) -> dict[str, str | None]`:
  for every entry of the lists of `ENTRY_LISTS[kind]` in raw data, keyed by its
  path (`effects[0]`), the sentence when that entry alone validates (with the
  item's own adapter), else None; never raises on bad data (a non-list field or
  a non-object entry gives None entries or none).
- CLI: `uv run python -m src.engine.cli describe <kind> <id>` prints the
  summary, then each entry's sentence, for the default content roots.

Wording rules (the rest is the builder's): present tense, one sentence per
entry ending with a period, names instead of ids, numbers with their unit,
the conditions as "while …" / "if …" clauses, no field names.

- [ ] **Step 1: Write the failing tests** (on the example project's catalog,
`load_catalog(DEFAULT_ROOTS)`, with `catalog_namer`):

```python
def test_a_reaction_reads_as_a_sentence():
    poison = catalog.statuses["poison"]
    assert describe_reaction(poison.reactions[0], name) == (
        "When its turn starts, the bearer loses 5% of its maximum HP."
    )

def test_a_modifier_with_a_condition():
    door = catalog.passives["at_deaths_door"]
    assert describe_modifier(door.modifiers[0], name) == (
        "Outgoing damage ×150% while the bearer's HP is below 10%."
    )

def test_a_resource_summary():
    assert summarize(catalog.resources["ap"], name) == (
        "Up to 10, starts at 3, +1 each turn. Every unit has it."
    )

def test_a_skill_summary_names_the_element_and_the_reach():
    assert summarize(catalog.skills["fireball"], name) == (
        "Deals Fire damage at 250% of attack to an enemy within 10 cells."
    )

def test_every_example_definition_and_entry_has_a_sentence(): ...
    # summarize and describe_entries for every content of the example project
    # and of the engine fixtures: non-empty strings ending with ".", no None,
    # no raw ids of contents that have a name

def test_an_entry_that_does_not_validate_has_no_sentence():
    data = {"effects": [{"effect": {"type": "damage"}}, {"sides": ["enemy"],
            "effect": {"type": "heal", "amount": 5}}]}
    entries = describe_entries("skills", data, name)
    assert entries["effects[0]"] is None
    assert entries["effects[1]"].endswith(".")
    assert describe_entries("skills", {"effects": 3}, name) == {}

def test_the_cli_describes_a_content(capsys): ...  # describe skills fireball
```

(The exact strings above are the agreed wording; keep them, and write the
others in the same voice.)

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/engine/content/test_sentences.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** `sentences.py` next to the event narration
(`src/engine/describe.py`), sharing its helpers where they fit; add the CLI
command.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, ruff, pyright.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): content reads as sentences"
```

---

### Task 3: Writing content back, and rewriting references

**Files:**
- Create: `src/engine/content/writing.py`
- Modify: `src/engine/content/refs.py` (`rename_references`)
- Modify: every file of `examples/sampler/content/` and
  `tests/engine/fixtures/content/` that is not already in the writer's form
- Test: `tests/engine/content/test_writing.py`, `tests/engine/content/test_refs.py`
- Docs: `docs/engine/content.md` (section "Writing files"), `docs/engine/code-map.md`

**Interfaces:**
- `format_document(kind: str, data: object) -> str`:
  - when `data` validates as `kind`: the model dumped by alias, without the
    fields equal to their default (but always `format`, `id`, `name` and the
    required fields), keys in schema order;
  - otherwise: `data` as given, keys in the order given;
  - both laid out the same way: two-space indentation, an object or array
    written on one line when that line (with its indentation and key) fits in
    88 characters, otherwise one item per line; `ensure_ascii=False`; final
    newline. This is the layout the example files already use; their key
    order changes to the schema's (an entry's `effect` comes first).
- `content_hash(text: str) -> str`: first 16 hex digits of SHA-256 of the
  UTF-8 text (the version a client sends back as `base_hash`).
- `rename_references(kind: str, data: object, renamed_kind: str, old: str, new: str) -> object | None`:
  the document with every reference to `renamed_kind`/`old` replaced by `new`,
  found with the reference walk (`walk_content` / `walk_scenario` +
  `node_refs`, their `Ref.field` paths; `resistance.<old>` in a modifier's
  `stat` for an element), or None when nothing changes. Raises
  `ValueError("cannot read <kind>")` when `data` does not validate (the walk
  needs a valid definition). Only content kinds can be renamed.

- [ ] **Step 1: Write the failing tests**

```python
def test_every_example_and_fixture_file_is_in_the_written_form(): ...
    # for each file: format_document(kind, json.loads(text)) == text

def test_defaults_are_left_out_and_keys_follow_the_schema():
    text = format_document("skills", {"name": "Hit", "id": "hit", "format": 2,
        "free": False, "max_distance": 1,
        "effects": [{"effect": {"type": "damage", "power": 100}, "sides": ["enemy"]}]})
    assert text == (
        '{\n  "format": 2,\n  "id": "hit",\n  "name": "Hit",\n  "max_distance": 1,\n'
        '  "effects": [{"effect": {"type": "damage", "power": 100}, "sides": ["enemy"]}]\n}\n'
    )

def test_invalid_data_is_written_as_given():
    text = format_document("skills", {"id": "x", "max_distance": -1})
    assert json.loads(text) == {"id": "x", "max_distance": -1}
    assert text.endswith("\n")

def test_long_lines_break_one_item_per_line(): ...
def test_writing_then_loading_gives_the_same_definition(): ...  # every example file
def test_content_hash_is_stable(): ...

def test_renaming_a_status_updates_every_reference(): ...
    # on the example: rename statuses/burn → scorch in every document;
    # the documents that named it change exactly at the walk's fields
    # (apply_status, has_status, trigger status, charges quantity...), the
    # others return None
def test_renaming_an_element_updates_resistances(): ...
def test_renaming_in_a_document_that_does_not_validate_raises(): ...
```

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/engine/content/test_writing.py tests/engine/content/test_refs.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the writer, the hash, the rewriter (it edits a copy
of the raw data at the walk's paths, so formatting and unknown keys stay), and
rewrite the example and fixture files with the writer.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, ruff, pyright.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/engine tests/engine examples docs/engine
git commit -m "feat(engine): a stable writer for content files and a reference rewriter"
```

---

### Task 4: Saving content, safely

**Files:**
- Create: `src/studio/hosts.py`, `src/studio/writes.py`
- Modify: `src/studio/__main__.py`, `src/studio/config.py`, `src/studio/app.py`,
  `src/studio/project.py`, `src/studio/routes/content.py`; move
  `current_project` to `src/studio/routes/deps.py`
- Modify: `studio/src/lib/api/openapi.json`, `studio/src/lib/api/schema.d.ts`
  (regenerated)
- Test: `tests/studio/test_hosts.py`, `tests/studio/test_saving.py`
- Docs: `docs/studio/getting-started.md` (`--allow-host`)

**Interfaces:**
- Consumes: `format_document`, `content_hash` (Task 3), `describe_entries`,
  `summarize`, `catalog_namer` (Task 2).
- Produces:
  - Host check: requests whose `Host` (without port) is not allowed answer 400
    in the error shape, "This server does not answer to <host>". Allowed:
    `localhost`, `127.0.0.1`, `::1`, the `--host` value when it is not a
    wildcard (`0.0.0.0`, `::`), and every `--allow-host NAME` (repeatable,
    `Settings.allowed_hosts: tuple[str, ...]`).
  - `Project.state()` returns the current immutable loaded state, and every
    route reads one state per request (closes the plan 1 minor on mixed
    reads).
  - `GET /api/content/{kind}/{id}` gains `hash` (of the file's text),
    `summary: str | null` (when the definition validates) and
    `sentences: dict[str, str | null]` (`describe_entries`).
  - `PUT /api/content/{kind}/{id}` body `{project: str, base_hash: str,
    data: object, force: bool = false}` → writes
    `format_document(kind, data)` to `content/<kind>/<id>.json`, refreshes the
    project, and answers the same body as the GET (with the new `hash`) plus
    `revision`. `data.id` other than `{id}` answers 400 "The id changes only
    through Rename". 409 for another project, and for a `base_hash` that is
    not the file's (unless `force`), with `field` null and `path` the file.
    404 when the file does not exist.
  - Writes are atomic: write to a temporary file in the same folder, then
    replace.

- [ ] **Step 1: Write the failing tests**

`test_hosts.py`: a foreign `Host` gets 400 in the error shape; `localhost:8765`
and `127.0.0.1` pass; `--allow-host studio.lan` lets `studio.lan` in;
`--host 0.0.0.0` alone does not allow an arbitrary host.

`test_saving.py` (on a copy of the example project):
- `test_saving_writes_the_canonical_file_and_returns_the_new_hash_and_revision`;
- `test_a_save_with_errors_is_written_and_reported` (`max_distance: -1` → file
  holds it, the response's problems name `max_distance`, the sentence map keeps
  the other entries);
- `test_a_half_filled_entry_has_no_sentence`;
- `test_a_stale_base_hash_is_a_conflict_unless_forced` (edit the file on disk
  first);
- `test_a_save_for_another_project_is_refused`;
- `test_the_id_cannot_change_through_a_save`;
- `test_saving_a_missing_file_is_404`;
- `test_the_content_view_has_hash_summary_and_sentences`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_hosts.py tests/studio/test_saving.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the host check (a small middleware, so the error
keeps the shape), the save route, `Project.state()`, the atomic write, the
`deps.py` move; regenerate the API files (`npm --prefix studio run gen:api`).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio/src/lib/api docs/studio
git commit -m "feat(studio): save content safely, behind a host check"
```

---

### Task 5: Library operations on the server

**Files:**
- Create: `src/studio/templates.py`, `src/studio/routes/library.py`
- Modify: `src/studio/writes.py`, `src/studio/project.py`, `src/studio/app.py`
- Modify: the generated API files
- Test: `tests/studio/test_library_ops.py`

**Interfaces:**
- Consumes: Task 3 (`rename_references`, `format_document`), Task 4 (write
  checks, atomic write).
- Produces (every body carries `project`; every answer carries `revision`):
  - `template(kind: str, content_id: str, name: str) -> dict[str, object]` in
    `templates.py`: the smallest definition of the kind that loads without
    problems in the example project (a skill: one damage effect on an enemy,
    `max_distance` 1; a unit: base stats; a scenario: one unit of the first
    unit model, or the smallest the engine accepts).
  - `new_id(name: str, taken: Collection[str]) -> str`: the name lowercased to
    `[a-z0-9_]`, `content` when empty, `_2`, `_3`… when taken.
  - `POST /api/content/{kind}` `{project, name, id?}` → creates
    `content/<kind>/<id>.json` from the template; answers the content view.
    409 when the id is taken.
  - `POST /api/content/{kind}/{id}/duplicate` `{project}` → a copy with id
    `new_id(<id> + "_copy")` and name "<name> (copy)"; answers the content
    view of the copy.
  - `POST /api/content/{kind}/{id}/rename` `{project, new_id, apply: bool}` →
    `{files: [{path, kind, id}], unreadable: [{path, kind, id}], revision}`:
    the files whose references change, and the files that name nothing
    readable (they do not load, so their references cannot be followed) —
    with `apply: false` nothing is written. With `apply: true`: renames the
    file and rewrites every listed file, all or nothing (write every new text
    to temporary files first, then replace; on a failure restore the
    originals). 409 when `new_id` is taken or not a valid id (400).
  - `DELETE /api/content/{kind}/{id}` `{project}` → 409 "<name> is used by …"
    with the users in `details` when `used_by` is not empty; otherwise moves the
    file to `.trash/<kind>/<id>--<UTC timestamp>.json`.
  - `GET /api/trash` → `[{entry, kind, id, name, deleted_at}]`, newest first.
  - `POST /api/trash/{entry}/restore` `{project}` → moves it back; 409 when the
    id exists again ("A <kind> named <id> exists: rename it first").
  - `.trash/` is outside `content/`, so the loader and the change snapshot
    ignore it.

- [ ] **Step 1: Write the failing tests** (copy of the example project):
- `test_every_template_loads_without_problems` (each kind, created through the
  route, has no problems of its own);
- `test_new_ids_avoid_taken_ones`;
- `test_duplicate_copies_with_a_new_id_and_name`;
- `test_rename_dry_run_lists_files_and_unreadable_ones_without_writing`
  (break a file that names the status first);
- `test_rename_applies_everywhere_and_keeps_the_project_clean` (rename
  `statuses/burn` → `scorch`: no new problems, `used_by` of `scorch` equals
  the old `used_by` of `burn`);
- `test_a_failed_rename_leaves_every_file_as_it_was` (monkeypatch the replace
  to fail on the second file);
- `test_rename_to_a_taken_or_invalid_id_is_refused`;
- `test_delete_refuses_while_used_and_names_the_users`;
- `test_delete_moves_to_the_trash_and_restore_brings_it_back`;
- `test_restore_refuses_when_the_id_exists_again`;
- `test_library_operations_for_another_project_are_refused`.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest tests/studio/test_library_ops.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** templates, ids, the routes; regenerate the API
files.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q`, ruff, pyright, `npm --prefix studio run check`.
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio/src/lib/api
git commit -m "feat(studio): new, duplicate, rename, delete and trash"
```

---

### Task 6: Accent colours

**Files:**
- Modify: `studio/src/lib/palette.ts`, `studio/src/lib/styles/tokens.css`,
  `studio/src/lib/theme.ts`, `studio/src/lib/state/theme.svelte.ts`,
  `studio/src/main.ts`, `studio/src/lib/workspace/TopBar.svelte`
- Test: `studio/src/lib/theme.test.ts`, `studio/src/lib/accent.test.ts`
- Docs: `docs/studio/workspace.md`

**Interfaces:**
- `type AccentName = "vermilion" | "ochre" | "teal" | "cobalt" | "plum" | "graphite"`;
  `ACCENTS: Record<AccentName, {label: string; light: AccentColours; dark: AccentColours}>`
  in `palette.ts`, where `AccentColours = {accent: string; accentInk: string}`
  (plus any other accent-derived token the palette already has). Starting
  values (adjust lightness only, within the same hue, until the contrast test
  passes):

  | Name | Label | Light | Dark |
  |---|---|---|---|
  | vermilion | Vermilion (default) | `#b53b0b` | `#ec7a45` |
  | ochre | Ochre | `#8a5a00` | `#e0a83a` |
  | teal | Teal | `#0f6b6b` | `#4fb3a9` |
  | cobalt | Cobalt | `#1d4ed8` | `#7ea6f6` |
  | plum | Plum | `#8a2c6b` | `#d688bf` |
  | graphite | Graphite | `#3d3833` | `#d9cfc0` |

- `loadAccent(storage: Storage | null): AccentName` (default `vermilion`, key
  `studio.accent`, unknown values give the default), `saveAccent`,
  `applyAccent(name: AccentName)` sets `data-accent` on the root element;
  `tokens.css` has one block per accent and theme
  (`:root[data-theme="light"][data-accent="teal"]`…), mirrored from
  `palette.ts` like the rest. Applied in `main.ts` before mount, next to the
  theme.
- The theme menu in the top bar gains an "Accent" group: one swatch per accent
  (a radio group with the label as accessible name and as tooltip), the
  current one marked; arrow keys move between swatches.

- [ ] **Step 1: Write the failing tests**: every accent, in both themes, keeps
`accent` on `paper`, `surface` and `sunken` and `accentInk` on `accent` at
4.5:1 or more; `tokens.css` mirrors `ACCENTS`; `loadAccent` defaults and
ignores unknown values; the swatch group sets and saves the accent
(component test).

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the palettes, the tokens, the menu group.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio docs/studio
git commit -m "feat(studio): a choice of accent colours"
```

---

### Task 7: The form system

**Files:**
- Create: `src/studio/schemas.py` (prints the content schemas file),
  `studio/src/lib/content/schemas.json`, `studio/src/lib/content/types.d.ts`,
  `studio/scripts/check-content-types.mjs`,
  `studio/src/lib/forms/` (`schema.ts`, `paths.ts`, `Form.svelte`, one
  component per control in `controls/`, `JsonView.svelte`)
- Modify: `studio/package.json` (`gen:content`, `check`)
- Test: `tests/studio/test_content_schemas_file.py`,
  `studio/src/lib/forms/schema.test.ts`, `studio/src/lib/forms/paths.test.ts`,
  `studio/src/lib/forms/completeness.test.ts`, component tests of the controls

**Interfaces:**
- Consumes: the annotated schemas (Task 1); `EVENT_FILTERS`; the library
  entries (names and ids per kind) from the project store.
- Produces:
  - `uv run python -m src.studio.schemas` prints
    `{"kinds": {kind: schema}, "event_filters": {event: [fields]}}`; the
    committed `schemas.json` equals it (pytest, parsed JSON); `gen:content`
    writes it and generates `types.d.ts` with json-schema-to-typescript; `check`
    fails when `types.d.ts` is stale.
  - `schema.ts`:
    - `resolve(root: JsonSchema, node: JsonSchema): JsonSchema` follows `$ref`;
    - `describe(node): FieldShape` classifies a schema node into one of
      `text`, `integer`, `boolean`, `choice` (enum), `reference`
      (`x-refers-to`), `reference-list`, `tuple` (prefixItems), `map`
      (patternProperties), `object`, `list` (array of objects or unions),
      `union` (oneOf), `nullable` (anyOf with null, wrapping its shape),
      `constant` (const) — and `unsupported` for anything else;
    - `variantOf(union: JsonSchema, value: unknown): number | null`: the
      member a value belongs to — by the member's `const` property (`type`,
      `quantity`), else by its single required key (`all`, `any`, `not`,
      `compare`, `has_status`…);
    - `blank(node): unknown`: the smallest value for a new item (required
      fields at their const or empty value).
  - `paths.ts`: `get(data, path)`, `set(data, path, value)` (immutable,
    structural sharing), `remove`, `move(data, listPath, from, to)`, and
    `parsePath("effects[0].effect.power")` matching the engine's field paths,
    so a problem's `field` finds its control.
  - `Form.svelte` props: `schema` (the node), `value`, `onchange(value)`,
    `problems` (by field path, relative to `value`), `choices` (by
    `x-refers-to` kind: `{id, label}[]`). Every control shows its title, its
    description as help text, its unit after numbers, the engine's errors under
    it, and a clear button when nullable. Reference controls list only what
    exists (`who` adds bearer/other/cause/subject; `stats` adds the base stats
    and `resistance.<element>` for each element; `unit`, `variables` and
    `objectives` come from the scenario being edited, empty elsewhere) and
    keep an unknown value visible, marked as unknown.
  - `JsonView.svelte`: the JSON of the part being edited, editable; the value
    is applied only when it parses, otherwise the parse error is shown in place
    and nothing changes.
  - `completeness.test.ts`: walks every property of every content schema in
    `schemas.json` and asserts `describe` never returns `unsupported` and that
    each shape has its control registered.

- [ ] **Step 1: Write the failing tests**: `schema.test.ts` (resolve, each
shape on real nodes of `schemas.json`, `variantOf` for an effect, a quantity
and a condition, `blank` for `SkillEffectEntry`), `paths.test.ts` (parse,
get/set/move with structural sharing, an engine path from Problems), the
completeness test, the freshness pytest, and component tests: a nullable
number clears to null; a reference select lists the given choices and marks an
unknown value; a union switches variant; the JSON view refuses invalid JSON.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test && uv run pytest tests/studio/test_content_schemas_file.py -q`
Expected: FAIL.

- [ ] **Step 3: Implement** the schema file, the generated types, `schema.ts`,
`paths.ts`, the controls and `Form.svelte`, the JSON view.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && uv run pytest tests/studio -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/studio tests/studio studio
git commit -m "feat(studio): a form for every field of every content kind"
```

---

### Task 8: Structured widgets

**Files:**
- Create: `studio/src/lib/forms/widgets/` (`ConditionBuilder.svelte`,
  `TriggerPicker.svelte`, `Recipients.svelte`, `AreaPreview.svelte`),
  `studio/src/lib/forms/area.ts`
- Modify: `studio/src/lib/forms/Form.svelte` (widget registry)
- Test: `studio/src/lib/forms/area.test.ts`, component tests of each widget

**Interfaces:**
- Consumes: `Form.svelte`, `schema.ts`, `paths.ts` (Task 7); `event_filters`.
- Produces — `Form.svelte` picks a widget by the `$defs` name or the fields of
  the node, before the generic controls:
  - **Condition builder** for any union of conditions: a group row (all / any /
    not) holds nested rows; a leaf row is one of quantity-comparison-value, has
    status, unit state, relation, hit filter; add a row or a group, remove,
    change a row's kind; nesting shown by indentation and a rule.
  - **Trigger picker** for `TriggerDef`: the event first (grouped as in the
    engine docs: turns, skills, hits, HP, statuses, zones, resources, battle),
    then only the fields of `EVENT_FILTERS[event]`; switching event drops the
    fields the new event does not take, and says so in a quiet note.
  - **Recipients** for the `to` / `sides` / `alive` fields of an effect entry:
    `to` as a choice (units, all, none as the schema allows), `sides` as
    toggles (self / ally / enemy), `alive` as alive / KO / any.
  - **Area and reach** for a skill's `max_distance`, `vertical_range` and
    `area`: the numbers plus a small grid preview (SVG, 9×9 cells around the
    user at the centre) of the reach and of the area at one example target.
    `area.ts`: `reachCells(maxDistance: number): Cell[]` and
    `areaCells(shape: "point"|"ball"|"cross"|"all", radius: number, target: Cell): Cell[]`
    — display only. The engine's own cells (`space.distance` for reach,
    `space.ball` and `space.cross` on a 9×9 grid, radius 0–2) are dumped by a
    pytest helper to the committed fixture
    `studio/src/lib/forms/area.fixture.json`; a pytest checks the fixture is
    current and `area.test.ts` checks `area.ts` against it, so the preview
    cannot drift from the engine.

- [ ] **Step 1: Write the failing tests**: `area.test.ts` against the fixture;
the condition builder adds a nested any-group and removes a row; the trigger
picker shows `outcome` only for `hit_concluded` and drops `target` when the
event changes away from `skill_used`; recipients toggles write `sides`.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the widgets and the fixture dump (a small pytest
helper that writes the engine's cells, and a test that the committed fixture
matches).

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && uv run pytest tests/studio -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio tests/studio
git commit -m "feat(studio): condition builder, trigger picker, recipients, area preview"
```

---

### Task 9: The editor

**Files:**
- Create: `studio/src/lib/editor/` (`Editor.svelte`, `EditorHeader.svelte`,
  `EntryList.svelte`, `history.ts`, `autosave.ts`, `editor.svelte.ts`,
  `layouts.ts`)
- Modify: `studio/src/lib/workspace/Workspace.svelte` (the editor replaces
  the read-only definition view; the Properties panel shows the selected
  entry's form), `studio/src/lib/library/ChangeWatcher.svelte` and the project
  store (`project.sync(revision)` used by both the watcher and saves),
  `studio/src/lib/library/ProblemsPanel.svelte` (a click selects the entry and
  focuses the field)
- Delete: `studio/src/lib/library/DefinitionView.svelte` and its test
- Test: `studio/src/lib/editor/history.test.ts`,
  `studio/src/lib/editor/autosave.test.ts`, component tests of the editor

**Interfaces:**
- Consumes: the save route (Task 4), the form system and widgets (Tasks 7–8),
  the sentences in the content view.
- Produces:
  - `history.ts`: `class History<T>` with `push(value: T, group?: string)`,
    `undo(): T | null`, `redo(): T | null`, `canUndo`, `canRedo`; consecutive
    pushes with the same `group` within 1000 ms merge into one step (typing in
    one field); at most 200 steps; a push after undo drops the redo branch.
  - `autosave.ts`: `createAutosave({save, delay = 400})` → `change(value)`,
    `flush(): Promise<void>`, `state: "saved" | "pending" | "saving" | "error"
    | "conflict"`; one save in flight at a time, the latest value wins; flush on
    editor close, on `visibilitychange` to hidden and on `pagehide`
    (`fetch(..., {keepalive: true})`).
  - `layouts.ts`: for each kind, which top-level fields are lists shown in the
    centre as sentences (`ENTRY_LISTS` of Task 2, plus `variables` for
    scenarios and the id lists `skills` / `passives` and the `resources` map of
    unit models, shown as chips), and which are definition fields edited in
    Properties when the header is selected.
  - **Editor** (a tab): header with name, id (read-only, with a Rename
    button), description, used by (links), the summary sentence and the save
    state ("Saved", "Saving…", "Not saved: <why>"); centre: each list with its
    entries as sentences (an incomplete entry reads "Incomplete <entry kind>"
    with a problem marker), add (a menu of the variants for unions), duplicate,
    delete, reorder by dragging and by Alt+Up / Alt+Down; selecting the header
    or an entry fills Properties with its form and a JSON view toggle.
    Ctrl+Z / Ctrl+Shift+Z (and Ctrl+Y) undo and redo inside the editor, text
    fields included (typing is grouped per field).
  - **Conflicts:** when the watcher sees the file changed and nothing is
    pending, the editor reloads it and says so; when a save answers 409 or the
    file changed with local edits pending, a banner offers "Load the file"
    (drops local edits, keeps them in history) and "Keep my version" (saves
    with `force`).
  - **Problems:** a click opens the editor, selects the entry of the problem's
    field and focuses that control (or the header form).

- [ ] **Step 1: Write the failing tests**: `history.test.ts` (grouping within
1000 ms, a new group after the gap, cap, redo dropped after a push);
`autosave.test.ts` with fake timers (debounce, one in flight and the latest
wins, flush, error and conflict states); editor component tests: editing a
field saves once after the delay and shows "Saved"; Ctrl+Z restores the value
and saves it; Alt+Down moves an entry and its sentence; a 409 shows the
conflict banner and "Keep my version" saves with `force`; a problem click
focuses the field.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the editor, history, autosave, layouts, the
conflict flow and `project.sync`; remove the read-only view.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build && npm --prefix studio run e2e`
Expected: PASS (update the plan 1 journey where it relied on the read-only
view).

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): the content editor, with autosave and undo"
```

---

### Task 10: Library operations in the interface

**Files:**
- Create: `studio/src/lib/library/` (`NewDialog.svelte`, `RenameDialog.svelte`,
  `DeleteDialog.svelte`, `TrashPanel.svelte`, `operations.svelte.ts`)
- Modify: `studio/src/lib/ui/Dialog.svelte`,
  `LibraryTree.svelte` (a context menu and keys), `Workspace.svelte`
  (Trash tab in the bottom panel), the command palette actions, the tabs store
  (a renamed definition keeps its tab; a deleted one closes)
- Test: component tests of each dialog and of the tree's keys

**Interfaces:**
- Consumes: the routes of Task 5; tabs, selection and palette of plan 1.
- Produces:
  - Tree: a "New …" button per kind group; on an item a menu (button and
    Shift+F10 / context-menu key) with Open, Duplicate, Rename (F2), Delete
    (Delete key); the palette gains "New <kind>", "Rename …", "Duplicate …",
    "Delete …", "Show trash".
  - **New:** a name field; the id shown as it will be (`new_id` rule, editable,
    checked live against the library); opens the new definition's editor.
  - **Rename:** the new id field; on "Check" the dry run lists the files that
    will change and, separately, the unreadable ones ("These files name
    nothing the studio can read, so they keep the old id"); "Rename" applies.
  - **Delete:** when used, lists the users as links and offers no delete
    button; otherwise confirms and moves to the trash, with "Undo" in the
    notice that restores it.
  - **Trash** (bottom panel tab): entries with kind, name, when; Restore.
  - `ui/Dialog.svelte`, which these dialogs are the first real users of, gets
    the fixes deferred in plan 1: initial focus on the first field (or an
    `autofocus` prop) instead of Close, children not rendered while closed, a
    press that starts inside and ends on the backdrop does not close it, the
    backdrop colour from a token.

- [ ] **Step 1: Write the failing tests**: the rename dialog shows both lists
from a mocked dry run and applies; delete of a used definition shows its users
and no delete button; F2 on a tree item opens rename; a renamed definition's
tab follows the new id; restore from the trash panel calls the route.

- [ ] **Step 2: Run them to verify they fail**

Run: `npm --prefix studio test`
Expected: FAIL.

- [ ] **Step 3: Implement** the dialogs, menu, keys, palette actions and trash
panel.

- [ ] **Step 4: Verify**

Run: `npm --prefix studio run check && npm --prefix studio test && npm --prefix studio run build`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add studio
git commit -m "feat(studio): new, duplicate, rename, delete and trash in the library"
```

---

### Task 11: The editing journey and the guide

**Files:**
- Create: `studio/e2e/editing.spec.ts`, `docs/studio/editors.md`
- Modify: `docs/studio/README.md`, `docs/studio/workspace.md` (shortcuts:
  Ctrl+Z, Ctrl+Shift+Z, Ctrl+Y, Alt+Up/Down, F2, Delete, Shift+F10),
  `docs/README.md`
- Test: the e2e spec

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Write the failing journeys** (fresh projects directory, copy of
the example):

```ts
test("a designer edits a skill, sees the error, undoes it", async ({ page }) => {
  // open Fireball; set max distance to -1 → the error appears under the field
  // and in Problems; the file on disk holds -1; Ctrl+Z → 10 again, the problem
  // disappears, the file holds 10
});
test("an edit survives an immediate reload", async ({ page }) => {
  // change Fireball's name, reload at once → the new name is there
});
test("rename a status and its users follow", async ({ page }) => {
  // rename Burn to scorch from the tree (F2): the dialog lists the users;
  // after renaming, the users' sentences still name it and Problems is empty
});
test("a new skill from the library", async ({ page }) => {
  // New skill "Spark" → its editor opens, the summary sentence reads, no problems
});
test("a change on disk while editing is not overwritten", async ({ page }) => {
  // open Fireball; write the file on disk; then edit in the studio → the
  // conflict banner appears; Load the file shows the disk version
});
```

- [ ] **Step 2: Run them to verify they fail where the behaviour is missing**

Run: `npm --prefix studio run e2e`
Expected: any failure points at a real gap; fix it in the owning code.

- [ ] **Step 3: Write the guide page** `docs/studio/editors.md`: the editor
(header, sentences, Properties, JSON view), the widgets, saving and undo,
conflicts, the library operations and the trash, the accent colours; update
the shortcuts table.

- [ ] **Step 4: Verify everything**

Run: `uv run pytest -q`, ruff, format, pyright, `npm --prefix studio run check`,
`npm --prefix studio test`, `npm --prefix studio run build`,
`npm --prefix studio run e2e`.
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add studio docs
git commit -m "test(studio): the editing journeys, and the editors guide"
```
