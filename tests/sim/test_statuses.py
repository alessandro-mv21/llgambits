from dataclasses import fields

import pytest

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.modifiers import DAMAGE_MULTIPLIERS, ModifierOp, Stat, StatModifier
from src.sim.statuses import StatusDef
from src.sim.targeting import reachable_destinations
from src.sim.testing import create_test_unit
from src.sim.timeline import preview_turns
from src.sim.unit import Team, UnitStats


def status_def(status_id: str, *modifiers: StatModifier, **changes) -> StatusDef:
    return StatusDef(
        id=status_id, name=status_id.title(), modifiers=modifiers, **changes
    )


def multiply(stat: Stat, value: int) -> StatModifier:
    return StatModifier(stat=stat, op=ModifierOp.MULTIPLY, value=value)


def add(stat: Stat, value: int) -> StatModifier:
    return StatModifier(stat=stat, op=ModifierOp.ADD, value=value)


def test_every_stat_but_the_damage_multipliers_is_a_base_stat() -> None:
    base_fields = {field.name for field in fields(UnitStats)}

    assert {
        stat.value for stat in Stat if stat not in DAMAGE_MULTIPLIERS
    } <= base_fields


@pytest.mark.parametrize("turns", [0, -1])
def test_turns_below_one_are_rejected(turns: int) -> None:
    with pytest.raises(ValueError):
        status_def("poison").new_status("b", turns=turns)


def test_new_status_starts_with_all_its_turns() -> None:
    status = status_def("poison").new_status("b", turns=3)

    assert status.source_id == "b"
    assert status.remaining_turns == 3
    assert status_def("mark").new_status("b", turns=None).remaining_turns is None


def test_without_statuses_stats_are_the_base_ones() -> None:
    unit = create_test_unit(BoardPosition(0, 0), movement_range=3, speed=100)

    assert unit.stat(Stat.MOVEMENT_RANGE) == 3
    assert unit.stat(Stat.SPEED) == 100
    assert unit.stat(Stat.OUTGOING_DAMAGE) == 100
    assert unit.stat(Stat.INCOMING_DAMAGE) == 100


def test_statuses_combine_their_modifiers() -> None:
    unit = create_test_unit(BoardPosition(0, 0), movement_range=3)
    for definition in [
        status_def("haste", add(Stat.MOVEMENT_RANGE, 2)),
        status_def("mark", multiply(Stat.INCOMING_DAMAGE, 200)),
        status_def("guard", multiply(Stat.INCOMING_DAMAGE, 50)),
    ]:
        unit.statuses[definition.id] = definition.new_status("b", turns=None)

    assert unit.stat(Stat.MOVEMENT_RANGE) == 5
    assert unit.stat(Stat.INCOMING_DAMAGE) == 100
    assert unit.base_stats.movement_range == 3


def test_same_status_again_replaces_the_old_one() -> None:
    unit = create_test_unit(BoardPosition(0, 0))
    poison = status_def("poison")
    unit.statuses[poison.id] = poison.new_status("b", turns=3)

    unit.statuses[poison.id] = poison.new_status("c", turns=3)

    assert list(unit.statuses) == ["poison"]
    assert unit.statuses["poison"].source_id == "c"


def test_effective_stats_drive_movement_and_turn_order() -> None:
    # "a" and "b" have the same speed and are both scheduled at tick 1000
    state = new_battle_state(
        Board(5, 1),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", movement_range=2),
            create_test_unit(BoardPosition(4, 0), unit_id="b", team=Team.OPPONENT),
        ],
    )
    slow = status_def(
        "slow", multiply(Stat.MOVEMENT_RANGE, 50), multiply(Stat.SPEED, 50)
    )
    state.unit("a").statuses[slow.id] = slow.new_status("b", turns=None)

    assert set(reachable_destinations(state, "a")) == {BoardPosition(1, 0)}
    # tick 1000: "b" wins the tie with a higher effective speed, then "a" keeps
    # its turn already scheduled; from then on "a" waits twice as long, and
    # also loses the tie at tick 3000
    assert preview_turns(state, 4) == ["b", "a", "b", "b"]
