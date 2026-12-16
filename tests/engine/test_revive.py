"""Reviving: a knocked out unit goes back on the field."""

from copy import deepcopy

import pytest

from src.engine.defs.base import Result, UnitStatus
from src.engine.defs.commands import EndTurnCommand, SkillCommand
from src.engine.effects.life import KnockOut
from src.engine.events import EventKind
from tests.engine.helpers import (
    ScriptedDice,
    do,
    enemies,
    events_of,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    seen,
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
MOURN = {
    "id": "mourn",
    "name": "Mourn",
    "reactions": [reaction("knocked_out", to(None, say("mourn")))],
}
ECHO = {
    "id": "echo",
    "name": "Echo",
    "reactions": [
        reaction({"event": "status_removed", "role": "subject"}, to(None, say("echo")))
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


def teach(fight, passive, *unit_ids):
    """Gives a passive that the catalog has to units that do not have it."""
    for unit_id in unit_ids:
        unit = fight.state.units[unit_id]
        unit.passives = (*unit.passives, passive)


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
    facing, resources, born = b.facing, deepcopy(b.resources), b.born
    fallen(fight)
    do(fight, {"type": "revive", "max_hp_percent": 25})
    assert (b.unit_state, b.hp, b.position) == (UnitStatus.ON_FIELD, 15, (1, 0))
    assert (b.facing, b.resources, b.statuses) == (facing, resources, [])
    assert b.born == born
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


def test_a_reraise_status_revives_its_bearer_after_the_knock_out():
    fight = arena(statuses=[RERAISE])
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


def test_auto_life_revives_once_per_battle():
    fight = arena(passives=[AUTO_LIFE])
    do(fight, {"type": "lose_hp", "amount": 100})
    b = fight.state.units["b"]
    assert (b.unit_state, b.hp) == (UnitStatus.ON_FIELD, 10)
    do(fight, {"type": "lose_hp", "amount": 100})
    assert (b.unit_state, b.hp) == (UnitStatus.KO, 0)
    assert len(events_of(fight, EventKind.REVIVED)) == 1


def test_a_boss_revived_in_the_chain_of_its_knock_out_keeps_the_battle_going():
    fight = arena(passives=[AUTO_LIFE], boss=True)
    fight.start()
    do(fight, {"type": "lose_hp", "amount": 100})
    fight.consequences()
    assert fight.state.outcome is None
    do(fight, {"type": "lose_hp", "amount": 100})
    fight.consequences()
    outcome = fight.state.outcome
    assert outcome is not None
    assert (outcome.result, outcome.reason) == (Result.VICTORY, "objective")


def test_the_fallen_unit_hears_only_its_own_knock_out_as_subject():
    fight = arena(passives=[MOURN], statuses=[ECHO])
    teach(fight, "mourn", "c")
    do(fight, {"type": "apply_status", "status": "echo", "turns": None})
    do(fight, {"type": "lose_hp", "amount": 100})
    fired = events_of(fight, EventKind.REACTION_FIRED)
    assert [e.data["instance"] for e in fired] == ["c/passive/mourn/0"]
    assert spoken(fight) == ["mourn"]


def test_who_answers_a_knock_out_cause_first_then_the_fallen_unit_then_the_others():
    fight = arena(statuses=[RERAISE], passives=[MOURN])
    teach(fight, "mourn", "a", "c")
    b = fight.state.units["b"]
    b.passives = tuple(p for p in b.passives if p != "mourn")
    do(fight, {"type": "apply_status", "status": "reraise", "turns": None})
    number = fight.state.units["b"].statuses[0].number
    do(fight, {"type": "lose_hp", "amount": 100})
    [index] = [
        i
        for i, event in enumerate(fight.state.log)
        if event.kind is EventKind.KNOCKED_OUT
    ]
    answers = [
        e.data["instance"]
        for e in events_of(fight, EventKind.REACTION_FIRED)
        if e.data["event"] == index
    ]
    assert answers == [
        "a/passive/mourn/0",
        f"b/status/{number}/0",
        "c/passive/mourn/0",
    ]


def test_a_unit_knocked_out_and_revived_during_its_own_turn_loses_the_rest_of_it():
    fight = arena(passives=[AUTO_LIFE])
    teach(fight, "auto_life", "a")
    fight.start()
    assert fight.state.turn is not None and fight.state.turn.unit == "a"
    do(fight, {"type": "lose_hp", "amount": 100}, recipient="a", source="a")
    fight.consequences()
    a = fight.state.units["a"]
    assert (a.unit_state, a.hp) == (UnitStatus.ON_FIELD, 10)
    assert "a" in fight.state.timeline.readiness
    ended = events_of(fight, EventKind.TURN_ENDED)
    assert [e.subject for e in ended] == ["a"]
    assert fight.state.turn is not None and fight.state.turn.unit != "a"


def test_a_unit_revived_by_a_lethal_hit_hears_its_conclusion_and_the_rest_of_the_skill():
    smash = skill(
        "smash",
        enemies({"type": "damage", "power": 100}),
        enemies({"type": "apply_status", "status": "mark", "turns": None}),
        max_distance=1,
    )
    mark = {"id": "mark", "name": "Mark"}
    answer = {
        "id": "answer",
        "name": "Answer",
        "reactions": [
            reaction(
                {"event": "hit_concluded", "role": "subject"}, to(None, say("hit"))
            )
        ],
    }
    fight = arena(passives=[answer], statuses=[RERAISE, mark], skills=[smash])
    fight.start()
    do(fight, {"type": "apply_status", "status": "reraise", "turns": None})
    fight.state.units["b"].hp = 5  # the hit of a (10 damage) is lethal
    fight.state.dice = ScriptedDice([57, 83], [100])
    start = len(fight.state.log)
    fight.execute(SkillCommand(unit="a", skill="smash", aim=(1, 0)))
    order = [
        (kind, subject)
        for kind, subject in seen(fight, start)
        if (kind, subject) != ("reaction_fired", None)
    ]
    kinds = [kind for kind, _ in order]
    first = kinds.index("knocked_out")
    assert kinds[first : first + 6] == [
        "knocked_out",
        "status_removed",
        "revived",
        "dialogue",  # b's passive rally: "back"
        "hit_concluded",
        "dialogue",  # b's passive answer: "hit"
    ]
    assert spoken(fight) == ["back", "hit"]
    b = fight.state.units["b"]
    assert (b.unit_state, b.hp) == (UnitStatus.ON_FIELD, 15)
    # b fights again when the second entry of the skill applies.
    assert [s.status for s in b.statuses] == ["mark"]
