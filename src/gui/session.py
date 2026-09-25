"""Connection between the debug GUI and the simulator, with no NiceGUI code.

A session owns one battle, the history of the commands executed on it, the
lab's skill and scenario catalogs and the scenario being played. It executes
commands through the engine and never applies combat rules itself.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.content.files import CONTENT_ROOT, USER_ROOT, ContentFileError
from src.content.scenario_files import (
    DEFAULT_SCENARIO_ID,
    load_scenario_catalog,
    save_scenario,
    scenario_from_data,
)
from src.content.scenarios import ScenarioDef, start_battle
from src.content.skill_files import load_skill_catalog, save_skill, skill_from_data
from src.sim.battle import execute_command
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
    """One battle, its command history and the lab's content catalogs.

    Skills and scenarios are read from a project directory and a user
    directory, each with a "skills" and a "scenarios" subdirectory; the
    editors write only in the user one. Content changes apply to the next
    battle: reset restarts the same scenario, start_scenario changes it.

    Attributes:
        content_root: Directory of the project's content, never written.
        user_root: Directory where the editors save content.
        skills: Valid skills of both directories, by ID.
        skill_errors: Problems of the skill files left out of the catalog.
        scenarios: Valid scenarios of both directories, by ID.
        scenario_errors: Problems of the scenario files left out of the catalog.
        scenario: The scenario being played, possibly an unsaved draft.
        state: The battle state.
        history: The executed commands, oldest first.
        revision: Incremented after every executed command and every reset;
            commands carry the revision they were created with.
    """

    def __init__(
        self, content_root: Path = CONTENT_ROOT, user_root: Path = USER_ROOT
    ) -> None:
        """Read the catalogs and start the default scenario.

        Args:
            content_root: Directory of the project's content.
            user_root: Directory where the editors save content.

        Raises:
            KeyError: If the default scenario is missing or invalid.
        """
        self.content_root = content_root
        self.user_root = user_root
        self.skills: dict[str, SkillDef] = {}
        self.skill_errors: list[ContentFileError] = []
        self.scenarios: dict[str, ScenarioDef] = {}
        self.scenario_errors: list[ContentFileError] = []
        self._read_content()
        self.scenario = self.scenarios[DEFAULT_SCENARIO_ID]
        self.state = start_battle(self.scenario, self.skills)
        self.history: list[CommandRecord] = []
        self.revision = 0

    def user_dir(self, kind: str) -> Path:
        """Directory where the editors save content of a kind ("skills", "scenarios")."""
        return self.user_root / kind

    def _read_content(self) -> None:
        """Read both catalogs; scenarios are checked against the skills read."""
        skills, self.skill_errors = load_skill_catalog(
            [self.content_root / "skills", self.user_dir("skills")]
        )
        self.skills = {skill.id: skill for skill in skills}
        scenarios, self.scenario_errors = load_scenario_catalog(
            [self.content_root / "scenarios", self.user_dir("scenarios")],
            self.skills.keys(),
        )
        self.scenarios = {scenario.id: scenario for scenario in scenarios}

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
            raise IllegalCommandError("The battle is over: restart the scenario.")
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
            raise StaleInputError("This command belongs to an earlier turn. Try again.")

    def reset(self) -> None:
        """Restart the current scenario with the content files as they are now.

        The catalogs are read again from disk. The new battle is built before
        the old one is replaced, so on error the running battle is kept.

        Raises:
            ScenarioError: If the scenario no longer fits the skill catalog,
                for instance because one of its skills was deleted.
        """
        self._read_content()
        state = start_battle(self.scenario, self.skills)
        self.state = state
        self.history.clear()
        self.revision += 1

    def start_scenario(self, scenario: ScenarioDef) -> None:
        """Play another scenario, from the catalog or an unsaved draft.

        Args:
            scenario: The scenario to play from now on.

        Raises:
            ScenarioError: If the scenario does not fit the skill catalog; the
                current scenario and battle are kept.
        """
        previous = self.scenario
        self.scenario = scenario
        try:
            self.reset()
        except ValueError:
            self.scenario = previous
            raise

    def is_user_file(self, kind: str, item_id: str) -> bool:
        """Tell whether a skill or scenario comes from the user directory.

        Args:
            kind: "skills" or "scenarios".
            item_id: ID of the item.
        """
        return (self.user_dir(kind) / f"{item_id}.json").is_file()

    def _check_can_save(
        self, kind: str, item_id: str, catalog: dict[str, Any], *, is_new: bool
    ) -> None:
        """Check that a draft may be saved under its id.

        Raises:
            ContentFileError: If a new item reuses an existing id, or an
                existing item is not in the user directory.
        """
        path = self.user_dir(kind) / f"{item_id}.json"
        if is_new and (item_id in catalog or path.exists()):
            raise ContentFileError(path, "id", f"{item_id!r} is already used")
        if not is_new and not path.is_file():
            raise ContentFileError(path, "id", f"only user {kind} can be changed")

    def save_skill_draft(self, data: dict[str, Any], *, is_new: bool) -> SkillDef:
        """Check a skill draft and save it in the user directory.

        The catalogs are read again, so the skill is available at once; the
        running battle keeps its own definitions until the next reset.

        Args:
            data: The draft, as content of a skill file.
            is_new: Whether the draft creates a skill rather than changing an
                existing user skill.

        Returns:
            The saved skill definition.

        Raises:
            ContentFileError: If the draft does not follow the format, a new
                skill reuses an existing id, or an existing skill is not a
                user skill.
        """
        directory = self.user_dir("skills")
        skill = skill_from_data(data, directory / f"{data.get('id', '')}.json")
        self._check_can_save("skills", skill.id, self.skills, is_new=is_new)
        save_skill(skill, directory)
        self._read_content()
        return skill

    def delete_skill(self, skill_id: str) -> None:
        """Delete a user skill file.

        Scenarios that use the skill become invalid until they are changed.

        Args:
            skill_id: ID of a user skill.

        Raises:
            ValueError: If the skill is not a user skill.
        """
        if not self.is_user_file("skills", skill_id):
            raise ValueError(f"{skill_id} is not a user skill")
        (self.user_dir("skills") / f"{skill_id}.json").unlink()
        self._read_content()

    def scenario_from_draft(self, data: dict[str, Any]) -> ScenarioDef:
        """Check a scenario draft against the format, its rules and the skills.

        Args:
            data: The draft, as content of a scenario file.

        Returns:
            The scenario definition.

        Raises:
            ContentFileError: If the draft breaks the format or a rule.
        """
        path = self.user_dir("scenarios") / f"{data.get('id', '')}.json"
        return scenario_from_data(data, path, self.skills.keys())

    def save_scenario_draft(self, data: dict[str, Any], *, is_new: bool) -> ScenarioDef:
        """Check a scenario draft and save it in the user directory.

        Args:
            data: The draft, as content of a scenario file.
            is_new: Whether the draft creates a scenario rather than changing
                an existing user scenario.

        Returns:
            The saved scenario definition.

        Raises:
            ContentFileError: If the draft breaks the format or a rule, a new
                scenario reuses an existing id, or an existing scenario is not
                a user scenario.
        """
        scenario = self.scenario_from_draft(data)
        self._check_can_save("scenarios", scenario.id, self.scenarios, is_new=is_new)
        save_scenario(scenario, self.user_dir("scenarios"))
        self._read_content()
        return scenario

    def delete_scenario(self, scenario_id: str) -> None:
        """Delete a user scenario file; the battle being played is not affected.

        Args:
            scenario_id: ID of a user scenario.

        Raises:
            ValueError: If the scenario is not a user scenario.
        """
        if not self.is_user_file("scenarios", scenario_id):
            raise ValueError(f"{scenario_id} is not a user scenario")
        (self.user_dir("scenarios") / f"{scenario_id}.json").unlink()
        self._read_content()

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
