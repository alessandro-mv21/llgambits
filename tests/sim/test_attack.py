from copy import deepcopy
from dataclasses import replace

import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import (
    EndTurnCommand,
    IllegalCommandError,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.skills import DamageDef
from src.sim.state import BattleState
from src.sim.testing import ATTACK, create_test_unit, units_at, use_skill
from src.sim.unit import Team

ATTACK_DAMAGE = 2
REACH_ATTACK = replace(
    ATTACK,
    targeting=replace(ATTACK.targeting, max_distance=2),
    effects=(DamageDef(power=ATTACK_DAMAGE),),
)


def attack(state: BattleState, target_id: str) -> UseSkillCommand:
    return use_skill(state, "a", "attack", target_id)


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first; "ally" is in range, only its team excludes it
    return new_battle_state(
        Board(5, 5),
        [
            create_test_unit(
                BoardPosition(0, 0),
                unit_id="a",
                team=Team.PLAYER,
                speed=110,
                skill_ids=("attack",),
            ),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(BoardPosition(0, 2), unit_id="ally", team=Team.PLAYER),
            create_test_unit(BoardPosition(4, 4), unit_id="far", team=Team.OPPONENT),
        ],
        [REACH_ATTACK],
    )


def test_legal_targets_are_enemies_in_range(state: BattleState) -> None:
    assert units_at(state, UseSkillCommand.targets_in_range(state, "a", "attack")) == [
        "b"
    ]


def test_attack_damages_target_and_spends_action(state: BattleState) -> None:
    hp_before = state.unit("b").current_hp

    execute_command(state, attack(state, "b"))

    assert state.unit("b").current_hp == hp_before - ATTACK_DAMAGE
    assert state.turn_state.has_acted


@pytest.mark.parametrize("target_id", ["ally", "far", "a"])
def test_illegal_attack_does_not_change_state(
    state: BattleState, target_id: str
) -> None:
    before = deepcopy(state)

    with pytest.raises(IllegalCommandError):
        execute_command(state, attack(state, target_id))

    assert state == before


def test_unit_without_the_attack_cannot_use_it(state: BattleState) -> None:
    execute_command(state, EndTurnCommand(actor_id="a"))
    actor_id = state.turn_state.unit_id

    with pytest.raises(IllegalCommandError):
        execute_command(
            state,
            use_skill(state, actor_id, "attack", "a"),
        )


def test_cannot_attack_twice_in_a_turn(state: BattleState) -> None:
    execute_command(state, attack(state, "b"))

    with pytest.raises(IllegalCommandError):
        execute_command(state, attack(state, "b"))


def test_can_move_then_attack(state: BattleState) -> None:
    # "far" is at (4, 4): move next to it, then hit it
    state.unit("a").base_stats = create_test_unit(
        BoardPosition(0, 0), movement_range=10, speed=110
    ).base_stats

    execute_command(
        state, MoveCommand(actor_id="a", target_position=BoardPosition(4, 3))
    )
    execute_command(state, attack(state, "far"))

    assert state.turn_state.has_moved
    assert state.turn_state.has_acted


def test_can_attack_then_move(state: BattleState) -> None:
    execute_command(state, attack(state, "b"))
    execute_command(
        state, MoveCommand(actor_id="a", target_position=BoardPosition(0, 1))
    )

    assert state.turn_state.has_moved
    assert state.turn_state.has_acted


def test_hp_does_not_go_below_zero(state: BattleState) -> None:
    target = state.unit("b")
    target.current_hp = ATTACK_DAMAGE - 1

    execute_command(state, attack(state, "b"))

    assert target.current_hp == 0


def test_new_turn_can_act_again(state: BattleState) -> None:
    execute_command(state, attack(state, "b"))

    execute_command(state, EndTurnCommand(actor_id="a"))

    assert state.turn_state.unit_id != "a"
    assert not state.turn_state.has_acted
