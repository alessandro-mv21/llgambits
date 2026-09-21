from dataclasses import dataclass

from src.sim.board import BoardPosition


@dataclass(frozen = True)
class UnitStats:
    max_hp: int
    movement_range: int
    attack: int

    speed: int # initiative

@dataclass(frozen=True)
class BattleUnit:
    id: str
    position: BoardPosition

    team: str
    stats: UnitStats

    current_hp: int
