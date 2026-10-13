"""Scenarios: how a battle starts, independent of any file format.

A scenario definition is immutable; every battle started from it gets fresh
units. Its rules (units on the board and off obstacles, distinct cells and
ids, both teams present, valid starting HP and AP, known skills and passives,
zones on distinct cells of the board off obstacles, known zones without
effects that need a source) are reported with the path of the field
involved, so files and editors can show them in place.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from src.sim.battle import needs_source, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.modifiers import Stat
from src.sim.passives import PassiveDef
from src.sim.skills import SkillDef
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.unit import BattleUnit, Team, UnitStats
from src.sim.zones import ZoneDef, ZonePlacement


@dataclass(frozen=True, kw_only=True)
class UnitSetup:
    """A unit as it is at the start of a battle.

    Attributes:
        id: Unique identifier of the unit within the scenario.
        team: The unit's team.
        position: The cell the unit starts on.
        base_stats: The unit's statistics, before any modifier.
        current_hp: Hit points at the start, between 1 and base_stats.max_hp.
        current_ap: Action points at the start, between 0 and
            base_stats.max_ap.
        boss: Whether the unit is a boss of its team.
        skill_ids: IDs of the skills the unit can use, in display order.
        passive_ids: IDs of the unit's passives, in display order.
    """

    id: str
    team: Team
    position: BoardPosition
    base_stats: UnitStats
    current_hp: int
    current_ap: int
    boss: bool = False
    skill_ids: tuple[str, ...] = ()
    passive_ids: tuple[str, ...] = ()

    def new_unit(self, passives: Mapping[str, PassiveDef] | None = None) -> BattleUnit:
        """Build a new battle unit in this starting state.

        current_hp is lowered to the effective max HP when a passive brings
        it below current_hp.

        Args:
            passives: The passive catalog, by ID; it must contain every
                passive of the unit.

        Returns:
            The unit, with its passives.

        Raises:
            KeyError: If a passive of the unit is missing from passives.
        """
        passives = passives or {}
        unit = BattleUnit(
            id=self.id,
            position=self.position,
            team=self.team,
            base_stats=self.base_stats,
            current_hp=self.current_hp,
            current_ap=self.current_ap,
            boss=self.boss,
            skill_ids=self.skill_ids,
            passives=tuple(passives[passive_id] for passive_id in self.passive_ids),
        )
        unit.current_hp = min(unit.current_hp, unit.stat(Stat.MAX_HP))
        return unit


@dataclass(frozen=True, kw_only=True)
class ScenarioDef:
    """Definition of a battle's starting setup.

    Attributes:
        id: Unique identifier, also the name of the scenario's file.
        name: Display name.
        description: Free text for whoever reads or edits the scenario; the
            rules ignore it.
        board: The grid of the battle.
        units: The units taking part, in turn-order tie-break and display order.
        zones: The zones on the board at the start, at most one per cell.
    """

    id: str
    name: str
    description: str = ""
    board: Board
    units: tuple[UnitSetup, ...]
    zones: tuple[ZonePlacement, ...] = ()


class ScenarioError(ValueError):
    """A scenario breaks one of its rules.

    Attributes:
        field: Location of the problem, such as "units[1].position".
        reason: What is wrong.
    """

    def __init__(self, field: str, reason: str) -> None:
        """Store the location and build the message "field: reason".

        Args:
            field: Location of the problem.
            reason: What is wrong.
        """
        self.field = field
        self.reason = reason
        super().__init__(f"{field}: {reason}")


def scenario_problems(
    scenario: ScenarioDef,
    skill_ids: Collection[str] | None = None,
    zone_ids: Collection[str] | None = None,
    passive_ids: Collection[str] | None = None,
) -> list[ScenarioError]:
    """List every rule a scenario breaks.

    Args:
        scenario: The scenario to check.
        skill_ids: IDs of the available skills; when given, every skill of
            every unit must be among them.
        zone_ids: IDs of the available zones; when given, every zone of the
            scenario must be among them.
        passive_ids: IDs of the available passives; when given, every passive
            of every unit must be among them.

    Returns:
        The problems, in the order of the fields; empty for a valid scenario.
    """
    problems: list[ScenarioError] = []
    board = scenario.board
    if board.width < 1 or board.height < 1:
        problems.append(ScenarioError("board", "width and height must be at least 1"))
    first_with_id: dict[str, int] = {}
    first_on_cell: dict[BoardPosition, int] = {}
    for index, unit in enumerate(scenario.units):
        field = f"units[{index}]"
        if unit.id in first_with_id:
            problems.append(
                ScenarioError(
                    f"{field}.id",
                    f"{unit.id!r} is already used by units[{first_with_id[unit.id]}]",
                )
            )
        first_with_id.setdefault(unit.id, index)
        if not board.in_bounds(unit.position):
            problems.append(
                ScenarioError(
                    f"{field}.position",
                    f"({unit.position.x}, {unit.position.y}) is outside the "
                    f"{board.width} x {board.height} board",
                )
            )
        elif board.is_blocked(unit.position):
            problems.append(
                ScenarioError(
                    f"{field}.position",
                    f"({unit.position.x}, {unit.position.y}) is an obstacle",
                )
            )
        elif unit.position in first_on_cell:
            problems.append(
                ScenarioError(
                    f"{field}.position",
                    f"same cell as units[{first_on_cell[unit.position]}]",
                )
            )
        first_on_cell.setdefault(unit.position, index)
        if not 1 <= unit.current_hp <= unit.base_stats.max_hp:
            problems.append(
                ScenarioError(
                    f"{field}.current_hp",
                    f"must be between 1 and max_hp ({unit.base_stats.max_hp}), "
                    f"got {unit.current_hp}",
                )
            )
        if not 0 <= unit.current_ap <= unit.base_stats.max_ap:
            problems.append(
                ScenarioError(
                    f"{field}.current_ap",
                    f"must be between 0 and max_ap ({unit.base_stats.max_ap}), "
                    f"got {unit.current_ap}",
                )
            )
        if len(set(unit.skill_ids)) != len(unit.skill_ids):
            problems.append(ScenarioError(f"{field}.skills", "a skill is repeated"))
        for skill_index, skill_id in enumerate(unit.skill_ids):
            if skill_ids is not None and skill_id not in skill_ids:
                problems.append(
                    ScenarioError(
                        f"{field}.skills[{skill_index}]", f"unknown skill {skill_id!r}"
                    )
                )
        if len(set(unit.passive_ids)) != len(unit.passive_ids):
            problems.append(ScenarioError(f"{field}.passives", "a passive is repeated"))
        for passive_index, passive_id in enumerate(unit.passive_ids):
            if passive_ids is not None and passive_id not in passive_ids:
                problems.append(
                    ScenarioError(
                        f"{field}.passives[{passive_index}]",
                        f"unknown passive {passive_id!r}",
                    )
                )
    if {unit.team for unit in scenario.units} != set(Team):
        problems.append(ScenarioError("units", "units of both teams are needed"))
    first_zone_on: dict[BoardPosition, int] = {}
    for index, zone in enumerate(scenario.zones):
        field = f"zones[{index}]"
        cell = zone.position
        if not board.in_bounds(cell):
            problems.append(
                ScenarioError(
                    f"{field}.position",
                    f"({cell.x}, {cell.y}) is outside the "
                    f"{board.width} x {board.height} board",
                )
            )
        elif board.is_blocked(cell):
            problems.append(
                ScenarioError(
                    f"{field}.position", f"({cell.x}, {cell.y}) is an obstacle"
                )
            )
        elif cell in first_zone_on:
            problems.append(
                ScenarioError(
                    f"{field}.position", f"same cell as zones[{first_zone_on[cell]}]"
                )
            )
        first_zone_on.setdefault(cell, index)
        if zone_ids is not None and zone.zone_id not in zone_ids:
            problems.append(
                ScenarioError(f"{field}.zone", f"unknown zone {zone.zone_id!r}")
            )
    return problems


def sourceless_zone_problems(
    scenario: ScenarioDef,
    zone_defs: Mapping[str, ZoneDef],
    statuses: Mapping[str, StatusDef],
) -> list[ScenarioError]:
    """List the zones of a scenario with effects that need a source.

    The zones of a scenario have no source, so they cannot have effects that
    need one (see battle.needs_source). Zones missing from the catalog are
    skipped: scenario_problems reports them.

    Args:
        scenario: The scenario to check.
        zone_defs: The zone catalog, by ID.
        statuses: The status catalog, by ID; it must contain every status the
            zones apply.

    Returns:
        One problem per zone with such an effect, in the order of the zones.
    """
    problems = []
    for index, zone in enumerate(scenario.zones):
        definition = zone_defs.get(zone.zone_id)
        if definition is None:
            continue
        for effect in definition.on_enter + definition.on_stay:
            if needs_source(effect, statuses):
                problems.append(
                    ScenarioError(
                        f"zones[{index}].zone",
                        f"zone {zone.zone_id!r} has an effect that needs a "
                        "source unit, such as damage based on attack",
                    )
                )
                break
    return problems


def start_battle(
    scenario: ScenarioDef,
    skills: Mapping[str, SkillDef],
    statuses: Mapping[str, StatusDef] | None = None,
    zone_defs: Mapping[str, ZoneDef] | None = None,
    passives: Mapping[str, PassiveDef] | None = None,
) -> BattleState:
    """Start a new battle from a scenario, with fresh units.

    Args:
        scenario: The scenario.
        skills: The skill catalog of the battle, by ID.
        statuses: The status catalog of the battle, by ID; it must contain
            every status the skills and zones apply.
        zone_defs: The zone catalog of the battle, by ID.
        passives: The passive catalog of the battle, by ID.

    Returns:
        The state at the start of the first turn.

    Raises:
        ScenarioError: The first rule the scenario breaks, including skills,
            zones and passives missing from the catalogs and zones with effects that
            need a source.
    """
    statuses = statuses or {}
    zone_defs = zone_defs or {}
    passives = passives or {}
    if problems := scenario_problems(
        scenario, skills.keys(), zone_defs.keys(), passives.keys()
    ):
        raise problems[0]
    if problems := sourceless_zone_problems(scenario, zone_defs, statuses):
        raise problems[0]
    return new_battle_state(
        scenario.board,
        [unit.new_unit(passives) for unit in scenario.units],
        list(skills.values()),
        list(statuses.values()),
        list(zone_defs.values()),
        scenario.zones,
    )
