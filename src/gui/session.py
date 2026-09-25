"""Connection between the debug GUI and the simulator, with no NiceGUI code.

A session owns one battle and the history of the actions executed on it. It
executes actions through the engine and never applies combat rules itself.
"""

from dataclasses import dataclass

from src.sim.actions import Action, AttackAction, IllegalActionError
from src.sim.battle import execute_action, new_battle_state
from src.sim.board import BoardPosition
from src.sim.events import Event
from src.sim.scenarios import two_vs_two
from src.sim.state import BattleState
from src.sim.targeting import legal_destinations


class StaleInputError(ValueError):
    """A command comes from a page rendered before the last action or reset."""


@dataclass(frozen=True)
class ActionRecord:
    """An executed action with the events it produced.

    Attributes:
        number: Position of the action in the history, starting from 1.
        time: Timeline tick of the turn in which the action was executed.
        action: The executed action.
        events: The events it emitted, in order.
    """

    number: int
    time: int
    action: Action
    events: tuple[Event, ...]


def _new_battle() -> BattleState:
    """Build a fresh state of the 2v2 scenario."""
    scenario = two_vs_two()
    return new_battle_state(scenario.board, scenario.units, scenario.skills)


class DebugSession:
    """One battle, its action history and a revision counter.

    Attributes:
        state: The battle state.
        history: The executed actions, oldest first.
        revision: Incremented after every executed action and every reset;
            commands carry the revision they were created with.
    """

    def __init__(self) -> None:
        """Start a new battle of the 2v2 scenario with an empty history."""
        self.state = _new_battle()
        self.history: list[ActionRecord] = []
        self.revision = 0

    @property
    def current_unit_id(self) -> str:
        """ID of the unit whose turn it is."""
        return self.state.turn_state.unit_id

    def execute(self, action: Action, *, revision: int) -> tuple[Event, ...]:
        """Execute an action and record it in the history.

        Args:
            action: The action to execute.
            revision: Revision the command was created with.

        Returns:
            The events emitted by the action.

        Raises:
            StaleInputError: If revision is not the current one.
            IllegalActionError: If the battle is over or the action is illegal;
                state, history and revision are unchanged.
        """
        self.check_revision(revision)
        if self.state.is_over:
            raise IllegalActionError("La battaglia è finita: riavvia lo scenario.")
        time = self.state.next_action_time[self.current_unit_id]
        events = tuple(execute_action(self.state, action))
        self.history.append(ActionRecord(len(self.history) + 1, time, action, events))
        self.revision += 1
        return events

    def check_revision(self, revision: int) -> None:
        """Check that a command belongs to the current revision.

        Args:
            revision: Revision the command was created with.

        Raises:
            StaleInputError: If revision is not the current one.
        """
        if revision != self.revision:
            raise StaleInputError("Il comando appartiene al turno precedente. Riprova.")

    def reset(self) -> None:
        """Replace the battle with a fresh one and clear the history."""
        self.state = _new_battle()
        self.history.clear()
        self.revision += 1

    def destinations(self) -> dict[BoardPosition, int]:
        """List where the current unit can move now.

        Returns:
            Reachable cells with the steps needed; empty if the unit has already
            moved or the battle is over.
        """
        if self.state.is_over or self.state.turn_state.has_moved:
            return {}
        return legal_destinations(self.state, self.current_unit_id)

    def targets(self) -> list[str]:
        """List whom the current unit can attack now.

        Returns:
            IDs of the valid targets; empty if the unit has already acted or the
            battle is over.
        """
        if self.state.is_over or self.state.turn_state.has_acted:
            return []
        return AttackAction.legal_targets(self.state, self.current_unit_id)
