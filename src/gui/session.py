"""Connection between the debug GUI and the simulator, with no NiceGUI code.

A session owns one battle and the history of the commands executed on it. It
executes commands through the engine and never applies combat rules itself.
"""

from dataclasses import dataclass

from src.content.scenarios import two_vs_two
from src.sim.battle import execute_command, new_battle_state
from src.sim.board import BoardPosition
from src.sim.commands import (
    AttackCommand,
    Command,
    IllegalCommandError,
    UseSkillCommand,
)
from src.sim.events import Event
from src.sim.state import BattleState
from src.sim.targeting import reachable_destinations


class StaleInputError(ValueError):
    """A command comes from a page rendered before the last command or reset."""


@dataclass(frozen=True)
class CommandRecord:
    """An executed command with the events it produced.

    Attributes:
        number: Position of the command in the history, starting from 1.
        time: Timeline tick of the turn in which the command was executed.
        command: The executed command.
        events: The events it emitted, in order.
    """

    number: int
    time: int
    command: Command
    events: tuple[Event, ...]


def _new_battle() -> BattleState:
    """Build a fresh state of the 2v2 scenario."""
    scenario = two_vs_two()
    return new_battle_state(scenario.board, scenario.units, scenario.skills)


class DebugSession:
    """One battle, its command history and a revision counter.

    Attributes:
        state: The battle state.
        history: The executed commands, oldest first.
        revision: Incremented after every executed command and every reset;
            commands carry the revision they were created with.
    """

    def __init__(self) -> None:
        """Start a new battle of the 2v2 scenario with an empty history."""
        self.state = _new_battle()
        self.history: list[CommandRecord] = []
        self.revision = 0

    @property
    def current_unit_id(self) -> str:
        """ID of the unit whose turn it is."""
        return self.state.turn_state.unit_id

    def execute(self, command: Command, *, revision: int) -> tuple[Event, ...]:
        """Execute a command and record it in the history.

        Args:
            command: The command to execute.
            revision: Revision the command was created with.

        Returns:
            The events emitted by the command.

        Raises:
            StaleInputError: If revision is not the current one.
            IllegalCommandError: If the battle is over or the command is illegal;
                state, history and revision are unchanged.
        """
        self.check_revision(revision)
        if self.state.is_over:
            raise IllegalCommandError("La battaglia è finita: riavvia lo scenario.")
        time = self.state.next_turn_time[self.current_unit_id]
        events = tuple(execute_command(self.state, command))
        self.history.append(CommandRecord(len(self.history) + 1, time, command, events))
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
        return reachable_destinations(self.state, self.current_unit_id)

    def targets(self) -> list[str]:
        """List whom the current unit can attack now.

        Returns:
            IDs of the valid targets; empty if the unit has already acted or the
            battle is over.
        """
        if self.state.is_over or self.state.turn_state.has_acted:
            return []
        return AttackCommand.targets_in_range(self.state, self.current_unit_id)

    def skill_targets(self) -> dict[str, list[str]]:
        """List whom the current unit can target now with each of its skills.

        Returns:
            For each skill of the unit, in the unit's order, the IDs of the
            valid targets; empty lists if the unit has already acted or the
            battle is over.
        """
        skill_ids = self.state.unit(self.current_unit_id).skill_ids
        if self.state.is_over or self.state.turn_state.has_acted:
            return {skill_id: [] for skill_id in skill_ids}
        return {
            skill_id: UseSkillCommand.targets_in_range(
                self.state, self.current_unit_id, skill_id
            )
            for skill_id in skill_ids
        }
