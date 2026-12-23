# SDD ledger — plan: docs/superpowers/plans/2026-12-18-studio-5-replays-and-batch.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md. Base: 5d50e1a (plan commit).
Agreed with the user: T1 haiku, others sonnet, final review opus; only Critical/Important go into per-task fix rounds; Minors collected below; reviews run alongside the next task when files are disjoint.

## Pre-flight

| Tasks | Shared | Finding |
|---|---|---|
| T1 → T5 | Workspace.svelte / bottom panel / PlayScreen | T1 must land before T5 (sequential anyway) |
| T2 → T3 | catalog_of, check_replay(replay, catalog), replay_scenario | match |
| T3 → T4 | BattleSession with stored commands + origin (batch open) | match |
| T3/T4 → T5/T6 | generated API types | match |
| T5 ↔ T6 | bottom panel Batch tab | → Ruling 1 |
| T3 | Changes when the current content cannot play the scenario | not specified → Ruling 2 |
| T4 | BatchView.battles without replays | payload kept small; replays stay server-side for Open |
| each task | self-consistency | tests match code steps |

Rulings:
- Ruling 1: T5 adds the bottom-panel tabs (Problems, Replays, Batch / Log, Replays, Batch) with an empty Batch placeholder; T6 fills it — cost if wrong: none.
- Ruling 2: replay with changes on a project where the scenario is missing or unplayable answers 422 with the problem (the Check says the same as "error") — cost if wrong: one message.

## Minors for the final wave

Task 1: dispatched (haiku), BASE 5d50e1a
Task 1: implementer DONE 9eb96ba (main chunk 599.29 kB, no warning); review dispatched (sonnet). Task 2: dispatched (sonnet), BASE 9eb96ba.
Ruling 3: the main chunk is only 0.7 kB under the limit, so the Replays and Batch panels (T5, T6) are loaded on demand too and every task's build must stay warning-free — cost if wrong: one more lazy import.
Task 1: review Approved, 0 Critical/Important; ⚠️ build size per report, re-checked by every later task's build (Ruling 3) and the final checks.
Task 1: complete (commits 5d50e1a..9eb96ba, review clean)
- T1: no {:catch} on the Play dynamic import (stays on Loading… if the chunk fails).
Task 2: implementer DONE cb9d033; review dispatched (sonnet). Task 3: dispatched (sonnet), BASE cb9d033.
Task 2: review Approved, 0 Critical/Important; ⚠️ no _catalog_of callers left (grep checked).
Task 2: complete (commits 9eb96ba..cb9d033, review clean)
- T2: test_check_on_own_content_unchanged ends with a mutation case (duplicate); KeyError message quoting (use e.args[0] in the studio); code-map.md ragged line.
Task 3: implementer DONE_WITH_CONCERNS 4db05b1 (no RED run; trashed replays not listed/restorable); review dispatched (sonnet). Task 4: dispatched (sonnet), BASE 4db05b1.
Ruling 4: trashed replays stay in .trash/replays/ without a restore in the UI — the trash panel lists content only; restoring by hand works — cost if wrong: a restore entry later (listed for the final wave).
- T3: trashed replays not listed in GET /api/trash nor restorable (Ruling 4).
Task 3: review Approved, 0 Critical/Important; ⚠️ types skimmed, freshness enforced by npm check (run by implementer).
Task 3: complete (commits cb9d033..4db05b1, review clean)
- T3: no RED run; tests missing for battle changes refused, open/changes on content that does not load, check current=error unplayable; scenario_of/scenario_name_of duplicate; TRASH_DIR/list_trash docstrings omit .trash/replays; replay_changes plays the replay four times.
Task 4: implementer DONE_WITH_CONCERNS ca54a96 (observations); review dispatched (sonnet). Task 5: dispatched (sonnet), BASE ca54a96.
Ruling 5: DELETE /api/batches/{id} answers the kept BatchView (200); BatchView gains `error` and a failing battle stops the batch with its reason — no silent drop — cost if wrong: one field.
Task 4: review Needs fixes — 2 Important (_run can leave a batch running forever on an exception incl. cancel-vs-submit race; no failing-battle test and no shutdown hook); fix round 1 dispatched (resume implementer).
- T4: last-battle failure race can lose the error (record it under the same lock as _settled); second shutdown(wait=True) joins nothing (docstring claim); Batches dict mutated without a lock; each BattleResult.replay embeds the full content (memory); hand-count test mirrors the implementation; SSE lacks Cache-Control: no-cache.
Task 4: fix 4aca7df; scoped re-review dispatched (sonnet: concurrency).
Task 4: fix round 1/5 (2 addressed, 0 open — _run lifecycle; failing-battle test and lifespan shutdown; commits ca54a96..4aca7df)
Task 4: complete (commits 4db05b1..4aca7df, review clean after 1 round)
- T4: _lifespan has no try/finally around yield; shutdown test does not assert workers exited.
Task 5: implementer DONE_WITH_CONCERNS cbf6fa0 (main chunk 598 kB after also lazy-loading ProjectSettings and CreditsDialog; store replays.ts without runes; index+1 shown); review dispatched (sonnet). Task 6: dispatched (sonnet), BASE cbf6fa0.
Ruling 6: stop chasing the 600 kB limit with one lazy import per task — Task 6 splits the large static data (icons.json, the content schemas or the vendor runtime, whichever weighs most) into its own chunk with Vite manualChunks so the main chunk has real headroom — cost if wrong: one config change.
Task 5: review Needs fixes — 1 Important (Play log moved into BottomPanel/Tabs loses its height chain: its own scroller no longer scrolls, follow-newest breaks, filter bar scrolls away). Fix round 1 held until Task 6's implementer reports (both touch the bottom panel; no concurrent edits in one tree).
- T5: ReplaysPanel check/checkAll results land after a revision change cleared them (call-counter guard); SaveReplayDialog offers Replace on the global 409 'Another project is open'; battle.adopt with no project leaves the handed session undeleted; saved notice re-keys the Replays panel (loses checks).
Task 6: implementer DONE_WITH_CONCERNS b685052,d2371de (no RED run; batch results not marked stale after an edit; main chunk 217 kB, default 500 kB limit restored); review dispatched (sonnet). Task 5 fix round 1 dispatched (resume implementer a83715064c948b782).
Ruling 7: batch results are a snapshot of the run: they stay on screen after an edit without a stale notice; only another project clears them — a batch states its scenario and revision-free settings, and re-running is one click — cost if wrong: one notice later.
Task 6: review Approved, 0 Critical/Important; ⚠️ build figures per report, re-checked by Task 7's build and the final checks.
Task 6: complete (commits cbf6fa0..d2371de, review clean)
- T6: cancel() releases the stream before DELETE (failed DELETE freezes the bar; re-follow in catch); projectPath() throws outside try in start(); tests: 'never manual' name overstates, count validation only 1001, stream onerror untested, project-change forget untested, cancel stub shows no partial progress; turns chart 17 px per value with no scaling (viewBox); adopt(view as BattleView) cast.
Task 5: fix ee01df0; scoped re-review dispatched (sonnet). Task 7: dispatched (sonnet), BASE ee01df0.
Task 5: fix round 1/5 (1 addressed, 0 open — Play log height chain via Tabs/BottomPanel flex; commits d2371de..ee01df0)
Task 5: complete (commits 4aca7df..ee01df0 incl. Task 6 between, review clean after 1 round)
- T5 fix: stray debug page.screenshot to the scratchpad in play.spec.ts (sent to the Task 7 implementer, which edits the e2e specs); focusable tabpanel with overflow auto may clip its focus outline.
Task 7: implementer DONE 3c4cb78 (turn limit ends in Draw, docs follow content.md; <picture> for dark screenshots); review dispatched (sonnet).
Final review dispatched (opus) over 62f9718..3c4cb78, concurrently with Task 7's review.
Task 7: review Needs fixes — 1 Important (batch.md:24-25 says results fill in as battles finish; they appear only when the batch finishes or is cancelled).
Ruling 8: Task 7's Important (one wrong sentence in batch.md) goes into the single final fix wave instead of its own round — the final review is running over the same head and a docs fix does not change what it reviews — cost if wrong: none beyond the wave.
- T7: <scenario>/<name> placeholders outside code spans vanish in Markdown (batch.md:156, playing.md:170, replays.md:151); Units table rows come from the start state, so reinforcements have no row (check and state); "a few hundred battles takes seconds" unbacked; replays.spec.ts:75 'Replay with changes' assertion matches the row button, scope to the Play header; batch.md omits that a new batch replaces the scenario's previous one.
Final review: stopped on the weekly usage limit; resumed on 23 Dec (user: continua).
Final review: ready after fixes — 3 Important (I1 batch.md results sentence; I2 _collect last-battle failure race; I3 turns histogram width), 3 new Minors, deferred Minors triaged. Fix wave dispatched (sonnet) with final-fixes.md.
Final fix wave: DONE_WITH_CONCERNS 7eda47b..daef537 (no race test for the Batches lock; OpenProject dependency duplicated in two routes; screenshots unchanged, chart spans 13 bars); scoped re-review dispatched (sonnet).
Final fix wave: re-review clean — all items addressed, no new Critical/Important (commits 3c4cb78..daef537).
Ruling 9: the three near-identical OpenProject 409 dependencies (battles, replays, batches; only the path differs) stay as they are; fold them into one factory in routes/deps.py the next time these routes change — no second fix wave — cost if wrong: ~12 duplicated lines.
- Residual Minors: test_batches 'counted by hand' comment overstates (figures are recorded from the engine); the 409 path for Sessions routes depends on listing `project` before `sessions`; the slowdown patch in test_failure_of_the_last_battle_is_not_lost needs a comment.
Final checks (controller): ruff/format/pyright clean, pytest 2263, svelte-check 0, vitest 1152, build no warning (main 223 kB), e2e 24.
