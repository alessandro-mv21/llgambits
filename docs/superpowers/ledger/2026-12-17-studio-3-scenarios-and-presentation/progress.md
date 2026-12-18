# SDD ledger — plan: docs/superpowers/plans/2026-12-17-studio-3-scenarios-and-presentation.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md (stage 3). Branch studio, BASE b0237d9. Models: implementers and task reviewers sonnet, final review opus.

## Pre-flight
| Rows | Produces / consumes | Found |
|---|---|---|
| T2 → T3 | explain_unit, Source, UnitExplanation | ok |
| T3 → T9, T10, T12 | fighter model + Close quarters as instances; UnitView | ok |
| T4 → T7, T11 | PresentationFile types in schemas.json/types.d.ts; GET/PUT /api/presentation | ok |
| T4 ↔ T5 | both touch project.py snapshot | sequential, ok |
| T5 → T7, T11 | team_colours, assets routes; T5 test reads --paper from tokens.css, T7 adds board surfaces | ok |
| T4 ↔ T6 | TokenLook.icon is a name of the icon set; the server cannot know the names | → Ruling 1 |
| T7 → T8 → T9 | Token, looks → Board props/callbacks → scenario tools | ok |
| T9 | editor.svelte.ts gains edit(next, group?) | ok |
| T10 → T11 | "Edit look" link opens the Presentation tab, built in T11 | → Ruling 2 |
| T1, T2, T3, T5, T6, T7, T8, T11, T12 self | tests vs code vs files | ok |

Rulings:
- Ruling 1: an icon name not in icons.json is treated by the client as no icon (falls back to initials) and shown as "unknown icon" in the Presentation tab; the server only checks it is a string — the icon set is a frontend asset — cost if wrong: a typo in a hand-edited file is not a server Problem.
- Ruling 2: in T10 the "Edit look" link renders only when an `oneditlook` callback is given; T11 wires it (same pattern as plan 2's Ruling 7) — cost if wrong: one prop passed in T11.

## Tasks
Task 1: dispatched (BASE b0237d9, implementer a0e64dd69d7b54d64, sonnet)
Task 1: implementer DONE_WITH_CONCERNS at 8c097a7 (added a palette action "Open another project" as the switch path; ChangeWatcher entering another project server-side still leaves without asking — writes would 409 anyway).
Ruling 3: remove the "Open another project" action — switching is close → picker, already guarded; the extra action duplicates it — cost if wrong: one palette action to re-add.
Task 1: Ruling 3 applied at 2d4d4ad. Review dispatched (sonnet).
Task 1: review Approved (sonnet), 0 Critical/Important.
Task 1: minor (deferred): CloseProjectDialog near-copy of CloseTabDialog (share one component); project dialog gives no reason per editor; no test for Escape/backdrop = keep nor several stuck editors; NUL trash test creates no file (unit-test _parse_trash_name instead); leaveProject has no re-entry guard; uneven comment wrap Workspace.svelte:574.
Task 1: complete (commits b0237d9..2d4d4ad, review clean)
Task 2: dispatched (BASE 2d4d4ad, implementer a5d3e4276ec76e8f5, sonnet)
Task 2: implementer DONE at 47c5590 (readiness/boss 'scenario' only when non-default; sources empty when unresolved; resource fields nobody replaces → default; merge_unit wraps explain_unit). Review dispatched (sonnet).
Task 2: review — spec met; 1 Important: a model with empty skills/passives reads "model" instead of "default" (units.py:326-328; UnitDef lists default to []).
Task 2: minor (deferred): model stats use model_fields_set, so a model writing jump: 2 explicitly reads "model" until the writer drops the default, then "default".
Task 2: minor (deferred): test_merge_and_explain_agree_on_every_example_unit is partly tautological (merge_unit wraps explain_unit); only the key-set check is useful.
Task 2: minor (deferred): untested — scenario patch over a model-patched resource field (rage.max 8 → 9), scenario patch on an all_units resource.
Task 2: minor (deferred): test_a_resource_every_unit_has and ..._for_its_three_fields overlap.
Task 2: minor (deferred): `unit.name or None` in _pick call is obscure; content.md resource wording could say why it differs from every_unit.
Task 2: fix round 1/5 (1 addressed, 0 open — empty model skills/passives read "default"; commits 47c5590..a92882b)
Task 2: minor (deferred): no test for a scenario unit writing [] over a model with skills (reads "scenario", empties the list).
Task 2: complete (commits 2d4d4ad..a92882b, review clean)
Task 3: dispatched (sonnet), BASE a92882b
Task 3: implementer agent a4069fe1736ebc889
Task 3: implementer DONE at 3a32ca7; review dispatched (sonnet)
Task 3: minor (deferred): test_close_quarters_resolves_as_before also pins example shape ({"fighter"}, "Fighter"); could be split.
Task 3: minor (deferred): non-object entry gives id/name "" — client must treat "" as no id.
Task 3: minor (deferred): _lenient in routes/scenarios.py is a second lenient-read helper beside the engine's.
Task 3: minor (deferred): edit_scenario's `change` param unannotated in tests/studio/test_scenario_units.py.
Task 3: complete (commits a92882b..3a32ca7, review clean)
Task 4: dispatched (sonnet), BASE 3a32ca7
Task 4: implementer agent acb83bd413fd1b74d
Task 4: implementer DONE_WITH_CONCERNS at 8cee6eb (nullable ContentFile kind/id + contentRefs; no raw text in state; format_json split from format_document; read_json_file moved to files.py). Review dispatched (sonnet).
Ruling 4: ProjectState keeps presentation + presentation_hash, not the raw text the brief lists — nothing reads the text; Task 11's autosave/conflict banner needs only hash, data, revision (GET returns them) — cost if wrong: add one field later.
Task 4: minor (deferred): rename result encodes presentation.json as a ContentFile with nullable kind/id (also makes `unreadable` nullable); cleaner as a separate RenameResult field (e.g. other_files) — final review should weigh fixing before merge.
Task 4: minor (deferred): save_presentation duplicates write_atomically's stage+replace to allow creation; shared helper with create_content possible.
Task 4: minor (deferred): untested — rename onto a key already in presentation (orphan look silently replaced, dry run silent); presentation write failing leaves content alone; invalid-JSON presentation silently not moved on rename (dry run silent).
Task 4: minor (deferred): rename rewrites a valid hand-edited presentation.json in canonical form.
Task 4: minor (deferred): RenameDialog "These files refer to it" wording is off for presentation.json.
Task 4: complete (commits 3a32ca7..8cee6eb, review clean)
Task 5: dispatched (sonnet), BASE 8cee6eb
Task 5: implementer agent a2727caad01858d8e
Task 5: implementer DONE at 20b84ad (settings read via new GET /api/project/settings, ProjectSummary unchanged; defaults #2f7fd0/#d4552f). Review dispatched (sonnet).
Task 5: review — Approved; spec met. Minors 1, 2, 4 promoted by ruling.
Ruling 5: ProjectSummary carries seed + team_colours; GET /api/project/settings removed; PUT answers the summary; request requires both team colours (defaults only for new projects / a project.json missing the key); put_asset's refresh/state move off the event loop — the declared reason (fixture churn) is against the no-backwards-compatibility rule, Tasks 7 and 11 build on this shape, and an async handler doing a project reload blocks the server — cost if wrong: one more fix round.
Task 5: minor (deferred): test_a_name_outside_the_rule_is_refused accepts 400 or 404; no test for a.png%0A (fullmatch verified by hand).
Task 5: minor (deferred): stat/read after asset_path check can 500 on a concurrent delete.
Task 5: minor (deferred): report says strict_content_type=True is set; it is FastAPI's default, no code sets it.
Task 5: fix round 1/5 (3 addressed, 0 open — summary carries seed/team_colours, both colours required, asset save in threadpool; commits 20b84ad..6e02725)
Task 5: minor (deferred): put_settings docstring in routes/projects.py badly wrapped (one over-long line + "open one." fragment).
Task 5: complete (commits 8cee6eb..6e02725, review clean)
Task 6: dispatched (sonnet), BASE 6e02725
Task 6: implementer agent a8ab2b236ebf8281d
Task 6: implementer DONE_WITH_CONCERNS at bbb736c (76 icons, pinned 82d9488; icons.json ~130 KB pushes main chunk past Vite's 500 kB warning). Review dispatched (sonnet).
Task 6: review — Approved; spec met (⚠️ pinned commit/paths not verifiable offline). 
Ruling 6: promote Task 6 minors 1, 2, 4 to a short fix round — the Vite chunk warning would print on every build (raise chunkSizeWarningLimit with a reason: local tool, Icon is needed synchronously everywhere); fetch-icons must refuse path attributes other than d/fill and an svg root transform (fail-don't-skip rule); a test title claims a focus check it doesn't make — cost if wrong: one small round.
Task 6: minor (deferred): background check is an exact string match only (pinned commit makes it safe).
Task 6: minor (deferred): CreditsDialog test checks count by substring and only made[0].
Task 6: minor (deferred): credits show repo slugs (carl-olsen, sbed...) not display names — align with Task 12 docs.
Task 6: minor (deferred): PATH_DATA duplicated in fetch-icons.mjs and icons.test.ts.
Task 6: fix round 1/5 (2 addressed, 1 open — path-attribute refusal bypassable by 'attr =', no-space attrs, '>' in quoted value, root style; commits bbb736c..7998d44)
Task 6: fix round 2/5 (1 addressed, 0 open — strict fail-closed SVG shape in icon-svg.mjs, ~50 probes fail closed; commits 7998d44..0ffd554)
Task 6: minor (deferred): fill value accepted as any string (discarded); PATH_DATA allows NBSP/newlines kept raw in icons.json.
Task 6: complete (commits 6e02725..0ffd554, review clean)
Task 7: dispatched (sonnet), BASE 0ffd554
Task 7: implementer agent a4871b20de674df06
Task 7: implementer DONE_WITH_CONCERNS at ba340f0 (boards #e8dfca/#0f0d0a; zoneFor(id,file) without name; tokenFor gains images; zone patterns deferred to Task 8 SVG defs; icon-only Badge unnamed; Workspace tests hit real fetch). Review dispatched (sonnet).
Ruling 7: inkOn picks the better of light/dark ink; 4.5:1 is guaranteed only for TOKEN_COLOURS (no two inks reach 4.5:1 on every colour) — editors (Task 11) may warn on a user colour below 4.5:1 — cost if wrong: unreadable initials on a few user colours.
Task 7: review — Needs fixes: 1 Important (icon-only Badge has no accessible name).
Ruling 8: zone patterns are SVG <pattern> defs drawn by the board (Task 8); Task 7 resolves only the pattern name — patterns are drawing, not palette colours — cost if wrong: Task 8 adds them to tokens.css instead.
Ruling 9: promote Task 7 minors into the fix round: stub /api/presentation and /api/assets in Workspace tests and forget() the store in beforeEach (unstubbed fetch can hit a dev server and passes for the wrong reason); sprite image sized to the token body (now zoomed ~1.5x); colour hash folds high bits before % 8 (Godot will copy it) — cost if wrong: one round.
Task 7: minor (deferred): palette.ts doc says accent.test.ts checks 4.5:1 (it's look.test.ts).
Task 7: minor (deferred): opponent default #d4552f only 3.08:1 on light board; user team colours not checked against boards.
Task 7: minor (deferred): failed presentation load not retried until next revision.
Task 7: minor (deferred): default badge label cut by UTF-16 units can split a surrogate pair.
Task 7: fix round 1/5 (4 addressed, 0 open — badge name, Workspace stubs, sprite box, hash folding; commits ba340f0..0640852)
Task 7: minor (deferred): sprite-box test leaves diamond and hexagon unchecked.
Task 7: complete (commits 0ffd554..0640852, review clean)
Task 8: dispatched (sonnet), BASE 0640852
Task 8: implementer agent a265985f98effcd00
Task 8: implementer DONE_WITH_CONCERNS at 1d157d7 (no stroke callback — Task 9 needs one; no onkey hook, keys bubble; token hides elevation number/zone icon; no real-browser look). Review dispatched (sonnet).
Ruling 10: the Board reports paint strokes (pointer down on a cell, cells entered while pressed, up) — Task 9's "a stroke is one undo group" needs it and the board owns pointer handling; added to Task 8's fix round, not to Task 9 — cost if wrong: Task 9 reshapes the callback.
Task 8: review — Needs fixes: I1 cursor stranded off-board after resize; I2 Shift+arrow moves the cursor before the parent can turn a unit; I3 a small drag within the start cell eats the click.
Ruling 11: promote Task 8 minors M1 (ondragend), M2 (buttons===0 / pointerId / Escape cancel a drag), M3 (elevation number visible under a token), M6 (duplicate highlight cells) into the fix round with the Ruling 10 stroke callbacks — Task 9 builds on all of them — cost if wrong: a bigger round.
Task 8: minor (deferred): M4 zone strip/icon sizes go negative with many zones on a small cell.
Task 8: minor (deferred): M5 token on an off-board cell drawn outside the grid; only the top token of a shared cell is grabbable.
Task 8: minor (deferred): M7 fractional centring offset; M8 sizing needs a definite parent height, first frame at 0x0, scrollbar shift; M9 no scrollIntoView for the cursor, highlights not in cell names; M10 aria-label "Board" hard-coded.
Task 8: fix round 1/5 (3 Important + R10 + 4 minors addressed, 0 open; commits 1d157d7..a0240f2)
Task 8: minor (deferred): unmount mid-gesture fires no ondragend/onstrokeend; Shift+Enter/Space also ignored; no steep/negative-diagonal Bresenham test.
Task 8: complete (commits 0640852..a0240f2, review clean)
Task 9: dispatched (sonnet), BASE a0240f2
Task 9: implementer agent a006e74e1ce2c14f5
Ruling 12: Task 9 interaction details decided at dispatch — Obstacle/Zone strokes: first cell decides add/remove, the rest follow; Shift+arrow sets facing to that direction; handle click rotates clockwise; Enter picks up / Enter drops / Escape cancels; units outside a shrunk board stay positioned and show in the tray as "outside the board" — cost if wrong: small UI changes after the user tries it.
Task 9: implementer hit the usage limit mid-task (uncommitted work inspected, clean); resumed with SendMessage
Task 9: implementer DONE_WITH_CONCERNS at 5f3afc6 (facing handle in a bar, not on the token; reserve not in tray; move/turn/team edits merge within 1 s; drops on occupied cells allowed). Review dispatched (sonnet).
Task 9: review — Needs fixes: 1 Important (per-mount stroke counter: after a tab switch two strokes share a group id and merge into one undo step).
Ruling 13: the facing handle is drawn at the selected unit on the board (Board gains an optional handle + callback); the bar button stays as the keyboard/screen-reader path — the approved spec (line 292) and the brief both say "a handle" — cost if wrong: a small redundant control.
Ruling 14: promote Task 9 minors 1 (each move/turn/team change its own undo step, no repeat on T), 2 (Enter while carrying onto an occupied cell; held Enter), 3 (carrying keyed by a path), 4 (Escape in fields, lost key-up), 5 (malformed board data), 7 (label mismatch), 8 (reserve hint), 10 (missing tests) — all user-visible in the main editing flow — cost if wrong: a bigger round.
Task 9: reserve units reachable through the reserve list, not in the tray — accepted (the engine forbids them a position).
Task 9: minor (deferred): edit.ts imports isDoc from editor.svelte (pure module pulls the editor in).
Task 9: minor (deferred): scene.svelte.ts shows the fetched name/model until the refetch after a save.
Task 9: fix round 1/5 (1 Important + R13 + 8 minors addressed, 0 open; commits 5f3afc6..b0ff98b)
Task 9: minor (deferred): carry tests don't cover removal of the carried unit nor a drop on its own cell.
Task 9: complete (commits a0240f2..b0ff98b, review clean)
Task 10: dispatched (sonnet), BASE b0ff98b
Task 10: implementer (a40dc3b89669ee817) DONE at aa31480. Review dispatched (sonnet).
Task 10: review — Needs fixes: I1 outline says "No units / It uses nothing" while loading, failed or unreadable; I2 a click in the outline (or the board) doesn't bring the unit to Properties when a library item is selected.
Ruling 15: promote Task 10 minors 1 (first load skipped when revision is undefined), 2 (units view moves into EditorState beside uses/sentences, replacing the WeakMap feed mutated inside a $derived), 3 (placeholder wording) — simpler lifetime while the context is warm — cost if wrong: some churn.
Task 10: minor (deferred): no hint when the model's file fails to load and "Use the model's" disappears; keyboard focus lost when the button goes away after the refetch.
Task 10: minor (deferred): five labelled regions inside the outline nav; labelOf relies on the first underscore only; model refetched per revision (same as UsesPanel).
Task 10: fix round 1/5 (5 addressed, 0 open; commits aa31480..4e3da53)
Task 10: minor (deferred): two Workspace effects set the selection on a tab change; could be one (or select() could set the selection store itself).
Task 10: complete (commits b0ff98b..4e3da53, review clean)
Ruling 16: the Presentation tab's unsaved edits take part in every loss guard of plan 2 (tab close, project close/switch, beforeunload) and a rename flushes it first, then it reloads — the spec's "every edit is saved and can be undone" covers this file too, the brief doesn't say it — cost if wrong: none, only work.
Task 11: dispatched (sonnet), BASE 4e3da53
Task 11: implementer (a417188f66e6c185f) DONE_WITH_CONCERNS at 7a47eca (SavedDocument extracted from EditorState; no RED run, 3 mutation checks; units of all scenarios refetched on every revision; 1024 px layout unchecked). Review dispatched (sonnet).
Task 11: review — Needs fixes: I1 the first autosave of a presentation.json with problems (or not JSON) drops what the browser couldn't read, no undo; I2 keyboard focus lost after a pick, "Use the default" and Remove, no Escape in the pickers. SavedDocument extraction compared with the old EditorState: no behaviour change.
Ruling 17: while presentation.json has problems the tab is read-only until the designer confirms "Edit anyway" (text says what is dropped); no autosave before that — never lose what somebody wrote by hand — cost if wrong: one extra click on a broken file.
Ruling 18: promote Task 11 minors 3 (team colour race, draft after a failed save), 4 (a presentation.json problem opens the tab), 5 (focus request), 8 partly (settings button name, image name edge cases, Enter on an invalid hex) and the missing tests of 7 — cost if wrong: a bigger round.
Task 11: minor (deferred): units of every scenario refetched on every revision, also after the presentation's own save.
Task 11: minor (deferred): "Unknown image" can flash after an upload; IconPicker has no roving tabindex; ProjectSettings snapshots the summary when it opens.
Task 11: fix round 1/5 (2 Important + 5 minors addressed, 0 open; commits 7a47eca..7615e31)
Task 11: complete (commits 4e3da53..7615e31, review clean)
Ruling 19: Task 12 also takes screenshots of the new screens (light and dark) and fixes what looks broken — no earlier task was looked at in a real browser — cost if wrong: none.
Task 12: dispatched (sonnet), BASE 7615e31
Task 12: implementer (a1f6b484d12684aa2) DONE_WITH_CONCERNS at 20448c2 (6 journeys, guides, 32 screenshots; fixed the sources table wrapping and text selection in the library). Review dispatched (sonnet).
Ruling 20: from the controller's look at the screenshots — (a) the default initials of a scenario unit come from its own name when it has one, two letters for a one-word name, and a token shows its label on hover (units sharing a model all read "F"); (b) the tab bar stays in view while the centre scrolls; (c) the Problems panel starts lower, so the board fits at 1280x800 — all in Task 12's fix round — cost if wrong: small visual changes.
Task 12: review — Needs fixes: 3 Important (guide: default objectives are "a team's bosses, or all its units" and a reserve requires written objectives; "elevation 0 is not written" is false unless the whole board is flat; the 1024 px screenshots predate the UnitSources fix). Minors 1-3, 6-8 of the guide/e2e joined to the round; library ids stay copyable (narrower fix than user-select: none).
Task 12: minor (deferred): hard-coded icon counts in presentation.md; a few lines over 80 columns.
Task 12: fix round 1/5 (all addressed except one new docs defect: the Reserve example's Guard has no model and doesn't load on a grid; commits 20448c2..7ceaea2)
Ruling 21: the Reserve example fix (and the workspace.md wording, the library test name) goes into the final-review fix wave instead of a second Task 12 round — a one-line docs change, the final wave touches docs anyway — cost if wrong: none, it is reviewed there.
Task 12: complete (commits 7615e31..7ceaea2, 1 carried to the final wave)
Final review: dispatched (opus) over e8ebdb7..7ceaea2
Final review: interrupted by the usage limit during pass 3; resumed with SendMessage on 18 Dec
Final review (opus): With fixes — Important: Ruling 21 items not done; presentation store stale after closing and reopening the same project; a scenario unit can't override a model's sprite/icon (design question). No data loss found on write paths. No ruling contested.
Ruling 22: final fix wave (final-fixes.md) = Important 1-2, Minors 1-2 and 4-9, deferred Task 4/5/6/7 items; "Replace" offered on the image 409 rather than dropping the parameter (a designer expects to update a sprite); presentation store's dead state dropped and a failed load retried — cost if wrong: small UI changes.
Ruling 23: the token-centre override (Important 3) is left as is and put to the user as a design question — it changes how looks merge, a design rule — cost if wrong: one more small change after the user answers.
Ruling 24: the settings save without a base check stays deferred — rare (a hand edit of project.json while the dialog is open) — cost if wrong: such an edit is overwritten.
Final fix wave: dispatched (sonnet), BASE 7ceaea2
Final fix wave: DONE at 7e8b6ca (presentation/unreadable_presentation booleans on RenameResult; ?v=<n> image URLs; Replace offer keyed on the 409 message). Scoped re-review dispatched (sonnet).
Final fix wave: re-review — all 13 items ADDRESSED; residual minors only.
Final: parked — editors.md new sentence not rewrapped — Ruling: cosmetic, fix with the next docs touch.
Final: parked — ImagePicker keeps "Replace <name>" visible after picking another image — Ruling: harmless (the button sends the refused file), fix when the picker is next touched.
Final: parked — the Replace offer keys on the 409 message text — Ruling: the error shape has no code and path does not tell the two 409s apart; a false offer only fails again with the same message.
Final: complete (commits b0237d9..7e8b6ca); checks run by the controller on 18 Dec: pytest 2167, ruff/format/pyright clean, svelte-check 0, vitest 906, build ok (main chunk 581 kB under the 600 kB limit), e2e 17.
