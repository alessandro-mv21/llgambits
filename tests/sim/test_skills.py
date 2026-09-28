from copy import deepcopy
from dataclasses import replace

import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import (
    IllegalCommandError,
    UseSkillCommand,
)
from src.sim.events import DamagedEvent, KOEvent
from src.sim.skills import DamageDef, SkillDef, TargetingRule, TargetSide
from src.sim.state import BattleState
from src.sim.testing import create_test_unit, plain_hit_result, units_at, use_skill
from src.sim.unit import Team

STRIKE = SkillDef(
    id="strike",
    name="Colpo",
    targeting=TargetingRule(side=TargetSide.ENEMY, max_distance=1),
    effects=(DamageDef(power=3),),
)
DOUBLE_SHOT = SkillDef(
    id="double_shot",
    name="Doppio dardo",
    targeting=TargetingRule(side=TargetSide.ENEMY, max_distance=3),
    effects=(DamageDef(power=1), DamageDef(power=2)),
)


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first
    a = create_test_unit(BoardPosition(0, 0), unit_id="a", team=Team.PLAYER, speed=110)
    return new_battle_state(
        Board(5, 5),
        [
            replace(a, skill_ids=("strike", "double_shot")),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(BoardPosition(0, 1), unit_id="ally", team=Team.PLAYER),
            create_test_unit(BoardPosition(3, 0), unit_id="far", team=Team.OPPONENT),
        ],
        [STRIKE, DOUBLE_SHOT],
    )


def test_skill_targets_follow_side_and_range(state: BattleState) -> None:
    assert units_at(state, UseSkillCommand.targets_in_range(state, "a", "strike")) == [
        "b"
    ]
    assert units_at(
        state, UseSkillCommand.targets_in_range(state, "a", "double_shot")
    ) == ["b", "far"]


def test_valid_aims_are_cells_ordered_by_distance(state: BattleState) -> None:
    assert UseSkillCommand.targets_in_range(state, "a", "double_shot") == [
        BoardPosition(1, 0),
        BoardPosition(3, 0),
    ]


@pytest.mark.parametrize(
    ("cell", "message"),
    [
        (BoardPosition(2, 0), "would affect no unit"),  # empty cell in range
        (BoardPosition(0, 1), "would affect no unit"),  # an ally, not an enemy
        (BoardPosition(-1, 0), "outside the board"),
        (BoardPosition(4, 0), "out of range"),
    ],
)
def test_aims_without_a_valid_unit_are_rejected(
    state: BattleState, cell: BoardPosition, message: str
) -> None:
    before = deepcopy(state)
    command = UseSkillCommand(
        actor_id="a", skill_id="double_shot", target_position=cell
    )

    with pytest.raises(IllegalCommandError, match=message):
        execute_command(state, command)

    assert state == before


def test_skill_damages_target_and_spends_action(state: BattleState) -> None:
    events = execute_command(state, use_skill(state, "a", "strike", "b"))

    assert state.unit("b").current_hp == 10 - 3
    assert state.turn_state.has_acted
    assert events == [
        DamagedEvent(
            source_id="a",
            target_id="b",
            damage=3,
            remaining_hp=7,
            result=plain_hit_result(3),
        )
    ]


def test_effects_are_applied_in_order(state: BattleState) -> None:
    events = execute_command(state, use_skill(state, "a", "double_shot", "far"))

    assert [e.damage for e in events if isinstance(e, DamagedEvent)] == [1, 2]


def test_skill_can_knock_out(state: BattleState) -> None:
    state.unit("b").current_hp = 3

    events = execute_command(state, use_skill(state, "a", "strike", "b"))

    assert KOEvent(unit_id="b") in events


def test_hits_after_a_knockout_do_nothing(state: BattleState) -> None:
    # the first shot (1 damage) knocks "b" out; the second finds a body
    state.unit("b").current_hp = 1

    events = execute_command(state, use_skill(state, "a", "double_shot", "b"))

    assert [type(event) for event in events] == [DamagedEvent, KOEvent]
    assert state.unit("b").current_hp == 0


@pytest.mark.parametrize(
    ("skill_id", "target_id"),
    [
        ("strike", "far"),  # out of range
        ("strike", "ally"),  # wrong side
        ("unknown", "b"),  # skill not owned
    ],
)
def test_illegal_skill_use_does_not_change_state(
    state: BattleState, skill_id: str, target_id: str
) -> None:
    before = deepcopy(state)

    with pytest.raises(IllegalCommandError):
        execute_command(state, use_skill(state, "a", skill_id, target_id))

    assert state == before


def test_cannot_use_two_skills_in_a_turn(state: BattleState) -> None:
    execute_command(state, use_skill(state, "a", "strike", "b"))

    with pytest.raises(IllegalCommandError):
        execute_command(state, use_skill(state, "a", "strike", "b"))


def test_knocked_out_units_are_not_targets(state: BattleState) -> None:
    state.unit("b").current_hp = 0

    assert UseSkillCommand.targets_in_range(state, "a", "strike") == []


def test_unit_with_unknown_skill_is_rejected() -> None:
    unit = replace(create_test_unit(BoardPosition(0, 0)), skill_ids=("missing",))

    with pytest.raises(ValueError):
        new_battle_state(Board(3, 3), [unit], [STRIKE])


def test_duplicate_skill_ids_are_rejected() -> None:
    with pytest.raises(ValueError):
        new_battle_state(
            Board(3, 3), [create_test_unit(BoardPosition(0, 0))], [STRIKE, STRIKE]
        )


@pytest.mark.parametrize(
    "build",
    [
        lambda: DamageDef(power=-1),
        lambda: TargetingRule(side=TargetSide.ENEMY, max_distance=-1),
        lambda: SkillDef(
            id="empty",
            name="Vuota",
            targeting=TargetingRule(side=TargetSide.SELF, max_distance=0),
            effects=(),
        ),
    ],
)
def test_invalid_definitions_are_rejected(build) -> None:
    with pytest.raises(ValueError):
        build()
