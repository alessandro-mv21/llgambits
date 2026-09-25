"""Skill definitions: immutable data describing who a skill targets and what it does.

A definition holds no battle state and no concrete effects; actions turn it into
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
    ALLY = "ally"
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
        range: Maximum Manhattan distance between user and target; 0 allows
            only the user's own cell.
        requires_alive: Whether knocked out units are excluded.

    Raises:
        ValueError: If range is negative.
    """

    side: TargetSide
    range: int
    requires_alive: bool = True

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.range < 0:
            raise ValueError(f"range must be >= 0, got {self.range}")


@dataclass(frozen=True, kw_only=True)
class EffectSpec(ABC):
    """Base class for the description of one effect of a skill.

    A spec holds only parameters, such as an amount; the units involved are
    known only when the skill is used, and the engine then builds the
    matching effects.
    """


@dataclass(frozen=True, kw_only=True)
class DamageSpec(EffectSpec):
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
    effects: tuple[EffectSpec, ...]

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")


BASIC_ATTACK_DAMAGE = 2
"""Base damage of the basic attack."""

BASIC_ATTACK = SkillDef(
    id="basic_attack",
    name="Attacco",
    targeting=UnitTargeting(side=TargetSide.ENEMY, range=1),
    effects=(DamageSpec(amount=BASIC_ATTACK_DAMAGE),),
)
"""The basic attack every unit has, outside any skill catalog.

Its range is a default: basic_attack_for sets it from the attacker's stats.
"""


def basic_attack_for(unit: BattleUnit) -> SkillDef:
    """Build the basic attack as a given unit performs it.

    Args:
        unit: The attacking unit.

    Returns:
        BASIC_ATTACK with its targeting range set to the unit's attack_range.
    """
    targeting = replace(BASIC_ATTACK.targeting, range=unit.stats.attack_range)
    return replace(BASIC_ATTACK, targeting=targeting)
