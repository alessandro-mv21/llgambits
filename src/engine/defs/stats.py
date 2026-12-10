"""Statistics of a unit and the limits of their values.

A statistic is either one of `BASE_STATS` or the resistance to an element,
named `resistance.<element id>`. The limits apply both to the values written
in files and to the effective values computed from them during a battle.
"""

import re

from pydantic import Field, ValidationInfo, field_validator

from src.engine.defs.base import ID_PATTERN, Def, Id

_LIMITS: dict[str, tuple[int, int | None]] = {
    "max_hp": (1, None),
    "attack": (0, None),
    "defence": (0, None),
    "speed": (0, None),
    "movement_range": (0, None),
    "jump": (0, None),
    "dodge_chance": (0, 100),
    "crit_chance": (0, 100),
    "outgoing_damage": (0, None),
    "incoming_damage": (0, None),
}
_RESISTANCE_LIMITS = (-100, 100)
_RESISTANCE_PREFIX = "resistance."

BASE_STATS: tuple[str, ...] = tuple(_LIMITS)
"""Names of the statistics every unit has, resistances excluded."""


def is_stat_name(name: str) -> bool:
    """Tells whether a string names a statistic.

    Args:
        name: String to check.

    Returns:
        True for the names in `BASE_STATS` and for `resistance.` followed by a
        well-formed id. Whether an element with that id exists is not checked.
    """
    if name in _LIMITS:
        return True
    if not name.startswith(_RESISTANCE_PREFIX):
        return False
    return re.fullmatch(ID_PATTERN, name.removeprefix(_RESISTANCE_PREFIX)) is not None


def stat_limits(name: str) -> tuple[int, int | None]:
    """Gives the lowest and highest value a statistic can have.

    Args:
        name: Name of a statistic, as accepted by `is_stat_name`.

    Returns:
        The minimum and the maximum, both included. The maximum is None when
        the statistic has none.

    Raises:
        ValueError: If the string does not name a statistic.
    """
    if not is_stat_name(name):
        raise ValueError(f'unknown stat "{name}"')
    return _LIMITS.get(name, _RESISTANCE_LIMITS)


def _check_limits(name: str, value: int) -> None:
    """Rejects a value outside the limits of its statistic.

    Args:
        name: Name of the statistic.
        value: Value to check.

    Raises:
        ValueError: If the value is below the minimum or above the maximum.
    """
    low, high = stat_limits(name)
    if value < low:
        raise ValueError(f"{name} must be at least {low}, got {value}")
    if high is not None and value > high:
        raise ValueError(f"{name} must be at most {high}, got {value}")


class _LimitedStats(Def):
    """Rejects the values of statistics that are outside their limits."""

    @field_validator(*BASE_STATS, check_fields=False)
    @classmethod
    def _within_limits(cls, value: int | None, info: ValidationInfo) -> int | None:
        if value is not None and info.field_name is not None:
            _check_limits(info.field_name, value)
        return value

    @field_validator("resistances", check_fields=False)
    @classmethod
    def _resistances_within_limits(
        cls, value: dict[str, int] | None
    ) -> dict[str, int] | None:
        for element, resistance in (value or {}).items():
            _check_limits(_RESISTANCE_PREFIX + element, resistance)
        return value


class Stats(_LimitedStats):
    """Base statistics of a unit, before any modifier.

    Attributes:
        max_hp: Hit points of the unit when unhurt.
        attack: Strength of its hits.
        defence: Protection against physical damage.
        speed: How fast its turns come. A unit with speed 0 never gets one.
        movement_range: Movement points per turn. Required on a grid, absent
            in a battle without one.
        jump: Largest difference in elevation it can cross in one step.
        dodge_chance: Percent chance of dodging a hit.
        crit_chance: Percent chance of its hits being critical.
        outgoing_damage: Percentage applied to the damage it deals.
        incoming_damage: Percentage applied to the damage it takes.
        resistances: Percentage of damage of each element it ignores, by
            element id; negative for a weakness. Elements left out count as 0.
    """

    max_hp: int
    attack: int
    defence: int
    speed: int
    movement_range: int | None = None
    jump: int = 2
    dodge_chance: int = 0
    crit_chance: int = 10
    outgoing_damage: int = 100
    incoming_damage: int = 100
    resistances: dict[Id, int] = Field(default_factory=dict)


class StatsPatch(_LimitedStats):
    """Statistics that replace those of a unit model, each one optional.

    A field left out, or null, keeps the value of the model. The fields are
    those of `Stats` and have the same limits.

    Attributes:
        max_hp: Hit points of the unit when unhurt.
        attack: Strength of its hits.
        defence: Protection against physical damage.
        speed: How fast its turns come.
        movement_range: Movement points per turn.
        jump: Largest difference in elevation it can cross in one step.
        dodge_chance: Percent chance of dodging a hit.
        crit_chance: Percent chance of its hits being critical.
        outgoing_damage: Percentage applied to the damage it deals.
        incoming_damage: Percentage applied to the damage it takes.
        resistances: Resistances by element id.
    """

    max_hp: int | None = None
    attack: int | None = None
    defence: int | None = None
    speed: int | None = None
    movement_range: int | None = None
    jump: int | None = None
    dodge_chance: int | None = None
    crit_chance: int | None = None
    outgoing_damage: int | None = None
    incoming_damage: int | None = None
    resistances: dict[Id, int] | None = None
