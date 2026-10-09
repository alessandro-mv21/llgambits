import pytest

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.skills import (
    CellsInArea,
    CreateZoneDef,
    DamageDef,
    HealDef,
    Relation,
    SkillDef,
    SkillEffect,
    SkillUser,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.targeting import (
    aim_reaches_something,
    candidate_aims,
    relation,
    units_in_area,
    valid_aims,
)
from src.sim.testing import create_test_unit, effects_on
from src.sim.unit import Team

ANYONE = Relation.SELF | Relation.ALLY | Relation.ENEMY


def hit(side: Relation, max_distance: int) -> SkillDef:
    return SkillDef(
        id="hit",
        name="Hit",
        max_distance=max_distance,
        effects=effects_on(UnitsInArea(side=side), DamageDef(power=1)),
    )


@pytest.fixture
def state() -> BattleState:
    # "a" and its ally "c" against "b"; "ko" is a knocked out enemy
    ko = create_test_unit(BoardPosition(0, 2), unit_id="ko", team=Team.OPPONENT)
    ko.current_hp = 0
    return new_battle_state(
        Board(4, 4),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", speed=110),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(BoardPosition(0, 1), unit_id="c"),
            ko,
        ],
    )


@pytest.mark.parametrize(
    ("other_id", "expected"),
    [("a", Relation.SELF), ("c", Relation.ALLY), ("b", Relation.ENEMY)],
)
def test_relation_classifies_self_ally_and_enemy(
    state: BattleState, other_id: str, expected: Relation
) -> None:
    assert relation(state.unit("a"), state.unit(other_id)) == expected


@pytest.mark.parametrize(
    ("side", "cell", "expected"),
    [
        (Relation.ENEMY, BoardPosition(1, 0), ["b"]),
        (Relation.ENEMY, BoardPosition(0, 1), []),  # an ally
        (Relation.ALLY, BoardPosition(0, 0), []),  # ALLY leaves out the user
        (Relation.SELF | Relation.ALLY, BoardPosition(0, 0), ["a"]),
        (ANYONE, BoardPosition(2, 2), []),  # empty cell
    ],
)
def test_units_in_area_are_the_matching_unit_on_the_cell(
    state: BattleState, side: Relation, cell: BoardPosition, expected: list[str]
) -> None:
    assert units_in_area(state, "a", UnitsInArea(side=side), [cell]) == expected


@pytest.mark.parametrize(("requires_alive", "expected"), [(True, []), (False, ["ko"])])
def test_knocked_out_units_are_recipients_only_if_allowed(
    state: BattleState, requires_alive: bool, expected: list[str]
) -> None:
    selector = UnitsInArea(side=Relation.ENEMY, requires_alive=requires_alive)

    assert units_in_area(state, "a", selector, [BoardPosition(0, 2)]) == expected


def test_candidate_aims_are_every_cell_in_range(state: BattleState) -> None:
    assert candidate_aims(state, "a", hit(Relation.ENEMY, 1)) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]


def test_valid_aims_are_the_candidates_with_recipients(state: BattleState) -> None:
    assert valid_aims(state, "a", hit(ANYONE, 1)) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]
    assert valid_aims(state, "a", hit(ANYONE, 2)) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]  # the KO unit at distance 2 is left out; (1, 1) and (2, 0) are empty


def test_any_effect_with_a_recipient_makes_an_aim_valid(state: BattleState) -> None:
    # damage to enemies, heal to allies: the ally's cell is valid for the heal
    skill = SkillDef(
        id="mixed",
        name="Mixed",
        max_distance=1,
        effects=(
            SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=1)),
            SkillEffect(
                on=UnitsInArea(side=Relation.ALLY), effect=HealDef(max_hp_percent=10)
            ),
        ),
    )

    assert valid_aims(state, "a", skill) == [BoardPosition(1, 0), BoardPosition(0, 1)]


def test_effects_on_the_user_do_not_make_an_aim_valid(state: BattleState) -> None:
    skill = SkillDef(
        id="drain",
        name="Drain",
        max_distance=3,
        effects=(
            SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=1)),
            SkillEffect(on=SkillUser(), effect=HealDef(max_hp_percent=10)),
        ),
    )

    assert not aim_reaches_something(state, "a", skill, BoardPosition(2, 2))
    assert aim_reaches_something(state, "a", skill, BoardPosition(1, 0))


def test_effects_on_cells_make_free_cells_valid_aims(state: BattleState) -> None:
    skill = SkillDef(
        id="burn",
        name="Burn",
        max_distance=3,
        effects=effects_on(CellsInArea(), CreateZoneDef(zone_id="fire", turns=None)),
    )

    assert aim_reaches_something(state, "a", skill, BoardPosition(2, 2))


def test_empty_side_is_rejected() -> None:
    with pytest.raises(ValueError, match="side"):
        UnitsInArea(side=Relation(0))


def test_skill_with_effects_only_on_its_user_is_rejected() -> None:
    with pytest.raises(ValueError, match="no effect on its area"):
        SkillDef(
            id="rest",
            name="Rest",
            max_distance=0,
            effects=effects_on(SkillUser(), HealDef(max_hp_percent=10)),
        )


@pytest.mark.parametrize(
    "build",
    [
        lambda: SkillEffect(
            on=UnitsInArea(side=Relation.ENEMY),
            effect=CreateZoneDef(zone_id="fire", turns=None),
        ),
        lambda: SkillEffect(
            on=SkillUser(), effect=CreateZoneDef(zone_id="fire", turns=None)
        ),
        lambda: SkillEffect(on=CellsInArea(), effect=DamageDef(power=1)),
    ],
)
def test_cell_effects_go_only_to_cells_and_cells_only_receive_them(build) -> None:
    with pytest.raises(ValueError, match="cells"):
        build()
