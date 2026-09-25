"""Units taking part in a battle and their fixed statistics."""

from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.config import BASE_DELAY


@dataclass(frozen=True)
class UnitStats:
    """Statistics of a unit that do not change during a battle.

    Attributes:
        max_hp: Hit points of a unit at full health.
        movement_range: Maximum number of orthogonal steps in one move.
        attack: Attack power; not read by the damage calculation.
        attack_range: Maximum Manhattan distance of the basic attack.
        speed: Initiative; a unit waits BASE_DELAY // speed ticks between
            its turns, so higher speed means more frequent turns.

    Raises:
        ValueError: If speed is not in (0, BASE_DELAY], which would give a
            turn delay of zero, or if attack_range is less than 1.
    """

    max_hp: int
    movement_range: int
    attack: int
    attack_range: int
    speed: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 < self.speed <= BASE_DELAY:
            raise ValueError(f"speed must be in (0, {BASE_DELAY}], got {self.speed}")
        if self.attack_range < 1:
            raise ValueError(f"attack_range must be >= 1, got {self.attack_range}")


@dataclass
class BattleUnit:
    """A unit on the board, with the state that changes during the battle.

    A knocked out unit stays on the board and keeps occupying its cell.

    Attributes:
        id: Unique identifier of the unit within the battle.
        position: The cell the unit occupies.
        team: Identifier of the unit's team; units with the same team are allies.
        stats: The unit's fixed statistics.
        current_hp: Remaining hit points, between 0 and stats.max_hp.
        skill_ids: IDs of the skills the unit can use, all present in the
            battle's skill catalog.
    """

    id: str
    position: BoardPosition
    team: str
    stats: UnitStats
    current_hp: int
    skill_ids: tuple[str, ...] = ()

    @property
    def is_alive(self) -> bool:
        """True while the unit has hit points left; False once knocked out."""
        return self.current_hp > 0
