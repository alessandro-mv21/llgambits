# SDD ledger — plan: docs/superpowers/plans/2026-12-16-engine-revive.md

Spec: docs/superpowers/specs/2026-12-16-engine-revive-design.md (reachable).
Branch: engine. Plan committed in 7c7a07f. User asked to save tokens:
implementers and task reviewers on sonnet, final review on opus.

## Pre-flight scan

| Pair / task | Shared | Produces vs consumes | Finding |
|---|---|---|---|
| T1–T2 | events.py, test_events.py, test_simulate.py | T1 HitSnapshot chances; T2 adds Event.reaction | vector B: T1 ece65c144ecd, T2 d9be8c157aa7 (text B + reaction 3): consistent |
| T2–T4 | battle.py | T2 Pending/Lineage in drain; T4 clears fallen_statuses per effect, Turn.knocked_out in consequences | consistent |
| T3–T4 | life.py, test_revive.py, events.py | T3 revive + arena fixture; T4 KnockOut + extends fixture | arena's b has passive rally (answers revived): T4 order test sees an extra report after the revive — see Ruling 2 |
| T3–T5 | revive effect | T5 gridless raise uses revive | consistent |
| T3–T6 | defs/effects.py SkillEffectEntry | T3 revive needs alive=false; T6 alive/sides only for to=units | to=user revive: T3 demands alive=false, T6 forbids it — see Ruling 1 |
| T5–T6 | test_targeting.py | T5 adds candidate_aims cases; T6 deletes one test | no conflict |
| T1,T2,T3,T4,T6 | docs/engine/code-map.md, content.md | additive rows; T6 rewrites open points | no conflict |
| T1 | — | tests vs code | consistent |
| T2 | — | tests vs code | consistent (battle() helper keywords to adapt, stated) |
| T3 | — | tests vs code | consistent |
| T4 | — | tests vs code | see Ruling 2 |
| T5 | — | tests vs code | consistent |
| T6 | — | tests vs code | consistent |

Ruling 1: in T3 the skill-entry check is "revive needs to=units and alive=false", message `revive needs to=units with alive=false: it only acts on knocked out units` — a to=user revive can never act (the user is fighting) and T6 forbids alive on to=user — if wrong, one message string to change.
Ruling 2: in T4's order test, compare only the reaction_fired reports whose `event` is the index of the knocked_out — the later report of b's rally (answering revived) is not part of the KO's answer — if wrong, a test assertion to widen.

## Tasks
Task 1: dispatched (base 7c7a07f, implementer sonnet)
Task 1: implemented c8f0d12 (implementer a4938f2f), review dispatched
Task 1: complete (commits 7c7a07f..c8f0d12, review clean). Minor parked: StartHit.apply docstring lacks a sentence on storing the chances; hits.md "it" ambiguous; no test pins None-while-read.
Task 2: dispatched (base c8f0d12, implementer sonnet a9d996d1)
Task 2: implemented d077eb8, review dispatched
Task 2: complete (commits c8f0d12..d077eb8, review clean). Minor parked: events.py to_json docstring wrap.
Task 3: dispatched (base d077eb8, implementer sonnet aba7b3d1, Ruling 1 passed in dispatch)
Task 3: implemented 12b7cb0 (trailer Sonnet 5.5: accurate attribution, kept), review dispatched
Task 3: complete (commits d077eb8..12b7cb0, review clean). Minor parked: SkillEffectEntry docstring wrap; statuses==[] vacuous (covered by Task 4 Reraise test); born-not-reset untested; max_hp floor is 1 (stat limits) so clamp fine.
Task 4: dispatched (base 12b7cb0, implementer sonnet aa7aed40, Ruling 2 passed in dispatch)
Task 4: implemented cbf4bb7, review dispatched
Task 4: complete (commits 12b7cb0..cbf4bb7, review clean). Minor parked: reactions.py literal "knocked_out" vs EventKind value; thin lost-turn test; role-exclusion test passed pre-change.
Task 5: dispatched (base cbf4bb7, implementer sonnet a364cb93)
Task 5: implemented 535ee0a (concerns: charge test uses heal+revive since apply_status skips KO — plan defect, accepted; raise listed on living allies — same as grid, accepted), review dispatched
Task 5: complete (commits cbf4bb7..535ee0a, review clean). Minor parked: in_reach docstring duplicate sentence; exited-target charge not tested with alive:false entry; commands.py:271 'if grid'.
Task 6: dispatched (base 535ee0a, implementer sonnet a7a19b18)
Task 6: implemented 41156e7 (concerns: fixture test numbers changed — plan defect, accepted; stale #open-design-points links in docs/README.md, scratchpad/Note.md — to final fix wave), review dispatched
Task 6: complete (commits 535ee0a..41156e7, review clean). Minor parked: point 32 pinned test could also cite targeting test; json.dumps TypeError theoretical; stale anchors docs/README.md:19, scratchpad/Note.md:40.
Final review: dispatched on opus (range 7c7a07f..41156e7)
Final review: With fixes. Findings in final-findings.md (2 Important docs/test, 8 Minor). Fix wave dispatched (sonnet).
Fix wave: 46d9832 (2316 passed). Re-review dispatched.
Re-review: Approved (all 10 addressed). Ruling: hits.md cosmetic line wrapping (~185-189, ~211) and one long test name left as they are — cosmetic, ruff passes — if wrong, a re-wrap.
Ruling: the design consequence of finding 1 (a unit Reraised by a lethal hit hears that hit's hit_concluded and takes the rest of the skill) kept as the spec implies and documented, raised to the user — if wrong, a rule change (e.g. defer auto-revive) in a later phase.
Final checks at 46d9832: ruff clean, format clean, pyright 0, pytest 2316 passed 1 skipped.
