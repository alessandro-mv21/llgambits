"""Connection between the web arena and the simulator, with no web code.

A session owns one battle, the history of the commands executed on it, the
lab's skill and scenario catalogs and the scenario being played. It executes
commands through the engine and never applies combat rules itself.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.content.files import CONTENT_ROOT, USER_ROOT, ContentFileError
from src.content.passive_files import (
    load_passive_catalog,
    passive_from_data,
    passive_status_error,
    save_passive,
)
from src.content.scenario_files import (
    DEFAULT_SCENARIO_ID,
    load_scenario_catalog,
    save_scenario,
    scenario_from_data,
)
from src.content.scenarios import (
    ScenarioDef,
    sourceless_zone_problems,
    start_battle,
)
from src.content.skill_files import (
    load_skill_catalog,
    save_skill,
    skill_from_data,
    unknown_status_error,
    unknown_zone_error,
)
from src.content.status_files import (
    load_status_catalog,
    save_status,
    status_from_data,
)
from src.content.zone_files import load_zone_catalog, save_zone, zone_from_data
from src.sim.battle import begin_battle, execute_command
from src.sim.board import BoardPosition
from src.sim.commands import (
    Command,
    UseSkillCommand,
)
from src.sim.config import ROLL_MAX, ROLL_MIN
from src.sim.damage import DamageHit, DamageKind, DamageRoll, compute_damage
from src.sim.events import Event
from src.sim.passives import PassiveDef
from src.sim.skills import DamageDef, MaxHpDamageDef, SkillDef, UnitsInArea
from src.sim.statuses import StatusDef
from src.sim.targeting import (
    area_cells,
    is_selected,
    reachable_destinations,
    shortest_path,
    units_in_area,
)
from src.sim.zones import ZoneDef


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


@dataclass(frozen=True, kw_only=True)
class DamagePreview:
    """Predicted damage of a skill on a target, over the range of the roll.

    Each value is computed by the engine with a fixed roll and no critical
    hit, so it follows any change to the damage formula.

    Attributes:
        central: Damage with the roll in the middle of ROLL_MIN and ROLL_MAX.
        low: Damage with the roll at ROLL_MIN.
        high: Damage with the roll at ROLL_MAX.
    """

    central: int
    low: int
    high: int


class LabSession:
    """One battle, its command history and the lab's content catalogs.

    Passives, statuses, zones, skills and scenarios are read from a project
    directory and a user directory, each with a "passives", a "statuses", a
    "zones", a "skills" and a "scenarios" subdirectory; the editors write only
    in the user one. Content changes apply to the next
    battle: reset restarts the same scenario, start_scenario changes it.

    Attributes:
        content_root: Directory of the project's content, never written.
        user_root: Directory where the editors save content.
        passives: Valid passives of both directories, by ID.
        passive_errors: Problems of the passive files left out of the catalog.
        statuses: Valid statuses of both directories, by ID.
        status_errors: Problems of the status files left out of the catalog.
        zones: Valid zones of both directories, by ID; every status they
            apply is in the status catalog.
        zone_errors: Problems of the zone files left out of the catalog.
        skills: Valid skills of both directories, by ID; every status they
            apply is in the status catalog.
        skill_errors: Problems of the skill files left out of the catalog.
        scenarios: Valid scenarios of both directories, by ID; their skills,
            zones and passives are in the catalogs, and their zones need no source.
        scenario_errors: Problems of the scenario files left out of the catalog.
        scenario: The scenario being played, possibly an unsaved draft.
        state: The battle state.
        start_events: The events of the start of the first turn, emitted
            before any command.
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
        self.passives: dict[str, PassiveDef] = {}
        self.passive_errors: list[ContentFileError] = []
        self.statuses: dict[str, StatusDef] = {}
        self.status_errors: list[ContentFileError] = []
        self.zones: dict[str, ZoneDef] = {}
        self.zone_errors: list[ContentFileError] = []
        self.skills: dict[str, SkillDef] = {}
        self.skill_errors: list[ContentFileError] = []
        self.scenarios: dict[str, ScenarioDef] = {}
        self.scenario_errors: list[ContentFileError] = []
        self._read_content()
        self.scenario = self.scenarios[DEFAULT_SCENARIO_ID]
        self.state = start_battle(
            self.scenario, self.skills, self.statuses, self.zones, self.passives
        )
        self.start_events = tuple(begin_battle(self.state))
        self.history: list[CommandRecord] = []
        self.revision = 0

    def user_dir(self, kind: str) -> Path:
        """Directory where the editors save content of a kind, such as "skills"."""
        return self.user_root / kind

    def _read_content(self) -> None:
        """Read the catalogs, each checked against the ones it depends on.

        Statuses are read first, then passives, zones and skills: a passive,
        zone or skill that names an unknown status, or a skill that creates
        an unknown zone, is left out, with its error. Scenarios are checked
        against the skills, zones and passives read.
        """
        statuses, self.status_errors = load_status_catalog(
            [self.content_root / "statuses", self.user_dir("statuses")]
        )
        self.statuses = {status.id: status for status in statuses}
        for status in statuses:
            path = self._file_of("statuses", status.id)
            if error := unknown_status_error(
                status.periodic, "periodic", self.statuses.keys(), path
            ):
                self.status_errors.append(error)
                del self.statuses[status.id]
        passives, self.passive_errors = load_passive_catalog(
            [self.content_root / "passives", self.user_dir("passives")]
        )
        self.passives = {}
        for passive in passives:
            path = self._file_of("passives", passive.id)
            if error := passive_status_error(passive, self.statuses.keys(), path):
                self.passive_errors.append(error)
            else:
                self.passives[passive.id] = passive
        zones, self.zone_errors = load_zone_catalog(
            [self.content_root / "zones", self.user_dir("zones")]
        )
        self.zones = {}
        for zone in zones:
            path = self._file_of("zones", zone.id)
            if error := self._zone_status_error(zone, path):
                self.zone_errors.append(error)
            else:
                self.zones[zone.id] = zone
        skills, self.skill_errors = load_skill_catalog(
            [self.content_root / "skills", self.user_dir("skills")]
        )
        self.skills = {}
        for skill in skills:
            path = self._file_of("skills", skill.id)
            if error := unknown_status_error(
                skill.effect_defs,
                "effects",
                self.statuses.keys(),
                path,
                item_field=".effect",
            ) or unknown_zone_error(skill.effect_defs, self.zones.keys(), path):
                self.skill_errors.append(error)
            else:
                self.skills[skill.id] = skill
        scenarios, self.scenario_errors = load_scenario_catalog(
            [self.content_root / "scenarios", self.user_dir("scenarios")],
            self.skills.keys(),
            self.zones.keys(),
            self.passives.keys(),
        )
        self.scenarios = {}
        for scenario in scenarios:
            if problems := sourceless_zone_problems(
                scenario, self.zones, self.statuses
            ):
                path = self._file_of("scenarios", scenario.id)
                self.scenario_errors.append(
                    ContentFileError(path, problems[0].field, problems[0].reason)
                )
            else:
                self.scenarios[scenario.id] = scenario

    def _zone_status_error(self, zone: ZoneDef, path: Path) -> ContentFileError | None:
        """Find the first effect of a zone that names a status missing from the catalog."""
        return unknown_status_error(
            zone.on_enter, "on_enter", self.statuses.keys(), path
        ) or unknown_status_error(zone.on_stay, "on_stay", self.statuses.keys(), path)

    def _file_of(self, kind: str, item_id: str) -> Path:
        """Path of the file an item was read from: the user one if it exists."""
        user_path = self.user_dir(kind) / f"{item_id}.json"
        return (
            user_path
            if user_path.is_file()
            else self.content_root / kind / f"{item_id}.json"
        )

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
        state = start_battle(
            self.scenario, self.skills, self.statuses, self.zones, self.passives
        )
        self.state = state
        self.start_events = tuple(begin_battle(state))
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
            kind: "passives", "statuses", "zones", "skills" or "scenarios".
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
            ContentFileError: If the draft does not follow the format,
                names an unknown status or zone, a new skill reuses an existing id,
                or an existing skill is not a user skill.
        """
        directory = self.user_dir("skills")
        path = directory / f"{data.get('id', '')}.json"
        skill = skill_from_data(data, path)
        if error := unknown_status_error(
            skill.effect_defs,
            "effects",
            self.statuses.keys(),
            path,
            item_field=".effect",
        ) or unknown_zone_error(skill.effect_defs, self.zones.keys(), path):
            raise error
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

    def save_status_draft(self, data: dict[str, Any], *, is_new: bool) -> StatusDef:
        """Check a status draft and save it in the user directory.

        The catalogs are read again, so the status is available at once; the
        running battle keeps its own definitions until the next reset.

        Args:
            data: The draft, as content of a status file.
            is_new: Whether the draft creates a status rather than changing an
                existing user status.

        Returns:
            The saved status definition.

        Raises:
            ContentFileError: If the draft does not follow the format, names
                an unknown status periodically, a new status reuses an existing
                id, or an existing status is not a user status.
        """
        directory = self.user_dir("statuses")
        path = directory / f"{data.get('id', '')}.json"
        status = status_from_data(data, path)
        known = {*self.statuses.keys(), status.id}
        if error := unknown_status_error(status.periodic, "periodic", known, path):
            raise error
        self._check_can_save("statuses", status.id, self.statuses, is_new=is_new)
        save_status(status, directory)
        self._read_content()
        return status

    def delete_status(self, status_id: str) -> None:
        """Delete a user status file.

        Skills that apply the status are left out of the catalog until they
        are changed, and scenarios that use those skills become invalid.

        Args:
            status_id: ID of a user status.

        Raises:
            ValueError: If the status is not a user status.
        """
        if not self.is_user_file("statuses", status_id):
            raise ValueError(f"{status_id} is not a user status")
        (self.user_dir("statuses") / f"{status_id}.json").unlink()
        self._read_content()

    def save_passive_draft(self, data: dict[str, Any], *, is_new: bool) -> PassiveDef:
        """Check a passive draft and save it in the user directory.

        The catalogs are read again, so the passive is available at once.

        Args:
            data: The draft, as content of a passive file.
            is_new: Whether the draft creates a passive rather than changing
                an existing user passive.

        Returns:
            The saved passive definition.

        Raises:
            ContentFileError: If the draft breaks the format, a reaction names
                an unknown status, a new passive reuses an existing id, or an
                existing passive is not a user passive.
        """
        directory = self.user_dir("passives")
        path = directory / f"{data.get('id', '')}.json"
        passive = passive_from_data(data, path)
        if error := passive_status_error(passive, self.statuses.keys(), path):
            raise error
        self._check_can_save("passives", passive.id, self.passives, is_new=is_new)
        save_passive(passive, directory)
        self._read_content()
        return passive

    def delete_passive(self, passive_id: str) -> None:
        """Delete a user passive file.

        Scenarios that assign the passive become invalid until they are
        changed.

        Args:
            passive_id: ID of a user passive.

        Raises:
            ValueError: If the passive is not a user passive.
        """
        if not self.is_user_file("passives", passive_id):
            raise ValueError(f"{passive_id} is not a user passive")
        (self.user_dir("passives") / f"{passive_id}.json").unlink()
        self._read_content()

    def save_zone_draft(self, data: dict[str, Any], *, is_new: bool) -> ZoneDef:
        """Check a zone draft and save it in the user directory.

        The catalogs are read again, so the zone is available at once; the
        running battle keeps its own definitions until the next reset.

        Args:
            data: The draft, as content of a zone file.
            is_new: Whether the draft creates a zone rather than changing an
                existing user zone.

        Returns:
            The saved zone definition.

        Raises:
            ContentFileError: If the draft does not follow the format, names
                an unknown status, a new zone reuses an existing id, or an
                existing zone is not a user zone.
        """
        directory = self.user_dir("zones")
        path = directory / f"{data.get('id', '')}.json"
        zone = zone_from_data(data, path)
        if error := self._zone_status_error(zone, path):
            raise error
        self._check_can_save("zones", zone.id, self.zones, is_new=is_new)
        save_zone(zone, directory)
        self._read_content()
        return zone

    def delete_zone(self, zone_id: str) -> None:
        """Delete a user zone file.

        Skills that create the zone are left out of the catalog, and
        scenarios that place it or use those skills become invalid, until
        they are changed.

        Args:
            zone_id: ID of a user zone.

        Raises:
            ValueError: If the zone is not a user zone.
        """
        if not self.is_user_file("zones", zone_id):
            raise ValueError(f"{zone_id} is not a user zone")
        (self.user_dir("zones") / f"{zone_id}.json").unlink()
        self._read_content()

    def scenario_from_draft(self, data: dict[str, Any]) -> ScenarioDef:
        """Check a scenario draft against the format, its rules and the catalogs.

        Args:
            data: The draft, as content of a scenario file.

        Returns:
            The scenario definition.

        Raises:
            ContentFileError: If the draft breaks the format or a rule.
        """
        path = self.user_dir("scenarios") / f"{data.get('id', '')}.json"
        scenario = scenario_from_data(
            data, path, self.skills.keys(), self.zones.keys(), self.passives.keys()
        )
        if problems := sourceless_zone_problems(scenario, self.zones, self.statuses):
            raise ContentFileError(path, problems[0].field, problems[0].reason)
        return scenario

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
            Reachable cells with the movement they cost; empty if the unit has already
            moved or the battle is over.
        """
        if self.state.is_over or self.state.turn_state.has_moved:
            return {}
        return reachable_destinations(self.state, self.current_unit_id)

    def path_to(self, destination: BoardPosition) -> tuple[BoardPosition, ...]:
        """Find the path the current unit would take to a cell.

        Args:
            destination: The cell to reach.

        Returns:
            The shortest path of targeting.shortest_path, which a move to
            destination follows; empty if there is none.
        """
        return shortest_path(self.state, self.current_unit_id, destination) or ()

    def area_preview(
        self, skill_id: str, aim: BoardPosition
    ) -> tuple[list[BoardPosition], list[str]]:
        """Show what the current unit's skill would reach if aimed at a cell.

        Args:
            skill_id: ID of a skill in the battle's catalog.
            aim: The cell the skill would be aimed at; its validity as an aim
                is not checked.

        Returns:
            The cells of the skill's area around aim, and the IDs of the
            units of the area that at least one effect would reach, both in
            the engine's order. The user is listed only if it is in the area
            and selected there.
        """
        skill = self.state.skills[skill_id]
        cells = area_cells(self.state, skill.area, aim)
        reached = {
            unit_id
            for effect in skill.effects
            if isinstance(effect.on, UnitsInArea)
            for unit_id in units_in_area(
                self.state, self.current_unit_id, effect.on, cells
            )
        }
        in_area = [unit.id for cell in cells if (unit := self.state.unit_at(cell))]
        return cells, [unit_id for unit_id in in_area if unit_id in reached]

    def damage_preview(self, skill_id: str, target_id: str) -> DamagePreview | None:
        """Predict the damage the current unit would deal with a skill.

        Each damage effect of the skill whose filter selects the target is computed
        on the current state and the results are summed; changes made by
        earlier effects of the same skill, such as a status it applies, are
        not taken into account. The battle's dice are not touched: the rolls
        are fixed and critical hits are left out.

        Args:
            skill_id: ID of a skill in the battle's catalog.
            target_id: ID of a unit in the skill's area.

        Returns:
            The predicted damage, or None if the skill deals no damage.
        """
        target = self.state.unit(target_id)
        hits = [
            DamageHit(
                source_id=self.current_unit_id,
                target_id=target_id,
                kind=DamageKind.DIRECT,
                damage_definition=effect,
                skill_id=skill_id,
            )
            for skill_effect in self.state.skills[skill_id].effects
            if isinstance(effect := skill_effect.effect, DamageDef | MaxHpDamageDef)
            and isinstance(selector := skill_effect.on, UnitsInArea)
            and is_selected(self.state, self.current_unit_id, selector, target)
        ]
        if not hits:
            return None

        def total(percent: int) -> int:
            roll = DamageRoll(percent=percent)
            return sum(compute_damage(self.state, hit, roll).final for hit in hits)

        return DamagePreview(
            central=total((ROLL_MIN + ROLL_MAX) // 2),
            low=total(ROLL_MIN),
            high=total(ROLL_MAX),
        )

    def skill_aims(self) -> dict[str, list[BoardPosition]]:
        """List where the current unit can aim each of its skills now.

        Returns:
            For each skill of the unit, in the unit's order, the valid aims
            (cells); empty lists if the unit has already acted or the battle
            is over, and for the skills the unit cannot afford.
        """
        unit = self.state.unit(self.current_unit_id)
        if self.state.is_over or self.state.turn_state.has_acted:
            return {skill_id: [] for skill_id in unit.skill_ids}
        return {
            skill_id: (
                UseSkillCommand.valid_aims(self.state, self.current_unit_id, skill_id)
                if self.state.skills[skill_id].cost_ap <= unit.current_ap
                else []
            )
            for skill_id in unit.skill_ids
        }
