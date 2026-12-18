# SDD ledger — plan: docs/superpowers/plans/2026-12-18-studio-4-play.md

Spec: docs/superpowers/specs/2026-12-16-studio-design.md. Base: 3d784e8 (plan commit ac765f8).
Agreed with the user: T1 haiku, others sonnet, final review opus; only Critical/Important go into per-task fix rounds; Minors collected in "Minors for the final wave".

## Pre-flight

| Tasks | Shared | Finding |
|---|---|---|
| T1 | look.ts, guide | self-consistent |
| T2 | stats/controller/replay | test_breakdown_lists_sources names `fury` as a status with modifiers, not verified → Ruling 1 |
| T2 → T3 | controller_named, Recorder.simulate/commands, content_of | match |
| T2 → T4 | stat_breakdown, StatPart.modifier → describe_modifier | match |
| T3 ↔ T4 | battles.py, routes/battles.py; BattleView.stale/log marked "(Task 4)" | → Ruling 2 |
| T3 | duel.json added to the sampler | existing tests counting sampler scenarios may change → Ruling 3 |
| T3 → T5 | BattleView via generated types | match |
| T5 | Token "ResolvedBadge-with-count" loosely named | → Ruling 4 |
| T5 → T6 | PlayScreen slots, UnitList for gridless aims | match |
| T6 ↔ T7 | keys: T6 1-9/M/E/Esc, T7 Z/Backspace/Space | no overlap |
| T7 → T8 | speed setting (T7) used by animation (T8) | match |
| T4 | incendiario in sampler for reaction nesting | present |

Rulings:
- Ruling 1: T2 may use any fixture status that has a modifier for test_breakdown_lists_sources if `fury` has none — the test's point is the source label — cost if wrong: none.
- Ruling 2: T3 leaves `stale` and `log` out of BattleView; T4 adds them — keeps T3's view honest — cost if wrong: none.
- Ruling 3: T3 updates any existing test or e2e whose count of sampler scenarios changes with duel.json — cost if wrong: none.
- Ruling 4: T5 token badges are `{look: ResolvedBadge, count: number | null, label: string}` — cost if wrong: a rename.

Task 1: dispatched (haiku), BASE ac765f8
Task 1: implementer DONE 8782f27; review dispatched (sonnet)
Task 2: dispatched (sonnet), BASE 8782f27 (runs alongside the Task 1 review; disjoint files)
Task 1: review Approved, 0 Critical/Important; ⚠️ renderer sprite>icon precedence is unchanged plan-3 Token behaviour (accepted).
Task 1: complete (commits ac765f8..8782f27, review clean)

## Minors for the final wave
- T8: HelpOverlay ids with spaces break aria-labelledby; float ids reused across animations (restart rise); "-0"/"-NaN" floats; shortcuts.test checks only two groups; e2e float assertion timing; workspace.md long line.
- T7: manual-team stop untested (battle.test title claims it; disabled Run/Step when manual due at the end); DialoguePanel timer not restarted for consecutive dialogues ({#key dialogueKey}); DialoguePanel steals focus each line; STEP_MS exported; BattleLog filters/open persist across Restart; TimeBar one tab stop per command; test titles in PlayControls/TimeBar; sectionsOf headingless sections before any turn_started.
- T6: DetailsPanel keeps the previous unit stats until the answer (clear at start); FacingPicker window arrow keys lack the editable/dialog guards and also move the board cursor; third resource row spills out of the token; preview panel flickers between aims (keep last answer dimmed); onsvgpointermove name, one-use selectUnit.
- T5: HP colours hard-coded in Token.svelte vs var(--positive) in UnitList; empty 20rem/12rem grid areas with no battle; #send clears an earlier unread error; seed accepts 1e3/0x10.
- T4: docstrings on _unit_names/_event_view/_event_views/_log/_stat_view; test_stats_breakdown_route compares only max_hp (compare every exposed stat); content_of per view (cache by revision?); lock test timing-based.
- T2: drop/reduce test_breakdown_matches_stat (Ruling 5); StatBreakdown.parts list in a frozen dataclass (tuple?); code-map.md:31-35 reflow; conditions.md:134-138 example numbers vs test.
- T1: no test for a deciding layer with only an unknown icon, nor for null sprite/icon falling through; presentation.md:29-34 dense wording; look.ts inline `sprite`.

Task 2: implementer DONE a917ae5; review dispatched (sonnet). Task 3: dispatched (sonnet), BASE a917ae5
Task 2: review Approved, 0 Critical/Important; ⚠️ suite green per report (2180), accepted.
Task 2: complete (commits 8782f27..a917ae5, review clean)
Ruling 5: test_breakdown_matches_stat (plan-mandated, now tautological, hard-codes 4 scenarios) is dropped or reduced in the final wave; Task 3 adding duel.json may trip its count, covered by Ruling 3 — cost if wrong: a weak test survives a little longer.
Task 3: implementer DONE_WITH_CONCERNS e269157 (observations, decided below); review dispatched (sonnet).
Ruling 6: BattleView.forecast keeps the engine meaning (turns after the current one); the turn strip draws state.turn.unit first, then the forecast — the plan's 'first key is the turn's unit' misread turn_order — cost if wrong: none.
Ruling 7: run replays stored future commands first, then stops at a manual team — redo should not halt on every manual step — cost if wrong: a small behaviour change.
Ruling 8: sessions live on Workspace.battles, cleared in Workspace.open — the one place the project changes — cost if wrong: none.
Task 3: review Approved, 0 Critical/Important; ⚠️ Workspace.open is the only assignment of the project (projects.py:89, checked); API freshness per check run, accepted.
Task 3: complete (commits a917ae5..e269157, review clean)
Ruling 9: Task 3 minors 1 (dead turn-is-None branch), 2 (a controller failing mid-execute: rebuild the session at its cursor so it stays as it was), 3 (tests for statuses/zones/charging/charge forecast/model fields) and 4 (a per-session lock) ride along in Task 4, which edits the same files — cheaper than a later wave — cost if wrong: a slightly bigger Task 4.
Ruling 10: a manual command is accepted when a controller team is due (take over the AI's turn) — useful for design experiments, documented — cost if wrong: one check.
Task 4: dispatched (sonnet), BASE e269157
Task 4: implementer DONE e7cb428 (frontend test/build/e2e not run: only generated types changed in studio/); review dispatched (sonnet).
Ruling 11: stat questions on the live state are fine — Battle.execute drops overflows noted by questions (asked, state.overflows = state.overflows, []), so the log and replays are unaffected; is_stale recomputing content_of per view is acceptable for a local tool — cost if wrong: a slower view on large projects.
Task 5: dispatched (sonnet), BASE e7cb428 (alongside the Task 4 review)
Task 4: review Approved, 0 Critical/Important; ⚠️ API freshness covered by the implementer's clean npm check; preview/stats get the project check through Sessions→OpenProject (reviewer checked). Reviewer's overflow-divergence minor contradicts Ruling 11: Battle.execute discards overflows noted before it (battle.py execute: asked dropped on a legal command); sessions only ask questions after start — stands.
Task 4: complete (commits e269157..e7cb428, review clean)
Task 5: implementer DONE_WITH_CONCERNS dc2b3d6 (observations); review dispatched (sonnet).
Ruling 12: resource pips (spec: on the token) are drawn for a resource whose max is at most 6, a thin bar under the HP bar otherwise; added to Task 6 — cost if wrong: a visual tweak.
Ruling 13: PlayScreen uses a fixed grid (right 20rem, bottom 12rem) instead of resizable panes — simpler; the editor layout keeps its panes — cost if wrong: a later layout change.
Task 5: review Approved with 1 Important (Design-only palette actions and Alt+W live while in Play); ⚠️ autosave 400 ms lag before Start negligible; e2e per report. Fix round 1 dispatched (resume implementer).
Task 5: fix 2d91152; scoped re-review dispatched (haiku). Task 6: dispatched (sonnet), BASE 2d91152 (alongside the re-review; the fix touched only Workspace.svelte)
Task 5: fix round 1/5 (1 addressed, 0 open — Design handlers in Play; commits dc2b3d6..2d91152)
Task 5: complete (commits e7cb428..2d91152, review clean after 1 round)
Ruling 14: the battle survives switching to Design and back (the store lives above PlayScreen); it ends only on project close/switch, Restart or a new battle — the spec's stale notice exists so the designer can edit content during a battle, which the plan's 'deleted when the screen leaves Play' (Task 5) contradicted; carried into Task 7 — cost if wrong: one more open session in memory.
Task 6: implementer DONE 6b3ce1c; review dispatched (sonnet).
Task 6: review Needs fixes, 1 Important (aimless skill fires on any click); ⚠️ hit_incoming/hit_evaded exclusive (hits.py: dodged → evaded, else incoming), preview serialised by the session lock (T4 d), due computed by the server — all checked. Fix round 1 dispatched (resume implementer).
Task 6: fix a706331; scoped re-review dispatched (haiku). Task 7: dispatched (sonnet), BASE a706331
Task 6: fix round 1/5 (1 addressed, 0 open — aimless skill on click; commits 6b3ce1c..a706331)
Task 6: complete (commits 2d91152..a706331, review clean after 1 round)
Task 7: implementer DONE_WITH_CONCERNS 277c2c2 (observations: LogGroup.index is the 0-based command position, so goto(index+1) — matches the server; an event click selects subject else cause); review dispatched (sonnet). Task 8: dispatched (sonnet), BASE 277c2c2
Task 7: review Approved, 0 Critical/Important; ⚠️ play guide is Task 8; stale via GET covered by e2e; layout checked by Task 8 screenshots.
Task 7: complete (commits a706331..277c2c2, review clean)
Task 8: implementer DONE_WITH_CONCERNS a80d2cf (observations: neutral-dice preview differs from rolls by design; board cells small at 1280); review dispatched (sonnet).
Task 8: review Approved, 0 Critical/Important; ⚠️ screenshots per report; two_vs_two run-to-end covered by the earlier test's flow and duel summary (controller allowed no repeats); code-map already lists CONTROLLERS.
Task 8: complete (commits 277c2c2..a80d2cf, review clean)
Final review: dispatched (opus), range 3d784e8..a80d2cf
Final review (opus): With fixes — 0 Critical, 2 Important (play errors lose details/path; FacingPicker window arrows fire through dialogs/fields and move the board cursor), 4 new Minor; fix-now from ledger Minors: HelpOverlay ids, float ids, drop test_breakdown_matches_stat. No ruling contested; declined: in-battle controller switching (spec mock shows 'Player: Manual ▾').
Ruling 15: the final fix wave = the five fix-now items (final-fixes.md); new Minors 1-4 left (Space on a focused button, cursor cost, late failures past forget, conditions.md language mix) — the reviewer triaged them as leave — cost if wrong: small follow-ups.
Final fix wave: dispatched (sonnet), FIX_BASE a80d2cf
Final fix wave: DONE abdd732; scoped re-review dispatched (sonnet).
Final fix wave: re-review — all 5 ADDRESSED, no new breakage (commits a80d2cf..abdd732).
Final: parked — the main JS chunk is 635 kB, over the 600 kB chunkSizeWarningLimit of plan 3, so the build prints a warning — Ruling 16: the fix (load the Play screen with a dynamic import) goes to plan 5 with the next frontend touch; no second fix wave — cost if wrong: a warning on every build until then.
Final: complete (commits ac765f8..abdd732); checks run by the controller: pytest 2220, ruff/format/pyright clean, svelte-check 0, vitest 1102, build ok with the chunk warning (Ruling 16), e2e 21.
