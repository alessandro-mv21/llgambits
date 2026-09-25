"""Controllers: whatever chooses the actions of a unit."""

import logging
from collections.abc import Callable
from typing import Protocol

from src.sim.actions import Action
from src.sim.state import BattleState

logger = logging.getLogger(__name__)


class Controller(Protocol):
    """Chooses the action of a unit on its turn."""

    def decide(self, state: BattleState, unit_id: str) -> Action:
        """Choose the next action of a unit.

        Args:
            state: The battle state; must not be modified.
            unit_id: ID of the unit whose turn it is.

        Returns:
            The action to execute.
        """
        ...


class HumanController:
    """A controller that asks a person, repeating until the action is legal.

    Attributes:
        read_action: Callback that obtains an action from the person, for
            example from the terminal.
    """

    def __init__(self, read_action: Callable[[BattleState, str], Action]) -> None:
        """Store the callback that reads actions.

        Args:
            read_action: Called with the state and the unit ID; returns the
                proposed action or raises ValueError on invalid input.
        """
        self.read_action = read_action

    def decide(self, state: BattleState, unit_id: str) -> Action:
        """Read actions until one is legal.

        Unreadable input and illegal actions are logged as warnings and the
        callback is called again.

        Args:
            state: The battle state; not modified.
            unit_id: ID of the unit whose turn it is.

        Returns:
            The first legal action read.
        """
        while True:
            try:
                proposed = self.read_action(state, unit_id)
                proposed.validate(state)
            except ValueError as error:
                logger.warning("Azione non valida: %s", error)
                continue
            return proposed
