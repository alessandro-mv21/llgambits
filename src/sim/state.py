from dataclasses import dataclass

from src.sim.board import Board, BoardPosition
from src.sim.unit import BattleUnit, UnitStats


@dataclass
class BattleState:
    board: Board
    units: dict[str, BattleUnit]  # Mapping from unit ID to BattleUnit

    def get_unit_from_id(self, unit_id: str) -> BattleUnit:
        return self.units[unit_id]

    def get_unit_at_position(self, position: BoardPosition) -> BattleUnit | None:
        for unit in self.units.values():
            if unit.position == position:
                return unit
        return None


if __name__ == "__main__":
    from src.cli.cli import print_current_battle_state

    board = Board(5, 5)
    basic_stats = UnitStats(max_hp=10, movement_range=3, attack=5, speed=2)
    units = {
        "unit1": BattleUnit(
            id="unit1",
            position=BoardPosition(1, 1),
            team="A",
            stats=basic_stats,
            current_hp=10,
        ),
        "unit2": BattleUnit(
            id="unit2",
            position=BoardPosition(2, 2),
            team="B",
            stats=basic_stats,
            current_hp=10,
        ),
    }

    state = BattleState(board=board, units=units)
    print_current_battle_state(state)
