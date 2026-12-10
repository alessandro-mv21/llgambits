"""Passives: permanent traits of a unit, such as a Picto of Expedition 33.

A PassiveDef describes a passive as data. A scenario assigns passives to a
unit, which keeps them for the whole battle: unlike a status, a passive has
no duration, is never consumed or removed and is kept when the unit is
knocked out.

A passive changes its bearer in two ways: modifiers, active whenever their
condition holds, and reactions, effects applied when something happens to
the bearer.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.sim.conditions import Condition, Subject
from src.sim.modifiers import StatModifier
from src.sim.skills import CellEffectDef, EffectDef


class ReactionTrigger(StrEnum):
    """What makes a reaction fire."""

    BATTLE_START = "battle_start"
    """The battle starts, before the first turn; there is no hit."""
    HIT_DEALT = "hit_dealt"
    """The bearer deals a direct hit; the other unit is the target."""
    HIT_RECEIVED = "hit_received"
    """The bearer receives a direct hit; the other unit is the source."""


HIT_TRIGGERS = frozenset({ReactionTrigger.HIT_DEALT, ReactionTrigger.HIT_RECEIVED})
"""Triggers that come with a hit, and so with an other unit and a skill."""


@dataclass(frozen=True, kw_only=True)
class ReactionEffect:
    """One effect of a reaction and who receives it.

    Attributes:
        to: The unit receiving the effect: the bearer, or the other unit of
            the hit.
        effect: What the effect does. It is applied as indirect: damage it
            deals is not a hit, so it triggers no reaction.

    Raises:
        ValueError: If the effect acts on cells: a reaction has no area.
    """

    to: Subject
    effect: EffectDef

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        on_cells = isinstance(self.effect, CellEffectDef)
        if on_cells:
            raise ValueError("a reaction cannot have an effect on cells")


@dataclass(frozen=True, kw_only=True)
class Reaction:
    """Effects a passive applies when its trigger happens to the bearer.

    A reaction fires only while its bearer is alive, after the event that
    triggers it, and only if its condition holds. For a hit, the condition is
    evaluated as the hit lands, before the hit consumes any status, so a
    reaction to hitting a marked target sees the mark the hit removes.

    Attributes:
        trigger: What makes the reaction fire.
        condition: Whether it fires, seen from the bearer and the hit; None
            for always.
        effects: What it does, in order.
        once_per_turn: Whether it fires at most once in each turn, whoever's
            turn it is.

    Raises:
        ValueError: If effects is empty, or an effect goes to the other unit
            of a trigger without a hit.
    """

    trigger: ReactionTrigger
    condition: Condition | None = None
    effects: tuple[ReactionEffect, ...]
    once_per_turn: bool = False

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError("a reaction needs at least one effect")
        if self.trigger not in HIT_TRIGGERS and any(
            effect.to == Subject.OTHER for effect in self.effects
        ):
            raise ValueError(
                f"a reaction to {self.trigger} has no other unit to affect"
            )


@dataclass(frozen=True, kw_only=True)
class PassiveDef:
    """Definition of a passive.

    Attributes:
        id: Unique identifier, used to reference the passive from scenarios.
        name: Display name.
        description: Free text for whoever reads or edits the passive; the
            rules ignore it.
        modifiers: Stat modifiers of the unit; they combine with those of the
            unit's statuses.
        reactions: Effects applied when something happens to the unit, in
            order.
    """

    id: str
    name: str
    description: str = ""
    modifiers: tuple[StatModifier, ...] = ()
    reactions: tuple[Reaction, ...] = ()

    @property
    def effect_defs(self) -> tuple[EffectDef, ...]:
        """Every effect of the reactions, in order."""
        return tuple(
            effect.effect for reaction in self.reactions for effect in reaction.effects
        )
