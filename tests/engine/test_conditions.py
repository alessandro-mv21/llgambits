from dataclasses import FrozenInstanceError

import pytest
from pydantic import TypeAdapter

from src.engine.conditions import Amount, Context, amount, holds, other_of, who
from src.engine.content.errors import ContentErrors
from src.engine.defs.base import Direction, Op, UnitStatus
from src.engine.defs.conditions import Condition, Quantity
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.state import ChargeEntry, StatusInstance
from src.engine.stats import stat
from tests.engine.helpers import grid, make_catalog, make_state, scenario, unit

COND = TypeAdapter(Condition)
QUANTITY = TypeAdapter(Quantity)
BELOW_10 = {
    "compare": {"quantity": "hp", "of": "bearer", "percent": True},
    "op": "<",
    "value": 10,
}


def mod(name, op, value, **fields):
    return {"stat": name, "op": op, "value": value} | fields


PASSIVES = [
    {
        "id": "augmented",
        "name": "Augmented Attack",
        "modifiers": [mod("attack", "mul", 150)],
    },
    {
        "id": "grade_bonus",
        "name": "Grade",
        "modifiers": [
            mod(
                "outgoing_damage",
                "add",
                10,
                per={"quantity": "resource", "resource": "grade", "of": "bearer"},
            )
        ],
    },
    {
        "id": "deaths_door",
        "name": "At Death's Door",
        "modifiers": [mod("outgoing_damage", "mul", 150, **{"if": BELOW_10})],
    },
    {
        "id": "exposed",
        "name": "Exposed Flanks",
        "modifiers": [
            mod("dodge_chance", "mul", 50, **{"if": {"hit": {"from": ["side"]}}}),
            mod("dodge_chance", "mul", 0, **{"if": {"hit": {"from": ["back"]}}}),
        ],
    },
    {"id": "sturdy", "name": "Sturdy", "modifiers": [mod("max_hp", "add", 20)]},
    {
        "id": "grudge",
        "name": "Grudge",
        "modifiers": [mod("crit_chance", "add", 7, **{"if": {"relation": ["enemy"]}})],
    },
    {"id": "frail", "name": "Frail", "modifiers": [mod("resistance.fire", "add", -25)]},
    {
        "id": "scout",
        "name": "Scout",
        "modifiers": [
            mod(
                "attack",
                "add",
                7,
                per={"quantity": "resource", "resource": "grade", "of": "other"},
            )
        ],
    },
]
STATUSES = [
    {"id": "fury", "name": "Fury", "modifiers": [mod("attack", "add", 5)]},
    {"id": "weak", "name": "Weak", "modifiers": [mod("attack", "mul", 80)]},
    {
        "id": "drained",
        "name": "Drained",
        "modifiers": [
            mod("speed", "mul", 0),
            mod("max_hp", "mul", 0),
            mod("dodge_chance", "add", 200),
        ],
    },
    {"id": "foretell", "name": "Foretell", "charges": 5},
    {"id": "ward", "name": "Ward", "modifiers": [mod("resistance.fire", "mul", 150)]},
    {
        "id": "ward_more",
        "name": "Ward More",
        "modifiers": [mod("resistance.fire", "mul", 150)],
    },
    {"id": "plain", "name": "Plain"},
]
GRADE = {"id": "grade", "name": "Grade", "max": 4, "start": 3, "per_turn": 0}
VOID = {"id": "void", "name": "Void", "max": 0, "start": 0, "per_turn": 0}
FIRE = {"id": "fire", "name": "Fire"}
WIN = {
    "id": "win",
    "result": "victory",
    "text": "Win",
    "condition": {"unit_state": "ko", "of": "wiegraf"},
}


@pytest.fixture
def state():
    return make_state(
        make_catalog(
            passives=PASSIVES,
            statuses=STATUSES,
            resources=[GRADE, VOID],
            elements=[FIRE],
            scenario=scenario(
                unit("ali", at=(0, 0), passives=["augmented"], stats={"attack": 20}),
                unit(
                    "verso",
                    at=(1, 0),
                    passives=["grade_bonus", "deaths_door"],
                    resources={"grade": {}, "void": {}},
                    stats={"max_hp": 80},
                ),
                unit("tank", at=(2, 0), passives=["sturdy"]),
                unit(
                    "ramza",
                    at=(2, 1),
                    passives=["grudge", "frail", "scout"],
                    resources={"void": {}},
                ),
                unit(
                    "wiegraf",
                    team="opponent",
                    at=(2, 2),
                    facing="down",
                    passives=["exposed"],
                    stats={"dodge_chance": 20},
                ),
                reserve=[unit("rookie", at=None, passives=["sturdy"])],
                variables={"phase": 2},
                objectives=[WIN],
                board=grid(
                    width=5, height=5, elevation=[[0, 0, 0, 5, 0]] + [[0] * 5] * 4
                ),
            ),
        )
    )


def give(state, unit_id, *statuses):
    for number, status in enumerate(statuses, start=100):
        state.units[unit_id].statuses.append(
            StatusInstance(status, None, 2, None, number, 0)
        )


def check(state, data, context):
    return holds(state, COND.validate_python(data), context)


def read(state, data, context):
    return amount(state, QUANTITY.validate_python(data), context)


def test_one_rounding_at_the_end(state):
    give(state, "ali", "fury", "weak")
    assert stat(state, "ali", "attack") == 30


@pytest.mark.parametrize(
    ("hp", "grade", "expected"), [(40, 3, 130), (7, 3, 195), (7, 4, 210), (8, 3, 130)]
)
def test_versos_grade(state, hp, grade, expected):
    state.units["verso"].hp = hp
    state.units["verso"].resources["grade"].value = grade
    assert stat(state, "verso", "outgoing_damage") == expected


def test_limits_and_effective_starting_hp(state):
    give(state, "ramza", "drained")
    assert [stat(state, "ramza", s) for s in ("speed", "max_hp", "dodge_chance")] == [
        0,
        1,
        100,
    ]
    assert state.units["tank"].hp == 120


@pytest.mark.parametrize(
    ("direction", "dodge"),
    [(None, 20), (Direction.FRONT, 20), (Direction.SIDE, 10), (Direction.BACK, 0)],
)
def test_modifiers_read_the_hit(state, direction, dodge):
    hit = direction and HitSnapshot(
        1, "ramza", "wiegraf", "attack", (), direction, False, "physical"
    )
    assert stat(state, "wiegraf", "dodge_chance", other="ramza", hit=hit) == dodge


def test_conditions(state):
    state.units["verso"].hp = 7
    assert check(state, BELOW_10, Context(me="verso"))
    state.units["verso"].hp = 8
    assert not check(state, BELOW_10, Context(me="verso"))
    reaction_hit = {"hit": {"tag": "reaction"}}
    assert not check(state, reaction_hit, Context(me="ramza")) and check(
        state, {"not": reaction_hit}, Context(me="ramza")
    )
    assert not check(state, {"relation": ["enemy"]}, Context(me="ramza"))
    assert check(state, {"relation": ["enemy"]}, Context(me="ramza", other="wiegraf"))
    assert check(state, {"all": []}, Context()) and not check(
        state, {"any": []}, Context()
    )
    enemies = {
        "compare": {"quantity": "count", "sides": ["enemy"]},
        "op": "=",
        "value": 1,
    }
    assert check(state, enemies, Context(me="ramza")) and not check(
        state, enemies, Context()
    )
    at_cell = {
        "compare": {"quantity": "count", "team": "player", "cells": [[2, 1]]},
        "op": ">=",
        "value": 1,
    }
    assert check(state, at_cell, Context())
    high = {"compare": {"quantity": "elevation_diff"}, "op": ">=", "value": 2}
    state.units["ramza"].position = (3, 0)
    assert check(state, high, Context(me="ramza", other="wiegraf")) and not check(
        state, high, Context(me="ramza")
    )


def test_the_other_unit_of_an_event():
    damage = Event(EventKind.DAMAGE, cause="a", subject="b")
    assert [other_of(me, damage) for me in ("a", "b", "c", None)] == [
        "b",
        "a",
        "b",
        "b",
    ]
    assert other_of("c", Event(EventKind.SKILL_USED, cause="a")) == "a"
    assert other_of("a", Event(EventKind.TURN_STARTED, subject="a")) is None


def test_the_other_unit_is_missing_when_the_event_has_nobody_else():
    assert other_of("a", Event(EventKind.SKILL_USED, cause="a")) is None
    assert other_of(None, Event(EventKind.BATTLE_STARTED)) is None
    assert other_of("a", Event(EventKind.DAMAGE, cause="a", subject="a")) == "a"


# From here on, each test checks one rule.


def test_context_and_amount_are_frozen():
    with pytest.raises(FrozenInstanceError):
        Context().me = "a"
    with pytest.raises(FrozenInstanceError):
        Amount(1).value = 2


def test_who_names_a_unit_of_the_context():
    event = Event(EventKind.DAMAGE, cause="c", subject="s")
    context = Context(me="a", other="b", event=event)
    assert [
        who(context, of) for of in ("bearer", "other", "cause", "subject", "ramza")
    ] == ["a", "b", "c", "s", "ramza"]


def test_who_finds_nobody_the_context_does_not_have():
    assert [who(Context(), of) for of in ("bearer", "other", "cause", "subject")] == [
        None
    ] * 4
    assert who(Context(), "ramza") == "ramza"


# A comparison is `value op threshold * scale`: each operator at, below and above.
@pytest.mark.parametrize(
    ("op", "below", "at", "above"),
    [
        ("<", False, False, True),
        ("<=", False, True, True),
        ("=", False, True, False),
        (">=", True, True, False),
        (">", True, False, False),
    ],
)
def test_comparisons_at_the_threshold(state, op, below, at, above):
    state.battle_turns = 5
    results = [
        check(
            state, {"compare": {"quantity": "turns"}, "op": op, "value": t}, Context()
        )
        for t in (4, 5, 6)
    ]
    assert results == [below, at, above]


def test_amount_compares_without_dividing():
    seven_of_eighty = Amount(700, 80)
    assert [seven_of_eighty.compare(Op.LT, t) for t in (8, 9, 10)] == [
        False,
        True,
        True,
    ]
    assert Amount(800, 80).compare(Op.EQ, 10) and not Amount(800, 80).compare(Op.EQ, 11)


def test_percentages_are_exact(state):
    state.units["verso"].hp = 7
    assert read(
        state, {"quantity": "hp", "of": "verso", "percent": True}, Context()
    ) == Amount(700, 80, "verso")
    assert read(state, {"quantity": "hp", "of": "verso"}, Context()) == Amount(7, 1)
    assert read(
        state,
        {"quantity": "resource", "resource": "grade", "of": "verso", "percent": True},
        Context(),
    ) == Amount(300, 4, "verso")
    assert read(
        state, {"quantity": "resource", "resource": "grade", "of": "verso"}, Context()
    ) == Amount(3, 1)


def test_a_percentage_of_hp_is_of_the_unit_it_names_not_the_bearer(state):
    # Verso has 80 maximum hit points, the bearer Tank 120.
    context = Context(me="tank", other="verso")
    below_10 = BELOW_10 | {"compare": BELOW_10["compare"] | {"of": "other"}}
    state.units["verso"].hp = 7
    assert check(state, below_10, context)  # 700 < 800
    state.units["verso"].hp = 9
    assert not check(
        state, below_10, context
    )  # 900 < 800; with Tank's maximum, 900 < 1200
    assert read(state, below_10["compare"], context) == Amount(900, 80, "verso")


def test_a_percentage_of_hp_is_of_the_effective_maximum(state):
    # Tank has 100 base and 120 effective maximum hit points.
    below_10 = BELOW_10 | {"op": "<"}
    at_10 = BELOW_10 | {"op": "="}
    state.units["tank"].hp = 11
    assert check(state, below_10, Context(me="tank")) and not check(
        state, at_10, Context(me="tank")
    )
    state.units["tank"].hp = 12
    assert not check(state, below_10, Context(me="tank")) and check(
        state, at_10, Context(me="tank")
    )


def test_a_resource_without_maximum_is_always_full_and_a_missing_one_is_empty(state):
    percent = {
        "quantity": "resource",
        "resource": "void",
        "of": "ramza",
        "percent": True,
    }
    assert read(state, percent, Context()) == Amount(100, 1)
    assert read(state, percent | {"of": "verso"}, Context()) == Amount(100, 1)
    assert read(state, percent | {"of": "ali"}, Context()) == Amount(0, 1)
    assert read(state, percent | {"of": "ali", "percent": False}, Context()) == Amount(
        0, 1
    )


def test_charges_of_a_status(state):
    charges = {"quantity": "charges", "status": "foretell", "of": "ali"}
    assert read(state, charges, Context()) == Amount(0)
    state.units["ali"].statuses.append(StatusInstance("plain", None, 2, None, 100, 0))
    state.units["ali"].statuses.append(StatusInstance("foretell", None, 2, 3, 101, 0))
    assert read(state, charges, Context()) == Amount(3)
    assert read(state, charges | {"status": "plain"}, Context()) == Amount(0)


def test_charged_actions(state):
    charging = {"quantity": "charging", "of": "ali"}
    for number, unit_id in enumerate(("ali", "ramza", "ali"), start=1):
        state.timeline.charges.append(
            ChargeEntry(number, unit_id, "slash", None, None, 100, 0)
        )
    assert read(state, charging, Context()) == Amount(2)
    assert read(state, charging | {"of": "ramza"}, Context()) == Amount(1)
    assert read(state, charging | {"of": "tank"}, Context()) == Amount(0)


def test_variables_and_turns(state):
    state.battle_turns = 7
    state.units["ali"].turns = 3
    assert read(
        state, {"quantity": "variable", "variable": "phase"}, Context()
    ) == Amount(2)
    assert read(state, {"quantity": "turns"}, Context()) == Amount(7)
    assert read(state, {"quantity": "turns", "of": "ali"}, Context()) == Amount(3)
    assert read(
        state, {"quantity": "turns", "of": "bearer"}, Context(me="ali")
    ) == Amount(3)


@pytest.mark.parametrize(
    "quantity",
    [
        {"quantity": "hp", "of": "bearer"},
        {"quantity": "resource", "resource": "grade", "of": "other"},
        {"quantity": "charges", "status": "foretell", "of": "cause"},
        {"quantity": "charging", "of": "subject"},
        {"quantity": "turns", "of": "bearer"},
        {"quantity": "count", "sides": ["ally"]},
        {"quantity": "elevation_diff"},
    ],
)
def test_a_quantity_about_nobody_is_missing_data(state, quantity):
    assert read(state, quantity, Context()) is None
    # Even `= 0` is false: a missing quantity is not zero.
    assert not check(state, {"compare": quantity, "op": "=", "value": 0}, Context())
    assert check(
        state, {"not": {"compare": quantity, "op": "=", "value": 0}}, Context()
    )


def test_counts_by_sides(state):
    def count(me, *sides):
        return read(state, {"quantity": "count", "sides": list(sides)}, Context(me=me))

    assert [count("ramza", side) for side in ("self", "ally", "enemy")] == [
        Amount(1),
        Amount(3),
        Amount(1),
    ]
    assert count("ramza", "self", "ally") == Amount(4)
    assert count("wiegraf", "ally") == Amount(0)
    assert count("wiegraf", "enemy") == Amount(4)


def test_counts_by_team_and_state(state):
    def count(**group):
        return read(state, {"quantity": "count"} | group, Context())

    assert count(team="player") == Amount(4) and count(team="opponent") == Amount(1)
    state.units["tank"].unit_state = UnitStatus.KO
    assert count(team="player") == Amount(3)
    assert count(team="player", state="ko") == Amount(1)
    assert count(team="player", state="reserve") == Amount(1)
    assert count(team="player", state="exited") == Amount(0)


def test_counts_on_cells(state):
    def count(cells):
        return read(
            state, {"quantity": "count", "team": "player", "cells": cells}, Context()
        )

    assert count([[2, 1], [0, 0], [4, 4]]) == Amount(2)
    assert count([[4, 4]]) == Amount(0)
    assert count([]) == Amount(0)


def test_the_difference_in_elevation(state):
    diff = {"quantity": "elevation_diff"}
    state.units["ramza"].position = (3, 0)  # elevation 5; Wiegraf's cell is at 0
    assert read(state, diff, Context(me="ramza", other="wiegraf")) == Amount(5)
    assert read(state, diff, Context(me="wiegraf", other="ramza")) == Amount(-5)
    assert read(state, diff, Context(me="ali", other="ali")) == Amount(0)


def test_the_difference_in_elevation_needs_both_cells(state):
    diff = {"quantity": "elevation_diff"}
    assert read(state, diff, Context(other="wiegraf")) is None
    assert read(state, diff, Context(me="ramza", other="rookie")) is None
    assert read(state, diff, Context(me="rookie", other="ramza")) is None


def test_without_a_grid_the_difference_in_elevation_is_zero():
    state = make_state(
        make_catalog(
            scenario=scenario(
                unit("a", at=None, stats={"movement_range": None}),
                unit("b", team="opponent", at=None),
                gridless=True,
            )
        )
    )
    diff = {"quantity": "elevation_diff"}
    assert read(state, diff, Context(me="a", other="b")) == Amount(0)
    assert read(state, diff, Context(me="a")) is None
    assert stat(state, "a", "movement_range") == 0


def test_a_unit_has_a_status(state):
    has_fury = {"has_status": "fury", "of": "ramza"}
    assert not check(state, has_fury, Context())
    give(state, "ramza", "fury")
    assert check(state, has_fury, Context())
    assert not check(state, {"has_status": "weak", "of": "ramza"}, Context())
    assert not check(state, has_fury | {"of": "ali"}, Context())
    assert check(state, has_fury | {"of": "bearer"}, Context(me="ramza"))
    assert check(state, has_fury | {"of": "other"}, Context(other="ramza"))
    assert not check(state, has_fury | {"of": "other"}, Context())


def test_a_condition_can_name_the_cause_and_the_subject_of_the_event(state):
    give(state, "ali", "fury")
    event = Event(EventKind.DAMAGE, cause="ali", subject="ramza")
    context = Context(me="verso", event=event)
    assert check(state, {"has_status": "fury", "of": "cause"}, context)
    assert not check(state, {"has_status": "fury", "of": "subject"}, context)
    assert not check(state, {"has_status": "fury", "of": "cause"}, Context(me="verso"))


def test_a_unit_is_in_a_state(state):
    ko = {"unit_state": "ko", "of": "tank"}
    on_field = {"unit_state": "on_field", "of": "tank"}
    assert check(state, on_field, Context()) and not check(state, ko, Context())
    state.units["tank"].unit_state = UnitStatus.KO
    assert check(state, ko, Context()) and not check(state, on_field, Context())
    assert not check(state, ko | {"of": "bearer"}, Context())
    assert check(state, {"unit_state": "reserve", "of": "rookie"}, Context())


def test_relations(state):
    def related(me, other, *relations):
        return check(state, {"relation": list(relations)}, Context(me=me, other=other))

    assert related("ramza", "ramza", "self") and not related(
        "ramza", "ramza", "ally", "enemy"
    )
    assert related("ramza", "ali", "ally") and not related(
        "ramza", "ali", "self", "enemy"
    )
    assert related("ramza", "wiegraf", "enemy") and not related(
        "ramza", "wiegraf", "self", "ally"
    )
    assert related("ramza", "wiegraf", "self", "enemy")
    assert not related(None, "ali", "ally") and not related("ramza", None, "ally")


def test_and_or_not(state):
    yes, no = {"all": []}, {"any": []}
    assert check(state, {"all": [yes, yes]}, Context()) and not check(
        state, {"all": [yes, no]}, Context()
    )
    assert not check(state, {"all": [no, yes]}, Context())
    assert check(state, {"any": [no, yes]}, Context()) and check(
        state, {"any": [yes, no]}, Context()
    )
    assert not check(state, {"any": [no, no]}, Context())
    assert check(state, {"not": no}, Context()) and not check(
        state, {"not": yes}, Context()
    )
    assert check(state, {"not": {"not": yes}}, Context())


HIT = HitSnapshot(
    1, "ali", "wiegraf", "slash", ("reaction",), Direction.SIDE, True, "fire"
)


@pytest.mark.parametrize(
    ("hit_filter", "matches"),
    [
        ({}, True),
        ({"skill": "slash"}, True),
        ({"skill": "bash"}, False),
        ({"tag": "reaction"}, True),
        ({"from": ["side", "back"]}, True),
        ({"from": ["front", "back"]}, False),
        ({"critical": True}, True),
        ({"critical": False}, False),
        ({"element": "fire"}, True),
        ({"element": "physical"}, False),
        (
            {
                "skill": "slash",
                "critical": True,
                "from": ["side"],
                "element": "fire",
                "tag": "reaction",
            },
            True,
        ),
        (
            {
                "skill": "slash",
                "critical": True,
                "from": ["side"],
                "element": "physical",
                "tag": "reaction",
            },
            False,
        ),
        (
            {
                "skill": "bash",
                "critical": True,
                "from": ["side"],
                "element": "fire",
                "tag": "reaction",
            },
            False,
        ),
    ],
)
def test_the_hit_has_to_match_every_field_given(state, hit_filter, matches):
    assert check(state, {"hit": hit_filter}, Context(hit=HIT)) is matches


def test_a_hit_condition_needs_a_hit(state):
    assert not check(state, {"hit": {}}, Context())
    plain = HitSnapshot(
        2, "ali", "wiegraf", "slash", (), Direction.FRONT, False, "physical"
    )
    assert not check(state, {"hit": {"tag": "reaction"}}, Context(hit=plain))
    assert check(state, {"not": {"hit": {"tag": "reaction"}}}, Context(hit=plain))
    # The hit of the event is not read unless the caller puts it in the context.
    assert not check(
        state, {"hit": {}}, Context(event=Event(EventKind.DAMAGE, hit=HIT))
    )


def test_modifiers_count_only_for_their_bearer(state):
    assert (stat(state, "ali", "attack"), stat(state, "ramza", "attack")) == (30, 10)
    assert stat(state, "ali", "defence") == 0


def test_modifiers_read_the_other_unit(state):
    assert stat(state, "ramza", "crit_chance", other="wiegraf") == 17
    assert stat(state, "ramza", "crit_chance", other="ali") == 10
    assert stat(state, "ramza", "crit_chance") == 10


def test_a_stepped_value_reads_its_quantity_and_is_zero_if_missing(state):
    # Scout adds 7 for each grade of the other unit, Verso has grade 3.
    assert stat(state, "ramza", "attack", other="verso") == 10 + 21
    assert stat(state, "ramza", "attack", other="ali") == 10
    assert stat(state, "ramza", "attack") == 10


# A negative intermediate value shows how the single division rounds: down.
@pytest.mark.parametrize(
    ("statuses", "expected"),
    [((), -25), (("ward",), -38), (("ward", "ward_more"), -57)],
)
def test_the_division_rounds_down_with_negative_values(state, statuses, expected):
    # -25 * 150 / 100 = -37.5 and -25 * 150 * 150 / 100^2 = -56.25.
    give(state, "ramza", *statuses)
    assert stat(state, "ramza", "resistance.fire") == expected


def test_resistances_stay_between_minus_100_and_100(state):
    def set_fire_resistance(unit_id, value):
        unit = state.units[unit_id]
        unit.stats = unit.stats.model_copy(update={"resistances": {"fire": value}})

    set_fire_resistance("ali", 90)
    give(state, "ali", "ward")  # 90 * 150 / 100 = 135
    set_fire_resistance("ramza", -80)  # with Frail: -80 - 25 = -105
    assert (
        stat(state, "ali", "resistance.fire"),
        stat(state, "ramza", "resistance.fire"),
    ) == (100, -100)


def test_an_unknown_statistic_is_an_error(state):
    with pytest.raises(ValueError, match="unknown stat"):
        stat(state, "ali", "luck")


def test_a_max_hp_modifier_cannot_depend_on_a_condition():
    # This is what keeps `stat` from calling itself through a percentage of hp.
    sick = {
        "id": "sick",
        "name": "Sick",
        "modifiers": [mod("max_hp", "mul", 50, **{"if": BELOW_10})],
    }
    with pytest.raises(ContentErrors):
        make_catalog(passives=[sick], scenario=scenario(unit("a", passives=["sick"])))
