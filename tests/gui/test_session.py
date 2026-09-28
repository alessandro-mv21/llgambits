from copy import deepcopy

import pytest

from src.gui.session import DebugSession, StaleInputError
from src.sim.board import BoardPosition
from src.sim.commands import (
    EndTurnCommand,
    IllegalCommandError,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.events import DamagedEvent, KOEvent, MovedEvent
from src.sim.state import BattleOutcome
from src.sim.testing import plain_hit_result
from src.sim.unit import Team


def run(session, command):
    return session.execute(command, revision=session.revision)


def test_sessions_are_isolated_and_move_updates_availability():
    first, second = DebugSession(), DebugSession()
    events = run(
        first, MoveCommand(actor_id="paperina", target_position=BoardPosition(2, 0))
    )
    assert events == (
        MovedEvent(
            unit_id="paperina",
            origin=BoardPosition(2, 1),
            destination=BoardPosition(2, 0),
        ),
    )
    assert first.destinations() == {}
    assert first.state.turn_state.has_moved
    assert not second.state.turn_state.has_moved
    assert second.state.unit("paperina").position == BoardPosition(2, 1)
    assert second.history == []


def test_illegal_action_changes_neither_state_nor_history():
    session = DebugSession()
    before = deepcopy(session.state)
    with pytest.raises(IllegalCommandError):
        run(
            session,
            UseSkillCommand(
                actor_id="paperina", skill_id="attack", target_id="paperino"
            ),
        )
    assert session.state == before
    assert session.history == []
    assert session.revision == 0


def test_duplicate_callback_and_callbacks_before_reset_are_rejected():
    session = DebugSession()
    command = EndTurnCommand(actor_id="paperina")
    run(session, command)
    before = deepcopy(session.state)
    with pytest.raises(StaleInputError):
        session.execute(command, revision=0)
    assert session.state == before
    revision = session.revision
    session.reset()
    assert session.history == []
    assert session.state.turn_state.unit_id == "paperina"
    with pytest.raises(StaleInputError):
        session.execute(command, revision=revision)


def test_full_battle_keeps_ko_body_and_stops_after_defeat():
    # every attack deals 20 - 5 defence = 15: two attacks knock out a unit at 30 HP
    session = DebugSession()
    for unit in session.state.units.values():
        unit.current_hp = 30
    for target in ["pippo", "pluto", "paperina", "paperino"]:
        actor = session.state.turn_state.unit_id
        run(
            session,
            UseSkillCommand(actor_id=actor, skill_id="attack", target_id=target),
        )
        run(session, EndTurnCommand(actor_id=actor))
    assert run(
        session,
        UseSkillCommand(actor_id="paperina", skill_id="attack", target_id="pippo"),
    ) == (
        DamagedEvent(
            source_id="paperina",
            target_id="pippo",
            damage=15,
            remaining_hp=0,
            result=plain_hit_result(20, defence=5),
        ),
        KOEvent(unit_id="pippo"),
    )
    assert session.state.outcome is None
    assert BoardPosition(1, 1) not in session.destinations()
    assert "pippo" not in session.state.next_turn_time
    run(session, EndTurnCommand(actor_id="paperina"))
    run(
        session,
        UseSkillCommand(actor_id="paperino", skill_id="attack", target_id="pluto"),
    )
    assert session.state.outcome == BattleOutcome(winner=Team.OPPONENT)
    assert all(targets == [] for targets in session.skill_targets().values())
    assert session.destinations() == {}
    before = deepcopy(session.state)
    history = list(session.history)
    with pytest.raises(IllegalCommandError):
        run(session, EndTurnCommand(actor_id="paperino"))
    assert session.state == before
    assert session.history == history
    session.reset()
    assert all(unit.is_alive for unit in session.state.units.values())
    assert session.state.outcome is None


def test_skill_targets_follow_each_skill_and_the_spent_action():
    session = DebugSession()
    assert session.skill_targets() == {
        "attack": ["pippo"],
        "fireball": ["pippo", "pluto"],
        "mark": ["pippo", "pluto"],
        "heal_half": ["pippo", "pluto", "paperino", "paperina"],
    }
    run(
        session,
        UseSkillCommand(actor_id="paperina", skill_id="heal_half", target_id="pippo"),
    )
    assert session.skill_targets() == {
        "attack": [],
        "fireball": [],
        "mark": [],
        "heal_half": [],
    }
