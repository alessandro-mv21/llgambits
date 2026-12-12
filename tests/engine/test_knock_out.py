import pytest

from src.engine.defs.base import Facing, UnitStatus
from src.engine.effects.life import KnockOut
from src.engine.state import ChargeEntry, StatusInstance
from tests.engine.helpers import (
    make_battle,
    make_catalog,
    scenario,
    unit,
)


def downed(**fields):
    """A battle where b is on the field with no hit points, poisoned then burning,
    with two charges of its own around one of a's."""
    fight = make_battle(
        make_catalog(
            statuses=[
                {"id": "poison", "name": "Poison"},
                {"id": "burn", "name": "Burn"},
            ],
            scenario=scenario(
                unit("a"), unit("b", team="opponent", at=(2, 0)), **fields
            ),
        )
    )
    state = fight.state
    state.units["b"].hp = 0
    state.units["b"].statuses = [
        StatusInstance("poison", "a", 2, None, 1, 0),
        StatusInstance("burn", None, None, None, 2, 0),
    ]
    state.timeline.charges = [
        ChargeEntry(5, "b", "slash", None, "a", 100, 0),
        ChargeEntry(6, "a", "slash", None, "b", 100, 0),
        ChargeEntry(7, "b", "bolt", (0, 0), None, 50, 300),
    ]
    state.timeline.extra = ["b"]
    return fight


def logged(fight):
    return [(e.kind.value, e.cause, e.subject, dict(e.data)) for e in fight.state.log]


def test_a_unit_with_no_hit_points_goes_down_and_everything_of_it_goes_with_it():
    fight = downed()
    fight.drain([KnockOut("b", "a")])
    assert logged(fight) == [
        ("knocked_out", "a", "b", {}),
        ("status_removed", None, "b", {"status": "poison", "reason": "ko"}),
        ("status_removed", None, "b", {"status": "burn", "reason": "ko"}),
        ("charge_canceled", "b", None, {"charge": 5, "skill": "slash", "reason": "ko"}),
        ("charge_canceled", "b", None, {"charge": 7, "skill": "bolt", "reason": "ko"}),
    ]
    state = fight.state
    assert state.units["b"].unit_state == UnitStatus.KO
    assert state.units["b"].statuses == []
    assert [c.number for c in state.timeline.charges] == [6]
    assert list(state.timeline.readiness) == ["a"]


def test_a_unit_that_goes_down_stays_where_it_was_and_keeps_its_extra_turns_for_later():
    fight = downed()
    fight.drain([KnockOut("b", None)])
    unit_b = fight.state.units["b"]
    assert (unit_b.position, unit_b.facing, unit_b.hp) == ((2, 0), Facing.LEFT, 0)
    assert fight.state.timeline.extra == ["b"]
    assert fight.state.log[0].cause is None


def test_a_unit_with_hit_points_left_does_not_go_down():
    fight = downed()
    fight.state.units["b"].hp = 1
    fight.drain([KnockOut("b", "a")])
    assert fight.state.log == []
    assert fight.state.units["b"].unit_state == UnitStatus.ON_FIELD
    assert (
        len(fight.state.units["b"].statuses) == 2
        and "b" in fight.state.timeline.readiness
    )


@pytest.mark.parametrize(
    "state", [UnitStatus.KO, UnitStatus.EXITED, UnitStatus.RESERVE]
)
def test_a_unit_that_is_not_on_the_field_does_not_go_down(state):
    fight = downed()
    fight.state.units["b"].unit_state = state
    fight.drain([KnockOut("b", "a")])
    assert fight.state.log == [] and fight.state.units["b"].unit_state == state
    assert len(fight.state.units["b"].statuses) == 2
