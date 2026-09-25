"""Connection between the debug GUI and the simulator, with no NiceGUI code.

A session owns one battle, the history of the commands executed on it, the
skill catalog of the lab and the skills assigned to each unit. It executes
commands through the engine and never applies combat rules itself.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.content.scenarios import two_vs_two
from src.content.skill_files import (
    CONTENT_SKILLS_DIR,
    USER_SKILLS_DIR,
    SkillFileError,
    load_catalog,
    save_skill,
    skill_from_data,
)
from src.sim.battle import execute_command, new_battle_state
from src.sim.board import BoardPosition
from src.sim.commands import (
    AttackCommand,
    Command,
    IllegalCommandError,
    UseSkillCommand,
)
from src.sim.events import Event
from src.sim.skills import SkillDef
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


class DebugSession:
    """One battle, its command history, the lab's skill catalog and assignment.

    The catalog is read from the project and user skill directories. Changes
    to skills or to the assignment apply to the next battle, started by reset.

    Attributes:
        content_dir: Directory of the project's skills, never written.
        user_dir: Directory where the editor saves skills.
        catalog: Valid skills of both directories, by ID.
        catalog_errors: Problems of the skill files left out of the catalog.
        assignment: Skill IDs of each unit of the scenario, by unit ID.
        state: The battle state.
        history: The executed commands, oldest first.
        revision: Incremented after every executed command and every reset;
            commands carry the revision they were created with.
    """

    def __init__(
        self, content_dir: Path = CONTENT_SKILLS_DIR, user_dir: Path = USER_SKILLS_DIR
    ) -> None:
        """Read the catalog and start a 2v2 battle with the default skills.

        Args:
            content_dir: Directory of the project's skills.
            user_dir: Directory where the editor saves skills.
        """
        self.content_dir = content_dir
        self.user_dir = user_dir
        self.catalog: dict[str, SkillDef] = {}
        self.catalog_errors: list[SkillFileError] = []
        self._read_catalog()
        scenario = two_vs_two(list(self.catalog.values()))
        self.assignment = {unit.id: unit.skill_ids for unit in scenario.units}
        self.state = new_battle_state(scenario.board, scenario.units, scenario.skills)
        self.history: list[CommandRecord] = []
        self.revision = 0

    def _read_catalog(self) -> None:
        """Read both skill directories into catalog and catalog_errors."""
        skills, self.catalog_errors = load_catalog([self.content_dir, self.user_dir])
        self.catalog = {skill.id: skill for skill in skills}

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
        """Start a new battle with the skill files and assignment as they are now.

        The catalog is read again from disk; assigned skills no longer in it
        are dropped from the assignment. The history is cleared.
        """
        self._read_catalog()
        self.assignment = {
            unit_id: tuple(s for s in skill_ids if s in self.catalog)
            for unit_id, skill_ids in self.assignment.items()
        }
        scenario = two_vs_two(list(self.catalog.values()), self.assignment)
        self.state = new_battle_state(scenario.board, scenario.units, scenario.skills)
        self.history.clear()
        self.revision += 1

    def is_user_skill(self, skill_id: str) -> bool:
        """Tell whether a skill of the catalog comes from the user directory."""
        return (self.user_dir / f"{skill_id}.json").is_file()

    def save_skill_draft(self, data: dict[str, Any], *, is_new: bool) -> SkillDef:
        """Check an editor draft and save it in the user directory.

        The catalog is read again, so the saved skill is available at once;
        the running battle keeps its own definitions until the next reset.

        Args:
            data: The draft, as content of a skill file.
            is_new: Whether the draft creates a skill rather than changing an
                existing user skill.

        Returns:
            The saved skill definition.

        Raises:
            SkillFileError: If the draft does not follow the format, a new
                skill reuses an existing id, or an existing skill is not a
                user skill.
        """
        skill_id = data.get("id", "")
        path = self.user_dir / f"{skill_id}.json"
        skill = skill_from_data(data, path)
        if is_new and (skill.id in self.catalog or path.exists()):
            raise SkillFileError(path, "id", f"{skill.id!r} is already used")
        if not is_new and not self.is_user_skill(skill.id):
            raise SkillFileError(path, "id", "only user skills can be changed")
        save_skill(skill, self.user_dir)
        self._read_catalog()
        return skill

    def delete_skill(self, skill_id: str) -> None:
        """Delete a user skill file and remove the skill from the assignment.

        Args:
            skill_id: ID of a user skill.

        Raises:
            ValueError: If the skill is not a user skill.
        """
        if not self.is_user_skill(skill_id):
            raise ValueError(f"{skill_id} is not a user skill")
        (self.user_dir / f"{skill_id}.json").unlink()
        self._read_catalog()
        self.assignment = {
            unit_id: tuple(s for s in skill_ids if s != skill_id)
            for unit_id, skill_ids in self.assignment.items()
        }

    def set_assignment(self, unit_id: str, skill_ids: tuple[str, ...]) -> None:
        """Choose the skills of a unit for the next battle.

        Args:
            unit_id: ID of a unit of the scenario.
            skill_ids: IDs of skills in the catalog, in display order.
        """
        self.assignment[unit_id] = skill_ids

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
