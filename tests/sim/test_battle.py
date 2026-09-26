import pytest

from src.sim.battle import Battle
from src.sim.board import Board, BoardPosition
from src.sim.commands import Command, MoveCommand, UseSkillCommand
from src.sim.controller import HumanController
from src.sim.damage import DamageResult, DamageStep
from src.sim.events import DamagedEvent, KOEvent, MovedEvent
from src.sim.testing import ATTACK, create_test_unit


def test_run_pauses_after_each_action_and_stops_after_final_ko() -> None:
    attacker = create_test_unit(
        BoardPosition(0, 0), unit_id="a", team="A", speed=110, skill_ids=("attack",)
    )
    target = create_test_unit(BoardPosition(2, 0), unit_id="b", team="B")
    target.current_hp = 2
    commands: list[Command] = [
        MoveCommand(actor_id="a", target_position=BoardPosition(1, 0)),
        UseSkillCommand(actor_id="a", skill_id="attack", target_id="b"),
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

    assert next(run) == [
        MovedEvent(
            unit_id="a", origin=BoardPosition(0, 0), destination=BoardPosition(1, 0)
        )
    ]
    assert attacker.position == BoardPosition(1, 0)
    assert target.current_hp == 2
    assert battle.state.defeated_team() is None

    assert next(run) == [
        DamagedEvent(
            source_id="a",
            target_id="b",
            damage=2,
            remaining_hp=0,
            result=DamageResult(steps=(DamageStep(label="base", total=2),)),
        ),
        KOEvent(unit_id="b"),
    ]
    assert battle.state.defeated_team() == "B"
    with pytest.raises(StopIteration):
        next(run)
    assert list(battle.run()) == []
