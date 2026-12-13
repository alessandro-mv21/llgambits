"""Hit points: indirect damage, healing, losing hit points and the KO that follows."""

import pytest
from pydantic import TypeAdapter

from src.engine.damage import DamageResult
from src.engine.defs.base import Direction, UnitStatus
from src.engine.defs.conditions import Condition
from src.engine.defs.effects import HealEffect
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.effects.life import deal_damage
from src.engine.events import EventKind, HitSnapshot
from tests.engine.helpers import (
    ScriptedDice,
    do,
    events_of,
    make_battle,
    make_catalog,
    reaction,
    scenario,
    to,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 3, "start": 2, "per_turn": 1, "all_units": True}
STATUSES = [
    {"id": "shield", "name": "Shield", "charges": 3},
    {"id": "offensive", "name": "Offensive", "group": "stance"},
    {"id": "defensive", "name": "Defensive", "group": "stance"},
    {
        "id": "frail",
        "name": "Frail",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": -50}],
    },
    {
        "id": "mark",
        "name": "Mark",
        "reactions": [
            reaction(
                {"event": "damage", "role": "subject"},
                to("bearer", {"type": "remove_status", "status": "mark"}),
            )
        ],
    },
    {
        "id": "sturdy",
        "name": "Sturdy",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": 20}],
    },
]


def fight(b_stats=None, **fields):
    """a (attack 20) against b (60 maximum hit points, 30 now), on a 5 by 5 board."""
    return make_battle(
        make_catalog(
            elements=[{"id": "fire", "name": "Fire"}],
            resources=[AP],
            statuses=STATUSES,
            scenario=scenario(
                unit("a", stats={"attack": 20}),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    stats={"max_hp": 60} | (b_stats or {}),
                    hp=30,
                ),
                **fields,
            ),
        )
    )


@pytest.mark.parametrize(
    ("effect", "b_stats", "steps", "immune"),
    [
        (
            {"power": 50, "element": "fire"},
            {"resistances": {"fire": 50}},
            [["base", 10], ["element", 5], ["multiplier", 5]],
            False,
        ),
        (
            {"power": 50, "element": "fire"},
            {"resistances": {"fire": -50}},
            [["base", 10], ["element", 15], ["multiplier", 15]],
            False,
        ),
        (
            {"power": 50, "element": "fire"},
            {"resistances": {"fire": 100}},
            [["base", 10], ["element", 0], ["multiplier", 0]],
            True,
        ),
        (
            {"power": 50},
            {"incoming_damage": 0},
            [["base", 10], ["multiplier", 0]],
            True,
        ),
        ({"power": 1}, {}, [["base", 0], ["multiplier", 0], ["minimum", 1]], False),
        ({"max_hp_percent": 10}, {}, [["base", 6], ["multiplier", 6]], False),
    ],
)
def test_indirect_damage(effect, b_stats, steps, immune):
    battle = fight(b_stats)
    do(battle, {"type": "damage"} | effect)
    [damage] = events_of(battle, EventKind.DAMAGE)
    assert ([list(s) for s in damage.data["steps"]], damage.data["immune"]) == (
        steps,
        immune,
    )
    assert (damage.cause, damage.data["hp"], damage.hit) == (
        "a",
        30 - steps[-1][1],
        None,
    )


def test_heal_lose_and_knock_out():
    battle = fight()
    for data in (
        {"type": "heal", "max_hp_percent": 25},
        {"type": "heal", "amount": 100},
        {"type": "heal", "amount": 5},
        {"type": "lose_hp", "amount": 70},
    ):
        do(battle, data)
    assert [
        (e.data["amount"], e.data["hp"]) for e in events_of(battle, EventKind.HEAL)
    ] == [(15, 45), (15, 60)]
    assert [e.kind for e in battle.state.log][-2:] == [
        EventKind.HP_LOST,
        EventKind.KNOCKED_OUT,
    ]
    assert battle.state.units["b"].unit_state is UnitStatus.KO


def test_resources_change_within_their_limits():
    battle = fight()
    for data in (
        {"type": "gain_resource", "resource": "ap", "amount": 5},
        {"type": "gain_resource", "resource": "ap", "amount": 1},
        {"type": "lose_resource", "resource": "ap", "amount": 2},
        {"type": "set_resource", "resource": "ap", "value": 9},
    ):
        do(battle, data)
    changes = [
        (e.data["before"], e.data["after"], e.data["reason"])
        for e in events_of(battle, EventKind.RESOURCE_CHANGED)
    ]
    assert changes == [(2, 3, "gain"), (3, 1, "loss"), (1, 3, "set")]


def test_statuses_reapply_stack_and_replace_their_group():
    battle = fight()
    for data in (
        {"type": "apply_status", "status": "shield", "turns": 2, "charges": 2},
        {"type": "apply_status", "status": "offensive", "turns": None},
        {"type": "apply_status", "status": "shield", "turns": 1, "charges": 2},
        {"type": "apply_status", "status": "defensive", "turns": 3},
    ):
        do(battle, data)
    b = battle.state.units["b"]
    assert [(s.status, s.turns, s.charges) for s in b.statuses] == [
        ("shield", 2, 3),
        ("defensive", 3, None),
    ]
    do(battle, {"type": "remove_charges", "status": "shield", "amount": 5})
    assert [
        (e.data["before"], e.data["after"])
        for e in events_of(battle, EventKind.CHARGES_CHANGED)
    ] == [(3, 0)]
    removed = [
        (e.data["status"], e.data["reason"])
        for e in events_of(battle, EventKind.STATUS_REMOVED)
    ]
    assert removed == [("offensive", "replaced"), ("shield", "no_charges")]


def test_consumed_statuses_and_capped_hp():
    battle = fight()
    battle.state.units["b"].hp = 60
    do(battle, {"type": "apply_status", "status": "frail", "turns": 2})
    assert battle.state.units["b"].hp == 10
    assert events_of(battle, EventKind.HP_CAPPED)[0].data == {"amount": 50, "hp": 10}
    do(battle, {"type": "apply_status", "status": "mark", "turns": None})
    do(battle, {"type": "damage", "max_hp_percent": 10})
    do(battle, {"type": "remove_status", "status": "frail"})
    reasons = [
        (e.data["status"], e.data["reason"])
        for e in events_of(battle, EventKind.STATUS_REMOVED)
    ]
    assert reasons == [("mark", "consumed"), ("frail", "removed")]
    assert battle.state.units["b"].hp == 9


def test_reactions_to_lethal_damage_cannot_save_the_target():
    """Between the lethal damage and the KO the target is out of the fight."""
    battle = fight(
        direction=[
            reaction(
                "damage",
                to("subject", {"type": "heal", "amount": 50}),
                to("subject", {"type": "apply_status", "status": "shield", "turns": 1}),
            )
        ]
    )
    do(battle, {"type": "damage", "max_hp_percent": 100})
    kinds = [e.kind for e in battle.state.log if e.kind != EventKind.REACTION_FIRED]
    assert kinds == [
        EventKind.DAMAGE,
        EventKind.EFFECT_SKIPPED,
        EventKind.EFFECT_SKIPPED,
        EventKind.KNOCKED_OUT,
    ]
    skipped = events_of(battle, EventKind.EFFECT_SKIPPED)
    assert {e.data["why"] for e in skipped} == {"not_fighting"}


# Indirect damage: what the event says and when the unit goes down.


def test_the_damage_event_tells_who_what_and_how_much_is_left():
    battle = fight()
    do(battle, {"type": "damage", "power": 50, "element": "fire"})
    [damage] = events_of(battle, EventKind.DAMAGE)
    assert (damage.cause, damage.subject, damage.hit) == ("a", "b", None)
    assert dict(damage.data) == {
        "amount": 10,
        "element": "fire",
        "hp": 20,
        "steps": [("base", 10), ("element", 10), ("multiplier", 10)],
        "immune": False,
    }
    assert battle.state.units["b"].hp == 20


def test_damage_by_power_reads_the_attack_of_the_source_not_of_who_acts():
    """a (attack 20) is the source; b (attack 10) is "I" of the effect, as the
    bearer of a status that a applied: 50% of 20 is 10, of 10 would be 5."""
    battle = fight()
    do(battle, {"type": "damage", "power": 50}, source="a", me="b")
    assert events_of(battle, EventKind.DAMAGE)[0].data["amount"] == 10


def test_damage_without_a_source_has_no_cause():
    battle = fight()
    do(battle, {"type": "damage", "max_hp_percent": 10}, source=None)
    assert events_of(battle, EventKind.DAMAGE)[0].cause is None


def test_damage_reports_all_of_its_amount_even_beyond_the_hit_points_left():
    battle = fight()
    do(battle, {"type": "damage", "max_hp_percent": 100})
    [damage] = events_of(battle, EventKind.DAMAGE)
    assert (damage.data["amount"], damage.data["hp"]) == (60, 0)
    assert battle.state.units["b"].hp == 0


@pytest.mark.parametrize(
    ("hp", "percent", "left"),
    [(29, 48, 1), (31, 50, 1), (30, 50, 0), (30, 52, 0), (1, 100, 0)],
)
def test_a_unit_goes_down_at_exactly_no_hit_points(hp, percent, left):
    """Of 60 maximum hit points, 48% is 28 (28.8 rounded down), 50% is 30 and 52% is 31."""
    battle = fight()
    battle.state.units["b"].hp = hp
    do(battle, {"type": "damage", "max_hp_percent": percent})
    assert battle.state.units["b"].hp == left
    assert bool(events_of(battle, EventKind.KNOCKED_OUT)) is (left == 0)
    # The KO is a child effect that exists only when the hit points ran out.
    assert battle.state.applied == (2 if left == 0 else 1)


def test_the_knock_out_by_damage_is_caused_by_its_source():
    battle = fight()
    do(battle, {"type": "damage", "max_hp_percent": 100})
    [knocked_out] = events_of(battle, EventKind.KNOCKED_OUT)
    assert (knocked_out.cause, knocked_out.subject) == ("a", "b")


def test_immune_damage_is_an_event_of_zero_and_no_knock_out():
    battle = fight({"incoming_damage": 0})
    do(battle, {"type": "damage", "max_hp_percent": 100})
    [damage] = events_of(battle, EventKind.DAMAGE)
    assert (damage.data["amount"], damage.data["hp"], damage.data["immune"]) == (
        0,
        30,
        True,
    )
    assert battle.state.applied == 1


def test_deal_damage_gives_the_hit_to_the_event_and_the_knock_out_to_the_children():
    battle = fight()
    snapshot = HitSnapshot(
        3, "a", "b", "slash", ("reaction",), Direction.FRONT, True, "fire"
    )
    result = DamageResult(40, (("base", 40), ("multiplier", 40)), False, "fire")
    applied = deal_damage(battle.state, "b", "a", result, snapshot)
    [event] = applied.events
    assert event.hit is snapshot
    assert (event.data["amount"], event.data["hp"], event.data["element"]) == (
        40,
        0,
        "fire",
    )
    assert [type(c).__name__ for c in applied.children] == ["KnockOut"]
    assert battle.state.units["b"].hp == 0


# Healing and losing hit points.


@pytest.mark.parametrize(
    ("amount", "hp", "healed"),
    [(5, 30, 5), (29, 30, 29), (30, 30, 30), (31, 30, 30), (3, 59, 1), (3, 60, 0)],
)
def test_healing_stops_at_the_maximum_and_says_only_what_changed(amount, hp, healed):
    battle = fight()
    battle.state.units["b"].hp = hp
    do(battle, {"type": "heal", "amount": amount})
    events = events_of(battle, EventKind.HEAL)
    assert battle.state.units["b"].hp == hp + healed
    if healed == 0:
        assert events == []
        return
    [heal] = events
    assert (heal.cause, heal.subject) == ("a", "b")
    assert dict(heal.data) == {"amount": healed, "hp": hp + healed}


@pytest.mark.parametrize(
    ("max_hp", "percent", "healed"), [(60, 25, 15), (50, 25, 12), (80, 1, 0)]
)
def test_healing_by_a_percentage_rounds_down(max_hp, percent, healed):
    battle = fight({"max_hp": max_hp})
    do(battle, {"type": "heal", "max_hp_percent": percent})
    assert [e.data["amount"] for e in events_of(battle, EventKind.HEAL)] == (
        [healed] if healed else []
    )
    assert battle.state.units["b"].hp == 30 + healed


def test_healing_by_a_percentage_rounds_down_with_a_large_maximum():
    battle = fight({"max_hp": 200})
    battle.state.units["b"].hp = 1
    do(battle, {"type": "heal", "max_hp_percent": 99})
    assert events_of(battle, EventKind.HEAL)[0].data["amount"] == 198


def test_healing_stops_at_the_effective_maximum_not_the_base_one():
    battle = fight()
    do(battle, {"type": "apply_status", "status": "sturdy", "turns": None})
    do(battle, {"type": "heal", "amount": 100})
    assert battle.state.units["b"].hp == 80


def test_healing_by_a_percentage_reads_the_effective_maximum():
    battle = fight()
    do(battle, {"type": "apply_status", "status": "sturdy", "turns": None})
    do(battle, {"type": "heal", "max_hp_percent": 25})
    assert events_of(battle, EventKind.HEAL)[0].data["amount"] == 20


def test_a_unit_over_its_maximum_is_not_healed_nor_hurt_by_it():
    battle = fight()
    battle.state.units["b"].hp = 70
    do(battle, {"type": "heal", "amount": 5})
    assert battle.state.units["b"].hp == 70
    assert events_of(battle, EventKind.HEAL) == []


def test_losing_hit_points_ignores_every_defence():
    battle = fight({"incoming_damage": 0, "defence": 99, "resistances": {"fire": 100}})
    do(battle, {"type": "lose_hp", "amount": 7})
    [lost] = events_of(battle, EventKind.HP_LOST)
    assert (lost.cause, lost.subject) == ("a", "b")
    assert dict(lost.data) == {"amount": 7, "hp": 23}
    assert battle.state.units["b"].hp == 23
    assert events_of(battle, EventKind.DAMAGE) == []


def test_the_knock_out_by_losing_hit_points_is_caused_by_its_source():
    battle = fight()
    do(battle, {"type": "lose_hp", "amount": 30})
    assert events_of(battle, EventKind.KNOCKED_OUT)[0].cause == "a"


def test_losing_a_percentage_of_the_maximum_rounds_down():
    battle = fight()
    do(battle, {"type": "lose_hp", "max_hp_percent": 25})
    do(battle, {"type": "lose_hp", "max_hp_percent": 1})  # 0.6 of a point: nothing
    assert [e.data["amount"] for e in events_of(battle, EventKind.HP_LOST)] == [15]
    assert battle.state.units["b"].hp == 15


@pytest.mark.parametrize(
    ("amount", "hp", "goes_down"), [(29, 1, False), (30, 0, True), (31, 0, True)]
)
def test_losing_hit_points_reports_the_whole_amount_and_knocks_out_at_zero(
    amount, hp, goes_down
):
    battle = fight()
    do(battle, {"type": "lose_hp", "amount": amount})
    [lost] = events_of(battle, EventKind.HP_LOST)
    assert (lost.data["amount"], lost.data["hp"]) == (amount, hp)
    assert bool(events_of(battle, EventKind.KNOCKED_OUT)) is goes_down
    assert battle.state.applied == (2 if goes_down else 1)


# A unit that does not fight is left alone by every effect of life, resources
# and statuses.

ON_A_UNIT = [
    {"type": "damage", "max_hp_percent": 10},
    {"type": "lose_hp", "amount": 1},
    {"type": "heal", "amount": 1},
    {"type": "gain_resource", "resource": "ap", "amount": 1},
    {"type": "lose_resource", "resource": "ap", "amount": 1},
    {"type": "set_resource", "resource": "ap", "value": 0},
    {"type": "apply_status", "status": "shield", "turns": 1},
    {"type": "remove_status", "status": "shield"},
    {"type": "remove_charges", "status": "shield", "amount": 1},
]


@pytest.mark.parametrize("data", ON_A_UNIT, ids=lambda data: data["type"])
@pytest.mark.parametrize(
    ("state", "hp"),
    [
        (UnitStatus.ON_FIELD, 0),
        (UnitStatus.KO, 0),
        (UnitStatus.EXITED, 30),
        (UnitStatus.RESERVE, 30),
    ],
)
def test_a_unit_that_does_not_fight_is_skipped(data, state, hp):
    battle = fight()
    unit_b = battle.state.units["b"]
    unit_b.unit_state, unit_b.hp = state, hp
    before = (unit_b.hp, unit_b.statuses, dict(unit_b.resources))
    do(battle, data)
    [skipped] = battle.state.log
    assert skipped.kind == EventKind.EFFECT_SKIPPED
    assert dict(skipped.data) == {
        "effect": data["type"],
        "recipient": "b",
        "why": "not_fighting",
    }
    assert (unit_b.hp, unit_b.statuses, dict(unit_b.resources)) == before


@pytest.mark.parametrize("data", ON_A_UNIT, ids=lambda data: data["type"])
def test_a_unit_that_fights_is_not_skipped(data):
    battle = fight()
    do(battle, data)
    assert not events_of(battle, EventKind.EFFECT_SKIPPED)


# The order of the reasons not to act: condition, chance, then a recipient that
# does not fight; the roll of the chance is drawn whatever happens.

HEAL = HealEffect(type="heal", amount=1)
HAS_SHIELD = TypeAdapter(Condition).validate_python(
    {"has_status": "shield", "of": "other"}
)


def knocked_out_target(percents):
    battle = fight()
    battle.state.units["b"].unit_state = UnitStatus.KO
    battle.state.units["b"].hp = 0
    battle.state.dice = ScriptedDice(percents)
    return battle


def apply_do(battle, **fields):
    call = Call(me="a", source="a", recipient="b")
    battle.drain([Do(HEAL, call, **fields)])
    return [e.data["why"] for e in events_of(battle, EventKind.EFFECT_SKIPPED)]


def test_a_target_that_does_not_fight_still_uses_the_roll_of_the_chance():
    battle = knocked_out_target([10])
    assert apply_do(battle, chance=50) == ["not_fighting"]
    assert battle.state.dice.left() == (0, 0)


def test_a_failed_chance_is_reported_before_a_target_that_does_not_fight():
    battle = knocked_out_target([90])
    assert apply_do(battle, chance=50) == ["chance"]
    assert battle.state.dice.left() == (0, 0)


def test_a_failed_condition_is_reported_before_a_target_that_does_not_fight():
    battle = knocked_out_target([])
    assert apply_do(battle, condition=HAS_SHIELD) == ["condition"]
