"""Conditions: when a rule of the engine applies, such as a conditional modifier.

A condition is a predicate on the units involved, seen from the unit that
carries it, the bearer. Some conditions only look at the bearer; others look
at a hit the bearer is part of, described by a HitContext: the other unit of
the hit and the skill dealing it. A condition that needs a hit is false when
there is none, as when the stats of a unit are shown outside any hit.

These conditions belong to the rules of the battle. They are evaluated by the
engine in the context it is given; they do not choose anything, unlike the
conditions of a controller, which search the state to pick a command.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from src.sim.modifiers import Stat

if TYPE_CHECKING:
    from src.sim.unit import BattleUnit


class Subject(StrEnum):
    """The unit a condition looks at."""

    BEARER = "bearer"
    """The unit carrying the condition, through a passive or a status."""
    OTHER = "other"
    """The other unit of the hit: its target when the bearer deals it, its
    source when the bearer receives it. Needs a hit."""


@dataclass(frozen=True, kw_only=True)
class HitContext:
    """The hit a condition is evaluated for, seen from the bearer.

    Attributes:
        other: The other unit of the hit: the target when the bearer deals
            the hit, the source when the bearer receives it; None for damage
            without a source, such as a zone placed by the scenario.
        skill_id: ID of the skill dealing the hit; None for indirect damage.
    """

    other: BattleUnit | None
    skill_id: str | None


@dataclass(frozen=True, kw_only=True)
class Condition(ABC):
    """Base class of the conditions: a predicate on the units of a battle."""

    @abstractmethod
    def holds(self, bearer: BattleUnit, hit: HitContext | None) -> bool:
        """Tell whether the condition holds.

        Args:
            bearer: The unit carrying the condition.
            hit: The hit being evaluated; None outside a hit.

        Returns:
            Whether it holds; False when it needs a hit, or a unit of the hit,
            that is missing.
        """


@dataclass(frozen=True, kw_only=True)
class HpBelow(Condition):
    """The subject's HP are below a share of its effective max HP.

    Attributes:
        subject: The unit looked at.
        percent: The share of max HP, between 1 and 100; the condition holds
            when current HP × 100 < percent × max HP.

    Raises:
        ValueError: If percent is not between 1 and 100.
    """

    subject: Subject
    percent: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 1 <= self.percent <= 100:
            raise ValueError(f"percent must be between 1 and 100, got {self.percent}")

    def holds(self, bearer: BattleUnit, hit: HitContext | None) -> bool:
        """See Condition.holds."""
        unit = _subject_unit(self.subject, bearer, hit)
        return unit is not None and (
            unit.current_hp * 100 < self.percent * unit.stat(Stat.MAX_HP)
        )


@dataclass(frozen=True, kw_only=True)
class HasStatus(Condition):
    """The subject has a status.

    Attributes:
        subject: The unit looked at.
        status_id: ID of the status definition.
    """

    subject: Subject
    status_id: str

    def holds(self, bearer: BattleUnit, hit: HitContext | None) -> bool:
        """See Condition.holds."""
        unit = _subject_unit(self.subject, bearer, hit)
        return unit is not None and self.status_id in unit.statuses


@dataclass(frozen=True, kw_only=True)
class SkillIs(Condition):
    """The hit comes from a skill. Needs a hit.

    Attributes:
        skill_id: ID of the skill.
    """

    skill_id: str

    def holds(self, bearer: BattleUnit, hit: HitContext | None) -> bool:
        """See Condition.holds."""
        return hit is not None and hit.skill_id == self.skill_id


def _subject_unit(
    subject: Subject, bearer: BattleUnit, hit: HitContext | None
) -> BattleUnit | None:
    """The unit a subject stands for, or None if the hit does not give one."""
    match subject:
        case Subject.BEARER:
            return bearer
        case Subject.OTHER:
            return None if hit is None else hit.other
