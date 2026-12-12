from src.engine.defs.base import Direction, Team, UnitStatus
from src.engine.defs.effects import DamageEffect
from src.engine.events import HitSnapshot
from src.engine.state import Hit
from tests.engine.helpers import grid, make_catalog, make_state, scenario, unit


def test_the_fighting_units_are_those_on_the_field_with_hit_points():
    cat = make_catalog(
        scenario=scenario(
            unit("a", at=(0, 0)),
            unit("b", at=(1, 0)),
            unit("c", at=(2, 0)),
            unit("d", at=(3, 0)),
            reserve=[unit("e", at=None)],
            objectives=[
                {
                    "id": "win",
                    "result": "victory",
                    "text": "Win",
                    "condition": {"unit_state": "ko", "of": "a"},
                }
            ],
            board=grid(),
        )
    )
    state = make_state(cat)
    state.units["a"].unit_state = UnitStatus.KO
    state.units["c"].hp = 0
    assert [u.id for u in state.fighting_units()] == ["b", "d"]
    assert [u.on_field for u in state.units.values()] == [
        False,
        True,
        True,
        True,
        False,
    ]
    assert [u.fighting for u in state.units.values()] == [
        False,
        True,
        False,
        True,
        False,
    ]
    assert state.unit("b") is state.units["b"]
    assert state.units["e"].team is Team.PLAYER


def test_the_numbers_of_instances_never_repeat():
    state = make_state(make_catalog(scenario=scenario(unit("a"))))
    assert [state.new_number() for _ in range(3)] == [1, 2, 3]
    assert state.counter == 3


def test_a_snapshot_of_a_hit_is_what_events_say_about_it():
    hit = Hit(
        number=7,
        source="a",
        target="b",
        skill="slash",
        effect=DamageEffect(type="damage", power=100, element="fire"),
        tags=("reaction",),
        direction=Direction.BACK,
        dodge=40,
        roll=101,
        crit=3,
        critical=True,
        reductions=[30],
    )
    assert hit.snapshot() == HitSnapshot(
        7, "a", "b", "slash", ("reaction",), Direction.BACK, True, "fire"
    )
