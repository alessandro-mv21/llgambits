# SDD ledger — plan: docs/superpowers/plans/2026-12-23-studio-6-guide-and-packaging.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md; reference battles: docs/roadmap.md (Banco di prova), docs/engine/coverage.md (Perimetro).
Agreed with the user (23 Dec): plan approved with Docker; the user added the example scenarios (the four reference battles, Tasks 5-8). Same token saving as plans 4-5: sonnet implementers and reviewers, opus final review; per-task fix rounds only for Critical/Important; Minors to the final wave; reviews in parallel with the next implementer.

## Pre-flight scan
| Rows | Shared | Finding |
|---|---|---|
| T1 ↔ T9 | scripts/studio.sh, Dockerfile → getting-started, troubleshooting | consistent |
| T2 ↔ T9 | SessionLost wording → troubleshooting | consistent |
| T2 ↔ T3 | frontend CSS/components | disjoint enough; sequential implementers |
| T2 ↔ T4 | journey runs on hardened routes | consistent |
| T5-T8 | examples/sampler, tests/studio/test_examples.py (each adds cases) | sequential; consistent |
| T5-T8 ↔ T9 | left-out mechanics → examples.md | → Ruling 3 |
| T1 self | start-script test "against a copy of studio/" (node_modules, a real npm build) | → Ruling 1 |
| T1 self | port-in-use: uvicorn logs and exits itself on a bind error | → Ruling 2 |
| T2 self | `..%2Fx` may never reach a route (router 404 without the error shape) | the test asserts the error shape on router 404s too — consistent with the spec's Errors |
| T3, T4, T9 self | consistent | — |
| T5-T8 self | "batch of 20 with basic ... no interrupted" | turn limit gives Draw, allowed; consistent |

Rulings:
- Ruling 1: the start-script test builds a fake repository in a temp folder (scripts/ copied, a minimal studio/ tree with src/, index.html, package-lock.json and dist/index.html, and a stub scripts/studio-frontend.sh that records it ran); studio.sh finds the root from its own path — no npm in the test — cost if wrong: the real build path is exercised only by hand and the Docker build.
- Ruling 2: the port check happens before uvicorn starts (bind a socket on host:port, close it), so the one-line message and exit 1 come from our code, not uvicorn's logs — cost if wrong: a small race between the check and uvicorn's bind.
- Ruling 3: each battle task lists the mechanics it left out in its report; the controller copies them into this ledger ("Left out:" lines) for Task 9's examples.md — cost if wrong: none.
Task 1: dispatched (sonnet), BASE b390e4c.
Task 1 implementer: a50f2c6ddedc79cdd
Task 1: implementer DONE_WITH_CONCERNS a664f60 (Docker image not built: dockerd not running and no access without sudo; both stages replayed by hand, server answered 200; container runs as root → root-owned files in /projects); review dispatched (sonnet). Task 2: dispatched (sonnet), BASE a664f60.
Ruling 4: the Docker image is verified by replaying its stages by hand, not by docker build — the daemon is not available without the user's sudo; the user builds it once and the final message says so — cost if wrong: a Dockerfile typo found by the user.
Task 2 implementer: a2773e4852db65ff6
Task 1: review Needs fixes — 2 Important (.dockerignore patterns root-only: studio/node_modules and __pycache__ enter the context, COPY studio/ overwrites npm ci; CMD via uv run fails under docker run --user, root default writes root-owned files into /projects). Fix round 1 held until Task 2's implementer reports (no two implementers committing in one tree).
- T1: .dockerignore could drop docs/tests; pip install uv unpinned (copy from ghcr.io/astral-sh/uv); test_missing_build_is_built lacks returncode assert, run helper docstring, shift fixture order; studio.sh find error when studio/src missing.
Task 2: implementer DONE_WITH_CONCERNS 1a1adab (sweep found 3 real 500s from over-long ids → MAX_ID_LENGTH 64; frontend tests written after the code, RED shown by stashing; after a real restart the project is gone too, so the page returns to the picker before any 404; SaveReplayDialog not wired to lost state); review dispatched (sonnet). Task 1 fix round 1 dispatched (resume a50f2c6ddedc79cdd).
Ruling 5: after a real server restart the page returning to the project picker (no project open) is the clear outcome; SessionLost covers sessions gone while the project stays open — cost if wrong: one line on the picker saying the server restarted.
Task 1: fix 17271d7; scoped re-review dispatched (sonnet). Task 3: dispatched (sonnet), BASE 17271d7.
Task 3 implementer: a715851d6721d82cb
Task 2: review Approved, 0 Critical/Important; ⚠️ checks per report.
Task 2: complete (commits a664f60..1a1adab, review clean)
- T2: order-independence test uses synthetic routes, not a real battle route; Sessions/ProjectBatches rely on routes declaring OpenProject (add a sweep assert: every /battles, /batches, /replays operation has a `project` query param); `name` exemption keyed by field name across routes; no 64/65 boundary test for check_id; copy of a long id loses `_copy` (trim before suffix); 64-char cap not mirrored in idProblem and SaveReplayDialog; exportUrl ignores `lost`; import order in ChangesView/BatchPanel; sweep ignores query params other than `project` and non-JSON bodies.
Task 1: fix round 1/5 (2 addressed, 0 open — .dockerignore ** patterns; CMD runs the venv python, any --user; commits 1a1adab..17271d7)
Task 1: complete (commits b390e4c..17271d7 incl. Task 2 between, review clean after 1 round)
- T1 fix: --user without a bind mount → root-owned anonymous volume (documented: mount a folder); studio.sh 2>/dev/null hides other find errors; COPY keeps host modes (umask 077 checkout unreadable by a non-root uid); ghcr uv tag unchecked (no daemon).
Task 3: implementer DONE_WITH_CONCERNS 4f1fab3 (layout already fit; test shown failing at 760 px; Play notices inline + stage min-height; Design bottom panel 140 px default cuts the Batch form at 768 px high; disk-change toast can cover Replays buttons); review dispatched (sonnet). Task 4: dispatched (sonnet), BASE 4f1fab3.
Task 4 implementer: acd07645dc1c65688
Task 3: review Approved, 0 Critical/Important; ⚠️ screenshot sweep per report (uncommitted by design).
Task 3: complete (commits 17271d7..4f1fab3, review clean)
- T3: layout test can pass vacuously if a region selector stops matching (assert controls found); zero-size controls skipped (skip only hidden ones); Project settings dialog buttons not in the regions; expect.soft to report every screen; run-on docstring at layout.spec.ts:31-35. Taste for the user: Design bottom panel default 140 px cuts the Batch form at 768 px high; disk-change toast can cover Replays row buttons for 8 s.
Task 4: implementer DONE 21f3fa9 (no app bug found; team setup = each unit's team in the scenario; cellAt/drag moved to helpers.ts); review dispatched (sonnet).
Task 5: dispatched (sonnet), BASE 21f3fa9, brief tasks-5-8-brief.md. Implementer: a5dbd63aabdb09161
Task 4: review Approved, 0 Critical/Important; ⚠️ flakiness per report (3 solo runs) — final checks run journey.spec.ts --repeat-each=10.
Task 4: complete (commits 4f1fab3..21f3fa9, review clean)
- T4: problems(0) at journey.spec.ts:141 already true (report: Problems list lags the server after a unit is added — check if that lag is an app bug); readFileSync without poll/Saved wait (:142-149); changes-dialog comment claims the diverging command, assertions do not (:221-231); positional Clear selector (:104); second battle relies on remembered Opponent=basic (:181-183).
Task 5: implementer DONE_WITH_CONCERNS 5bf5ab8 (full e2e not re-run after fixing 4 specs; variable `lamps` not `lamp_step` because sentences forbid raw ids with `_`); review dispatched (sonnet). Task 6: dispatched (sonnet), BASE 5bf5ab8.
Left out (lampmaster): At Death's Door present but never triggers in the replay; lamp order is a step counter with 6 reactions (no != or digit arithmetic in conditions); boss phase is Fury + dialogue, no new skill; lamps are opponent units with speed 0 (no non-unit targets).
Task 6 implementer: ae23bfef455b867a5
Task 5: review Approved, 0 Critical/Important; ⚠️ full e2e after the spec fixes → final checks (layout, replays, foundations).
Task 5: complete (commits 21f3fa9..5bf5ab8, review clean)
Left out (lampmaster), corrected by the review: At Death's Door is a replay-length choice, not an engine gap (say "not shown"); the lamp order uses `not` + `=` (works around the missing !=); the 4x relight block comes from reaction effects having one recipient (`ReactionEffectEntry.to`) — engine constraint, say so; blade_broken dialogue and cancel fire even with no charge running (known simplification).
- T5: Pictos other than Defensive Mode/Energising Pain not asserted by event; test_examples imports helpers from test_batches (move to tests/studio/helpers.py at the end); redundant GET assert in the batch test; hard-coded content counts churn per battle (SCENARIOS, skills == N, Scenarios N in foundations.spec); exact turn-count and positional dialogue slice are brittle; VICTORY hard-code needs a docstring line.
Task 6: implementer DONE_WITH_CONCERNS b60e8c6 (replay re-recording needed on any content change, no script in repo; Play: with three statuses the unit cards overlap the skill buttons at 1280x800 — pre-existing, for the final wave; ice element dropped, Frost is physical; `counter` skill only used via use_skill); review dispatched (sonnet). Task 7: dispatched (sonnet), BASE b60e8c6.
Left out (e33_advanced): Lune's shared stain cap (two separate resources, two colours not four); Verso's rank 0-3, changed only by hits dealt or taken; no distinct parry outcome; break fills through an explicit skill effect and absorbed hits still fill it; only the boss has a Shield, from the start.
- T6: Play unit cards overlap the skill buttons when a unit has three statuses at 1280x800 (layout bug; the 1024 layout test did not catch it).
Task 7 implementer: a8ef1fccecb6eb3ff
Task 6: review Needs fixes — 2 Important (shield and break do not interact: absorbed hits fill the bar, though resources-and-statuses.md:96-99 says E33's rule is writable with today's pieces — implement the conditioned break effect and re-record, or reword as a choice; brittle tests: test_battle_log.py ~163-176 exact resistance rows, test_content.py 230-238 and 385-394 use `ice` as a throwaway element with elements == 2 — rename the id, relative counts, rows from the catalog's elements). Fix round 1 held until Task 7's implementer reports (no two implementers in one tree).
- T6: Left out list padded (only the shared stain cap and the distinct parry are agreed out of scope; rank sources and party shields are choices; rank max 3 vs conditions.md:243 max 4 — say why); resource_steps should use events(subject=); skipped-turn assert not tied to the skip; Rush/Slow speed modifiers not asserted; hard-coded content counts (derive from catalog); turns == 18 redundant.
Task 7: implementer DONE_WITH_CONCERNS fa87d59 (staged demo; basic vs basic 32/40 victories; unit renamed squire to avoid a test's `knight`); review dispatched (sonnet). Task 6 fix round 1 dispatched (resume ae23bfef455b867a5), incl. deriving the hard-coded content counts.
Left out (fft_story): CT wait bonus, Brave-based counter chance (agreed out of scope); FFT jobs, MP, speed-as-CT simplified. Not shown: a move refused by jump and a Slash refused by vertical_range (a refused command is never recorded; no height step above 2 on this map); charge dodged by moving away (lampmaster shows an interrupted charge).
Task 7: review Needs fixes — 3 Important (Left out list dishonest — corrected below in this ledger; the jump limit is demonstrable by a test (Rafa jump 1 refused onto the plateau, Ramza jump 2 allowed) and is not; slash's vertical_range 2 can never refuse on this map — test it on a board with a 3-level step, or drop it). Fix round 1 held until Task 6's fix reports.
Left out (fft_story), corrected: CT wait bonus, Brave-based counter chance (coverage.md Fuori perimetro); charge time from a stat (timeline.md:244 fixes it on the skill). Not shown: jobs and MP (expressible, not modelled); Holy Sword's vertical/radius area; a refused move or Slash (refused commands are never recorded; pinned by tests after the fix); charge dodged by moving away.
- T7: defeat test never exercises the Rafa branch (rename or add a hand-driven Rafa case); Thunder test pins the exact list of turns between cast and strike (brittle); "from above" test asserts geometry only in a comment; screenshot header shows a throwaway project name (retake with a neutral name).
Task 6: fix 4eda3a1 (breaking_blow with a shield-conditioned break gain, replay re-recorded; resistance rows from the catalog; testium; derived content counts); scoped re-review dispatched (sonnet). Task 7 fix round 1 dispatched (resume a8ef1fccecb6eb3ff).
Left out (e33_advanced), after the fix: only Lune's shared stain cap and the distinct parry (agreed out of scope). Choices kept simple: rank 0-3 from hits (max 3 so the extra turn comes in a short battle; conditions.md:243 has 4), shield only on the boss from the start, two stain colours.
Task 6: fix round 1/5 (2 addressed, 0 open — shield-conditioned break; robust element tests; derived counts; commits fa87d59..4eda3a1)
Task 6: complete (commits 5bf5ab8..4eda3a1 incl. Task 7 between, review clean after 1 round)
- T6 fix: breaking_blow max_distance 0 (heavy_blow had 1; irrelevant gridless, but odd if reused on a grid); resources-and-statuses.md:94-99 describes a different conditional for E33 break (doc could mention the shield version).
Task 7: fix 013ea6c; scoped re-review dispatched (sonnet). Task 8: dispatched (sonnet), BASE 013ea6c.
Task 8 implementer: ae769baf3197e172e
Task 7: fix round 1/5 (3 addressed, 0 open — honest lists; jump and vertical_range pinned by tests; commits 4eda3a1..013ea6c)
Task 7: complete (commits b60e8c6..013ea6c incl. Task 6's fix between, review clean after 1 round)
- T7 fix: Ramza probe relies on CT order (pass first="ramza"); probe() docstring "all three have to be listed" unenforced.
Task 8: implementer DONE 10fbfb4 (R1/R2 in the scenario direction, not a passive: claims TriggerDef.target is a literal unit id, no "bearer is a recipient" form — contradicts direction.md's note, reviewer to check); review dispatched (sonnet). Task 9: dispatched (sonnet), BASE 10fbfb4.
Left out (undertale_froggit): R1/R2 as a passive on Froggit's model (pending the review's check). Not shown: two Froggits, a Froggit KO instead of Spare, frisk_down firing; the minigame is out of scope by agreement.
Task 9 implementer: a50ae55ad72fdc9b9 (left-out notes handed as left-out.md)
Task 8: review Approved, 0 Critical/Important; R1/R2 as a passive confirmed not expressible (TriggerDef.target literal id; ActorFilter only on cause/subject; no recipient condition; effect_skipped is LOG_ONLY) — docs/engine/direction.md:231-234 contradicts the engine.
Task 8: complete (commits 013ea6c..10fbfb4, review clean)
Ruling 6: direction.md:231-234 (R1/R2 "can also live in a passive of Froggit's model") is corrected in the final wave to say the engine cannot express "I am among the recipients" today; adding that trigger form is an engine change, flagged to the user, not made — cost if wrong: the doc keeps promising a form that fails.
Left out (undertale_froggit), final: R1/R2 as a passive on Froggit's model (no "bearer among the recipients" trigger or condition; a resource_changed passive would fire after the change; R2 has no trigger since effect_skipped is log-only) — they live in the scenario direction.
- T8: `spoken` repeats `dialogues`' query; hp > 0 assert redundant (assert hp == max or drop); spare test name promises both branches (rename or add mood 1); frisk_down defeat never driven (cheap test).
Task 9: implementer DONE 5081f01; review dispatched (sonnet). Final review dispatched (opus) over f754eed..5081f01, concurrently.
Task 9: review Approved, 0 Critical/Important; ⚠️ link check per report.
Task 9: complete (commits 10fbfb4..5081f01, review clean)
- T9: shortcuts-doc test ignores rows without backticks (count all body rows); key copies in prose (playing.md:172-178) can drift — cut to a link; stale comment shortcuts.ts:18; troubleshooting "does not open from another computer" contradicts the Docker -p advice (merge with the Host-check entry); Docker headline command publishes on every interface — show 127.0.0.1:8765:8765 (Dockerfile header, README too); docs/studio/README intro and docs/README ragged line; examples.md <picture> without <source>; middle-click/double-click repeated in workspace.md and shortcuts.md.
Final review (opus): ready with fixes — 1 Important new (Breaking Blow that strips the last charge still gains break: the `if` is read after the shield reaction), the queued Play overlap bug and direction.md (Ruling 6) raised to must-fix; deferred Minors triaged. Fix wave dispatched (sonnet) with final-fixes.md.
Final fix wave: DONE 5081f01..cd4ecf4 (9 commits); scoped re-review dispatched (sonnet); controller runs all checks + journey x10.
Final fix wave: re-review clean — all items addressed, no new Critical/Important (commits 5081f01..cd4ecf4).
- Residual: journey.spec.ts:63 comment says "no model yet" but the problem is the empty id (controller fixes the comment); layout.spec waits for the disk-change toast to clear before hit-testing (masks a toast overlap — taste item already with the user); copy_id trims ids over 51 chars even when id+_copy would fit (harmless).
Final checks (controller): ruff/format/pyright clean, pytest 2378, svelte-check+prettier clean, vitest 1176, build no warning (main 223.67 kB), e2e 27, journey x10 passed. Comment fix d014860.
