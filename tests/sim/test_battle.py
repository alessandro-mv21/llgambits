import pytest

from src.sim.battle import Battle
from src.sim.board import Board, BoardPosition
from src.sim.commands import Command, MoveCommand, UseSkillCommand
from src.sim.controller import HumanController
from src.sim.elements import Element
from src.sim.events import (
    BattleEndedEvent,
    DamagedEvent,
    KOEvent,
    MovedEvent,
    TurnStartedEvent,
)
from src.sim.state import BattleOutcome
from src.sim.testing import ATTACK, create_test_unit, plain_hit_result
from src.sim.unit import Team


def test_run_pauses_after_each_action_and_stops_after_final_ko() -> None:
    attacker = create_test_unit(
        BoardPosition(0, 0),
        unit_id="a",
        team=Team.PLAYER,
        speed=110,
        skill_ids=("attack",),
    )
    target = create_test_unit(BoardPosition(2, 0), unit_id="b", team=Team.OPPONENT)
    target.current_hp = 2
    commands: list[Command] = [
        MoveCommand(actor_id="a", path=(BoardPosition(1, 0),)),
        UseSkillCommand(
            actor_id="a", skill_id="attack", target_position=BoardPosition(2, 0)
        ),
    ]
    pending = iter(commands)
    battle = Battle(
        Board(3, 3),
        [attacker, target],
        {"a": HumanController(lambda state, unit_id: next(pending))},
        [ATTACK],
    )

    run = battle.run()
    assert attacker.position == BoardPosition(0, 0)

    assert next(run) == [TurnStartedEvent(unit_id="a")]

    assert next(run) == [
        MovedEvent(
            unit_id="a", origin=BoardPosition(0, 0), destination=BoardPosition(1, 0)
        )
    ]
    assert attacker.position == BoardPosition(1, 0)
    assert target.current_hp == 2
    assert battle.state.outcome is None

    assert next(run) == [
        DamagedEvent(
            source_id="a",
            target_id="b",
            damage=2,
            remaining_hp=0,
            element=Element.PHYSICAL,
            result=plain_hit_result(2),
        ),
        KOEvent(unit_id="b"),
        BattleEndedEvent(winner=Team.PLAYER),
    ]
    assert battle.state.outcome == BattleOutcome(winner=Team.PLAYER)
    with pytest.raises(StopIteration):
        next(run)
    assert list(battle.run()) == []
