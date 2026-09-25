import string
from dataclasses import dataclass, field

from src.sim.board import Board, BoardPosition
from src.sim.skills import SkillDef
from src.sim.unit import BattleUnit


@dataclass
class TurnState:
    """Represents the state of a single unit's turn."""

    unit_id: str
    has_moved: bool = False
    has_acted: bool = False


@dataclass
class BattleState:
    board: Board
    units: dict[str, BattleUnit]  # Mapping from unit ID to BattleUnit

    # Mapping from unit ID to the next time they can act
    next_action_time: dict[str, int]
    turn_state: TurnState

    # Skill definitions for this battle, by ID; fixed once the battle starts
    skills: dict[str, SkillDef] = field(default_factory=dict)

    def get_unit_from_id(self, unit_id: str) -> BattleUnit:
        return self.units[unit_id]

    def defeated_team(self) -> str | None:
        """First team whose units are all knocked out, or None if every team fights on."""
        teams_alive: dict[str, bool] = {}
        for unit in self.units.values():
            teams_alive[unit.team] = teams_alive.get(unit.team, False) or unit.is_alive
        for team, alive in teams_alive.items():
            if not alive:
                return team
        return None

    def get_unit_at_position(self, position: BoardPosition) -> BattleUnit | None:
        for unit in self.units.values():
            if unit.position == position:
                return unit
        return None

    def __str__(self) -> str:
        # One letter per unit on the grid, explained in the legend below it
        symbols = {
            unit_id: string.ascii_letters[i] if i < len(string.ascii_letters) else "?"
            for i, unit_id in enumerate(self.units)
        }
        cell = len(str(max(self.board.width, self.board.height) - 1))

        header = " " * (cell + 1) + " ".join(
            f"{x:>{cell}}" for x in range(self.board.width)
        )
        rows = [header]
        for y in range(self.board.height):
            cells = []
            for x in range(self.board.width):
                unit = self.get_unit_at_position(BoardPosition(x, y))
                symbol = symbols[unit.id] if unit is not None else "."
                cells.append(f"{symbol:>{cell}}")
            rows.append(f"{y:>{cell}} " + " ".join(cells))

        moved = "yes" if self.turn_state.has_moved else "no"
        rows.append("")
        rows.append(f"Turn: {self.turn_state.unit_id} (moved: {moved})")
        for unit_id, unit in self.units.items():
            marker = "  <" if unit_id == self.turn_state.unit_id else ""
            next_turn = (
                f"next {self.next_action_time[unit_id]}" if unit.is_alive else "KO"
            )
            rows.append(
                f"  {symbols[unit_id]} {unit_id}  team {unit.team}"
                f"  hp {unit.current_hp}/{unit.stats.max_hp}"
                f"  pos ({unit.position.x},{unit.position.y})"
                f"  {next_turn}{marker}"
            )
        return "\n".join(rows)


if __name__ == "__main__":
    ...
