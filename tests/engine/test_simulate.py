"""Previews of commands on a copy of the battle, and the flags of 64-bit overflows."""

from copy import deepcopy
from dataclasses import FrozenInstanceError, fields

import pytest
from pydantic import TypeAdapter

from src.engine.commands import IllegalCommand, legal_commands
from src.engine.conditions import Context, holds
from src.engine.constants import COMMAND_CAP
from src.engine.damage import hit_damage, indirect_damage
from src.engine.defs.base import Direction, Result
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.defs.conditions import Condition
from src.engine.defs.effects import DamageEffect, EffectDef
from src.engine.dice import BattleDice, NeutralDice
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.events import LOG_ONLY, EventKind
from src.engine.numbers import I64_MAX
from src.engine.state import Hit, ResourceValue
from src.engine.stats import stat
from tests.engine.helpers import (
    do,
    enemies,
    events_of,
    make_battle,
    make_catalog,
    make_state,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)

EFFECT = TypeAdapter(EffectDef)
CONDITION = TypeAdapter(Condition)
MARKS = [{"id": "maybe", "name": "Maybe"}, {"id": "surely", "name": "Surely"}]
STRIKE = skill(
    "strike",
    enemies({"type": "damage", "power": 100}),
    enemies({"type": "apply_status", "status": "maybe", "turns": 1}, chance=99),
    enemies({"type": "apply_status", "status": "surely", "turns": 1}, chance=100),
)
COMMAND = SkillCommand(unit="a", skill="strike", aim=(1, 0))


def duel(seed=7):
    fight = make_battle(
        make_catalog(
            statuses=MARKS,
            skills=[STRIKE],
            scenario=scenario(
                unit("a", skills=["strike"], stats={"crit_chance": 100}),
                unit("b", team="opponent", at=(1, 0), stats={"dodge_chance": 50}),
            ),
        ),
        seed=seed,
    )
    fight.start()
    return fight


def test_simulating_never_touches_the_battle():
    """Review Focus 3: a hundred previews leave the battle and its dice as they were."""
    fight, twin = duel(), duel()
    for _ in range(100):
        fight.simulate(COMMAND)
    assert fight.state.log == twin.state.log and fight.state.units == twin.state.units
    assert [fight.state.dice.percent() for _ in range(5)] == [
        twin.state.dice.percent() for _ in range(5)
    ]


def test_previews_use_neutral_dice():
    preview = duel().simulate(COMMAND)
    [damage] = [e for e in preview.events if e.kind == EventKind.DAMAGE]
    assert damage.hit.critical and ["roll", 10] in [
        list(s) for s in damage.data["steps"]
    ]
    assert [
        e.data["status"] for e in preview.events if e.kind == EventKind.STATUS_APPLIED
    ] == ["surely"]


def test_the_preview_carries_the_chances_of_the_real_hit():
    [incoming] = [
        e for e in duel().simulate(COMMAND).events if e.kind == EventKind.HIT_INCOMING
    ]
    assert (incoming.hit.crit_chance, incoming.hit.dodge_chance) == (100, 50)


def test_the_reactions_of_a_preview_point_into_its_own_log():
    ouch = {
        "id": "ouch",
        "name": "Ouch",
        "reactions": [reaction("hit_taken", to(None, say("ouch")))],
    }
    fight = make_battle(
        make_catalog(
            passives=[ouch],
            statuses=MARKS,
            skills=[STRIKE],
            scenario=scenario(
                unit("a", skills=["strike"]),
                unit("b", team="opponent", at=(1, 0), passives=["ouch"]),
            ),
        )
    )
    fight.start()
    sim = fight.simulate(COMMAND)
    [spoken] = [e for e in sim.events if e.kind == EventKind.DIALOGUE]
    assert spoken.reaction is not None
    assert sim.state.log[spoken.reaction].kind is EventKind.REACTION_FIRED
    assert spoken.reaction >= len(fight.state.log)


def test_calculations_beyond_64_bits_are_flagged():
    stacked = {
        "id": "stacked",
        "name": "Stacked",
        "modifiers": [{"stat": "attack", "op": "mul", "value": 150}] * 8,
    }
    fight = make_battle(
        make_catalog(
            passives=[stacked],
            scenario=scenario(
                unit("a", passives=["stacked"], stats={"attack": 1000}),
                unit("b", team="opponent", at=(1, 0)),
            ),
        )
    )
    hit = TypeAdapter(EffectDef).validate_python({"type": "damage", "power": 100})
    fight.drain([Do(hit, Call(me="a", source="a", recipient="b"))])
    assert [
        e.data for e in fight.state.log if e.kind == EventKind.NUMERIC_OVERFLOW
    ] == [{"where": "attack of a"}]
    assert [
        e.data["amount"] for e in fight.state.log if e.kind == EventKind.DAMAGE
    ] == [25628]


# The calculations that can go beyond 64 bits. `edge(p)` is the largest value
# whose product with `p` still fits: one more and the product overflows.


def edge(percent):
    return I64_MAX // percent


FIRE = [{"id": "fire", "name": "Fire"}]


def passive(*modifiers):
    return {"id": "mods", "name": "Mods", "modifiers": list(modifiers)}


def mul(name, value):
    return {"stat": name, "op": "mul", "value": value}


def add(name, value, **fields):
    return {"stat": name, "op": "add", "value": value} | fields


def world(a=None, b=None, mods=(), on="a"):
    """Units a and b with the statistics `a` and `b` change; `mods` are the
    modifiers of a passive worn by the unit `on`."""
    wearer = {"passives": ["mods"]}
    return make_state(
        make_catalog(
            elements=FIRE,
            passives=[passive(*mods)] if mods else [],
            scenario=scenario(
                unit("a", stats=a or {}, **(wearer if on == "a" and mods else {})),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    stats=b or {},
                    **(wearer if on == "b" and mods else {}),
                ),
            ),
        )
    )


def test_a_value_is_beyond_64_bits_from_one_more_than_the_largest_one():
    state = world(a={"attack": I64_MAX})
    assert stat(state, "a", "attack") == I64_MAX and state.overflows == []
    state = world(a={"attack": I64_MAX + 1})
    assert stat(state, "a", "attack") == I64_MAX + 1
    assert state.overflows == ["attack of a"]


@pytest.mark.parametrize(
    ("base", "percent", "beyond"),
    [
        (edge(127), 127, False),
        (edge(127) + 1, 127, True),
        (2**56 - 1, 128, False),
        (2**56, 128, True),
    ],
)
def test_the_product_of_the_stat_is_checked_and_the_value_stays_exact(
    base, percent, beyond
):
    state = world(a={"attack": base}, mods=[mul("attack", percent)])
    assert stat(state, "a", "attack") == base * percent // 100
    assert state.overflows == (["attack of a"] if beyond else [])


@pytest.mark.parametrize(
    ("lost", "beyond"), [(edge(127), False), (edge(127) + 1, True)]
)
def test_a_negative_product_beyond_64_bits_is_noted_too(lost, beyond):
    state = world(a={"attack": 0}, mods=[add("attack", -lost), mul("attack", 127)])
    assert stat(state, "a", "attack") == 0
    assert state.overflows == (["attack of a"] if beyond else [])


@pytest.mark.parametrize(("modifiers", "beyond"), [(9, False), (10, True)])
def test_the_divisor_of_the_percentages_is_checked_on_its_own(modifiers, beyond):
    state = world(a={"attack": 0}, mods=[mul("attack", 100)] * modifiers)
    assert stat(state, "a", "attack") == 0
    assert state.overflows == (["attack of a"] if beyond else [])


def test_what_a_modifier_adds_per_quantity_is_checked_even_if_the_sum_comes_back():
    for value, expected in ((edge(127), []), (edge(127) + 1, ["attack of a"] * 2)):
        per = {"quantity": "hp", "of": "bearer"}
        state = world(
            a={"attack": 0, "max_hp": 127},
            mods=[add("attack", value, per=per), add("attack", -value, per=per)],
        )
        assert stat(state, "a", "attack") == 0
        assert state.overflows == expected


@pytest.mark.parametrize(
    ("unit_id", "name", "mods", "where"),
    [
        ("a", "attack", [add("attack", 2**63)], "attack of a"),
        ("b", "defence", [add("defence", 2**63)], "defence of b"),
        ("b", "speed", [add("speed", 2**63)], "speed of b"),
        (
            "b",
            "resistance.fire",
            [add("resistance.fire", 2**63)],
            "resistance.fire of b",
        ),
    ],
)
def test_the_calculation_is_named_after_the_stat_and_the_unit(
    unit_id, name, mods, where
):
    state = world(mods=mods, on=unit_id)
    stat(state, unit_id, name)
    assert state.overflows == [where]


def damage_flags(state, **effect):
    """What `indirect_damage` noted for a damage of a on b."""
    state.overflows.clear()
    indirect_damage(state, DamageEffect(type="damage", **effect), "b", "a")
    return state.overflows


def hit_flags(state, effect=None, **fields):
    """What `hit_damage` noted for a hit of a on b: `fields` are those of `Hit`."""
    state.overflows.clear()
    effect = DamageEffect(type="damage", **(effect or {"power": 100}))
    hit = Hit(
        number=1,
        source="a",
        target="b",
        skill="strike",
        effect=effect,
        tags=(),
        direction=Direction.FRONT,
        dodge=99,
        roll=100,
        crit=0,
        critical=False,
        reductions=[],
    )
    for name, value in fields.items():
        setattr(hit, name, value)
    hit_damage(state, hit)
    return state.overflows


SAME = ["damage to b"]
NOTHING = {"incoming_damage": 0}
"""A target that takes nothing, so that the steps after a product see 0."""


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_base_of_a_damage_is_the_attack_times_the_power(attack, flags):
    state = world(a={"attack": attack}, b=NOTHING)
    assert damage_flags(state, power=127) == flags


@pytest.mark.parametrize(("hp", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_base_of_a_damage_can_be_a_percentage_of_the_maximum_hit_points(hp, flags):
    state = world(b={"max_hp": hp} | NOTHING)
    assert damage_flags(state, max_hp_percent=127) == flags


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_element_step_of_a_damage_is_checked(attack, flags):
    state = world(a={"attack": attack}, b=NOTHING | {"resistances": {"fire": -27}})
    assert damage_flags(state, power=100, element="fire") == flags


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_incoming_damage_step_of_a_damage_is_checked(attack, flags):
    state = world(a={"attack": attack}, b={"incoming_damage": 127})
    assert damage_flags(state, power=100) == flags


def test_a_damage_is_named_after_its_target():
    state = world(a=NOTHING, b={"attack": edge(100) + 1})
    indirect_damage(state, DamageEffect(type="damage", power=100), "a", "b")
    assert state.overflows == ["damage to a"]


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_base_of_a_hit_is_checked(attack, flags):
    state = world(a={"attack": attack}, b={"defence": 2**62})
    assert hit_flags(state, {"power": 127}) == flags


@pytest.mark.parametrize(("hp", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_base_of_a_hit_can_be_a_percentage_of_the_maximum_hit_points(hp, flags):
    state = world(b={"max_hp": hp, "defence": 2**62})
    assert hit_flags(state, {"max_hp_percent": 127}) == flags


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_element_step_of_a_hit_is_checked(attack, flags):
    state = world(a={"attack": attack}, b=NOTHING | {"resistances": {"fire": -27}})
    assert hit_flags(state, {"power": 100, "element": "fire"}, roll=95) == flags


@pytest.mark.parametrize(("attack", "flags"), [(edge(105), []), (edge(105) + 1, SAME)])
def test_the_roll_step_is_checked(attack, flags):
    state = world(a={"attack": attack, "outgoing_damage": 0})
    assert hit_flags(state, roll=105) == flags


@pytest.mark.parametrize(("attack", "flags"), [(edge(127), []), (edge(127) + 1, SAME)])
def test_the_first_product_of_the_multiplier_is_checked(attack, flags):
    state = world(a={"attack": attack, "outgoing_damage": 127}, b=NOTHING)
    assert hit_flags(state) == flags


@pytest.mark.parametrize(
    ("attack", "flags"), [(edge(10000), []), (edge(10000) + 1, SAME)]
)
def test_the_second_product_of_the_multiplier_is_checked(attack, flags):
    state = world(a={"attack": attack})
    assert hit_flags(state) == flags


@pytest.mark.parametrize(
    ("attack", "critical", "flags"),
    [
        (edge(250), True, SAME),
        (edge(250) + 1, False, SAME),
        (edge(250) + 1, True, SAME * 2),
    ],
)
def test_the_critical_step_is_checked_after_the_multiplier_that_always_comes_first(
    attack, critical, flags
):
    state = world(a={"attack": attack})
    assert hit_flags(state, critical=critical) == flags


@pytest.mark.parametrize(
    ("attack", "reductions", "flags"),
    [
        (edge(125000), [50, 50, 50], []),
        (edge(125000) + 1, [50, 50, 50], SAME),
        (edge(10000), [1] * 5, SAME * 3),
        (edge(10000), [100] * 5, []),
    ],
)
def test_the_numerator_of_the_reductions_is_checked_at_every_step(
    attack, reductions, flags
):
    state = world(a={"attack": attack})
    assert hit_flags(state, reductions=reductions) == flags


@pytest.mark.parametrize(
    ("reductions", "flags"), [(9, []), (10, SAME), (11, SAME * 2), (12, SAME * 3)]
)
def test_the_denominator_of_the_reductions_is_checked_at_every_step(reductions, flags):
    state = world(a={"attack": 0})
    assert hit_flags(state, reductions=[50] * reductions) == flags


def arena(a=None, b=None, mods=(), **fields):
    """Battle between a and b where a stands next to b, not yet started."""
    return make_battle(
        make_catalog(
            elements=FIRE,
            passives=[passive(*mods)] if mods else [],
            scenario=scenario(
                unit("a", stats=a or {}, skills=["strike"]),
                unit("b", team="opponent", at=(1, 0), stats=b or {}, **fields),
            ),
            skills=[STRIKE],
            statuses=MARKS,
        )
    )


def overflows_of(fight):
    return [e.data["where"] for e in events_of(fight, EventKind.NUMERIC_OVERFLOW)]


@pytest.mark.parametrize("kind", ["heal", "lose_hp"])
@pytest.mark.parametrize(
    ("max_hp", "flags"), [(edge(127), []), (edge(127) + 1, ["hit points of b"])]
)
def test_a_percentage_of_the_maximum_hit_points_is_checked(kind, max_hp, flags):
    fight = arena(b={"max_hp": max_hp})
    fight.state.units["b"].hp = 1
    do(fight, {"type": kind, "max_hp_percent": 127})
    assert overflows_of(fight) == flags


def test_an_effect_that_changes_nothing_still_reports_the_calculation_that_went_beyond():
    """Healing a unit that is at its maximum gives no event, but the percentage
    of the maximum was computed."""
    fight = arena(b={"max_hp": edge(127) + 1})
    do(fight, {"type": "heal", "max_hp_percent": 127})
    assert kinds(fight) == ["numeric_overflow"]
    assert overflows_of(fight) == ["hit points of b"]


@pytest.mark.parametrize("kind", ["delay_turn", "advance_turn"])
@pytest.mark.parametrize(
    ("percent", "flags"), [(edge(1000), []), (edge(1000) + 1, ["turn of b"])]
)
def test_the_shift_of_a_turn_is_checked_and_named_after_the_unit_that_it_moves(
    kind, percent, flags
):
    fight = arena()
    do(fight, {"type": kind, "percent": percent})
    assert overflows_of(fight) == flags
    shift = percent * 10 * (-1 if kind == "delay_turn" else 1)
    assert fight.state.timeline.readiness["b"] == shift


def percent_of_hp(unit_id, op="<", value=10):
    return CONDITION.validate_python(
        {
            "compare": {"quantity": "hp", "of": unit_id, "percent": True},
            "op": op,
            "value": value,
        }
    )


@pytest.mark.parametrize(
    ("hp", "flags"), [(edge(100), []), (edge(100) + 1, ["condition of b"])]
)
def test_the_hit_points_of_a_percentage_are_checked_before_they_are_divided(hp, flags):
    state = world(b={"max_hp": 10**17})
    state.units["b"].hp = hp
    assert not holds(state, percent_of_hp("b"), Context(me="a"))
    assert state.overflows == flags


@pytest.mark.parametrize(
    ("value", "flags"), [(edge(100), []), (edge(100) + 1, ["condition of b"])]
)
def test_the_resource_of_a_percentage_is_checked_before_it_is_divided(value, flags):
    state = world()
    state.units["b"].resources["mood"] = ResourceValue(value, 10**17, 0)
    condition = CONDITION.validate_python(
        {
            "compare": {
                "quantity": "resource",
                "resource": "mood",
                "of": "b",
                "percent": True,
            },
            "op": "<",
            "value": 10,
        }
    )
    assert not holds(state, condition, Context(me="a"))
    assert state.overflows == flags


@pytest.mark.parametrize(
    ("maximum", "flags"), [(edge(127), []), (edge(127) + 1, ["condition of b"])]
)
def test_the_threshold_times_the_maximum_of_a_resource_percentage_is_checked(
    maximum, flags
):
    state = world()
    state.units["b"].resources["mood"] = ResourceValue(1, maximum, 0)
    condition = CONDITION.validate_python(
        {
            "compare": {
                "quantity": "resource",
                "resource": "mood",
                "of": "b",
                "percent": True,
            },
            "op": "<",
            "value": 127,
        }
    )
    assert holds(state, condition, Context(me="a"))
    assert state.overflows == flags


@pytest.mark.parametrize(
    ("max_hp", "flags"), [(edge(127), []), (edge(127) + 1, ["condition of b"])]
)
def test_the_threshold_times_the_maximum_of_a_percentage_is_checked(max_hp, flags):
    state = world(b={"max_hp": max_hp})
    state.units["b"].hp = 1
    assert holds(state, percent_of_hp("b", value=127), Context(me="a"))
    assert state.overflows == flags


def test_a_condition_is_named_after_the_unit_it_measures_not_the_one_that_asks():
    state = world(a={"max_hp": 10**17}, b={"max_hp": 10**17})
    state.units["a"].hp = state.units["b"].hp = edge(100) + 1
    context = Context(me="a", other="b")
    for of, name in (("bearer", "a"), ("other", "b"), ("b", "b")):
        state.overflows.clear()
        holds(state, percent_of_hp(of), context)
        assert state.overflows == [f"condition of {name}"]


def kinds(fight, start=0):
    return [e.kind.value for e in fight.state.log[start:]]


def watcher(trigger, **fields):
    """A passive that says something after `trigger`, where it holds the `if`."""
    return {
        "id": "watcher",
        "name": "Watcher",
        "reactions": [reaction(trigger, to(None, say("hm")), **fields)],
    }


BELOW_10 = {
    "compare": {"quantity": "hp", "of": "bearer", "percent": True},
    "op": "<",
    "value": 10,
}


def test_an_overflow_is_reported_after_the_events_of_its_effect_and_the_reactions_to_them():
    """The condition of a reaction reads the maximum hit points, which go beyond
    64 bits: the effect itself, losing one hit point, reads nothing."""
    fight = make_battle(
        make_catalog(
            passives=[watcher("hp_lost", condition=BELOW_10)],
            scenario=scenario(
                unit("a"),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    passives=["watcher"],
                    stats={"max_hp": 2**63},
                ),
            ),
        )
    )
    fight.state.units["b"].hp = 5
    do(fight, {"type": "lose_hp", "amount": 1})
    assert kinds(fight) == [
        "hp_lost",
        "reaction_fired",
        "numeric_overflow",
        "numeric_overflow",
        "dialogue",
    ]
    assert overflows_of(fight) == ["max_hp of b", "condition of b"]
    overflow = fight.state.log[2]
    assert (overflow.subject, overflow.cause) == (None, None)
    assert EventKind.NUMERIC_OVERFLOW in LOG_ONLY


def test_an_overflow_is_reported_once_per_calculation_in_the_order_they_first_appeared():
    """The damage notes `max_hp of b`, then `damage to b` at the base and again
    at the multiplier; the names sorted would put `damage to b` first."""
    asked = {"max_hp": 2**63}
    assert damage_flags(world(b=asked), max_hp_percent=100) == [
        "max_hp of b",
        "damage to b",
        "damage to b",
    ]
    fight = arena(b=asked)
    do(fight, {"type": "damage", "max_hp_percent": 100})
    assert overflows_of(fight) == ["max_hp of b", "damage to b"]


def test_a_calculation_that_comes_back_after_another_is_reported_once_at_its_first_place():
    """A hit of power 127 from a unit with attack `edge(127) + 1` notes
    `damage to b` (the base), then `outgoing_damage of a` (ten x100 modifiers:
    divisor 100^10), then `damage to b` again at the roll."""
    heavy = skill("heavy", enemies({"type": "damage", "power": 127}))
    fight = make_battle(
        make_catalog(
            passives=[passive(*[mul("outgoing_damage", 100)] * 10)],
            skills=[heavy],
            scenario=scenario(
                unit(
                    "a",
                    skills=["heavy"],
                    passives=["mods"],
                    stats={"attack": edge(127) + 1, "crit_chance": 0},
                ),
                unit("b", team="opponent", at=(1, 0)),
            ),
        )
    )
    fight.start()
    fight.execute(SkillCommand(unit="a", skill="heavy", aim=(1, 0)))
    assert overflows_of(fight) == ["damage to b", "outgoing_damage of a"]


def test_every_effect_reports_its_own_overflows_even_when_the_name_was_reported_before():
    fight = arena(b={"max_hp": edge(127) + 1})
    fight.state.units["b"].hp = 5
    call = Call(me="a", source="a", recipient="b")
    heal = Do(EFFECT.validate_python({"type": "heal", "max_hp_percent": 127}), call)
    fight.drain([heal, heal])
    assert kinds(fight) == ["heal", "numeric_overflow", "numeric_overflow"]
    assert overflows_of(fight) == ["hit points of b"] * 2


def test_the_effects_of_a_reaction_report_their_overflows_too():
    mend = {
        "id": "mend",
        "name": "Mend",
        "reactions": [
            reaction("hp_lost", to("bearer", {"type": "heal", "max_hp_percent": 127}))
        ],
    }
    fight = make_battle(
        make_catalog(
            passives=[mend],
            scenario=scenario(
                unit("a"),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    passives=["mend"],
                    stats={"max_hp": edge(127) + 1},
                ),
            ),
        )
    )
    fight.state.units["b"].hp = 5
    do(fight, {"type": "lose_hp", "amount": 1})
    assert kinds(fight) == ["hp_lost", "reaction_fired", "heal", "numeric_overflow"]
    assert overflows_of(fight) == ["hit points of b"]


def test_an_effect_reports_only_its_own_overflows():
    """The heal goes beyond 64 bits; the effects before and after it do not."""
    fight = arena(b={"max_hp": edge(127) + 1})
    fight.state.units["b"].hp = 5
    call = Call(me="a", source="a", recipient="b")
    lose = Do(EFFECT.validate_python({"type": "lose_hp", "amount": 1}), call)
    heal = Do(EFFECT.validate_python({"type": "heal", "max_hp_percent": 127}), call)
    fight.drain([lose, heal, lose])
    assert kinds(fight) == ["hp_lost", "heal", "numeric_overflow", "hp_lost"]
    assert overflows_of(fight) == ["hit points of b"]


def test_a_calculation_made_between_effects_is_not_reported_by_the_next_one():
    fight = arena(a={"attack": 2**63})
    stat(fight.state, "a", "attack")
    assert fight.state.overflows == ["attack of a"]
    do(fight, {"type": "lose_hp", "amount": 1})
    assert overflows_of(fight) == []


# Simulating.

RETORT = {
    "id": "retort",
    "name": "Retort",
    "reactions": [
        reaction(
            {"event": "damage", "role": "subject"},
            to("cause", {"type": "lose_hp", "amount": 3}),
        )
    ],
}
SKILLS = [
    STRIKE,
    skill("bolt", enemies({"type": "damage", "power": 100}), charge_speed=50),
    skill(
        "again", {"to": "user", "effect": {"type": "extra_turn"}}, area={"shape": "all"}
    ),
]
BOLT = SkillCommand(unit="a", skill="bolt", aim=(1, 0))
AGAIN = SkillCommand(unit="a", skill="again", aim=(0, 0))


def lab(a=None, b=None, seed=7):
    """A started duel: a strikes, charges a bolt or takes an extra turn; b
    answers damage by hurting whoever dealt it."""
    fight = make_battle(
        make_catalog(
            statuses=MARKS,
            passives=[RETORT],
            skills=SKILLS,
            scenario=scenario(
                unit(
                    "a",
                    skills=["strike", "bolt", "again"],
                    stats={"crit_chance": 0} | (a or {}),
                ),
                unit(
                    "b",
                    team="opponent",
                    at=(1, 0),
                    passives=["retort"],
                    stats=b or {},
                ),
            ),
        ),
        seed=seed,
    )
    fight.start()
    return fight


GADGET = skill(
    "gadget",
    enemies({"type": "damage", "power": 100}),
    {"to": "cells", "effect": {"type": "create_zone", "zone": "mist", "turns": 2}},
    costs=[{"resource": "ap", "amount": 1}],
)
LIMITED = {
    "id": "limited",
    "name": "Limited",
    "reactions": [
        reaction(
            {"event": "damage", "role": "subject"},
            to("cause", {"type": "lose_hp", "amount": 3}),
            limit="once_per_turn",
        ),
        reaction(
            {"event": "damage", "role": "subject"},
            to("cause", {"type": "lose_hp", "amount": 2}),
            limit="once_per_battle",
        ),
    ],
}
GOALS = [
    {
        "id": "win",
        "result": "victory",
        "text": "Defeat b",
        "condition": {"unit_state": "ko", "of": "b"},
    },
    {
        "id": "bonus",
        "result": "draw",
        "text": "Never mind",
        "condition": {"unit_state": "ko", "of": "a"},
        "active": False,
    },
]
DIRECTION = reaction(
    "damage",
    to(None, {"type": "set_variable", "variable": "mark", "value": 5}),
    to(None, {"type": "set_objective", "objective": "bonus", "active": True}),
    to("a", {"type": "give_skill", "skill": "spare"}),
)
GADGET_COMMAND = SkillCommand(unit="a", skill="gadget", aim=(1, 0))


def rich(seed=7):
    """A started duel with everything a command can change: costs and recovery
    of a resource, a zone, a variable, an objective, reactions with limits,
    charges, extra turns and the timeline."""
    fight = make_battle(
        make_catalog(
            statuses=MARKS,
            resources=[{"id": "ap", "name": "AP", "max": 3, "start": 3, "per_turn": 1}],
            zones=[{"id": "mist", "name": "Mist"}],
            passives=[RETORT, LIMITED],
            skills=[
                *SKILLS,
                GADGET,
                skill("spare", enemies({"type": "damage", "power": 1})),
            ],
            scenario=scenario(
                unit(
                    "a",
                    skills=["strike", "bolt", "again", "gadget"],
                    resources={"ap": {}},
                    stats={"crit_chance": 0},
                ),
                unit("b", team="opponent", at=(1, 0), passives=["retort", "limited"]),
                variables={"mark": 0},
                objectives=GOALS,
                direction=[DIRECTION],
            ),
        ),
        seed=seed,
    )
    fight.start()
    return fight


def untouched(fight):
    """Every field of the state of a battle, copied, and what the dice draw
    next, and the effects counted in the chain: what a preview must leave as it
    was. The fields are read from the dataclass, so a new one is covered."""
    state = fight.state
    snapshot = {}
    for field in fields(state):
        value = deepcopy(getattr(state, field.name))
        snapshot[field.name] = (
            [value.percent() for _ in range(5)] if field.name == "dice" else value
        )
    return snapshot | {"effects of the chain": fight._chain}


def test_previews_leave_everything_as_it_was_and_the_battle_goes_on_as_if_unseen():
    fight, twin = rich(), rich()
    before = untouched(fight)
    assert before["variables"] == {"mark": 0} and before["zones"] == {}
    commands = (COMMAND, BOLT, AGAIN, GADGET_COMMAND, EndTurnCommand(unit="a"), STEP)
    previews = [fight.simulate(command) for command in commands * 5]
    assert untouched(fight) == before == untouched(twin)
    # The previews did change the copies: each of these is a field they share
    # with the battle if the copy is not deep.
    gadget = previews[3].state
    assert gadget.variables == {"mark": 5} and list(gadget.zones) == [(1, 0)]
    assert gadget.objectives["bonus"] is True
    assert gadget.units["a"].resources["ap"].value == 2
    assert gadget.units["a"].skills[-1] == "spare"
    assert gadget.fired_this_turn and gadget.fired_this_battle
    ended = previews[4].state
    assert ended.timeline.readiness != fight.state.timeline.readiness
    assert ended.units["a"].resources["ap"].value == 3 and ended.turn.unit == "b"
    fight.execute(GADGET_COMMAND)
    twin.execute(GADGET_COMMAND)
    assert untouched(fight) == untouched(twin)
    assert fight.state.log == twin.state.log


def test_a_preview_cut_by_the_cap_leaves_the_hit_it_cut_in_the_copy_only(monkeypatch):
    fight = rich()
    before = untouched(fight)
    monkeypatch.setattr("src.engine.battle.EFFECT_CAP", 6)
    preview = fight.simulate(COMMAND)
    assert preview.state.outcome.reason == "effect_cap"
    assert list(preview.state.hits) == [1]
    assert untouched(fight) == before


def test_the_notes_of_the_battle_are_not_touched_by_a_preview():
    fight = walker(SLOW)
    legal_commands(fight.state)
    before = untouched(fight)
    assert before["overflows"] != []
    for command in (STEP, EndTurnCommand(unit="a")):
        fight.simulate(command)
    assert untouched(fight) == before


def test_the_simulation_is_a_copy_of_its_own_that_shares_only_what_never_changes():
    fight = lab()
    preview = fight.simulate(COMMAND)
    state = preview.state
    assert isinstance(state.dice, NeutralDice) and isinstance(
        fight.state.dice, BattleDice
    )
    assert state is not fight.state and state.units is not fight.state.units
    assert state.units["b"] is not fight.state.units["b"]
    assert state.units["b"].hp < fight.state.units["b"].hp
    assert (state.catalog, state.scenario, state.grid) == (
        fight.state.catalog,
        fight.state.scenario,
        fight.state.grid,
    )
    assert state.catalog is fight.state.catalog and state.grid is fight.state.grid
    assert all(a is b for a, b in zip(state.log, fight.state.log, strict=False))
    state.units["b"].hp = 1
    assert fight.state.units["b"].hp > 1
    with pytest.raises(FrozenInstanceError):
        preview.state = fight.state  # type: ignore[misc]


def test_the_events_of_a_simulation_are_the_new_ones_of_the_copy_with_those_for_the_log_only():
    fight = lab()
    known = len(fight.state.log)
    preview = fight.simulate(COMMAND)
    assert preview.state.log[:known] == fight.state.log
    assert preview.events == preview.state.log[known:] != []
    assert preview.events[0].kind == EventKind.SKILL_USED
    assert EventKind.REACTION_FIRED in {e.kind for e in preview.events}
    assert fight.simulate(COMMAND).events == preview.events


def test_a_simulation_reports_the_overflows_of_the_command():
    fight = lab(a={"attack": edge(100) + 1}, b={"incoming_damage": 0})
    preview = fight.simulate(COMMAND)
    assert [
        e.data["where"] for e in preview.events if e.kind == EventKind.NUMERIC_OVERFLOW
    ] == ["damage to b"]
    assert events_of(fight, EventKind.NUMERIC_OVERFLOW) == []


def test_a_simulation_shows_the_reactions_the_charges_and_the_extra_turns_of_a_command():
    fight = lab()
    hurt = fight.simulate(COMMAND).state
    assert hurt.units["a"].hp == 97 and fight.state.units["a"].hp == 100
    charging = fight.simulate(BOLT)
    assert [c.skill for c in charging.state.timeline.charges] == ["bolt"]
    assert EventKind.CHARGE_STARTED in {e.kind for e in charging.events}
    assert fight.state.timeline.charges == []
    extra = fight.simulate(AGAIN)
    assert extra.state.timeline.extra == ["a"] and fight.state.timeline.extra == []


def test_a_simulation_can_end_the_battle_that_goes_on_in_reality():
    fight = lab(b={"max_hp": 1})
    preview = fight.simulate(COMMAND)
    assert preview.state.outcome is not None
    assert preview.state.outcome.result == Result.VICTORY
    assert preview.events[-1].kind == EventKind.BATTLE_ENDED
    assert fight.state.outcome is None and fight.state.units["b"].hp == 1


@pytest.mark.parametrize(
    ("command", "message"),
    [
        (
            SkillCommand(unit="b", skill="strike", aim=(0, 0)),
            r'is not the unit in turn \("a"\)',
        ),
        (SkillCommand(unit="a", skill="strike", aim=(4, 4)), "out of reach"),
    ],
)
def test_a_simulated_command_that_is_illegal_raises_and_changes_nothing(
    command, message
):
    fight = lab()
    before = untouched(fight)
    with pytest.raises(IllegalCommand, match=message) as simulated:
        fight.simulate(command)
    with pytest.raises(IllegalCommand) as executed:
        fight.execute(command)
    assert str(simulated.value) == str(executed.value)
    assert untouched(fight) == before


def test_nothing_can_be_simulated_before_the_battle_starts_or_after_it_is_over():
    fight = lab(b={"max_hp": 1})
    fresh = make_battle(fight.state.catalog)
    with pytest.raises(IllegalCommand, match="has not started"):
        fresh.simulate(COMMAND)
    fight.execute(COMMAND)
    assert fight.state.outcome is not None
    before = untouched(fight)
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.simulate(COMMAND)
    assert untouched(fight) == before


@pytest.mark.parametrize(("dodge", "evaded"), [(99, False), (100, True)])
def test_neutral_dice_dodge_only_with_a_chance_of_100(dodge, evaded):
    preview = lab(b={"dodge_chance": dodge}).simulate(COMMAND)
    kinds_seen = {e.kind for e in preview.events}
    assert (EventKind.HIT_EVADED in kinds_seen) is evaded
    assert (EventKind.DAMAGE in kinds_seen) is not evaded


@pytest.mark.parametrize(("crit", "critical"), [(99, False), (100, True)])
def test_neutral_dice_strike_a_critical_only_with_a_chance_of_100(crit, critical):
    preview = lab(a={"crit_chance": crit}).simulate(COMMAND)
    [damage] = [e for e in preview.events if e.kind == EventKind.DAMAGE]
    assert damage.hit.critical is critical
    names = [name for name, _ in damage.data["steps"]]
    assert ("crit" in names) is critical


def test_neutral_dice_roll_the_damage_at_100_percent():
    fight = lab(a={"attack": 150})
    [damage] = [e for e in fight.simulate(COMMAND).events if e.kind == EventKind.DAMAGE]
    assert [list(s) for s in damage.data["steps"]][:3] == [
        ["base", 150],
        ["defence", 150],
        ["roll", 150],
    ]


# What is calculated outside the effects: validation, objectives, setup.

STEP = MoveCommand(unit="a", path=[(0, 1)])
SLOW = [mul("movement_range", 100)] * 10
"""Ten percentages of 100: a divisor of 100^10, beyond 64 bits, and the same value."""


def walker(mods=(), **fields):
    """A started duel where a, who wears `mods`, can move; b stands at (1, 0)."""
    fight = make_battle(
        make_catalog(
            passives=[passive(*mods)] if mods else [],
            scenario=scenario(
                unit("a", passives=["mods"] if mods else []),
                unit("b", team="opponent", at=(1, 0)),
                **fields,
            ),
        )
    )
    fight.start()
    return fight


def test_what_the_validation_of_a_legal_command_calculates_is_reported_first_in_its_chain():
    plain, slow = walker(), walker(SLOW)
    start = len(plain.state.log)
    assert len(slow.state.log) == start
    for fight in (plain, slow):
        fight.execute(STEP)
    assert kinds(plain, start) == ["unit_turned", "step"]
    assert kinds(slow, start) == ["numeric_overflow", *kinds(plain, start)]
    assert overflows_of(slow) == ["movement_range of a"]
    assert slow.state.units["a"].position == plain.state.units["a"].position == (0, 1)


def test_the_calculations_of_the_objectives_are_reported_each_time_they_are_checked():
    """The objective compares the hit points of b as a percentage with 127:
    127 times the maximum is beyond 64 bits. They are checked before the first
    turn and again after it starts, never twice for one check."""
    goal = {
        "id": "win",
        "result": "victory",
        "text": "Break b",
        "condition": {
            "compare": {"quantity": "hp", "of": "b", "percent": True},
            "op": ">",
            "value": 127,
        },
    }
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("a"),
                unit("b", team="opponent", at=(1, 0), stats={"max_hp": edge(127) + 1}),
                objectives=[goal],
            )
        )
    )
    fight.start()
    assert kinds(fight) == [
        "battle_started",
        "numeric_overflow",
        "turn_started",
        "numeric_overflow",
    ]
    assert overflows_of(fight) == ["condition of b"] * 2


def test_the_hit_points_a_unit_starts_with_are_calculated_at_the_setup_and_reported_by_start():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("a", stats={"max_hp": 2**63}),
                unit("b", team="opponent", at=(1, 0)),
            )
        )
    )
    assert fight.state.log == [] and fight.state.overflows == ["max_hp of a"]
    fight.start()
    assert kinds(fight)[:2] == ["numeric_overflow", "battle_started"]
    assert overflows_of(fight)[0] == "max_hp of a"
    assert kinds(fight) == [
        "numeric_overflow",
        "battle_started",
        "turn_started",
        "numeric_overflow",
    ]
    assert overflows_of(fight) == ["max_hp of a"] * 2


def test_a_command_that_ends_the_turn_by_the_cap_reports_its_validation_before_the_end():
    fight = walker(SLOW)
    start = len(fight.state.log)
    fight.state.turn.commands = COMMAND_CAP
    fight.execute(STEP)
    assert kinds(fight, start) == ["numeric_overflow", "battle_ended"]
    assert fight.state.units["a"].position == (0, 0)


def test_questions_are_never_reported_and_what_they_noted_is_dropped_by_the_next_command():
    fight = walker(SLOW)
    start = len(fight.state.log)
    assert legal_commands(fight.state) != []
    assert set(fight.state.overflows) == {"movement_range of a"}
    assert len(fight.state.log) == start
    fight.execute(EndTurnCommand(unit="a"))
    assert events_of(fight, EventKind.NUMERIC_OVERFLOW) == []


@pytest.mark.parametrize(
    "command",
    [
        SkillCommand(unit="b", skill="strike", aim=(0, 0)),
        MoveCommand(unit="a", path=[(0, 1), (0, 2), (0, 3), (0, 4)]),
    ],
)
def test_an_illegal_command_leaves_the_log_and_the_notes_as_they_were(command):
    """The move is refused after its validation read the movement range, which
    went beyond 64 bits: the note is not kept, the earlier ones are."""
    fight = walker(SLOW)
    legal_commands(fight.state)
    before = untouched(fight)
    assert before["overflows"] != []
    with pytest.raises(IllegalCommand):
        fight.execute(command)
    assert untouched(fight) == before
