"""Stat modifiers: how temporary effects change a unit's statistics.

A statistic has a base value, which never changes, and an effective value
computed on demand from the base and the modifiers currently active. Nothing
is undone when a modifier ends: it simply stops being passed in.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from src.sim.config import BASE_DELAY

if TYPE_CHECKING:
    from src.sim.conditions import Condition


class Stat(StrEnum):
    """A statistic that modifiers can change.

    Every value except the damage multipliers (OUTGOING_DAMAGE and
    INCOMING_DAMAGE) is the name of a field of UnitStats.
    """

    MAX_HP = "max_hp"
    """A change does not rescale the current HP; they are only lowered to a
    new maximum below them."""
    ATTACK = "attack"
    SPEED = "speed"
    MOVEMENT_RANGE = "movement_range"
    DEFENCE = "defence"
    OUTGOING_DAMAGE = "outgoing_damage"
    """Percentage applied to the damage the unit deals; its base is always 100."""
    INCOMING_DAMAGE = "incoming_damage"
    """Percentage applied to the damage the unit receives; its base is always 100."""
    AP_PER_TURN = "ap_per_turn"
    """Action points regained at the start of each of the unit's turns."""
    FIRE_RESISTANCE = "fire_resistance"
    """Percentage removed from the fire damage the unit receives; negative
    for a weakness. The same holds for the other resistances."""
    ICE_RESISTANCE = "ice_resistance"
    LIGHTNING_RESISTANCE = "lightning_resistance"
    WIND_RESISTANCE = "wind_resistance"
    CRIT_CHANCE = "crit_chance"
    """Percentage chance that a direct hit of the unit is critical."""


MIN_RESISTANCE = -100
"""Lowest effective resistance: the damage is doubled."""

MAX_RESISTANCE = 100
"""Highest effective resistance: the damage is removed."""

DAMAGE_MULTIPLIERS = frozenset({Stat.OUTGOING_DAMAGE, Stat.INCOMING_DAMAGE})
"""Statistics with no field in UnitStats: their base is BASE_DAMAGE_MULTIPLIER."""

STAT_LIMITS: dict[Stat, tuple[int, int | None]] = {
    Stat.MAX_HP: (1, None),
    Stat.ATTACK: (0, None),
    Stat.SPEED: (1, BASE_DELAY),
    Stat.MOVEMENT_RANGE: (0, None),
    Stat.DEFENCE: (0, None),
    Stat.OUTGOING_DAMAGE: (0, None),
    Stat.INCOMING_DAMAGE: (0, None),
    Stat.AP_PER_TURN: (0, None),
    Stat.FIRE_RESISTANCE: (MIN_RESISTANCE, MAX_RESISTANCE),
    Stat.ICE_RESISTANCE: (MIN_RESISTANCE, MAX_RESISTANCE),
    Stat.LIGHTNING_RESISTANCE: (MIN_RESISTANCE, MAX_RESISTANCE),
    Stat.WIND_RESISTANCE: (MIN_RESISTANCE, MAX_RESISTANCE),
    Stat.CRIT_CHANCE: (0, 100),
}
"""Lowest and highest effective value of each statistic; None means no maximum.

SPEED is capped at BASE_DELAY because a higher speed would give a turn delay
of zero. A resistance of MAX_RESISTANCE removes all the damage, which is then
raised to the minimum damage; one of MIN_RESISTANCE doubles it.
"""


class ModifierOp(StrEnum):
    """How a modifier combines with the value of a statistic."""

    ADD = "add"
    """Add value to the base, before any multiplication."""
    MULTIPLY = "multiply"
    """Multiply by value percent: 200 doubles, 50 halves."""


@dataclass(frozen=True, kw_only=True)
class StatModifier:
    """A change to one statistic.

    Attributes:
        stat: The statistic changed.
        op: How value is combined with the statistic.
        value: For ADD, the amount added, negative for a penalty; for
            MULTIPLY, a percentage, where 100 leaves the value unchanged.
        condition: When the modifier is active; None for always. Evaluated
            whenever the statistic is read, for the unit carrying the
            modifier and the hit being computed, if any; see Condition.holds.

    Raises:
        ValueError: If op is MULTIPLY and value is negative, or if a modifier
            of MAX_HP has a condition: conditions on HP read the max HP, so
            it must not depend on them.
    """

    stat: Stat
    op: ModifierOp
    value: int
    condition: Condition | None = None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.op == ModifierOp.MULTIPLY and self.value < 0:
            raise ValueError(
                f"a multiplicative modifier cannot be negative, got {self.value}"
            )
        if self.stat == Stat.MAX_HP and self.condition is not None:
            raise ValueError("a modifier of max_hp cannot have a condition")


def apply_modifiers(stat: Stat, base: int, modifiers: Iterable[StatModifier]) -> int:
    """Compute the effective value of a statistic.

    The additions are summed to the base first, then every multiplication is
    applied, whatever their order in modifiers. The calculation uses integers
    only and rounds down once, at the end, so it stays exact for any size;
    the result is then clamped to STAT_LIMITS.

    Args:
        stat: The statistic to compute.
        base: Its base value.
        modifiers: Any modifiers; those of other statistics are ignored.
            Iterated only once.

    Returns:
        The effective value, within the limits of stat.
    """
    total = base
    product = 1
    multiplications = 0
    for modifier in modifiers:
        if modifier.stat != stat:
            continue
        match modifier.op:
            case ModifierOp.ADD:
                total += modifier.value
            case ModifierOp.MULTIPLY:
                product *= modifier.value
                multiplications += 1
    value = total * product // 100**multiplications
    lowest, highest = STAT_LIMITS[stat]
    value = max(value, lowest)
    if highest is not None:
        value = min(value, highest)
    return value
