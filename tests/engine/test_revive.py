"""Reviving: a knocked out unit goes back on the field."""

from copy import deepcopy

import pytest

from src.engine.defs.base import UnitStatus
from src.engine.defs.commands import EndTurnCommand, SkillCommand
from src.engine.effects.life import KnockOut
from src.engine.events import EventKind
from tests.engine.helpers import (
    do,
    events_of,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 3, "start": 2, "per_turn": 1, "all_units": True}
RALLY = {
    "id": "rally",
    "name": "Rally",
    "reactions": [
        reaction({"event": "revived", "role": "subject"}, to(None, say("back")))
    ],
}


def arena(passives=(), statuses=(), skills=(), units=(), **b_fields):
    """a (player), b (opponent, 60 maximum hit points, the passive `rally` that
    says "back" when b is revived) and c (opponent, far away), on a 5 by 5
    board, all with the resource `ap`.

    Args:
        passives: Definitions of more passives; b has them all.
        statuses: Definitions of statuses.
        skills: Definitions of skills; a has them all.
        units: More units of the scenario.
        **b_fields: Fields of b that replace the ones above (`boss=True`).
    """
    b = {"stats": {"max_hp": 60}, "passives": ["rally", *(p["id"] for p in passives)]}
    return make_battle(
        make_catalog(
            resources=[AP],
            passives=[RALLY, *passives],
            statuses=list(statuses),
            skills=list(skills),
            scenario=scenario(
                unit("a", skills=[s["id"] for s in skills]),
                unit("b", team="opponent", at=(1, 0), **(b | b_fields)),
                unit("c", team="opponent", at=(4, 4)),
                *units,
            ),
        )
    )


def fallen(fight, unit_id="b"):
    """Takes a unit to 0 hit points and knocks it out."""
    fight.state.units[unit_id].hp = 0
    fight.drain([KnockOut(unit_id, None)])


def spoken(fight):
    """The texts said in the battle, in order."""
    return [
        line["text"]
        for event in events_of(fight, EventKind.DIALOGUE)
        for line in event.data["lines"]
    ]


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
        ({"max_hp_percent": 250}, 60),
    ],
)
def test_revive_gives_at_least_one_and_at_most_the_maximum(effect, hp):
    fight = arena()
    fallen(fight)
    do(fight, {"type": "revive"} | effect)
    assert fight.state.units["b"].hp == hp
    [revived] = events_of(fight, EventKind.REVIVED)
    assert dict(revived.data) == {"amount": hp, "hp": hp}


def test_revive_stops_at_the_effective_maximum():
    brittle = {
        "id": "brittle",
        "name": "Brittle",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": -20}],
    }
    fight = arena(passives=[brittle])
    fallen(fight)
    do(fight, {"type": "revive", "amount": 100})
    assert fight.state.units["b"].hp == 40
    do(fight, {"type": "lose_hp", "amount": 40})
    do(fight, {"type": "revive", "max_hp_percent": 50})
    assert fight.state.units["b"].hp == 20


@pytest.mark.parametrize(
    ("unit_state", "hp"),
    [(UnitStatus.ON_FIELD, 30), (UnitStatus.EXITED, 0), (UnitStatus.RESERVE, 60)],
)
def test_only_a_knocked_out_unit_is_revived(unit_state, hp):
    fight = arena()
    b = fight.state.units["b"]
    b.unit_state, b.hp = unit_state, hp
    before = (b.unit_state, b.hp, b.position, deepcopy(fight.state.timeline))
    do(fight, {"type": "revive", "amount": 10})
    assert (b.unit_state, b.hp, b.position, fight.state.timeline) == before
    assert not events_of(fight, EventKind.REVIVED)
    [skipped] = events_of(fight, EventKind.EFFECT_SKIPPED)
    assert dict(skipped.data) == {
        "effect": "revive",
        "recipient": "b",
        "why": "not_ko",
    }
    assert spoken(fight) == []


def test_a_revived_unit_takes_its_pending_extra_turn():
    fight = arena()
    fight.start()
    assert fight.state.turn is not None and fight.state.turn.unit == "a"
    do(fight, {"type": "extra_turn"})
    do(fight, {"type": "lose_hp", "amount": 100})
    assert fight.state.units["b"].unit_state == UnitStatus.KO
    do(fight, {"type": "revive", "amount": 10})
    fight.execute(EndTurnCommand(unit="a"))
    started = events_of(fight, EventKind.TURN_STARTED)[-1]
    assert (started.subject, started.data["extra"]) == ("b", True)


def test_a_skill_revives_a_fallen_ally():
    raise_ = skill(
        "raise",
        {
            "to": "units",
            "sides": ["ally"],
            "alive": False,
            "effect": {"type": "revive", "max_hp_percent": 50},
        },
    )
    fight = arena(skills=[raise_], units=[unit("d", at=(0, 1))])
    fight.start()
    fallen(fight, "d")
    fight.execute(SkillCommand(unit="a", skill="raise", aim=(0, 1)))
    d = fight.state.units["d"]
    assert (d.unit_state, d.hp) == (UnitStatus.ON_FIELD, 50)
    [revived] = events_of(fight, EventKind.REVIVED)
    assert (revived.cause, revived.subject) == ("a", "d")
