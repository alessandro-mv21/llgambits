"""Skill definitions: immutable data describing where a skill is aimed and what it does.

A definition holds no battle state and no concrete effects; commands turn it into
effects each time a unit uses it.
"""

from abc import ABC
from dataclasses import dataclass
from enum import Flag, auto


class TargetSide(Flag):
    """How a unit relates to the unit using a skill; members combine with |.

    For example ALLY | SELF selects the user's whole team, and
    SELF | ALLY | ENEMY every unit.
    """

    SELF = auto()
    """The unit using the skill."""
    ALLY = auto()
    """Units of the same team, the user excluded."""
    ENEMY = auto()
    """Units of the other team."""


@dataclass(frozen=True, kw_only=True)
class TargetingRule:
    """Rule deciding which cells a skill can be aimed at and whom it affects.

    A skill is always aimed at a cell within max_distance of its user; the
    units on that cell that match side are the ones the skill affects. A
    cell is a valid aim only if the skill affects someone there.

    Attributes:
        side: Which units are affected, relative to the user.
        max_distance: Maximum Manhattan distance between the user and the
            aimed cell; 0 allows only the user's own cell.
        requires_alive: Whether knocked out units are left out.

    Raises:
        ValueError: If side is empty or max_distance is negative.
    """

    side: TargetSide
    max_distance: int
    requires_alive: bool = True

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.side:
            raise ValueError("side must include at least one relation")
        if self.max_distance < 0:
            raise ValueError(f"max_distance must be >= 0, got {self.max_distance}")


@dataclass(frozen=True, kw_only=True)
class EffectDef(ABC):
    """Base class for the description of one effect of a skill.

    A definition holds only parameters, such as an amount; the units involved are
    known only when the skill is used, and the engine then builds the
    matching effects.
    """


@dataclass(frozen=True, kw_only=True)
class DamageDef(EffectDef):
    """Deal damage to the chosen target.

    Attributes:
        power: Percentage of the user's effective ATTACK dealt as base damage:
            100 deals ATTACK, 250 deals two and a half times it.

    Raises:
        ValueError: If power is negative.
    """

    power: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.power < 0:
            raise ValueError(f"power must be >= 0, got {self.power}")


@dataclass(frozen=True, kw_only=True)
class MaxHpDamageDef(EffectDef):
    """Deal damage to the chosen target as a share of its maximum HP.

    Attributes:
        max_hp_percent: Percentage of the target's max_hp dealt as base
            damage, rounded down.

    Raises:
        ValueError: If max_hp_percent is not between 0 and 100.
    """

    max_hp_percent: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.max_hp_percent < 0 or self.max_hp_percent > 100:
            raise ValueError(
                f"max_hp_percent must be between 0 and 100, got {self.max_hp_percent}"
            )


@dataclass(frozen=True, kw_only=True)
class HealDef(EffectDef):
    """Restore hit points to the chosen target, as a share of its maximum HP.

    Attributes:
        max_hp_percent: Percentage of the target's max_hp restored, rounded
            down; the target never exceeds its max_hp.

    Raises:
        ValueError: If max_hp_percent is not between 0 and 100.
    """

    max_hp_percent: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 <= self.max_hp_percent <= 100:
            raise ValueError(
                f"max_hp_percent must be in [0, 100], got {self.max_hp_percent}"
            )


@dataclass(frozen=True, kw_only=True)
class ApplyStatusDef(EffectDef):
    """Put a status on the chosen target, replacing one of the same kind.

    Attributes:
        status_id: ID of a status in the battle's status catalog.
    """

    status_id: str


@dataclass(frozen=True, kw_only=True)
class SkillDef:
    """Definition of a skill.

    Using a skill spends the user's action for the turn.

    Attributes:
        id: Unique identifier, used to reference the skill from units.
        name: Display name.
        targeting: Rule selecting the cells the skill can be aimed at and the
            units it affects.
        effects: Effects applied in order on each use.

    Raises:
        ValueError: If effects is empty.
    """

    id: str
    name: str
    targeting: TargetingRule
    effects: tuple[EffectDef, ...]

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")
