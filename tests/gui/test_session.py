from copy import deepcopy

import pytest

from src.gui.session import DebugSession, StaleInputError
from src.sim.actions import AttackAction, EndTurnAction, IllegalActionError, MoveAction
from src.sim.board import BoardPosition
from src.sim.damage import DamageResult, DamageStep
from src.sim.events import DamagedEvent, KOEvent, MovedEvent


def act(session, action):
    return session.execute(action, revision=session.revision)


def test_sessions_are_isolated_and_move_updates_availability():
    first, second = DebugSession(), DebugSession()
    events = act(
        first, MoveAction(actor_id="paperina", target_position=BoardPosition(2, 0))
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
    assert second.state.get_unit_from_id("paperina").position == BoardPosition(2, 1)
    assert second.history == []


def test_illegal_action_changes_neither_state_nor_history():
    session = DebugSession()
    before = deepcopy(session.state)
    with pytest.raises(IllegalActionError):
        act(session, AttackAction(actor_id="paperina", target_id="paperino"))
    assert session.state == before
    assert session.history == []
    assert session.revision == 0


def test_duplicate_callback_and_callbacks_before_reset_are_rejected():
    session = DebugSession()
    action = EndTurnAction(actor_id="paperina")
    act(session, action)
    before = deepcopy(session.state)
    with pytest.raises(StaleInputError):
        session.execute(action, revision=0)
    assert session.state == before
    revision = session.revision
    session.reset()
    assert session.history == []
    assert session.state.turn_state.unit_id == "paperina"
    with pytest.raises(StaleInputError):
        session.execute(action, revision=revision)


def test_full_battle_keeps_ko_body_and_stops_after_defeat():
    session = DebugSession()
    for target in ["pippo", "pluto", "paperina", "paperino"]:
        actor = session.state.turn_state.unit_id
        act(session, AttackAction(actor_id=actor, target_id=target))
        act(session, EndTurnAction(actor_id=actor))
    assert act(session, AttackAction(actor_id="paperina", target_id="pippo")) == (
        DamagedEvent(
            unit_id="paperina",
            target_id="pippo",
            damage=2,
            remaining_hp=0,
            result=DamageResult(steps=(DamageStep(label="base", total=2),)),
        ),
        KOEvent(unit_id="pippo"),
    )
    assert session.state.defeated_team() is None
    assert BoardPosition(1, 1) not in session.destinations()
    assert "pippo" not in session.state.next_action_time
    act(session, EndTurnAction(actor_id="paperina"))
    act(session, AttackAction(actor_id="paperino", target_id="pluto"))
    assert session.state.defeated_team() == "pippo_pluto"
    assert session.targets() == []
    assert session.destinations() == {}
    before = deepcopy(session.state)
    history = list(session.history)
    with pytest.raises(IllegalActionError):
        act(session, EndTurnAction(actor_id="paperino"))
    assert session.state == before
    assert session.history == history
    session.reset()
    assert all(unit.is_alive for unit in session.state.units.values())
    assert session.state.defeated_team() is None
