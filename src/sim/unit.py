"""Units taking part in a battle, their base statistics and their effective ones."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import StrEnum

from src.sim.board import BoardPosition
from src.sim.conditions import HitContext
from src.sim.config import (
    BASE_DAMAGE_MULTIPLIER,
    BASE_DELAY,
    DEFAULT_AP_PER_TURN,
    DEFAULT_CRIT_CHANCE,
    DEFAULT_MAX_AP,
)
from src.sim.elements import RESISTANCES
from src.sim.modifiers import (
    DAMAGE_MULTIPLIERS,
    MAX_RESISTANCE,
    MIN_RESISTANCE,
    Stat,
    StatModifier,
    apply_modifiers,
)
from src.sim.passives import PassiveDef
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
        defence: Subtracted from every direct physical hit the unit receives.
        speed: Initiative; a unit waits BASE_DELAY // speed ticks between
            its turns, so higher speed means more frequent turns.
        max_ap: The most action points a unit can have; skills spend them.
            Unlike the other statistics, no modifier changes it.
        ap_per_turn: Action points regained at the start of each of the
            unit's turns, up to max_ap.
        fire_resistance: Percentage removed from the fire damage the unit
            receives; negative for a weakness, 100 to remove it all.
        ice_resistance: The same, for ice damage.
        lightning_resistance: The same, for lightning damage.
        wind_resistance: The same, for wind damage.
        crit_chance: Percentage chance that a direct hit of the unit is
            critical.

    Raises:
        ValueError: If speed is not in (0, BASE_DELAY], which would give a
            turn delay of zero, if max_ap or ap_per_turn is negative, if a
            resistance is not between MIN_RESISTANCE and MAX_RESISTANCE, or
            if crit_chance is not between 0 and 100.
    """

    max_hp: int
    movement_range: int
    attack: int
    defence: int
    speed: int
    max_ap: int = DEFAULT_MAX_AP
    ap_per_turn: int = DEFAULT_AP_PER_TURN
    fire_resistance: int = 0
    ice_resistance: int = 0
    lightning_resistance: int = 0
    wind_resistance: int = 0
    crit_chance: int = DEFAULT_CRIT_CHANCE

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 < self.speed <= BASE_DELAY:
            raise ValueError(f"speed must be in (0, {BASE_DELAY}], got {self.speed}")
        if self.max_ap < 0:
            raise ValueError(f"max_ap must be at least 0, got {self.max_ap}")
        if self.ap_per_turn < 0:
            raise ValueError(f"ap_per_turn must be at least 0, got {self.ap_per_turn}")
        for resistance in RESISTANCES.values():
            value = getattr(self, resistance.value)
            if not MIN_RESISTANCE <= value <= MAX_RESISTANCE:
                raise ValueError(
                    f"{resistance} must be between {MIN_RESISTANCE} and "
                    f"{MAX_RESISTANCE}, got {value}"
                )
        if not 0 <= self.crit_chance <= 100:
            raise ValueError(
                f"crit_chance must be between 0 and 100, got {self.crit_chance}"
            )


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
        current_hp: Remaining hit points, between 0 and the effective max HP.
        current_ap: Remaining action points, between 0 and max_ap.
        boss: Whether the unit is a boss of its team: a team with bosses is
            defeated once all of them are knocked out.
        skill_ids: IDs of the skills the unit can use, all present in the
            battle's skill catalog.
        passives: The unit's passives, kept for the whole battle.
        statuses: The unit's active statuses, by status definition ID, in
            the order they were first applied; a unit has at most one status
            per definition. Change them only through add_status,
            remove_status and clear_statuses, which keep current_hp within
            the effective max HP.
    """

    id: str
    position: BoardPosition
    team: Team
    base_stats: UnitStats
    current_hp: int
    current_ap: int
    boss: bool = False
    skill_ids: tuple[str, ...] = ()
    passives: tuple[PassiveDef, ...] = ()
    statuses: dict[str, Status] = field(default_factory=dict)

    @property
    def is_alive(self) -> bool:
        """True while the unit has hit points left; False once knocked out."""
        return self.current_hp > 0

    def add_status(self, status: Status) -> int:
        """Give the unit a status, replacing one of the same definition.

        Args:
            status: The status.

        Returns:
            HP lost because the effective max HP fell below current_hp.
        """
        self.statuses[status.definition.id] = status
        return self._cap_hp()

    def remove_status(self, status_id: str) -> int:
        """Remove one of the unit's statuses.

        Args:
            status_id: ID of the definition of an active status.

        Returns:
            HP lost because the effective max HP fell below current_hp, as
            when a status raising it ends.

        Raises:
            KeyError: If the unit has no such status.
        """
        del self.statuses[status_id]
        return self._cap_hp()

    def clear_statuses(self) -> None:
        """Remove every status, as when the unit is knocked out."""
        self.statuses.clear()
        self._cap_hp()

    def _cap_hp(self) -> int:
        """Lower current_hp to the effective max HP when it is above it.

        The max HP is at least 1, so a knocked out unit stays at 0 and a
        living one stays alive.

        Returns:
            HP lost; 0 when current_hp was within the maximum.
        """
        excess = max(0, self.current_hp - self.stat(Stat.MAX_HP))
        self.current_hp -= excess
        return excess

    def modifiers(
        self, stat: Stat, hit: HitContext | None = None
    ) -> Iterator[StatModifier]:
        """Yield the active modifiers of a statistic.

        The modifiers of the passives come first, then those of the active
        statuses. A modifier with a condition is yielded only when the
        condition holds for this unit and hit.

        Args:
            stat: The statistic; modifiers of other statistics are skipped
                before their conditions are evaluated.
            hit: The hit being computed, seen from this unit; None outside a
                hit, which leaves out the modifiers whose condition needs one.
        """
        for modifier in self._all_modifiers():
            if modifier.stat != stat:
                continue
            if modifier.condition is None or modifier.condition.holds(self, hit):
                yield modifier

    def _all_modifiers(self) -> Iterator[StatModifier]:
        """Yield every modifier of the passives, then of the active statuses."""
        for passive in self.passives:
            yield from passive.modifiers
        for status in self.statuses.values():
            yield from status.definition.modifiers

    def stat(self, stat: Stat, hit: HitContext | None = None) -> int:
        """Compute the effective value of a statistic.

        Args:
            stat: The statistic. Its base is the base_stats field of the same
                name, or BASE_DAMAGE_MULTIPLIER for a damage multiplier.
            hit: The hit being computed, seen from this unit, for the
                conditional modifiers; None outside a hit.

        Returns:
            The base value with the modifiers of the passives and of the
            active statuses applied, within the limits of the statistic.
        """
        if stat in DAMAGE_MULTIPLIERS:
            base = BASE_DAMAGE_MULTIPLIER
        else:
            base = getattr(self.base_stats, stat.value)
        return apply_modifiers(stat, base, self.modifiers(stat, hit))
