"""Units taking part in a battle, their base statistics and their effective ones."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum

from src.sim.board import BoardPosition
from src.sim.config import BASE_DAMAGE_MULTIPLIER, BASE_DELAY
from src.sim.modifiers import DAMAGE_MULTIPLIERS, Stat, StatModifier, apply_modifiers
from src.sim.statuses import Status


class Team(StrEnum):
    """The side a unit fights on; every battle has exactly these two teams."""

    PLAYER = "player"
    """The side of the player."""
    OPPONENT = "opponent"
    """The side the player fights against."""


@dataclass(frozen=True)
class UnitStats:
    """Statistics of a unit that do not change during a battle.

    Attributes:
        max_hp: Hit points of a unit at full health.
        movement_range: Maximum number of orthogonal steps in one move.
        attack: Attack power; a skill's damage is a percentage of it.
        defence: Subtracted from every direct hit the unit receives.
        speed: Initiative; a unit waits BASE_DELAY // speed ticks between
            its turns, so higher speed means more frequent turns.

    Raises:
        ValueError: If speed is not in (0, BASE_DELAY], which would give a
            turn delay of zero.
    """

    max_hp: int
    movement_range: int
    attack: int
    defence: int
    speed: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 < self.speed <= BASE_DELAY:
            raise ValueError(f"speed must be in (0, {BASE_DELAY}], got {self.speed}")


@dataclass
class BattleUnit:
    """A unit on the board, with the state that changes during the battle.

    A knocked out unit stays on the board and keeps occupying its cell.

    Attributes:
        id: Unique identifier of the unit within the battle.
        position: The cell the unit occupies.
        team: The unit's team; units with the same team are allies.
        base_stats: The unit's statistics before any modifier; they do not
            change during the battle. Read effective values with stat().
        current_hp: Remaining hit points, between 0 and base_stats.max_hp.
        boss: Whether the unit is a boss of its team: a team with bosses is
            defeated once all of them are knocked out.
        skill_ids: IDs of the skills the unit can use, all present in the
            battle's skill catalog.
        statuses: The unit's active statuses, by status definition ID, in
            the order they were first applied; a unit has at most one status
            per definition.
    """

    id: str
    position: BoardPosition
    team: Team
    base_stats: UnitStats
    current_hp: int
    boss: bool = False
    skill_ids: tuple[str, ...] = ()
    statuses: dict[str, Status] = field(default_factory=dict)

    @property
    def is_alive(self) -> bool:
        """True while the unit has hit points left; False once knocked out."""
        return self.current_hp > 0

    def modifiers(self) -> Iterator[StatModifier]:
        """Yield the stat modifiers of every active status, in status order."""
        for status in self.statuses.values():
            yield from status.definition.modifiers

    def stat(self, stat: Stat) -> int:
        """Compute the effective value of a statistic.

        Args:
            stat: The statistic. Its base is the base_stats field of the same
                name, or BASE_DAMAGE_MULTIPLIER for a damage multiplier.

        Returns:
            The base value with the modifiers of the active statuses applied,
            within the limits of the statistic.
        """
        if stat in DAMAGE_MULTIPLIERS:
            base = BASE_DAMAGE_MULTIPLIER
        else:
            base = getattr(self.base_stats, stat.value)
        return apply_modifiers(stat, base, self.modifiers())
