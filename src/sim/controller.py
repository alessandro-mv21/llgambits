"""Controllers: whatever chooses the commands of a unit."""

import logging
from collections.abc import Callable
from typing import Protocol

from src.sim.commands import Command
from src.sim.state import BattleState

logger = logging.getLogger(__name__)


class Controller(Protocol):
    """Chooses the command of a unit on its turn."""

    def decide(self, state: BattleState, unit_id: str) -> Command:
        """Choose the next command of a unit.

        Args:
            state: The battle state; must not be modified.
            unit_id: ID of the unit whose turn it is.

        Returns:
            The command to execute.
        """
        ...


class HumanController:
    """A controller that asks a person, repeating until the command is legal.

    Attributes:
        read_command: Callback that obtains a command from the person, for
            example from the terminal.
    """

    def __init__(self, read_command: Callable[[BattleState, str], Command]) -> None:
        """Store the callback that reads commands.

        Args:
            read_command: Called with the state and the unit ID; returns the
                proposed command or raises ValueError on invalid input.
        """
        self.read_command = read_command

    def decide(self, state: BattleState, unit_id: str) -> Command:
        """Read commands until one is legal.

        Unreadable input and illegal commands are logged as warnings and the
        callback is called again.

        Args:
            state: The battle state; not modified.
            unit_id: ID of the unit whose turn it is.

        Returns:
            The first legal command read.
        """
        while True:
            try:
                proposed = self.read_command(state, unit_id)
                proposed.validate(state)
            except ValueError as error:
                logger.warning("Azione non valida: %s", error)
                continue
            return proposed
