import pytest

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.skills import TargetingRule, TargetSide
from src.sim.state import BattleState
from src.sim.targeting import candidate_aims, recipients, relation, valid_aims
from src.sim.testing import create_test_unit
from src.sim.unit import Team

ANYONE = TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY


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
    [("a", TargetSide.SELF), ("c", TargetSide.ALLY), ("b", TargetSide.ENEMY)],
)
def test_relation_classifies_self_ally_and_enemy(
    state: BattleState, other_id: str, expected: TargetSide
) -> None:
    assert relation(state.unit("a"), state.unit(other_id)) == expected


@pytest.mark.parametrize(
    ("side", "cell", "expected"),
    [
        (TargetSide.ENEMY, BoardPosition(1, 0), ["b"]),
        (TargetSide.ENEMY, BoardPosition(0, 1), []),  # an ally
        (TargetSide.ALLY, BoardPosition(0, 0), []),  # ALLY leaves out the user
        (TargetSide.SELF | TargetSide.ALLY, BoardPosition(0, 0), ["a"]),
        (ANYONE, BoardPosition(2, 2), []),  # empty cell
    ],
)
def test_recipients_are_the_matching_unit_on_the_cell(
    state: BattleState, side: TargetSide, cell: BoardPosition, expected: list[str]
) -> None:
    rule = TargetingRule(side=side, max_distance=3)

    assert recipients(state, "a", rule, cell) == expected


@pytest.mark.parametrize(("requires_alive", "expected"), [(True, []), (False, ["ko"])])
def test_knocked_out_units_are_recipients_only_if_allowed(
    state: BattleState, requires_alive: bool, expected: list[str]
) -> None:
    rule = TargetingRule(
        side=TargetSide.ENEMY, max_distance=3, requires_alive=requires_alive
    )

    assert recipients(state, "a", rule, BoardPosition(0, 2)) == expected


def test_candidate_aims_are_every_cell_in_range(state: BattleState) -> None:
    rule = TargetingRule(side=TargetSide.ENEMY, max_distance=1)

    assert candidate_aims(state, "a", rule) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]


def test_valid_aims_are_the_candidates_with_recipients(state: BattleState) -> None:
    rule = TargetingRule(side=ANYONE, max_distance=1)

    assert valid_aims(state, "a", rule) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]
    assert valid_aims(state, "a", TargetingRule(side=ANYONE, max_distance=2)) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]  # the KO unit at distance 2 is left out; (1, 1) and (2, 0) are empty


def test_empty_side_is_rejected() -> None:
    with pytest.raises(ValueError, match="side"):
        TargetingRule(side=TargetSide(0), max_distance=1)
