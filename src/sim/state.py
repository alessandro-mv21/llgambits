"""The mutable state of a battle."""

from dataclasses import dataclass, field

from src.sim.board import Board, BoardPosition
from src.sim.skills import SkillDef
from src.sim.unit import BattleUnit


@dataclass
class TurnState:
    """The turn in progress and the resources its unit has spent.

    Each turn allows one move and one action (an attack or a skill), in any
    order.

    Attributes:
        unit_id: ID of the unit whose turn it is.
        has_moved: Whether the unit has already moved this turn.
        has_acted: Whether the unit has already attacked or used a skill.
    """

    unit_id: str
    has_moved: bool = False
    has_acted: bool = False


@dataclass
class BattleState:
    """Everything that describes a battle at a given moment.

    Attributes:
        board: The grid the battle takes place on.
        units: Every unit in the battle, knocked out ones included, by ID.
        next_action_time: Timeline tick of the next turn of each unit, by ID.
            Only units that are still alive appear here.
        turn_state: The turn in progress.
        skills: Skill definitions available in this battle, by ID. They do
            not change once the battle has started.
    """

    board: Board
    units: dict[str, BattleUnit]
    next_action_time: dict[str, int]
    turn_state: TurnState
    skills: dict[str, SkillDef] = field(default_factory=dict)

    def get_unit_from_id(self, unit_id: str) -> BattleUnit:
        """Return the unit with the given ID.

        Args:
            unit_id: ID of a unit in the battle.

        Returns:
            The unit.

        Raises:
            KeyError: If no unit has that ID.
        """
        return self.units[unit_id]

    def get_unit_at_position(self, position: BoardPosition) -> BattleUnit | None:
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

    def defeated_team(self) -> str | None:
        """Find a team whose units are all knocked out.

        Returns:
            The first such team, in the order teams appear in units, or None
            if every team still has a unit alive.
        """
        teams = dict.fromkeys(unit.team for unit in self.units.values())
        teams_alive = {unit.team for unit in self.units.values() if unit.is_alive}
        return next((team for team in teams if team not in teams_alive), None)

    @property
    def is_over(self) -> bool:
        """True once a team has been defeated."""
        return self.defeated_team() is not None
