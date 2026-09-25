from abc import ABC
from dataclasses import dataclass
from enum import StrEnum


class TargetSide(StrEnum):
    ENEMY = "enemy"
    ALLY = "ally"  # the actor included
    SELF = "self"
    ANY = "any"


@dataclass(frozen=True, kw_only=True)
class UnitTargeting:
    """Target a single unit within a Manhattan range."""

    side: TargetSide
    range: int
    requires_alive: bool = True

    def __post_init__(self) -> None:
        if self.range < 0:
            raise ValueError(f"range must be >= 0, got {self.range}")


@dataclass(frozen=True, kw_only=True)
class EffectSpec(ABC):
    """Data describing an effect of a skill; the engine turns it into effects."""


@dataclass(frozen=True, kw_only=True)
class DamageSpec(EffectSpec):
    amount: int

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"amount must be >= 0, got {self.amount}")


@dataclass(frozen=True, kw_only=True)
class SkillDef:
    id: str
    name: str
    targeting: UnitTargeting
    effects: tuple[EffectSpec, ...]  # applied in order

    def __post_init__(self) -> None:
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")
