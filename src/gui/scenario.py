"""Fresh instances of the same 2v2 scenario used by the manual CLI."""

from src.sim.battle import new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.state import BattleState
from src.sim.unit import BattleUnit, UnitStats


def create_battle() -> BattleState:
    stats = UnitStats(max_hp=4, movement_range=2, attack=2, attack_range=1, speed=100)
    layout = [
        ("pippo", "pippo_pluto", 1, 1),
        ("pluto", "pippo_pluto", 1, 2),
        ("paperino", "paperino_paperina", 2, 2),
        ("paperina", "paperino_paperina", 2, 1),
    ]
    units = [
        BattleUnit(
            id=unit_id,
            team=team,
            position=BoardPosition(x, y),
            stats=stats,
            current_hp=stats.max_hp,
        )
        for unit_id, team, x, y in layout
    ]
    return new_battle_state(Board(5, 4), units)
