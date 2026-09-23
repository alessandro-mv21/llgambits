from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.config import BASE_DELAY


@dataclass(frozen=True)
class UnitStats:
    max_hp: int
    movement_range: int
    attack: int

    speed: int  # initiative

    def __post_init__(self) -> None:
        # Above BASE_DELAY the turn delay would be 0 and the timeline would loop
        if not 0 < self.speed <= BASE_DELAY:
            raise ValueError(f"speed must be in (0, {BASE_DELAY}], got {self.speed}")


@dataclass
class BattleUnit:
    id: str
    position: BoardPosition

    team: str
    stats: UnitStats

    current_hp: int
