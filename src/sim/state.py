from dataclasses import dataclass

from src.sim.board import Board, BoardPosition
from src.sim.unit import BattleUnit


@dataclass
class BattleState:
    board: Board
    units: dict[str, BattleUnit]  # Mapping from unit ID to BattleUnit

    next_action_time: dict[str, int]  # Mapping from unit ID to the next time they can act
    has_moved: bool

    def get_unit_from_id(self, unit_id: str) -> BattleUnit:
        return self.units[unit_id]

    def get_unit_at_position(self, position: BoardPosition) -> BattleUnit | None:
        for unit in self.units.values():
            if unit.position == position:
                return unit
        return None


if __name__ == "__main__":
    ...
