"""The worked examples of the specification, replayed from real content files.

The files are in `fixtures/content/` and the numbers are those of the
examples in docs/engine: events and reactions (Incendiario), resources and
statuses (the break bar) and space (behind Wiegraf). The numbers in the
assertions come from the documents; when one differs, the engine or the
fixture is wrong, never the number.

The dice are scripted: a hit draws its dodge, its damage roll and its
critical in that order, and `run` gives every command the same numbers unless
a test says otherwise.
"""

import json
import shutil
from pathlib import Path

import pytest

from src.engine.battle import Battle
from src.engine.content.loading import load_catalog
from src.engine.defs.base import Direction, Facing, UnitStatus
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.events import LOG_ONLY, Event, EventKind
from src.engine.stats import stat
from tests.engine.helpers import ScriptedDice

CONTENT = Path(__file__).parent / "fixtures" / "content"
CATALOG = load_catalog([CONTENT])


def battle(scenario_id, catalog=CATALOG):
    fight = Battle.create(catalog, scenario_id, seed=1)
    fight.start()
    return fight


def run(fight, command, percents=(90, 90), rolls=(100,)):
    fight.state.dice = ScriptedDice(percents, rolls)
    mark = len(fight.state.log)
    fight.execute(command)
    return [e for e in fight.state.log[mark:] if e.kind not in LOG_ONLY]


def of_kind(events: list[Event], kind: EventKind) -> list[Event]:
    return [e for e in events if e.kind == kind]


def changes_of_resources(events):
    return [
        (
            e.subject,
            e.data["resource"],
            e.data["before"],
            e.data["after"],
            e.data["reason"],
        )
        for e in of_kind(events, EventKind.RESOURCE_CHANGED)
    ]


def attack_incendiario(fight):
    return run(fight, SkillCommand(unit="incendiario", skill="attack", aim=(1, 0)))


def test_incendiario_follows_the_four_rules():
    fight = battle("incendiario")
    events = attack_incendiario(fight)
    damage = next(e for e in events if e.kind == EventKind.DAMAGE)
    assert (damage.data["amount"], damage.data["hp"]) == (40, 30)
    after = events[events.index(damage) + 1 :]
    assert [
        (e.kind.value, e.data.get("status") or e.data.get("id")) for e in after
    ] == [
        ("status_applied", "burn"),
        ("status_removed", "mark"),
        ("dialogue", "boss_half"),
        ("status_applied", "fury"),
        ("hit_concluded", None),
    ]
    assert after[1].data["reason"] == "consumed"
    run(fight, EndTurnCommand(unit="incendiario"))
    events = run(fight, SkillCommand(unit="incendiario", skill="attack", aim=(1, 0)))
    assert [
        (e.data["amount"], e.data["hp"]) for e in events if e.kind == EventKind.HEAL
    ] == [(15, 45)]


def test_the_boss_knocked_out_in_one_blow_says_nothing():
    fight = battle("incendiario")
    hero = fight.state.units["incendiario"]
    hero.stats = hero.stats.model_copy(update={"attack": 30})
    boss = fight.state.units["boss"]
    boss.hp = 60
    events = attack_incendiario(fight)
    assert [d.data["amount"] for d in of_kind(events, EventKind.DAMAGE)] == [60]
    assert boss.hp == 0 and boss.unit_state is UnitStatus.KO
    assert of_kind(events, EventKind.DIALOGUE) == []
    assert of_kind(events, EventKind.STATUS_APPLIED) == []
    assert [s.status for s in boss.statuses] == []


def test_the_boss_after_the_first_hit_has_burn_for_three_turns_and_a_permanent_fury():
    fight = battle("incendiario")
    attack_incendiario(fight)
    boss = fight.state.units["boss"]
    assert [(s.status, s.turns) for s in boss.statuses] == [("burn", 3), ("fury", None)]
    assert boss.hp == 30
    assert stat(fight.state, "boss", "attack") == 13


def test_the_second_hit_is_not_doubled_and_the_direction_does_not_repeat():
    fight = battle("incendiario")
    attack_incendiario(fight)
    between = run(fight, EndTurnCommand(unit="incendiario"))
    events = attack_incendiario(fight)
    damage = of_kind(events, EventKind.DAMAGE)
    assert [(d.data["amount"], d.data["hp"]) for d in damage] == [(20, 10)]
    for later in (between, events):
        assert of_kind(later, EventKind.DIALOGUE) == []
        assert of_kind(later, EventKind.STATUS_APPLIED) == []
    assert fight.state.units["incendiario"].hp == 45


def test_healing_fire_heals_again_on_the_next_turn():
    fight = battle("incendiario")
    attack_incendiario(fight)
    run(fight, EndTurnCommand(unit="incendiario"))
    attack_incendiario(fight)
    run(fight, EndTurnCommand(unit="incendiario"))
    events = attack_incendiario(fight)
    assert [
        (e.data["amount"], e.data["hp"]) for e in of_kind(events, EventKind.HEAL)
    ] == [(15, 60)]


def test_healing_fire_fires_once_in_a_turn_however_many_hits_there_are(tmp_path):
    root = tmp_path / "content"
    shutil.copytree(CONTENT, root)
    half_blow = {"sides": ["enemy"], "effect": {"type": "damage", "power": 50}}
    (root / "skills" / "double_blow.json").write_text(
        json.dumps(
            {
                "format": 2,
                "id": "double_blow",
                "name": "Double Blow",
                "max_distance": 1,
                "effects": [half_blow, half_blow],
            }
        )
    )
    path = root / "scenarios" / "incendiario.json"
    scenario = json.loads(path.read_text())
    scenario["units"][0]["skills"] = ["attack", "double_blow"]
    path.write_text(json.dumps(scenario))
    fight = battle("incendiario", load_catalog([root]))
    attack_incendiario(fight)
    run(fight, EndTurnCommand(unit="incendiario"))
    events = run(
        fight,
        SkillCommand(unit="incendiario", skill="double_blow", aim=(1, 0)),
        percents=(90, 90, 90, 90),
        rolls=(100, 100),
    )
    assert [d.data["hp"] for d in of_kind(events, EventKind.DAMAGE)] == [20, 10]
    assert [
        (e.data["amount"], e.data["hp"]) for e in of_kind(events, EventKind.HEAL)
    ] == [(15, 45)]


def break_bar_after_the_blow():
    fight = battle("break_bar")
    events = run(fight, SkillCommand(unit="hero", skill="heavy_blow", aim=(1, 0)))
    return fight, events


def test_the_break_bar():
    fight, events = break_bar_after_the_blow()
    assert changes_of_resources(events) == [
        ("hero", "ap", 4, 2, "cost"),
        ("boss", "break", 8, 10, "gain"),
        ("boss", "break", 10, 0, "set"),
    ]
    # Cost first, then the hit, then the gain; Rottura stuns before it empties.
    assert [
        (e.kind.value, e.data.get("status") or e.data.get("resource")) for e in events
    ] == [
        ("resource_changed", "ap"),
        ("skill_used", None),
        ("hit_incoming", None),
        ("damage", None),
        ("hit_concluded", None),
        ("resource_changed", "break"),
        ("status_applied", "stunned"),
        ("resource_changed", "break"),
    ]
    events = run(fight, EndTurnCommand(unit="hero"))
    assert [
        (e.kind.value, e.data.get("status")) for e in events if e.subject == "boss"
    ] == [
        ("resource_changed", None),
        ("turn_started", None),
        ("turn_skipped", "stunned"),
        ("status_removed", "stunned"),
        ("turn_closing", None),
        ("turn_ended", None),
    ]


def test_the_stunned_boss_waits_one_turn_only_and_its_bar_is_empty():
    fight, _ = break_bar_after_the_blow()
    boss = fight.state.units["boss"]
    assert [(s.status, s.turns) for s in boss.statuses] == [("stunned", 1)]
    assert boss.resources["break"].value == 0
    run(fight, EndTurnCommand(unit="hero"))
    assert boss.statuses == []
    assert of_kind(fight.state.log, EventKind.TURN_SKIPPED)[0].subject == "boss"


def test_a_bar_below_the_maximum_does_not_stun():
    fight, _ = break_bar_after_the_blow()
    run(fight, EndTurnCommand(unit="hero"))
    events = run(fight, SkillCommand(unit="hero", skill="heavy_blow", aim=(1, 0)))
    assert changes_of_resources(events) == [
        ("hero", "ap", 3, 1, "cost"),
        ("boss", "break", 0, 3, "gain"),
    ]
    assert fight.state.units["boss"].statuses == []


def wiegraf_hit_from(path, standing_on, percents):
    fight = battle("wiegraf")
    events = run(fight, MoveCommand(unit="ramza", path=path))
    assert fight.state.units["ramza"].position == standing_on
    events += run(
        fight, SkillCommand(unit="ramza", skill="attack", aim=(2, 2)), percents=percents
    )
    return fight, events


def test_wiegraf_is_hit_from_behind():
    fight = battle("wiegraf")
    events = run(
        fight, MoveCommand(unit="ramza", path=[(3, 3), (3, 2), (3, 1), (2, 1)])
    )
    events += run(
        fight, SkillCommand(unit="ramza", skill="attack", aim=(2, 2)), percents=(5, 90)
    )
    assert [e.data["after"] for e in events if e.kind == EventKind.UNIT_TURNED] == [
        Facing.LEFT,
        Facing.DOWN,
    ]
    incoming = next(e for e in events if e.kind == EventKind.HIT_INCOMING)
    assert incoming.hit is not None and incoming.hit.direction is Direction.BACK
    assert [e.data["outcome"] for e in events if e.kind == EventKind.HIT_CONCLUDED] == [
        "landed"
    ]
    run(fight, EndTurnCommand(unit="ramza"))
    assert fight.state.units["ramza"].facing is Facing.DOWN


@pytest.mark.parametrize(
    ("path", "cell", "direction", "dodge", "outcome"),
    [
        # Row "(2, 3)" of the table: from the front, the 20 of Wiegraf; a roll
        # of 19 is below it and 20 is not.
        ([(2, 4), (2, 3)], (2, 3), Direction.FRONT, 19, "evaded"),
        ([(2, 4), (2, 3)], (2, 3), Direction.FRONT, 20, "landed"),
        # Row "(1, 2)": from the side, 20 x 50% = 10.
        ([(2, 4), (1, 4), (1, 3), (1, 2)], (1, 2), Direction.SIDE, 9, "evaded"),
        ([(2, 4), (1, 4), (1, 3), (1, 2)], (1, 2), Direction.SIDE, 10, "landed"),
        # Row "(2, 1)": from behind, 20 x 0% = 0; not even a roll of 0 dodges.
        ([(3, 3), (3, 2), (3, 1), (2, 1)], (2, 1), Direction.BACK, 0, "landed"),
    ],
)
def test_the_dodge_of_wiegraf_by_the_direction_of_the_hit(
    path, cell, direction, dodge, outcome
):
    _, events = wiegraf_hit_from(path, cell, percents=(dodge, 90))
    first_event_of_the_hit = next(e for e in events if e.hit is not None)
    assert first_event_of_the_hit.hit is not None
    assert first_event_of_the_hit.hit.direction is direction
    assert [e.data["outcome"] for e in of_kind(events, EventKind.HIT_CONCLUDED)] == [
        outcome
    ]


def test_ramza_choosing_up_at_the_end_of_the_turn_is_hit_from_behind_next():
    fight, _ = wiegraf_hit_from(
        [(3, 3), (3, 2), (3, 1), (2, 1)], (2, 1), percents=(5, 90)
    )
    run(fight, EndTurnCommand(unit="ramza", facing=Facing.UP))
    assert fight.state.units["ramza"].facing is Facing.UP
    events = run(
        fight,
        SkillCommand(unit="wiegraf", skill="attack", aim=(2, 1)),
        percents=(90, 90),
    )
    incoming = next(e for e in events if e.kind == EventKind.HIT_INCOMING)
    assert incoming.hit is not None and incoming.hit.direction is Direction.BACK
