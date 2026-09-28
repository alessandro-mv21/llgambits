from copy import deepcopy
from dataclasses import replace

import pytest

from src.sim.battle import execute_command, new_battle_state, resolve_consequences
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand, IllegalCommandError, UseSkillCommand
from src.sim.events import (
    BattleEndedEvent,
    DamagedEvent,
    KOEvent,
    TurnEndedEvent,
    TurnStartedEvent,
)
from src.sim.skills import DamageDef, SkillDef, TargetingRule, TargetSide
from src.sim.state import BattleOutcome, BattleState
from src.sim.testing import ATTACK, create_test_unit, use_skill
from src.sim.unit import BattleUnit, Team

# Hits any unit within 1, the user included, hard enough to knock it out
BOOM = SkillDef(
    id="boom",
    name="Boom",
    targeting=TargetingRule(
        side=TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY, max_distance=1
    ),
    effects=(DamageDef(power=99),),
)


def boom(state: BattleState, target_id: str) -> UseSkillCommand:
    return use_skill(state, "a", "boom", target_id)


def build(*, ally: bool = True, boss_ids: tuple[str, ...] = ()) -> BattleState:
    # "a" is the fastest, so it acts first; "c" is its ally, "b" the opponent
    units = [
        create_test_unit(
            BoardPosition(0, 0),
            unit_id="a",
            speed=110,
            skill_ids=("boom", "attack"),
        ),
        create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
    ]
    if ally:
        units.append(create_test_unit(BoardPosition(0, 1), unit_id="c"))
    units = [replace(unit, boss=unit.id in boss_ids) for unit in units]
    return new_battle_state(Board(4, 4), units, [BOOM, ATTACK])


def event_types(events: list) -> list[type]:
    return [type(event) for event in events]


def test_actor_knocked_out_in_its_turn_loses_the_turn() -> None:
    state = build()

    events = execute_command(state, boom(state, "a"))

    assert event_types(events) == [
        DamagedEvent,
        KOEvent,
        TurnEndedEvent,
        TurnStartedEvent,
    ]
    assert state.outcome is None
    assert state.turn_state.unit_id != "a"
    assert state.unit(state.turn_state.unit_id).is_alive
    assert "a" not in state.next_turn_time


def test_actor_knocking_out_its_own_team_ends_the_battle() -> None:
    state = build(ally=False)

    events = execute_command(state, boom(state, "a"))

    assert events[-1] == BattleEndedEvent(winner=Team.OPPONENT)
    assert TurnEndedEvent not in event_types(events)
    assert state.outcome == BattleOutcome(winner=Team.OPPONENT)
    assert state.turn_state.unit_id == "a"


def test_team_loses_with_its_boss_even_if_others_stand() -> None:
    state = build(boss_ids=("a",))

    execute_command(state, boom(state, "a"))

    assert state.unit("c").is_alive
    assert state.outcome == BattleOutcome(winner=Team.OPPONENT)


def test_team_goes_on_while_its_boss_stands() -> None:
    state = build(boss_ids=("c",))

    execute_command(state, boom(state, "a"))

    assert state.outcome is None


def test_both_teams_defeated_together_is_a_draw() -> None:
    state = build()
    for unit in state.units.values():
        unit.current_hp = 0

    assert resolve_consequences(state) == [BattleEndedEvent(winner=None)]
    assert state.outcome == BattleOutcome(winner=None)


@pytest.mark.parametrize(
    "command",
    [
        EndTurnCommand(actor_id="a"),
        UseSkillCommand(
            actor_id="a", skill_id="attack", target_position=BoardPosition(1, 0)
        ),
    ],
)
def test_no_command_is_accepted_after_the_end(command) -> None:
    state = build(ally=False)
    execute_command(state, boom(state, "b"))
    before = deepcopy(state)

    with pytest.raises(IllegalCommandError, match="over"):
        execute_command(state, command)

    assert state == before


@pytest.mark.parametrize(
    "units",
    [
        [create_test_unit(BoardPosition(0, 0))],
        [
            create_test_unit(BoardPosition(0, 0)),
            replace(
                create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
                current_hp=0,
            ),
        ],
    ],
)
def test_battle_already_decided_cannot_start(units: list[BattleUnit]) -> None:
    with pytest.raises(ValueError, match="defeated"):
        new_battle_state(Board(4, 4), units)
