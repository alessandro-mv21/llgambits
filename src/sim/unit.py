from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.config import BASE_DELAY


@dataclass(frozen=True)
class UnitStats:
    max_hp: int
    movement_range: int
    attack: int
    attack_range: int  # Manhattan distance of the basic attack

    speed: int  # initiative

    def __post_init__(self) -> None:
        # Above BASE_DELAY the turn delay would be 0 and the timeline would loop
        if not 0 < self.speed <= BASE_DELAY:
            raise ValueError(f"speed must be in (0, {BASE_DELAY}], got {self.speed}")
        if self.attack_range < 1:
            raise ValueError(f"attack_range must be >= 1, got {self.attack_range}")


@dataclass
class BattleUnit:
    id: str
    position: BoardPosition

    team: str
    stats: UnitStats

    current_hp: int

    skill_ids: tuple[
        str, ...
    ] = ()  # skills the unit can use, from the battle's catalog

    @property
    def is_alive(self) -> bool:
        return self.current_hp > 0
