# SDD ledger — plan: docs/superpowers/plans/2026-12-16-studio-1-foundations.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md (stage 1).
Models: implementers and task reviewers sonnet; final review opus (user's choice).
Plan committed at b096c17.

## Pre-flight scan

| Rows | Produces / consumes | Finding |
|---|---|---|
| T1 self | test uses DEFAULT_ROOTS, Battle.create(catalog, id, seed), play_out(Battle) | agrees with engine (checked signatures, Outcome reasons) |
| T1 → T3 | examples/sampler/ produced; T3 copies it | ok |
| T2 self | tests list matches modules | ok |
| T2 → T3/T4 | StudioError, create_app, Settings | ok |
| T3 self | create/copy routes "return the project summary of Task 4" | forward reference: Task 4's summary does not exist yet → Ruling 1 |
| T3 → T4 | Workspace stores path + ProjectFile; T4 adds Project | ok |
| T4 self | duplicate-id test | possible: files carry an `id` field (loading.py:166-173) | ok |
| T4 → T5 | routes final before openapi.json is generated | ok (T6, T7 add no routes) |
| T5 self | openapi freshness test vs `python -m src.studio.openapi > file` | byte comparison fragile → Ruling 2 |
| T5 → T7 | e2e script + Playwright webServer on a temp projects dir | ok |
| T6 → T7 | palette lists library entries (GET /api/library from T4) | ok |
| T7 self | e2e expects "Problems 1" after breaking burn.json | burn is referenced elsewhere, dependants add errors → Ruling 3 |

Rulings:
- Ruling 1: Task 3's create/copy/open routes return `{"name", "path"}`; Task 4 widens the same response to the full summary (`revision`, `counts`, `problems`) — the plan's own Interfaces put the summary in Task 4 — cost if wrong: one response shape changed in Task 4.
- Ruling 2: the openapi freshness test compares parsed JSON, not bytes — formatting of the dump is not the contract — cost if wrong: none.
- Ruling 3: the e2e asserts the Problems tab shows a non-zero count and a row for burn.json, not exactly 1 — breaking a referenced file also yields reference errors in its users — cost if wrong: a looser assertion.

## Tasks
Task 1: dispatched (BASE b096c17, implementer agent abb6fc186f28be0cf, sonnet)
Task 1: implementer DONE_WITH_CONCERNS at 8e9da2e.
- Ruling: archived current docs overwrote older prototype copies in docs/archive — the old copies are earlier versions of the same docs and remain in git history; no backwards compatibility — cost if wrong: restore from history.
- Ruling: old burn (5% max HP per turn) dropped in favour of the fixture's burn — plan says the fixture wins — cost if wrong: the example has no damage-over-time fire status (poison still shows a periodic loss).
Task 1: review Approved (sonnet), 0 Critical/Important; Minors parked for the final review: inert fixture burn in the sampler, example test only smoke + no parametrize, project.json unvalidated until T3, fixtures duplicated in examples/, dangling links in archived docs, docs/roadmap.md "Moduli oggi" lists src/content.
Task 1: complete (commits b096c17..8e9da2e, review clean)
Task 2: dispatched (BASE 8e9da2e, implementer agent a97d3e1870469746e, sonnet). Decisions given: test-only raising route added in the test; 422 in the error shape; unknown /api paths 404 in the error shape.
Task 2: implementer DONE at 9e7309a (SPA fallback via 404 handler; TestClient works with httpx2). Review dispatched (sonnet).
Task 2: review Needs fixes — Important: null byte in path → 500. Ruling: FastAPI /docs, /redoc, /openapi.json outside /api contradict "every non-/api path serves the app" → moved under /api, joins the loop.
Task 2: minor (deferred): missing asset with extension returns index 200; dead "Not found" branch in on_http_error and HTTPException(404) detail lost; HEAD /api/health 405; traceback logged twice; on_not_found lacks docstring, unused param.
Task 2: fix round 1 dispatched (resume a97d3e1870469746e), FIX_BASE 9e7309a
Task 2: fix round 1/5 (2 addressed, 0 open — null byte path; framework pages under /api; commits 9e7309a..12b625c)
Task 2: complete (commits 8e9da2e..12b625c, review clean)
Task 3: dispatched (BASE 12b625c, implementer a654dcf80690b4aec, sonnet). Decisions: Ruling 1 applied; Settings.example_dir; empty slug error; .studio.json invalid → empty; open dedups recent.
Task 3: implementer DONE at 50d6ff0; review dispatched (sonnet)
Task 3: review Needs fixes — 3 Important: recent write failure fails open; half-made folder on failed create/copy; ~user / null byte path → 500.
Task 3: minor (deferred): ASCII-only slug message for non-Latin names; route re-reads workspace state with assert instead of open's return value (carry to Task 4); empty path opens cwd; names untrimmed; iterdir of unreadable projects dir → 500; seed preservation untested; dead recent entries count against cap.
Task 3: fix round 1 dispatched (resume a654dcf80690b4aec), FIX_BASE 50d6ff0
Task 3: fix round 1/5 (3 addressed, 0 open — recent write; half-made folder; odd paths; commits 50d6ff0..ae97b39)
Task 3: complete (commits 12b625c..ae97b39, review clean)
Task 4: dispatched (BASE ae97b39, implementer ab5da566802eb6c73, sonnet). Decisions: closure via referenced_content on tolerant catalog then build_catalog; refs walk may be made tolerant of missing ids (engine query, with test); open/create/copy return Project (closes T3 minor on assert); counts every kind; snapshot includes file set.
Task 4: implementer stopped by usage limit after RED; resumed same agent (uncommitted loading.py + test_loading.py in tree).
Task 4: implementer DONE_WITH_CONCERNS at 122f0de.
- Ruling: used_by stays filled for a definition that did not load (uses empty) — seeing what a broken file affects serves the designer; the plan's "empty" for both was over-specified — cost if wrong: one-line change in _references.
- Ruling: a duplicate id inside one content folder surfaces as a file-name/id mismatch (the engine checks the stem first; a true duplicate needs two roots) — matches engine behaviour — cost: none.
- Note: studio tests written after project.py (no RED run for test_content.py); refs walk already tolerant; ProjectFile moved to project.py, Workspace.project replaces path/project_file.
Task 4: review Needs fixes — Important: snapshot committed before load (+ RecursionError uncaught in read_documents and content route).
- Ruling: raised to Important — torn state under concurrent requests (Task 7 fires parallel requests after each change) — cost: one immutable state object.
- Ruling: raised to Important — snapshot must cover exactly what the loader reads (swap files bump revision; symlinked kind folder missed) — cost: small.
Task 4: minor (deferred): revision resets to 1 on reopen (client must also compare path); missing tests (closure via passive, non-object JSON, invalid project.json at open, vanishing file); _unplayable_reason cost per scenario; routes/content imports current_project from routes/projects; missing docstrings _reject_constant/_refs, private _Key in public signature, unused settings fixture.
Task 4: fix round 1 dispatched (resume ab5da566802eb6c73), FIX_BASE 122f0de
Task 4: fix round 1/5 (3 addressed, 0 open — load-then-swap + RecursionError; immutable state; snapshot = loader's files; commits 122f0de..a6e1001)
Task 4: minor (deferred): routes read several Project accessors per request (one response may mix two adjacent loads; a project.view() would fix); _Loaded holds mutable containers by convention; non-StudioError from ProjectFile.read propagates in _load.
Task 4: complete (commits ae97b39..a6e1001, review clean)
Task 5: dispatched (BASE a6e1001, implementer a1ff7eca27f4a5b70, sonnet). Decisions: vite svelte-ts scaffold, Fontsource variable fonts, @lucide/svelte, dark palette designed by implementer with AA contrast test, check fails on stale schema.d.ts, smoke e2e now.
Task 5: implementer DONE_WITH_CONCERNS at 2fb11c0 (TS pinned 5.9.3 for openapi-typescript; playwright needs chromium 1259 installed once; ApiError typed by hand since OpenAPI lacks error bodies; muted ink darkened to #6b6150 for AA).
- Ruling: muted ink darkened from the mockup — the spec requires AA contrast — cost: slightly darker secondary text.
- Ruling: TS 5.9 pin accepted — tool compatibility — cost: none now.
Task 5: review dispatched (sonnet) with package excluding lockfile and generated API files.
Task 5: review Needs fixes — 3 Important: error shape not in OpenAPI (hand-typed ApiError, false 422 schema); 2xx non-JSON → raw SyntaxError; placeholder renders failed health as success.
- Ruling: plan-mandated disabled-reason-in-title raised to Important — conflicts with "everything reachable by keyboard"; aria-disabled + aria-describedby when a reason is given — cost: small component change.
- Ruling: theme applied before mount raised to Important — visible flash on dark systems, Task 6 inherits — cost: few lines.
Task 5: minor (deferred): Tabs aria-controls to absent panels / ids with spaces / empty list; Dialog initial focus on Close, children rendered closed, drag-out closes, raw backdrop colour; contrast pairs only on paper; label/field styles duplicated in Panel/TextField/Select; control sizes and borders not tokenised; aria-pressed styling in App instead of IconButton; tones by colour only; Select default "" not an option; playwright.config mkdtemp per load + unquoted path; gen:api truncates on failure; ts.config deprecated; explicit noUncheckedIndexedAccess false.
Task 5: fix round 1 dispatched (resume a1ff7eca27f4a5b70), FIX_BASE 2fb11c0
Task 5: fix round 1/5 (5 addressed, 0 open — ErrorResponse in OpenAPI; unwrap yields ApiError; danger notice; aria-disabled with reason; theme before mount; commits 2fb11c0..74e5e8b)
Task 5: minor (deferred): first paint before module may lack theme vars (inline script in index.html would close it); unwrap maps programming errors to "Cannot reach" (cause in details).
Task 5: complete (commits a6e1001..74e5e8b, review clean)
Task 6: dispatched (BASE 74e5e8b, implementer a13c1efee84f6364b, sonnet).
- Ruling: command-palette matcher goes to studio/src/lib/search.ts (not palette.ts, which Task 5 used for the colour palette) — name clash — cost: none.
- Decisions: start-up via GET /api/project (409 → picker); Close project client-side; state keyed by project path; library fetched on open with a refetch function for Task 7.
Task 6: implementer DONE at 580ab94 (palette matches display name only; divider valuemin 0; layout key studio.layout:<path>; asApiError added). Review dispatched (sonnet).
Task 6: review Needs fixes — Important: focus lost on keyboard tab close; plan-mandated Ctrl+W never reaches the page.
- Ruling: Ctrl+W replaced by Alt+W (Option+W, matched on event.code) plus Delete and middle click — browsers reserve Ctrl+W — cost: the guide (Task 7) must list Alt+W.
- Ruling: raised to Important — palette search by id too; clamp palette index when items change — cheap, core to the palette — cost: small.
- Accepted: divider aria-valuemin 0 (collapsed = 0); dividers counted in the 360 px centre budget.
Task 6: minor (deferred): libraryError has no consumer (Task 7 should show it); focus after running "Open X" returns to opener not the tab; TabBar aria-controls to absent panels and close buttons inside tablist; pointermove writes localStorage each event; maxSize duplicates clamp arithmetic; Ctrl+K in empty state as bare kbd; browserStorage split between theme.ts and storage.ts; tests missing for project.svelte.ts start-up/stale answers, Ctrl+K toggle, divider drag; picker forms have separate pending flags; ErrorNotice shows details behind a toggle (server details = exception text, by design).
Task 6: fix round 1 dispatched (resume a13c1efee84f6364b), FIX_BASE 580ab94
Task 6: fix round 1/5 (4 addressed, 0 open — focus after keyboard close; Alt+W; palette by id; clamped index; commits 580ab94..12c656d)
Task 6: minor (deferred): duplicate li rule in CommandPalette; no event.repeat guard on Alt+W; empty-centre text says Ctrl+K on macOS.
Task 6: complete (commits 74e5e8b..12c656d, review clean)
Task 7: dispatched (BASE 12c656d, implementer aa36b4b75be4a094d, sonnet). Carried: Ruling 3 (e2e non-zero problems), Alt+W ignores editable targets, libraryError shown, mac shortcut in empty state, guide lists Alt+W.
Task 7: implementer DONE at c8cc209 (vanished tabs closed via library; revision route lacks path so another project with same revision is not detected; line marking ignores indices; STUDIO_E2E_PROJECTS_DIR). Review dispatched (sonnet).
Task 7: review Needs fixes — Important: different project with same revision not detected (revision route lacks path).
- Ruling: raised to Important — focus lost when watcher closes a vanished tab; isEditable matches checkbox so Alt+W fails after ticking the filter; reload note hidden so live region silent (+ timer restart) — cheap, keyboard/a11y — cost: small.
- Accepted: vanished tabs pruned via library; visible-again = revision check; indices ignored in line marking (documented); left panel without visible heading (tree labelled).
Task 7: minor (deferred): stale reveal after a failed load; selection not cleared when its definition disappears + UsesPanel refetch on equal selection; two tab stops per definition; problem lines computed twice, UsesPanel and DefinitionView fetch the same content; pruning test window; tree aria-label omits id; e2e does not prove open-tab reload or line highlight; no ChangeWatcher→DefinitionView integration test; guide Node ≥ 22 claim without engines field.
Task 7: fix round 1 dispatched (resume aa36b4b75be4a094d), FIX_BASE c8cc209
Task 7: fix round 1/5 (4 addressed, 0 open — revision route with path; focus on vanished tab; isEditable text-only; live note + timer; commits c8cc209..2d2102c)
Task 7: complete (commits 12c656d..2d2102c, review clean)
Final checks at 2d2102c (controller): ruff clean, format 115 files, pyright 0 errors, pytest 1858 passed; studio check clean, vitest 142 passed, build ok, e2e 2 passed. Final review dispatched (opus), package review-final.diff.
Final review: With fixes (opus). 2 Important (dead workspace after restart; unplayable reason tooltip-only) + before-merge minors. Fix wave list: final-fixes.md.
- Ruling: Host header check (TrustedHostMiddleware) deferred to plan 2, before the first write route — read-only API today, and a host allowlist must be designed with the Docker option — cost if wrong: DNS-rebinding can read project paths until then.
- Ruling: no server-side close route — with the 409 handling of fix 1 the client state stays honest — cost: reload after Close re-enters the open project.
- Ruling: README English section stays (new docs in English, old Italian ones translated later per the user) — cost: mixed-language README until translation.
Final fix wave dispatched (sonnet, agent aacab77d744de36ef), FIX_BASE 2d2102c.
Final fix wave: DONE_WITH_CONCERNS at 4afb9a6.
- Ruling: light accent #c2410c → #b53b0b app-wide — AA on sunken (4.13 → 4.66) is required by the spec — cost if wrong: a slightly darker orange than the mockup.
- Accepted: lost-contact note shares the status live region; /openapi.json and dotted paths now 404 in the error shape; reopen notice in danger tone.
Final fix wave re-review: all 11 addressed, no new Critical/Important (sonnet).
Final fix wave: minor (deferred): changes note + lost-contact note join without a final period; a 409 from a request begun before a project switch sends to the picker (narrow, fails safe); --projects-dir ~nosuchuser gives a traceback in the CLI; plan and mockups still name the old accent.
Final checks at 4afb9a6 (controller): ruff clean, format 115 files, pyright 0 errors, pytest 1864 passed; studio check clean, vitest 172 passed, build ok, e2e 2 passed.
Plan complete.
