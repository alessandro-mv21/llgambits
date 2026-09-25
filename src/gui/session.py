"""Framework-free connection between the debug UI and the existing simulator.

Combat data stays in BattleState; selection/mode stay in the view. A session owns
one battle and its observed history. It never implements combat rules.
"""

from dataclasses import dataclass

from src.gui.scenario import create_battle
from src.sim.actions import (
    Action,
    AttackAction,
    IllegalActionError,
    legal_destinations,
)
from src.sim.battle import execute_action
from src.sim.board import BoardPosition
from src.sim.events import Event


class StaleInputError(ValueError):
    """A callback belongs to a view rendered before the last action or reset."""


@dataclass(frozen=True)
class ActionRecord:
    number: int
    time: int
    action: Action
    events: tuple[Event, ...]


class DebugSession:
    def __init__(self) -> None:
        self.state = create_battle()
        self.history: list[ActionRecord] = []
        self.revision = 0

    def execute(self, action: Action, *, revision: int) -> tuple[Event, ...]:
        """Execute a command once, then keep its events for inspection."""
        self.check_revision(revision)
        if self.state.defeated_team() is not None:
            raise IllegalActionError("La battaglia è finita: riavvia lo scenario.")
        time = self.state.next_action_time[self.state.turn_state.unit_id]
        events = tuple(execute_action(self.state, action))
        self.history.append(ActionRecord(len(self.history) + 1, time, action, events))
        self.revision += 1
        return events

    def check_revision(self, revision: int) -> None:
        if revision != self.revision:
            raise StaleInputError("Il comando appartiene al turno precedente. Riprova.")

    def reset(self) -> None:
        self.state = create_battle()
        self.history.clear()
        self.revision += 1

    def destinations(self) -> dict[BoardPosition, int]:
        turn = self.state.turn_state
        if self.state.defeated_team() is not None or turn.has_moved:
            return {}
        return legal_destinations(self.state, turn.unit_id)

    def targets(self) -> list[str]:
        turn = self.state.turn_state
        if self.state.defeated_team() is not None or turn.has_acted:
            return []
        return AttackAction.legal_targets(self.state, turn.unit_id)
