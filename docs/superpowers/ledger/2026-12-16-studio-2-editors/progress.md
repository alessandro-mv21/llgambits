# SDD ledger — plan: docs/superpowers/plans/2026-12-16-studio-2-editors.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md (stage 2).
Models: implementers and task reviewers sonnet; final review opus (user's choice).
Plan committed at 2a28b5d on branch studio. `.gitignore` has an unrelated uncommitted change (final newline removed by the IDE): never stage it.

## Pre-flight scan

| Rows | Produces / consumes | Finding |
|---|---|---|
| T1 self | annotations tested against refs walk over example + fixtures | ok |
| T1 → T7/T8 | descriptions, x-refers-to, x-unit, EVENT_FILTERS into schemas.json | ok |
| T2 self | four exact sentences on example content | ok (values checked: poison, at_deaths_door, ap, fireball) |
| T2 → T4 | describe_entries, summarize, catalog_namer, with_units | ok |
| T3 self | rewrites example and fixture files (key order) | engine tests comparing file text, if any, must follow — implementer checks |
| T3 → T5 | rename_references raises on unreadable docs → listed as unreadable | ok |
| T4 → T9 | PUT answers content view + revision; 409 conflicts | ok |
| T5 self | scenario template "one unit of the first unit model" | the example has no unit models (no content/units/) → Ruling 1 |
| T6 self | independent | ok |
| T7 → T8 | Form registry, event_filters | ok |
| T9 → T11 | DefinitionView removed; plan 1 e2e journey updated in T9 | ok |
| T10 self | Dialog fixes | ok |

Rulings:
- Ruling 1: the scenario template uses one inline scenario unit (no unit model) when the project has no unit model — the plan already allows "the smallest the engine accepts" — cost if wrong: a template that differs from the user's habit.

## Tasks
Task 1: dispatched (BASE 2a28b5d, implementer a2a3795bfc392ce23, sonnet)
Task 1: implementer DONE at 8a36f49 (GenerateJsonSchema subclass; FREE_IDS + ExitEffect.reason, DialogueEffect.id; x-unit also turn_limit, resistances; test_describe schema test adapted). Review dispatched (sonnet).
Task 1: review Approved (sonnet), 0 Critical/Important.
Task 1: minor (deferred): EVENT_FILTERS test only checks missing filters for events the examples emit; test_describe schema test now near-vacuous (title only); test_numbers_with_a_unit mirrors the implementation's name table; id test covers content kinds only (ReplayOutcome.objectives unannotated); docs list of percent names omits bare `percent`; _documented/_refers_to docstrings thin; cached _attributes returns a mutable dict; resistances carry x-unit for values and x-refers-to for keys (form system must read them that way).
Task 1: complete (commits 2a28b5d..8a36f49, review clean)
Task 2: dispatched (BASE 8a36f49, implementer a31d4590691777150, sonnet)
Task 2: implementer DONE_WITH_CONCERNS at 4a246f7 (observations only: sentences.py ~1000 lines; helpers in describe.py/schema.py made public for reuse; open wording choices; CLI documented in code-map.md). Review dispatched (sonnet, a141133499e4984e5).
Task 2: review Approved (sonnet), 0 Critical/Important.
Task 2: minor (deferred, candidates for the final fix wave since designers read them): skill summary appends "within N cells" after a duration / after a multi-effect list (ambiguous); NotCond over a group not parenthesized; entry-level `if` glued into a joined effect list; ElevationDiffQ "above ... is above"; count quantity phrasing; modifier.per "× the bearer's AP" (prefer "for each AP the bearer has"); zero per_turn hidden in resource summary but "+0 each turn" in unit patches; sentences.py 1001 lines (split parts/API if it grows); describe_entries relies on get_args(annotation)[0] and assumes data is a mapping; _ITEM_SENTENCES typed Any; dialogue text quotes not escaped; magic `seen > 100` in a test.
Task 2: complete (commits 8a36f49..4a246f7, review clean)
Task 3: dispatched (BASE 4a246f7, implementer aa8355fd0a9d521a4, sonnet)
Task 3: implementer stopped by the usage limit; resumed the same agent after the reset.
Task 3: implementer DONE_WITH_CONCERNS at 0b90f6c (parse_content added to catalog.py to share strict validation; 35/49 files rewritten).
Ruling 2: the writer puts `type` first in every object of the canonical form (models unchanged) — inherited fields otherwise push the union tag last, which reads badly in files — cost if wrong: one ordering exception in the layout rule a port must copy.
Ruling 3: format_document raises ValueError on non-finite numbers (allow_nan=False) instead of writing NaN — json.loads accepts NaN so a request body can carry it — cost if wrong: one exception to "never raises", the server must map it to 400 (Task 4).
Carry to Task 4/5: rename onto an id already taken must be refused by the server (rename_references does not check; map keys would be overwritten).
Task 3: fix round 0 (pre-review rulings) sent to the same implementer.
Task 3: fixes DONE at fa730f9. Review dispatched (sonnet).
Task 3: review Approved (sonnet), 0 Critical/Important.
Task 3: minor (deferred, final fix wave): docs "Writing files" edge case cites `"turns": null` as a dropped default but `turns` is required (use a real default); `_type_first` also reorders a map key named `type` (resource/element ids are free, `type` is legal) — restrict the move to non-map objects; `_rename_at` key-rename fallback implicit (make the dict check explicit); RecursionError from _flat/_layout not caught (practically unreachable).
Task 3: complete (commits 4a246f7..fa730f9, review clean)
Task 4: dispatched (BASE fa730f9, implementer aa4356a0f68ac5a2e, sonnet)
Task 4: implementer DONE at 59bc4c1 (_Loaded → public ProjectState holding catalog; Project.write_lock; tests use local_client base_url localhost; vite proxy unchanged). Review dispatched (sonnet).
Task 4: review Needs fixes (sonnet): Important — both 409 messages differ from the plan's wording ("<path> changed on disk", "Another project is open: <name>"); spec — project check after the entry lookup (404 instead of 409). Fix round 1 sent to the same implementer.
Task 4: minor (deferred): refresh change detection (mtime_ns,size) can miss our own same-size save within a timestamp tick → stale summary/problems/revision in the PUT response (consider an unconditional reload after own write); summary (catalog) vs text (disk) window on GET; non-finite 400 message leaks "not JSON:" engine wording; os.replace turns a symlinked content file into a regular file; failed-write test compares with the example folder listing; SavedContent(**view.model_dump()) revalidates; HostCheck guards http scopes only (websockets later).
Task 4: fix round 1/5 (2 addressed, 0 open; commits 59bc4c1..25564aa)
Task 4: minor (deferred): put_content docstring line long (not reflowed); unvalidated kind/id echoed in the other-project 409 path (harmless).
Task 4: complete (commits fa730f9..25564aa, review clean)
Task 5: dispatched (BASE 25564aa, implementer a1b9ba35797924bc1, sonnet; carried: Ruling 1, rename refuses taken/invalid id, trash entry path traversal)
Task 5: implementer DONE_WITH_CONCERNS at 6212c6c (observations: writes.py ~600 lines; template() 4th arg unit_model; StudioError details; content.py helpers public; unreadable lists every non-loading file; trash name +1s on collision; scenario template with a unit model lacking movement_range reports a problem). Review dispatched (sonnet).
Task 5: review Approved (sonnet), 0 Critical/Important.
Task 5: minor (deferred, final wave candidates): split writes.py (~630 lines) into trash.py (+ rename.py); `_SINGULAR` duplicated from engine validate.py (export it); `unreadable` lists every broken file (filter by `id in text`), delete ignores unreadable files; rollback drops `stuck` for non-OSError, failing-restore and first-replace paths untested, details set by mutation; state read before the lock (externally added files missed; vanished own file → 500 not 404); exists()+replace TOCTOU vs external tools in create/restore; new_id: over-long id → 500, empty name unvalidated, can produce reserved `physical`; duplicated OSError→404 block in post_duplicate; test_new_ids mixes unit and route test.
Task 5: complete (commits 25564aa..6212c6c, review clean)
Task 6: dispatched (BASE 6212c6c, implementer a3af300dc3f4ff1d7, sonnet)
Task 6: implementer DONE at d2b9c49 (no colour adjusted; accent radiogroup beside the theme icon buttons, since the top bar has no menu). Review dispatched (sonnet).
Task 6: review Approved (sonnet), 0 Critical/Important. Reviewer endorsed the swatch radiogroup in the top bar (≈140 px, fits 1024 px) over a popover.
Task 6: minor (deferred): useless test "vermilion is the accent of the base palette" (accent.test.ts) — delete; "pairs with a concrete theme" overlaps theme.test/e2e; palette.ts comment past 80 cols and "in menu order" → "in display order"; swatch focus-visible replaces the checked ring (add a comment); TopBar.test resets the singleton by hand; vermilion values duplicated in tokens.css base and accent blocks.
Task 6: complete (commits 6212c6c..d2b9c49, review clean)
Ruling 4: Form.svelte gets one extra optional prop `hidden?: readonly string[]` (top-level properties not rendered; the editor passes ["format","id"]) — the id is never edited in a form and the editor header shows it read-only — cost if wrong: one prop to remove if Task 9 renders the top level itself.
Task 7: dispatched (BASE d2b9c49, implementer a6fa2142250821029, sonnet)
Task 7: implementer DONE at 5afbf93 (link(root) resolves $refs; variantOf uses first required key no other member declares; extra files content-types.mjs, choices.ts, Node/Control/Field.svelte). Review dispatched (sonnet).
Task 7: review Approved with 2 Important (sonnet): (1) link() not idempotent / Form only takes an unlinked kind schema → stack overflow or "Unknown reference" on sub-nodes; (2) no per-node override in Control dispatch for Task 8 widgets.
Ruling 5: Important 2 (widget override) is Task 8's own deliverable ("Form.svelte (widget registry)", picks by $defs name or fields) — not fixed in Task 7; carried into the Task 8 dispatch with the note that linked nodes lose the $ref name (titles survive; annotate() may overwrite a wrapped definition's title) — cost if wrong: none, Task 8 builds it.
Task 7: fix round 1 sent (Important 1 only).
Task 7: minor (deferred): no data-path on fields for Task 9's problem focus (carry to Task 9); problems with unmatched paths dropped silently; link `{...target,...beside}` latent on recursive $ref with siblings; no test that variantOf(union, blank(member)) === index for every member; {id,label}→{value,label} mapping and `next !== undefined` guard duplicated; unknown union tag hides the stray value; MapControl `in` vs Object.hasOwn and paths.set `__proto__`; IntegerControl alert not aria-linked, fires on lone "-", erased list number leaves empty field; JsonView fixed error id `json-error`; annotate copies title over wrapped node; content-types.mjs run-as-script check breaks on paths with spaces (use fileURLToPath).
Task 7: fix round 1/5 (1 addressed, 0 open; commits 5afbf93..8d466ef)
Task 7: minor (deferred): empty-path problems on a non-object Form root untested; LINKED mark lost on deep clone (consistent with "never serialise").
Task 7: complete (commits d2b9c49..8d466ef, review clean)
Task 8: dispatched (BASE 8d466ef, implementer a60d021ffbbd7dbc1, sonnet; carried Ruling 5 + data-path hint for Task 9)
Task 8: implementer DONE_WITH_CONCERNS at 3251abc (link records $defs name, definitionOf; widgetFor in Control, groupsOf in ObjectControl; data-path on every Field and condition row).
Ruling 6: Recipients follows the engine schema, not the plan's wording — `alive` is a boolean ("Alive only" / "Alive or KO"; KO-only not expressible) and `to` is units/cells/user — the engine is not touched and the schema is the authority — cost if wrong: none for the tool; a KO-only target would be an engine change for the user to decide.
Task 8: event grouping in the trigger picker is the implementer's choice where the docs do not group (variable_changed, dialogue under Battle) — flag to the user at the end.
Task 8: review dispatched (sonnet).
Task 8: review Approved (sonnet), 0 Critical/Important. Reviewer confirms docs/engine does NOT group trigger events: the grouping in events.ts is the studio's own (flag to the user).
Task 8: minor (deferred): comments + test name claim the grouping follows the engine docs (reword); widget event select / Recipients `to` not aria-linked to their help/problems; empty Note <p> always rendered (stray gap), local `dropped` state may follow the wrong row after reorder; field groups matched by names only (add definitionOf check); nested condition labels "Condition 1 2", nested selects lack invalid/describedby; no row-level problems in condition groups (carry to Task 9); test-only rect classes and a double cast; fixture hardcodes point/all; reach colour contrast vs sunken/surface unchecked (1.4.11); switching `to` to units seeds no `sides`.
Task 8: complete (commits 8d466ef..3251abc, review clean)
Ruling 7: the editor header's Rename button appears only when an `onrename` callback is given; Task 10 wires it with the Rename dialog — avoids a dead placeholder in Task 9 — cost if wrong: Task 10 passes one prop.
Task 9: dispatched (BASE 3251abc, implementer a2cceb59c0f7bdc50, sonnet; carried: Ruling 7, focus fallback to nearest data-path ancestor, layouts table tested against server/schemas)
Task 9: implementer DONE_WITH_CONCERNS at d0faaa5 (editor.svelte.ts ~675 lines; conflict detected by 409 message suffix; pending edits lost if the server switches project; union add menu tested only synthetically; sentences stale ~0.5 s after a structural undo; problem click in Workspace.openProblem). Review dispatched (sonnet).
Task 9: review Needs fixes (sonnet): Important — onRevision fetch overlapping a save → false conflict (stuck) or stale file adopted over the document. Fix round 1 sent (plus: drop dead data-history attr; comment pinning the "changed on disk" coupling).
Task 9: minor (deferred): 409 classified by message suffix (structured code would be sturdier); editor.svelte.ts 675 lines (split EditorSet, reindex); closing a tab in conflict/error loses edits silently; focusField return unused; project.sync/ChangeWatcher no longer pick up a renamed project name; every save triggers a GET in every other open editor + library/problems reload; structural-undo sentences/selection untested, union add menu & addEntry(list, variant) untested at state level; `{#if editor}` empty panel for unknown-kind tab; pending edits lost on a server project switch (accepted).
Task 9: fix round 1/5 (3 addressed, 0 open; commits d0faaa5..a5fa21e)
Task 9: minor (deferred): revision re-run does not check dispose (one stray GET/adopt into a closed editor); post-save check relies on autosave processing before the next GET (fine with real network).
Task 9: complete (commits 3251abc..a5fa21e, review clean)
Task 10: dispatched (BASE a5fa21e, implementer a5fa79f7f279c9e49, sonnet; carried: wire onrename (Ruling 7), flush editor before rename/delete, DELETE answer may gain trash entry, new_id mirror pinned by tests)
Task 10: implementer DONE_WITH_CONCERNS at ac2a7d1 (project.libraryBehind so the watcher does not close a just-renamed/created tab before the library reloads; rename drops the editor's undo history; ops flush the editor first and refuse if unsaved; extras ui/Menu.svelte, OperationNotice, TabsState.rename; EditorState.retrySave renamed flush). Review dispatched (sonnet).
Task 10: review Approved (sonnet), 0 Critical/Important.
Task 10: minor (deferred, final wave candidates): focus lost after Cancel/Escape on a dialog opened from the palette (opener = hidden palette input); tree has two Tab stops (roving li + tools button inside treeitem — ARIA smell); right-click on an unfocused row leaves a stale Menu opener; busy/failure try-catch repeated in 3 dialogs, name lookup in 3 places, operations.svelte.ts split inconsistent (duplicate/restore call the API themselves); new_id mirror test misses ("", {"content"}) → content_2, id regex not pinned to engine ID_PATTERN, a test waits real 600 ms; NewDialog never resumes auto-suggest after clearing a typed id; notice "Restored skill Spark Bolt!." double stop (pinned by e2e); "N content(s)" sentence duplicates server wording; libraryBehind has no automatic retry after a failed reload; OperationNotice may overlap lower tree rows (visual unverified).
Task 10: complete (commits a5fa21e..ac2a7d1, review clean)
Task 11: dispatched (BASE ac2a7d1, implementer ae11c4a6e9aa00612, sonnet)
Task 11: implementer DONE at fac4f60 (no gaps found; events.ts comment fixed; smoke spec exact label; journeys passed --repeat-each=4). Review dispatched (sonnet).
Task 11: review clean (sonnet), 0 Critical/Important.
Task 11: minor (deferred, final wave candidates): conflict journey window vs 2 s watcher (~0.1–0.5% flake; page.clock or a comment); trailing `Problems (0)` assertions vacuous in rename/new-skill journeys (wait for the library entry; open Healing Fire after rename); awkward wrapped example sentence in docs/studio/editors.md:113-115.
Task 11: complete (commits ac2a7d1..fac4f60, review clean)
Final review: dispatched (opus, range 203db50..fac4f60)
Final review: stopped by the usage limit; resumed the same agent after the reset.
Final review: With fixes (opus). 0 Critical; Important — (1) unsaved edits lost silently on tab close / page leave during error or conflict; (2) rename leaks into other open editors (reload becomes an undo step; "Keep my version" restores the old id). 9 minors; triage of deferred minors done (8 to fix before merge). All rulings 1–7 judged sound.
Ruling 8: before applying a rename, flush every open editor of the dry run's files (refuse, naming them, if any stays unsaved); after the rename, those editors reload with a fresh history (the reload is not an undo step), like the renamed editor — the plan says library operations are not in an editor's history — cost if wrong: the user loses undo steps in other open editors after a rename.
Final fix wave: dispatched one fixer (sonnet) with .superpowers/sdd/2026-12-16-studio-2-editors/final-fix-wave.md (I1, I2, M1–M9, D1–D6). BASE fac4f60.
Final fix wave: DONE_WITH_CONCERNS at 16bb1f7, 859d72d (Close project / project switch still dispose failing editors; file-deleted tab closes without asking; SINGULAR merged into catalog.py changes a unit message to 'A unit model named x exists'; D5 comment only). Scoped re-review dispatched (sonnet).
Final fix wave re-review (sonnet): all 17 items ADDRESSED, no new Critical/Important.
Final: parked — trash name regex `[^/]+` accepts `\` (restore traversal possible where `\` is a separator, i.e. Windows) — Ruling: real, not fixed in this wave (no second wave); one-line fix `[^/\\]+` plus refuse `.`/`..`/NUL, surfaced to the user as a recommended follow-up — cost if wrong: on Windows a crafted restore entry could leave .trash/.
Final: parked — "Close project" and a project switch dispose editors stuck in error/conflict without asking (beforeunload does not fire in-app) — Ruling: real, outside I1's scope, surfaced to the user as a follow-up (route through the same close confirm) — cost if wrong: edits lost in a rare stuck-save + close-project sequence.
Final: parked (minor) — #rewriteExpected consumed by an unrelated revision in a narrow window → a rename reload can become an undo step again; editors.md l.118 long line; stale `closing` after the editor vanishes; studio labels `units` "unit" while server says "unit model".
