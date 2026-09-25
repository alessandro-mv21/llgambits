"""Skill definitions: immutable data describing who a skill targets and what it does.

A definition holds no battle state and no concrete effects; commands turn it into
effects each time a unit uses it.
"""

from abc import ABC
from dataclasses import dataclass, replace
from enum import StrEnum

from src.sim.unit import BattleUnit


class TargetSide(StrEnum):
    """Which units a skill may target, relative to the unit using it."""

    ENEMY = "enemy"
    """Units of another team."""
    ALLY_OR_SELF = "ally_or_self"
    """Units of the same team, the user included."""
    SELF = "self"
    """Only the unit using the skill."""
    ANY = "any"
    """Every unit."""


@dataclass(frozen=True, kw_only=True)
class UnitTargeting:
    """Targeting rule that selects a single unit within a Manhattan range.

    Attributes:
        side: Which units are eligible, relative to the user.
        max_distance: Maximum Manhattan distance between user and target; 0 allows
            only the user's own cell.
        requires_alive: Whether knocked out units are excluded.

    Raises:
        ValueError: If max_distance is negative.
    """

    side: TargetSide
    max_distance: int
    requires_alive: bool = True

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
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
        amount: Base damage, before modifiers.

    Raises:
        ValueError: If amount is negative.
    """

    amount: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.amount < 0:
            raise ValueError(f"amount must be >= 0, got {self.amount}")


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
class SkillDef:
    """Definition of a skill.

    Using a skill spends the user's action for the turn.

    Attributes:
        id: Unique identifier, used to reference the skill from units.
        name: Display name.
        targeting: Rule selecting the valid targets.
        effects: Effects applied in order on each use.

    Raises:
        ValueError: If effects is empty.
    """

    id: str
    name: str
    targeting: UnitTargeting
    effects: tuple[EffectDef, ...]

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")


BASIC_ATTACK_DAMAGE = 2
"""Base damage of the basic attack."""

BASIC_ATTACK = SkillDef(
    id="basic_attack",
    name="Attacco",
    targeting=UnitTargeting(side=TargetSide.ENEMY, max_distance=1),
    effects=(DamageDef(amount=BASIC_ATTACK_DAMAGE),),
)
"""The basic attack every unit has, outside any skill catalog.

Its max_distance is a default: basic_attack_for sets it from the attacker's stats.
"""


def basic_attack_for(unit: BattleUnit) -> SkillDef:
    """Build the basic attack as a given unit performs it.

    Args:
        unit: The attacking unit.

    Returns:
        BASIC_ATTACK with its targeting max_distance set to the unit's attack_range.
    """
    targeting = replace(BASIC_ATTACK.targeting, max_distance=unit.stats.attack_range)
    return replace(BASIC_ATTACK, targeting=targeting)
