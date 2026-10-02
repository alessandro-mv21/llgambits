"""Scenarios: how a battle starts, independent of any file format.

A scenario definition is immutable; every battle started from it gets fresh
units. Its rules (units on the board and off obstacles, distinct cells and
ids, both teams present, valid starting HP, known skills) are reported with
the path of the field involved, so files and editors can show them in place.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.skills import SkillDef
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.unit import BattleUnit, Team, UnitStats


@dataclass(frozen=True, kw_only=True)
class UnitSetup:
    """A unit as it is at the start of a battle.

    Attributes:
        id: Unique identifier of the unit within the scenario.
        team: The unit's team.
        position: The cell the unit starts on.
        base_stats: The unit's statistics, before any modifier.
        current_hp: Hit points at the start, between 1 and base_stats.max_hp.
        boss: Whether the unit is a boss of its team.
        skill_ids: IDs of the skills the unit can use, in display order.
    """

    id: str
    team: Team
    position: BoardPosition
    base_stats: UnitStats
    current_hp: int
    boss: bool = False
    skill_ids: tuple[str, ...] = ()

    def new_unit(self) -> BattleUnit:
        """Build a new battle unit in this starting state, with full action points."""
        return BattleUnit(
            id=self.id,
            position=self.position,
            team=self.team,
            base_stats=self.base_stats,
            current_hp=self.current_hp,
            current_ap=self.base_stats.max_ap,
            boss=self.boss,
            skill_ids=self.skill_ids,
        )


@dataclass(frozen=True, kw_only=True)
class ScenarioDef:
    """Definition of a battle's starting setup.

    Attributes:
        id: Unique identifier, also the name of the scenario's file.
        name: Display name.
        board: The grid of the battle.
        units: The units taking part, in turn-order tie-break and display order.
    """

    id: str
    name: str
    board: Board
    units: tuple[UnitSetup, ...]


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
    scenario: ScenarioDef, skill_ids: Collection[str] | None = None
) -> list[ScenarioError]:
    """List every rule a scenario breaks.

    Args:
        scenario: The scenario to check.
        skill_ids: IDs of the available skills; when given, every skill of
            every unit must be among them.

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
        if len(set(unit.skill_ids)) != len(unit.skill_ids):
            problems.append(ScenarioError(f"{field}.skills", "a skill is repeated"))
        for skill_index, skill_id in enumerate(unit.skill_ids):
            if skill_ids is not None and skill_id not in skill_ids:
                problems.append(
                    ScenarioError(
                        f"{field}.skills[{skill_index}]", f"unknown skill {skill_id!r}"
                    )
                )
    if {unit.team for unit in scenario.units} != set(Team):
        problems.append(ScenarioError("units", "units of both teams are needed"))
    return problems


def start_battle(
    scenario: ScenarioDef,
    skills: Mapping[str, SkillDef],
    statuses: Mapping[str, StatusDef] | None = None,
) -> BattleState:
    """Start a new battle from a scenario, with fresh units.

    Args:
        scenario: The scenario.
        skills: The skill catalog of the battle, by ID.
        statuses: The status catalog of the battle, by ID; it must contain
            every status the skills apply.

    Returns:
        The state at the start of the first turn.

    Raises:
        ScenarioError: The first rule the scenario breaks, including skills
            missing from the catalog.
    """
    if problems := scenario_problems(scenario, skills.keys()):
        raise problems[0]
    return new_battle_state(
        scenario.board,
        [unit.new_unit() for unit in scenario.units],
        list(skills.values()),
        list((statuses or {}).values()),
    )
