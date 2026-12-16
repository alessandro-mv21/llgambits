# Engine phase before the studio: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** add reviving a KO unit (effect, event, auto-revive), let KO units be
aimed without a grid, close the open design points, and make events carry what
the studio needs (which reaction they come from, the chances of the hit).

**Architecture:** everything extends what exists: a new effect handler in
`effects/life.py`, a new event kind, one narrow listening exception in
`reactions.py` fed by `KnockOut`, two new fields on events filled in by
`Battle.drain` and `StartHit`, and load rules in the definitions and in
`content/validate.py`. This is the last phase that changes the logic of combat
and turns.

**Tech Stack:** Python 3.14, uv, pydantic 2.13, pytest, ruff, pyright.

**Spec:** [2026-12-16-engine-revive-design.md](../specs/2026-12-16-engine-revive-design.md),
on top of the engine specification in [docs/engine/](../../engine/coverage.md)
and its [code map](../../engine/code-map.md) (open design points 14–30 are
referred to by number).

## Global Constraints

- Branch `engine` (the engine branch, pushed and not merged); code in
  `src/engine/`, tests in `tests/engine/`.
- Imports always with the `src.` prefix.
- Checks at the end of every task: `uv run ruff check src tests`,
  `uv run ruff format src tests`, `uvx pyright src`, `uv run pytest` (one
  pytest process at a time).
- Docstrings Google style, descriptive and complete, never a diary of
  decisions. Visible text (errors, narration, reasons) in English.
- Docs: new or rewritten passages in English; Italian passages stay Italian
  unless the rule they state changes, in which case that passage is rewritten
  in English.
- Integers only; every order defined; no backwards compatibility (fingerprints
  change, replays recorded before this phase may stop checking: accepted).
- Every rule added or changed is pinned by a test with distinct values, and
  written in `docs/engine/` with a numeric example and its edge cases (spec,
  *Constraints*).
- Commit at the end of each task, with the message given and the trailer
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- A unit knocked out during its own turn and revived in the same chain: its
  turn ends anyway (the existing rule "KO during one's turn ends it" stays
  true); test in Task 4.
- A revive whose percentage rounds to 0, or that is larger than a `max_hp`
  lowered by a passive: it gives at least 1 and at most the effective maximum;
  test in Task 3.
- Several units answering the same `knocked_out`: the cause first, then the
  fallen unit, then the others, so an ally's "on KO" reaction and a Reraise
  keep a defined order; test in Task 4.
- The preview (`Battle.simulate`): its events' `reaction` indices point into
  the copied log, so the studio can resolve them, and its hit events carry the
  real chances; tests in Tasks 1 and 2.
- Documents built in Python (tuples for cells, `StrEnum` values) still load
  under strict types, while `"80"`, `true` and `100.0` for an integer fail with
  the field's path; test in Task 6.

---

### Task 1: The hit carries its chances

The events of a hit say the critical and dodge chances read when the hit
started, so the studio's preview shows the engine's numbers.

**Files:**
- Modify: `src/engine/state.py` (`Hit`, `Hit.snapshot`)
- Modify: `src/engine/events.py` (`HitSnapshot`)
- Modify: `src/engine/effects/hits.py` (`StartHit.apply`)
- Test: `tests/engine/test_hits.py`, `tests/engine/test_simulate.py`,
  `tests/engine/test_events.py`
- Docs: `docs/engine/hits.md`, `docs/engine/content.md`,
  `docs/engine/data-model.md`

**Interfaces:**
- Produces: `Hit.crit_chance: int | None = None`,
  `Hit.dodge_chance: int | None = None`; `HitSnapshot.crit_chance: int | None = None`,
  `HitSnapshot.dodge_chance: int | None = None`; `HitSnapshot.to_json()` gains
  the keys `crit_chance` and `dodge_chance`.

- [ ] **Step 1: Write the failing tests**

In `tests/engine/test_hits.py` (the `duel()` there: Boss `crit_chance` 10,
Ultima `dodge_chance` 20; `start(fight, dodge=..., crit=...)`):

```python
def chances(fight):
    return [
        (e.kind.value, e.hit.crit_chance, e.hit.dodge_chance)
        for e in fight.state.log
        if e.hit is not None
    ]


def test_every_event_of_a_hit_carries_the_chances_read_when_it_started():
    fight = duel()
    start(fight)  # dodge 57, crit 83: lands, not critical
    assert chances(fight) == [
        ("hit_incoming", 10, 20),
        ("damage", 10, 20),
        ("hit_concluded", 10, 20),
    ]


def test_an_evaded_hit_carries_its_chances_too():
    fight = duel()
    start(fight, dodge=12)
    assert chances(fight) == [("hit_evaded", 10, 20), ("hit_concluded", 10, 20)]
```

Also `test_the_dodge_chance_is_read_knowing_whether_the_hit_is_critical`: give
Ultima a passive with a modifier `dodge_chance` `add` 30 under a `hit`
condition with `critical: true`; with crit roll 5 (critical) the events carry
`dodge_chance` 50, with crit roll 83 they carry 20.

In `tests/engine/test_simulate.py` (its `duel()`: a `crit_chance` 100, b
`dodge_chance` 50):
`test_the_preview_carries_the_chances_of_the_real_hit`: the `hit_incoming` of
`fight.simulate(COMMAND).events` has `crit_chance` 100 and `dodge_chance` 50.

In `tests/engine/test_events.py`: the `DAMAGE` fixture's snapshot gets
`crit_chance=100, dodge_chance=15`; `test_the_fingerprint_is_portable` asserts
`fingerprint([DAMAGE]) == "ece65c144ecd"`, and a new
`test_the_hit_of_an_event_lists_its_chances` asserts
`canonical_json([DAMAGE.to_json()])` equals text B below. The value was
computed from the literal text with SHA-256, not from the code:

```text
[{"cause":"boss","data":{"amount":12,"element":"fire","hp":30,"immune":false,"steps":[["attack",20],["marked",40]]},"hit":{"crit_chance":100,"critical":true,"direction":"side","dodge_chance":15,"element":"fire","id":7,"skill":"slash","source":"boss","tags":["reaction"],"target":"ultima"},"kind":"damage","subject":"ultima"}]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/test_hits.py tests/engine/test_simulate.py tests/engine/test_events.py -q`
Expected: FAIL (`HitSnapshot` has no attribute `crit_chance`).

- [ ] **Step 3: Implement**

`StartHit.apply` stores on the `Hit` the `crit_chance` it reads, then the
`dodge_chance` it reads (in that order, as today); `Hit.snapshot` copies both.
While a chance is being read the snapshot passed to `stat` has it `None`; every
event of the hit has both.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS.

- [ ] **Step 5: Docs**

`hits.md`: in phase 1, a paragraph saying every event of the hit carries both
chances in its snapshot, with the numbers of the existing example (Boss 10,
Ultima 20); in *Anteprima nell'interfaccia*, that the preview reads the chances
from the events instead of recomputing them. `content.md`: the keys of `hit` in
the fingerprint section, text B and its vector. `data-model.md`: the *Colpo in
corso* row lists the two chances.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): hit events carry the crit and dodge chances"
```

---

### Task 2: Every event says which reaction it comes from

**Files:**
- Modify: `src/engine/events.py` (`Event`)
- Modify: `src/engine/battle.py` (`drain`, `_answer`, `_report_overflows`)
- Test: `tests/engine/test_cycle.py`, `tests/engine/test_simulate.py`,
  `tests/engine/test_events.py`
- Docs: `docs/engine/events-and-reactions.md`, `docs/engine/content.md`,
  `docs/engine/data-model.md`, `docs/engine/code-map.md`

**Interfaces:**
- Consumes: `HitSnapshot` of Task 1.
- Produces: `Event.reaction: int | None = None` (last field), and the key
  `reaction` in `Event.to_json()`. In `battle.py`, the tuple of reaction keys
  that rule 3 checks is renamed from `Origin` to `Lineage` (the word *origin*
  stays free for what the studio calls the origin of an event, which is this
  field).

The rule:

- `reaction` is the index in the log of the `reaction_fired` report of the
  nearest reaction the event descends from; `None` if it descends from none.
- Effects given to `drain` have `None`. The effects of a reaction that fires
  have the index of its `reaction_fired` report. Children have their
  parent's.
- Every event logged while an effect is applied has that effect's value: its
  own events, the `reaction_fired` / `reaction_blocked` reports of the
  reactions answering them, and the `numeric_overflow` reports of the effect.
- Events logged outside any effect have `None`: the `numeric_overflow` reports
  of `execute` and `consequences`, and the `battle_ended` of the effect cap.

- [ ] **Step 1: Write the failing tests**

In `tests/engine/test_cycle.py`:

```python
def test_an_event_points_at_the_report_of_the_nearest_reaction_it_comes_from():
    fight = battle(
        direction=[
            reaction(
                "battle_started",
                to(None, {"type": "set_variable", "variable": "x", "value": 1}),
                to(None, say("hello")),
            ),
            reaction("variable_changed", to(None, say("changed"))),
        ],
        variables={"x": 0},
    )
    fight.start()
    log = fight.state.log
    first, second = [
        i for i, e in enumerate(log) if e.kind is EventKind.REACTION_FIRED
    ]
    assert log[first].reaction is None
    assert log[first + 1].kind is EventKind.VARIABLE_CHANGED
    assert log[first + 1].reaction == first
    assert log[second].reaction == first
    assert [
        (e.data["lines"][0]["text"], e.reaction)
        for e in events_of(fight, EventKind.DIALOGUE)
    ] == [("changed", second), ("hello", first)]
    assert all(e.reaction is None for e in events_of(fight, EventKind.TURN_STARTED))
```

(Adapt `battle(...)`'s keywords to the helper of `test_cycle.py`; the scenario
needs the variable `x`.)

Also in `test_cycle.py`:
- `test_the_children_of_an_effect_keep_its_reaction`: a direction reaction to
  `battle_started` does `lose_hp` 100 to the only opponent (100 HP); the
  `hp_lost` and the `knocked_out` (a child of the loss) both have the index of
  that reaction's report; the `battle_ended` that follows has `None`.
- `test_a_blocked_report_has_the_reaction_of_the_effect_it_answers`: in the
  existing counter-loop case of rule 3, the `reaction_blocked` report has the
  same `reaction` as the event it answers.

In `tests/engine/test_simulate.py`,
`test_the_reactions_of_a_preview_point_into_its_own_log`: b has a passive
reaction to `hit_taken` that says `"ouch"`; for
`sim = fight.simulate(COMMAND)`, the dialogue in `sim.events` has a `reaction`
`r` with `sim.state.log[r].kind is EventKind.REACTION_FIRED`, and `r` is at
least the length of the real log.

In `tests/engine/test_events.py`, every expected canonical text gains
`"reaction":null` between `"kind"` and `"subject"`; `DAMAGE` gets
`reaction=3`. New vectors (computed from the literal texts with SHA-256):

| Events | Fingerprint |
|---|---|
| `[STEP, SAY]` (text A) | `0f5ae3a25121` |
| `[DAMAGE]` (text B with `"reaction":3`) | `d9be8c157aa7` |
| the `unit_turned` of `test_an_enum_in_the_data_is_fingerprinted_by_its_value` | `0c9807e2a1d3` |
| the escaped dialogue of `test_strings_are_escaped_the_way_json_does_and_nothing_more` | `90a3e7e3c255` |
| `[]` | `4f53cda18c2b` (unchanged) |

Text A:

```text
[{"cause":null,"data":{"from":[3,4],"to":[3,3]},"hit":null,"kind":"step","reaction":null,"subject":"ramza"},{"cause":null,"data":{"id":"intro","lines":[{"speaker":"Narratore","text":"Città","unit":null}]},"hit":null,"kind":"dialogue","reaction":null,"subject":null}]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/test_cycle.py tests/engine/test_simulate.py tests/engine/test_events.py -q`
Expected: FAIL (`Event` has no attribute `reaction`).

- [ ] **Step 3: Implement**

The queue of `drain` holds a small frozen dataclass
`Pending(effect: Effect, lineage: Lineage, reaction: int | None)`;
`_answer(event, lineage, reaction) -> list[Pending]` logs
`dataclasses.replace(event, reaction=reaction)` and builds its reports with the
same value; `_report_overflows(reaction: int | None = None)`. Existing tests
that compare whole events descending from a reaction get the expected index;
do not weaken them to kinds.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS.

- [ ] **Step 5: Docs**

`events-and-reactions.md`: a new English subsection under *Il ciclo*, "Which
reaction an event comes from", with the rule above and the log of the first
test as its example (indices included); rename "origin" to "lineage" where the
English pseudo-code of the cycle uses it, and add one sentence where rule 3 is
explained saying that the *origine* of rule 3 is called *lineage* in the code.
`content.md`: six keys per event, text A, text B with `"reaction":3`, the
vector table above. `data-model.md`: the *Event* row. `code-map.md`: the row of
`events.py` and of `battle.py` in the module map.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): every event names the reaction it comes from"
```

---

### Task 3: The `revive` effect and the `revived` event

**Files:**
- Modify: `src/engine/defs/effects.py` (`ReviveEffect`, `_EFFECTS`, the
  `EffectDef` union, `SkillEffectEntry._fits_in_a_skill`)
- Modify: `src/engine/events.py` (`EventKind.REVIVED`, the `why` list of
  `EFFECT_SKIPPED`)
- Modify: `src/engine/defs/reactions.py` (`TRIGGER_EVENTS`)
- Modify: `src/engine/effects/life.py` (`revive` handler)
- Modify: `src/engine/describe.py` (narration of `revived`)
- Create: `tests/engine/test_revive.py`
- Test: `tests/engine/defs/test_effects.py`, `tests/engine/test_describe.py`
- Docs: `docs/engine/direction.md`, `docs/engine/events-and-reactions.md`,
  `docs/engine/resources-and-statuses.md`, `docs/engine/code-map.md`

**Interfaces:**
- Consumes: `Event.reaction` (Task 2) only through existing helpers.
- Produces: `ReviveEffect(_HpEffect)` with `type: Literal["revive"]`;
  `EventKind.REVIVED = "revived"` (cause: the source of the effect, if any;
  subject: the unit; data: `amount`, `hp`); `@handles("revive") def
  revive(state: BattleState, effect: ReviveEffect, call: Call) -> Applied` in
  `effects/life.py`; the skip reason `not_ko`.

The rule:

- Only a KO unit is revived. Any other recipient (fighting, exited, in the
  reserve) gives `effect_skipped` with `why: not_ko` and changes nothing.
- The hit points are `amount`, or `max_hp_percent` of the effective `max_hp`
  (rounded down, as for `heal`), then at least 1 and at most the effective
  `max_hp`.
- The unit goes back on the field on its own cell, with no statuses, its
  facing and resources as they were, and readiness 0 on the timeline (inserted
  like a reinforcement's). Its passives hear `revived` (they never stopped
  existing; `born` is not reset). A pending extra turn is taken when its turn
  comes, since the unit fights again.
- A skill entry with `revive` must say `alive: false` (load error otherwise:
  `revive needs alive=false: it only acts on knocked out units`).
- Narration: `"<subject> is revived[ by <cause>] (<hp> HP)"`.

- [ ] **Step 1: Write the failing tests**

`tests/engine/test_revive.py`, with a fixture `arena(**fields)`: a (player,
(0, 0)), b (opponent, (1, 0), `max_hp` 60, a passive `rally` that answers
`revived` with role `subject` by saying `"back"`), c (opponent, (4, 4)); a
resource `ap` for all units; `fallen(fight, unit="b")` that sets its hit
points to 0 and drains `KnockOut(unit, None)`; and `spoken(fight)`, the texts
of the dialogue events in order. Each test adds the passives, statuses or
`boss` flag it needs to this fixture.

```python
def test_revive_brings_a_knocked_out_unit_back_on_its_cell():
    fight = arena()
    b = fight.state.units["b"]
    facing, resources = b.facing, deepcopy(b.resources)
    fallen(fight)
    do(fight, {"type": "revive", "max_hp_percent": 25})
    assert (b.unit_state, b.hp, b.position) == (UnitStatus.ON_FIELD, 15, (1, 0))
    assert (b.facing, b.resources, b.statuses) == (facing, resources, [])
    assert fight.state.timeline.readiness["b"] == 0
    revived = events_of(fight, EventKind.REVIVED)
    assert [(e.cause, e.subject, dict(e.data)) for e in revived] == [
        ("a", "b", {"amount": 15, "hp": 15})
    ]
    assert spoken(fight) == ["back"]


@pytest.mark.parametrize(
    ("effect", "hp"),
    [
        ({"amount": 7}, 7),
        ({"amount": 100}, 60),
        ({"max_hp_percent": 1}, 1),  # 1% of 60 is 0: at least 1
    ],
)
def test_revive_gives_at_least_one_and_at_most_the_maximum(effect, hp):
    ...


def test_revive_stops_at_the_effective_maximum():
    # b with a passive "brittle" (max_hp add -20): amount 100 gives 40
    ...


@pytest.mark.parametrize(
    ("unit_state", "hp"),
    [(UnitStatus.ON_FIELD, 30), (UnitStatus.EXITED, 0), (UnitStatus.RESERVE, 60)],
)
def test_only_a_knocked_out_unit_is_revived(unit_state, hp):
    # effect_skipped {"effect": "revive", "recipient": "b", "why": "not_ko"},
    # no revived event, b unchanged
    ...
```

Also in `test_revive.py`:
- `test_a_revived_unit_takes_its_pending_extra_turn`: battle started, a's
  turn; `extra_turn` to b, then b knocked out by `lose_hp` 100, then `revive`
  `amount` 10 on b; after `EndTurnCommand(unit="a")` the next `turn_started`
  has subject b and `extra` true.
- `test_a_skill_revives_a_fallen_ally`: a has `raise` (reach 1,
  `to: units`, `sides: [ally]`, `alive: false`, `revive` 50%); ally d at
  (0, 1) is KO; `SkillCommand(unit="a", skill="raise", aim=(0, 1))` gives d 50
  of its 100 HP.

In `tests/engine/defs/test_effects.py`:
`test_revive_in_a_skill_needs_alive_false` (with `sides: [ally]` and no
`alive`, validation fails with the message above; with `alive: false` it
loads).

In `tests/engine/test_describe.py`: the `revived` cases of `test_lines`, with
and without a cause (`"Bea is revived by Ann (30 HP)"`, `"Bea is revived
(30 HP)"`, using the names of that file).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/test_revive.py tests/engine/defs/test_effects.py tests/engine/test_describe.py -q`
Expected: FAIL (`unknown effect: expected a type among ...`).

- [ ] **Step 3: Implement** the definition, the event kind, the trigger event,
the handler (reusing `_hp_amount`), the skill entry rule and the narration
template. `revive` is not in `NEEDS_FIGHTING_RECIPIENT`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS (the schema and narration coverage tests pick up the new kind).

- [ ] **Step 5: Docs**

`direction.md`, §5 (units on the field, KO, exited, in the reserve): the
`revive` effect in English, with the example of the first test (60 max HP,
25% → 15 HP, readiness 0) and the edge cases (not KO → `not_ko`; at least 1
HP; effective maximum; pending extra turn; passives hear `revived`).
`events-and-reactions.md`: the `revived` row of the vocabulary table and the
trigger list; `not_ko` among the reasons of `effect_skipped`.
`resources-and-statuses.md`: `revive` with `heal` and `lose_hp` in the line
on percentages. `code-map.md`: the row of `effects/life.py`.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): revive a knocked out unit"
```

---

### Task 4: A unit hears its own KO

**Files:**
- Modify: `src/engine/state.py` (`BattleState.fallen_statuses`, `Turn.knocked_out`)
- Modify: `src/engine/effects/life.py` (`KnockOut.apply`)
- Modify: `src/engine/reactions.py` (`listeners`, `_unit_listeners`)
- Modify: `src/engine/battle.py` (`drain`, `consequences`)
- Test: `tests/engine/test_revive.py`
- Docs: `docs/engine/events-and-reactions.md`, `docs/engine/commands.md`,
  `docs/engine/direction.md`, `docs/engine/code-map.md`

**Interfaces:**
- Consumes: `revive` (Task 3).
- Produces: `BattleState.fallen_statuses: dict[str, list[StatusInstance]]`,
  emptied by `drain` before each effect; `Turn.knocked_out: bool = False`;
  `_unit_listeners(state, unit, statuses=None)` (None: the unit's own).

The rule:

- When `knocked_out` is answered, its subject is listed right after its cause
  (where the subject always goes), although it no longer fights, with its
  passives and the statuses it had just before the KO, in their usual order.
  Of these, only the reactions whose trigger is `knocked_out` with role
  `subject` can fire; everything else about them (filters, limits, condition,
  rule 3) is as usual. Their keys and `me` are as if the statuses were still
  there; the conditions see the unit as it is now (KO, no statuses).
- `KnockOut.apply` records the statuses in `fallen_statuses` before
  `withdraw` removes them, so the log order does not change: `knocked_out`,
  its reports, the `status_removed`, the `charge_canceled`, then the effects of
  the reactions (a revive).
- The outcome is checked only after the chain (as today), so a unit revived in
  the chain of its KO keeps its team in the battle, a boss included.
- A unit knocked out during its own turn loses the rest of the turn even if it
  is revived in the same chain: `KnockOut` sets `Turn.knocked_out`, and
  `consequences` closes such a turn.
- A dying unit still does not hear the damage that takes it to 0 (point 21).

- [ ] **Step 1: Write the failing tests**

In `tests/engine/test_revive.py`, statuses and passives:

```python
RERAISE = {
    "id": "reraise",
    "name": "Reraise",
    "reactions": [
        reaction(
            {"event": "knocked_out", "role": "subject"},
            to("bearer", {"type": "revive", "max_hp_percent": 25}),
        )
    ],
}
AUTO_LIFE = {
    "id": "auto_life",
    "name": "Auto-life",
    "reactions": [
        reaction(
            {"event": "knocked_out", "role": "subject"},
            to("bearer", {"type": "revive", "amount": 10}),
            limit="once_per_battle",
        )
    ],
}


def test_a_reraise_status_revives_its_bearer_after_the_knock_out():
    fight = arena()
    do(fight, {"type": "apply_status", "status": "reraise", "turns": None})
    start = len(fight.state.log)
    do(fight, {"type": "lose_hp", "amount": 100})
    assert seen(fight, start) == [
        ("hp_lost", "b"),
        ("knocked_out", "b"),
        ("status_removed", "b"),
        ("revived", "b"),
        ("dialogue", None),  # b's passive rally answers revived
    ]
    revived = events_of(fight, EventKind.REVIVED)[0]
    assert (revived.cause, revived.data["hp"]) == ("a", 15)  # a applied it
    assert fight.state.units["b"].statuses == []
```

Also:
- `test_auto_life_revives_once_per_battle`: b with `auto_life`; the first
  `lose_hp` 100 leaves b on the field with 10 HP; the second leaves it KO and
  adds no `revived`.
- `test_a_boss_revived_in_the_chain_of_its_knock_out_keeps_the_battle_going`:
  b is a boss with `auto_life`, c is an opponent; battle started; `lose_hp`
  100 on b, then `consequences()`: no outcome; a second time: victory with
  reason `objective`.
- `test_the_fallen_unit_hears_only_its_own_knock_out_as_subject`: b and c
  both have a passive `mourn` that answers `knocked_out` with the default
  role `any`, and b has a status `echo` that answers `status_removed` with
  role `subject`; when b falls, the only `reaction_fired` is
  `c/passive/mourn/0`.
- `test_who_answers_a_knock_out_cause_first_then_the_fallen_unit_then_the_others`:
  a and c have `mourn`, b has `reraise` (applied by a); `lose_hp` 100 on b
  with source a; the `reaction_fired` instances are, in order,
  `a/passive/mourn/0`, `b/status/<its number>/0`, `c/passive/mourn/0`.
- `test_a_unit_knocked_out_and_revived_during_its_own_turn_loses_the_rest_of_it`:
  battle started, a's turn, a has `auto_life`; `lose_hp` 100 on a (recipient
  and source a), then `consequences()`: a is on the field with 10 HP and back
  on the timeline, its turn has been closed (`turn_ended` for a) and the turn
  now being played belongs to another unit.
- `test_reactions_to_lethal_damage_cannot_save_the_target` and
  `test_bearers_out_of_the_fight_and_newborns_do_not_listen` stay as they are.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/test_revive.py -q`
Expected: FAIL (no `revived` after the knock out).

- [ ] **Step 3: Implement** `fallen_statuses` (recorded by `KnockOut`,
emptied by `drain` next to `state.overflows`), the listing exception in
`listeners`, and `Turn.knocked_out` (set by `KnockOut` when the unit is the
one in turn; `consequences` treats it like a skipped turn).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS.

- [ ] **Step 5: Docs**

`events-and-reactions.md`: who listens (in English, where the listeners and
their order are described): the exception, the log order, the example of the
Reraise test (25% of 60 → 15 HP, cause a), and edge cases (role `any` does not
hear it; `once_per_battle` auto-life; the outcome after the chain; point 21
unchanged). `commands.md`, *Casi limite*: the line "KO o uscita durante il
proprio turno" in English, adding that a revive in the same chain does not
give the turn back. `direction.md` §4 (objectives): one sentence on the boss
revived in the chain of its KO. `code-map.md`: the row of `reactions.py`.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): a unit's statuses and passives hear its own knock out"
```

---

### Task 5: KO units can be aimed without a grid

Open points 14, 15 and 16.

**Files:**
- Modify: `src/engine/targeting.py` (`in_reach`, a public
  `on_the_board(unit: UnitState) -> bool` replacing `_ON_THE_BOARD` at its uses)
- Modify: `src/engine/effects/skills.py` (`use_skill` without a grid)
- Modify: `src/engine/commands.py` (`_aim_problem`)
- Test: `tests/engine/test_gridless.py`, `tests/engine/test_counters.py`,
  `tests/engine/test_skill_use.py`, `tests/engine/test_targeting.py`
- Docs: `docs/engine/space.md`, `docs/engine/timeline.md`,
  `docs/engine/commands.md`

**Interfaces:**
- Consumes: `revive` (Task 3), for the gridless revive test.
- Produces: `on_the_board(unit)`: true for a unit on the field or KO.

The rule:

- Without a grid a unit aim is in reach if the unit is on the field or KO;
  exited and reserve units cannot be aimed at (`"<id>" cannot be targeted`).
  Recipients are still filtered by `alive`, so an `alive: true` skill aimed at
  a KO unit is refused with `"<id>" reaches no one`.
- `use_skill` from a reaction behaves the same in both modes: a KO recipient
  is aimed at and the skill is announced with no recipients (its `skill_used`
  is heard); a recipient that has exited or is in the reserve gives
  `no_recipient`.
- A charge aimed at a unit that then goes KO resolves on it with its
  `alive: false` effects only (as on a grid, where the KO unit keeps its cell);
  one aimed at a unit that has exited reaches no one. Reach is not checked
  again at resolution (unchanged).
- Without a grid, an `all` skill given a target is refused with
  `this skill takes no target` (with a grid the message stays
  `this skill aims at its user`).

- [ ] **Step 1: Write the failing tests**

- `test_gridless.py`: replace
  `test_a_unit_that_is_knocked_out_or_has_left_cannot_be_aimed_at` with
  `test_a_knocked_out_unit_can_be_aimed_at_but_one_that_has_left_cannot`: add
  to the arena a skill `raise` (`to: units`, `sides: [ally]`, `alive: false`,
  `revive` `amount` 5) given to mira; after `knock_out(fight, "ivy")`,
  `aims_for(state, "mira", "raise") == ["ivy"]` and executing it revives ivy
  with 5 HP; after `knock_out(fight, "zed")`,
  `SkillCommand(unit="mira", skill="strike", target="zed")` raises
  `IllegalCommand` matching `'"zed" reaches no one'`; after abe exits, the
  same with `target="abe"` matches `'"abe" cannot be targeted'`; the checks on
  `aims_for`, `recipients_for` and `skill_problem` for the units that are gone
  stay.
- `test_gridless.py`: `test_a_charge_aimed_at_a_unit_that_goes_down_reaches_it_only_with_alive_false_effects`
  (a charge with one `alive: true` damage and one `alive: false`
  `apply_status`; the target goes KO before it resolves: only the status
  applies), unless an existing test already pins it.
- `test_counters.py`: replace
  `test_without_a_grid_a_recipient_that_does_not_fight_is_out_of_reach` with
  `test_without_a_grid_a_knocked_out_recipient_is_aimed_at_and_reaches_no_one`
  (same expectations as the grid test
  `test_a_knocked_out_recipient_still_has_a_cell_and_the_skill_reaches_no_one`)
  and `test_without_a_grid_a_recipient_that_has_left_gives_no_recipient`
  (`{"effect": "use_skill", "recipient": "foe", "why": "no_recipient"}`; the
  `nova` case stays).
- `test_skill_use.py`: the gridless `ping` cases expect
  `this skill takes no target`; the gridless `"froggit" cannot be targeted`
  cases for a KO froggit expect `"froggit" reaches no one`.
- `test_targeting.py`: `candidate_aims` without a grid lists KO units and not
  exited or reserve ones, in the order of the scenario.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/test_gridless.py tests/engine/test_counters.py tests/engine/test_skill_use.py tests/engine/test_targeting.py -q`
Expected: FAIL on the replaced tests.

- [ ] **Step 3: Implement** the reach rule, the `use_skill` rule and the
message.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS.

- [ ] **Step 5: Docs**

`space.md`: the paragraph "Two consequences of the table" rewritten (KO units
can be aimed at in both modes); the *Mira* row of the table if needed.
`timeline.md`, *Carica*: the gridless bullet in English, as in the rule above.
`commands.md`: the aim checks and their messages, if listed there.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): knocked out units can be aimed at without a grid"
```

---

### Task 6: Load rules and the design decisions

Open points 27, 29, 30, `enter` outside the reserve, the `incendiario`
fixture, and code-map's list of decisions.

**Files:**
- Modify: `src/engine/content/loading.py` (strict validation)
- Modify: `src/engine/content/schema.py` (module docstring)
- Modify: `src/engine/content/validate.py` (`_effect`, `_enter`)
- Modify: `src/engine/defs/effects.py` (`SkillEffectEntry._fits_in_a_skill`)
- Modify: `tests/engine/fixtures/content/scenarios/incendiario.json`
- Test: `tests/engine/content/test_loading.py`,
  `tests/engine/content/test_validate.py`, `tests/engine/defs/test_effects.py`,
  `tests/engine/test_targeting.py`, `tests/engine/test_spec_examples.py`
- Docs: `docs/engine/code-map.md`, `docs/engine/coverage.md`,
  `docs/engine/content.md`, `docs/engine/resources-and-statuses.md`

**Interfaces:**
- Produces: nothing new for other code; `build_catalog` refuses more.

The rules:

- **30, strict types:** each document is validated as
  `KINDS[kind].model_validate_json(json.dumps(fields), strict=True)`. In JSON
  mode strict pydantic still takes arrays for cells and strings for enums, but
  refuses `"80"`, `true` and `100.0` for an integer and `1` for a boolean.
  `Def` itself stays lax, so definitions built in code are unaffected.
- **27:** an `apply_status` whose `charges` exceed the status's `charges` is a
  load error at `charges`: `status "<id>" holds at most <n> charges`. Applying
  again still caps at the maximum at run time.
- **29:** in a skill entry with `to: cells` or `to: user`, writing `sides` or
  `alive` is a load error: `sides is only for to=units`, `alive is only for
  to=units` (written means present in `model_fields_set`).
- **`enter`:** naming a unit that is not in the scenario's reserve is a load
  error at `unit`: `unit "<id>" is not in the reserve of scenario "<id>"`.
- **Fixture:** the second direction reaction of `incendiario` adds
  `{"compare": {"quantity": "hp", "of": "boss"}, "op": ">", "value": 0}` to its
  `all`, so a boss taken to 0 in one blow says nothing (the rule "`unit_state:
  on_field` holds at 0 HP before the KO is applied" stays).

- [ ] **Step 1: Write the failing tests**

```python
# tests/engine/content/test_loading.py
@pytest.mark.parametrize("value", ["80", True, 100.0])
def test_a_value_of_the_wrong_type_is_a_load_error(value):
    with pytest.raises(ContentErrors) as raised:
        make_catalog(
            units=[{"id": "goblin", "name": "Goblin", "stats": stats(max_hp=value)}]
        )
    assert [(e.path, e.field) for e in raised.value.errors] == [
        ("units/goblin.json", "stats.max_hp")
    ]
```

(Use the attribute names of `ContentErrors` / `ContentError` as they are.)
Also `test_cells_and_enums_load_from_json_values`: a scenario with a
reinforcement cell written as a tuple and a team as `Team.OPPONENT` loads.

- `test_validate.py`: `test_charges_above_the_maximum_of_the_status_are_an_error`
  (status `shield` with `charges` 3: `apply_status` with 4 is refused at
  `...effect.charges` with `status "shield" holds at most 3 charges`, 3
  loads); `test_entering_a_unit_that_is_not_in_the_reserve_is_an_error` (units
  a, b; reserve r; a direction `enter` of b is refused at `...effect.unit`
  with `unit "b" is not in the reserve of scenario "test"`; of r loads).
- `defs/test_effects.py`: `test_sides_and_alive_are_only_for_units`
  (parametrized on `to: cells` with `create_zone` and `to: user` with
  `dialogue`, each with `sides` and with `alive`).
- `test_targeting.py`: delete
  `test_an_entry_on_cells_has_no_unit_recipients_even_with_sides` (now a load
  error, pinned above).
- `test_spec_examples.py`: `test_the_boss_knocked_out_in_one_blow_says_nothing`
  (boss at 30 HP before the first attack, which deals 30: the boss is KO and
  there is no `dialogue` and no `fury`).

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/engine/content tests/engine/defs/test_effects.py tests/engine/test_spec_examples.py -q`
Expected: FAIL on the new tests.

- [ ] **Step 3: Implement** the four rules and the fixture change. Fix any
existing test or fixture that relied on coercion by writing the right type.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest tests/engine -q`
Expected: PASS.

- [ ] **Step 5: Docs**

`code-map.md`: *Open design points* becomes *Design decisions* (dated 16
December): the introduction says they are decided; each point keeps its
number and gets a "Rule:" line (what the code does now) and "Pinned:" (tests),
with 14, 15, 16, 27, 29, 30 as changed, the new `enter` rule and the
`unit_state` rule of the fixture; add an entry for the listening exception of
Task 4 next to 21. `coverage.md`: revive leaves *Fuori perimetro* and gets a
row in the coverage table (in English). `content.md`, *Validazione*: strict
types and the new load errors. `resources-and-statuses.md`: the line
"Charges are capped from the first application" becomes "written above the
maximum is a load error; applying again caps at the maximum". `schema.py`: the
docstring sentence on coercion now says loading is strict.

- [ ] **Step 6: Checks and commit**

```bash
git add src/engine tests/engine docs/engine
git commit -m "feat(engine): stricter content loading and the design decisions"
```
