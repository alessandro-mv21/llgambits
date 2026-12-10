"""The mutable state of a battle."""

from dataclasses import dataclass, field

from src.sim.board import Board, BoardPosition
from src.sim.config import DEFAULT_SEED
from src.sim.dice import Dice
from src.sim.skills import SkillDef
from src.sim.statuses import StatusDef
from src.sim.unit import BattleUnit, Team
from src.sim.zones import Zone, ZoneDef


@dataclass
class TurnState:
    """The turn in progress and the resources its unit has spent.

    Each turn allows one move and one action (an attack or a skill), in any
    order.

    Attributes:
        unit_id: ID of the unit whose turn it is.
        has_moved: Whether the unit has already moved this turn.
        has_acted: Whether the unit has already attacked or used a skill.
        is_ending: Whether the unit has ended its turn; resolve_consequences
            then passes the turn to the next unit, unless the battle is over.
        fired_reactions: The reactions limited to once per turn that already
            fired in this turn, as (bearer ID, passive ID, index of the
            reaction in the passive).
    """

    unit_id: str
    has_moved: bool = False
    has_acted: bool = False
    is_ending: bool = False
    fired_reactions: set[tuple[str, str, int]] = field(default_factory=set)


@dataclass(frozen=True)
class BattleOutcome:
    """How a battle ended.

    Attributes:
        winner: The only team left undefeated, or None for a draw, when the
            last teams were defeated by the same command.
    """

    winner: Team | None


@dataclass
class BattleState:
    """Everything that describes a battle at a given moment.

    Attributes:
        board: The grid the battle takes place on.
        units: Every unit in the battle, knocked out ones included, by ID.
        next_turn_time: Timeline tick of the next turn of each unit, by ID.
            Only units that are still alive appear here.
        turn_state: The turn in progress.
        skills: Skill definitions available in this battle, by ID. They do
            not change once the battle has started.
        statuses: Status definitions available in this battle, by ID; the
            skills can only apply these. They do not change once the battle
            has started.
        zone_defs: Zone definitions available in this battle, by ID. They do
            not change once the battle has started.
        zones: The zones on the board, by cell; at most one per cell, never
            on an obstacle.
        outcome: How the battle ended; None while it is still going on.
        turns_passed: How many turns have started since the battle began,
            the current one included.
        dice: Source of the battle's random draws. Left out of comparisons:
            two states with the same content are equal whatever their draws.
    """

    board: Board
    units: dict[str, BattleUnit]
    next_turn_time: dict[str, int]
    turn_state: TurnState
    skills: dict[str, SkillDef] = field(default_factory=dict)
    statuses: dict[str, StatusDef] = field(default_factory=dict)
    zone_defs: dict[str, ZoneDef] = field(default_factory=dict)
    zones: dict[BoardPosition, Zone] = field(default_factory=dict)
    outcome: BattleOutcome | None = None
    turns_passed: int = 0
    dice: Dice = field(default_factory=lambda: Dice(DEFAULT_SEED), compare=False)

    def unit(self, unit_id: str) -> BattleUnit:
        """Return the unit with the given ID.

        Args:
            unit_id: ID of a unit in the battle.

        Returns:
            The unit.

        Raises:
            KeyError: If no unit has that ID.
        """
        return self.units[unit_id]

    def unit_at(self, position: BoardPosition) -> BattleUnit | None:
        """Return the unit occupying a cell, knocked out or not.

        Args:
            position: The cell to look at.

        Returns:
            The unit on that cell, or None if the cell is empty.
        """
        for unit in self.units.values():
            if unit.position == position:
                return unit
        return None

    def bosses_for_team(self, team: Team) -> set[str]:
        """Return the IDs of the bosses of a team.

        Args:
            team: The team.

        Returns:
            The IDs of the team's units marked as boss, knocked out ones
            included; empty if the team has no bosses.
        """
        return {
            unit.id for unit in self.units.values() if unit.team == team and unit.boss
        }

    def status_def(self, status_id: str) -> StatusDef:
        """Return the status definition with the given ID.

        Args:
            status_id: ID of a status in the catalog.

        Returns:
            The definition.

        Raises:
            KeyError: If the status is not in the catalog.
        """
        return self.statuses[status_id]

    @property
    def is_over(self) -> bool:
        """True once the battle has an outcome."""
        return self.outcome is not None
