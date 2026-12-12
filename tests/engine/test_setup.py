import copy

import pytest

from src.engine.defs.base import Facing, UnitStatus
from src.engine.dice import BattleDice
from src.engine.events import Event, EventKind
from src.engine.setup import new_state
from src.engine.state import ResourceValue
from tests.engine.helpers import (
    enemies,
    grid,
    make_catalog,
    make_state,
    scenario,
    skill,
    stats,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 10, "start": 3, "per_turn": 1, "all_units": True}
MUD = {"id": "mud", "name": "Mud", "move_cost": 3}
WIN = {
    "id": "win",
    "result": "victory",
    "text": "Win",
    "condition": {"unit_state": "ko", "of": "goblin"},
}


def win_when_ko(unit_id):
    return WIN | {"condition": {"unit_state": "ko", "of": unit_id}}


TOUGH = {"id": "tough", "name": "Tough"}
SLASH = skill("slash", enemies({"type": "damage", "power": 100}))
GOBLIN = {
    "id": "goblin",
    "name": "Goblin",
    "stats": stats(max_hp=60),
    "skills": ["slash"],
    "passives": ["tough"],
    "resources": {"ap": {"start": 7}},
}


def catalog():
    return make_catalog(
        resources=[AP],
        zones=[MUD],
        scenario=scenario(
            unit("ramza", at=(0, 1)),
            unit("goblin", team="opponent", at=(3, 1), readiness=200, hp=50),
            reserve=[unit("archer", team="opponent", at=None)],
            objectives=[WIN],
            variables={"phase": 1},
            board=grid(
                width=4,
                height=3,
                zones=[{"zone": "mud", "cell": [1, 1], "turns": None}],
            ),
        ),
    )


def test_a_new_state_follows_the_scenario():
    state = make_state(catalog(), seed=42)
    assert list(state.units) == ["ramza", "goblin", "archer"]
    ramza, goblin, archer = state.units.values()
    assert (ramza.unit_state, archer.unit_state) == (
        UnitStatus.ON_FIELD,
        UnitStatus.RESERVE,
    )
    assert (ramza.facing, goblin.facing, archer.facing) == (
        Facing.RIGHT,
        Facing.LEFT,
        None,
    )
    assert (ramza.hp, goblin.hp) == (100, 50)
    assert ramza.resources == {"ap": ResourceValue(3, 10, 1)}
    assert state.timeline.readiness == {"ramza": 0, "goblin": 200}
    assert state.zones[(1, 1)].zone == "mud" and state.zones[(1, 1)].source is None
    assert (state.variables, state.objectives) == ({"phase": 1}, {"win": True})
    assert state.turn is None and state.outcome is None and state.log == []


def test_the_units_keep_the_order_of_the_scenario_with_the_reserve_last():
    state = make_state(catalog())
    assert [(u.id, u.order) for u in state.units.values()] == [
        ("ramza", 0),
        ("goblin", 1),
        ("archer", 2),
    ]
    assert [u.position for u in state.units.values()] == [(0, 1), (3, 1), None]
    assert "archer" not in state.timeline.readiness


def test_a_unit_starts_with_what_its_model_and_the_scenario_give():
    slasher = {
        "id": "g2",
        "unit": "goblin",
        "team": "opponent",
        "position": [3, 0],
        "name": "Big one",
        "boss": True,
        "stats": {"max_hp": 80},
    }
    state = make_state(
        make_catalog(
            resources=[AP],
            passives=[TOUGH],
            skills=[SLASH],
            units=[GOBLIN],
            scenario=scenario(unit("ramza"), slasher, objectives=[win_when_ko("g2")]),
        )
    )
    ramza, goblin = state.units.values()
    assert (goblin.name, goblin.boss, goblin.team) == ("Big one", True, "opponent")
    assert (goblin.stats.max_hp, goblin.stats.attack) == (80, 10)
    assert goblin.hp == 80  # unhurt: the base maximum of this unit, not the model's
    assert goblin.skills == ["slash"] and goblin.passives == ("tough",)
    assert goblin.resources == {"ap": ResourceValue(7, 10, 1)}
    assert (ramza.name, ramza.boss, ramza.skills, ramza.passives) == (
        "Ramza",
        False,
        [],
        (),
    )
    assert (goblin.turns, goblin.statuses, goblin.born) == (0, [], 0)


def test_the_skills_of_a_unit_are_a_copy_of_its_definition():
    other = {"id": "g3", "unit": "goblin", "team": "opponent", "position": [3, 1]}
    cat = make_catalog(
        resources=[AP],
        passives=[TOUGH],
        skills=[SLASH],
        units=[GOBLIN],
        scenario=scenario(
            unit("ramza"),
            {"id": "g2", "unit": "goblin", "team": "opponent", "position": [3, 0]},
            other,
        ),
    )
    state = make_state(cat)
    state.units["g2"].skills.append("fireball")
    assert state.units["g3"].skills == ["slash"]
    assert cat.units["goblin"].skills == ["slash"]


def test_the_resources_of_each_unit_are_its_own():
    cat = make_catalog(
        resources=[AP],
        scenario=scenario(
            unit("a", resources={"ap": {"max": 6, "start": 5, "per_turn": 2}}),
            unit("b", at=(1, 0)),
        ),
    )
    state = make_state(cat)
    assert state.units["a"].resources == {"ap": ResourceValue(5, 6, 2)}
    assert state.units["b"].resources == {"ap": ResourceValue(3, 10, 1)}
    state.units["b"].resources["ap"].value = 0
    assert state.units["a"].resources["ap"].value == 5
    assert cat.resources["ap"].start == 3


def test_a_unit_faces_what_the_scenario_says_or_else_the_nearest_enemy():
    cat = make_catalog(
        scenario=scenario(
            unit("a", at=(2, 2)),
            unit("ally", at=(2, 3)),  # next to `a`, yet not an enemy of it
            unit("turned", at=(0, 0), facing="up"),
            unit("near", team="opponent", at=(2, 0)),
            unit("tie", team="opponent", at=(0, 2)),  # as near to `a` as `near`
            unit("far", team="opponent", at=(4, 4)),
            reserve=[
                unit("late", team="opponent", at=None, facing="left"),
                unit("later", team="opponent", at=None),
            ],
            objectives=[win_when_ko("far")],
        )
    )
    faces = {u.id: u.facing for u in make_state(cat).units.values()}
    assert faces == {
        "a": Facing.UP,  # `near` and `tie` are 2 away: the first of them counts
        "ally": Facing.UP,  # three enemies 3 away: again the first
        "turned": Facing.UP,  # written; the nearest enemy would make it right
        "near": Facing.DOWN,
        "tie": Facing.RIGHT,
        "far": Facing.LEFT,  # `ally` is its nearest enemy
        "late": Facing.LEFT,
        "later": None,
    }


def test_without_a_grid_nobody_has_a_cell_or_a_facing():
    cat = make_catalog(
        scenario=scenario(
            unit("a", at=None, facing="up"),
            unit("b", team="opponent", at=None),
            gridless=True,
        )
    )
    state = make_state(cat)
    assert state.grid is None and state.zones == {}
    assert [(u.position, u.facing) for u in state.units.values()] == [(None, None)] * 2


def test_the_zones_of_the_board_are_numbered_and_have_no_source():
    cat = make_catalog(
        zones=[MUD],
        scenario=scenario(
            unit("a"),
            board=grid(
                zones=[
                    {"zone": "mud", "cell": [2, 2], "turns": 3},
                    {"zone": "mud", "cell": [1, 4], "turns": None},
                ]
            ),
        ),
    )
    state = make_state(cat)
    first, second = state.zones[(2, 2)], state.zones[(1, 4)]
    assert (first.cell, first.turns, first.number) == ((2, 2), 3, 1)
    assert (second.cell, second.turns, second.number) == ((1, 4), None, 2)
    assert (first.source, first.born, second.source, second.born) == (None, 0, None, 0)
    assert state.new_number() == 3


def test_objectives_start_as_the_scenario_says_and_variables_are_copied():
    asleep = WIN | {"id": "trap", "active": False}
    cat = make_catalog(
        scenario=scenario(
            unit("goblin", team="opponent"),
            unit("ramza", at=(1, 0)),
            objectives=[WIN, asleep],
            variables={"phase": 1, "gold": 0},
        )
    )
    state = make_state(cat)
    assert state.objectives == {"win": True, "trap": False}
    assert list(state.objectives) == ["win", "trap"]
    state.variables["phase"] = 2
    assert cat.scenarios["test"].variables == {"phase": 1, "gold": 0}


def test_nothing_has_happened_yet():
    state = make_state(catalog())
    assert state.timeline.charges == [] and state.timeline.extra == []
    assert (state.hits, state.fired_this_turn, state.fired_this_battle) == (
        {},
        set(),
        set(),
    )
    assert (state.battle_turns, state.applied) == (0, 0)
    assert state.counter == 1  # only the zone of the board has a number
    assert state.zones[(1, 1)].born == 0
    assert all(u.born == 0 and u.turns == 0 for u in state.units.values())


def test_the_dice_come_from_the_seed():
    state = make_state(catalog(), seed=42)
    expected = BattleDice(42)
    assert [state.dice.percent() for _ in range(5)] == [
        expected.percent() for _ in range(5)
    ]


def test_an_unknown_scenario_is_an_error():
    with pytest.raises(KeyError):
        new_state(catalog(), "missing", 1)


def test_copies_share_definitions_and_nothing_else():
    state = make_state(catalog())
    twin = copy.deepcopy(state)
    assert (
        twin.catalog is state.catalog
        and twin.units["ramza"].stats is state.units["ramza"].stats
    )
    state.log.append(Event(EventKind.BATTLE_STARTED, data={"x": 1}))
    assert (
        copy.deepcopy(state).log == state.log
    )  # gli eventi sono immutabili e si condividono
    twin.units["ramza"].hp = 1
    assert state.units["ramza"].hp == 100
    assert [twin.dice.percent() for _ in range(3)] == [
        state.dice.percent() for _ in range(3)
    ]


def test_starting_hp_is_the_effective_maximum_unless_the_scenario_says_otherwise():
    sturdy = {
        "id": "sturdy",
        "name": "Sturdy",
        "modifiers": [{"stat": "max_hp", "op": "add", "value": 20}],
    }
    state = make_state(
        make_catalog(
            passives=[sturdy],
            scenario=scenario(
                unit("tank", at=(0, 0), passives=["sturdy"]),
                unit("hurt", at=(1, 0), passives=["sturdy"], hp=50),
                reserve=[unit("rookie", at=None, passives=["sturdy"])],
                objectives=[win_when_ko("tank")],
            ),
        )
    )
    assert [state.units[name].hp for name in ("tank", "hurt", "rookie")] == [
        120,
        50,
        120,
    ]
    assert state.log == []


def test_a_copy_shares_the_grid_the_scenario_and_the_events_only():
    state = make_state(catalog())
    state.log.append(Event(EventKind.BATTLE_STARTED, data={"x": 1}))
    twin = copy.deepcopy(state)
    assert twin.grid is state.grid and twin.scenario is state.scenario
    assert twin.log[0] is state.log[0]
    twin.log.append(Event(EventKind.BATTLE_STARTED))
    twin.units["ramza"].skills.append("slash")
    twin.units["ramza"].resources["ap"].value = 0
    twin.zones[(1, 1)].turns = 1
    twin.variables["phase"] = 9
    twin.objectives["win"] = False
    twin.fired_this_battle.add("r")
    twin.timeline.readiness["ramza"] = 500
    assert len(state.log) == 1 and state.units["ramza"].skills == []
    assert state.units["ramza"].resources["ap"].value == 3
    assert state.zones[(1, 1)].turns is None and state.variables == {"phase": 1}
    assert state.objectives == {"win": True} and state.fired_this_battle == set()
    assert state.timeline.readiness["ramza"] == 0
