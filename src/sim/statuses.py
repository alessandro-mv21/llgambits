"""Statuses: temporary conditions a unit carries, such as poison or a guard.

A StatusDef describes a kind of status as data: the stat modifiers it grants,
the effects it applies at the start of each of its bearer's turns, and when it
ends. A Status is one instance of it on a unit.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.sim.modifiers import StatModifier
from src.sim.skills import EffectDef


class Trigger(StrEnum):
    """An event that can consume a status."""

    HIT_RECEIVED = "hit_received"
    """The bearer receives a direct hit, whatever the damage."""
    HIT_DEALT = "hit_dealt"
    """The bearer deals a direct hit, whatever the damage."""


@dataclass(frozen=True, kw_only=True)
class StatusDef:
    """Definition of a kind of status.

    Every part is optional: a status with no modifiers and no periodic
    effects is a plain tag that other rules can check. The two ways of ending
    combine; a status with neither lasts until it is removed or its bearer is
    knocked out.

    Attributes:
        id: Unique identifier, used to reference the status from skills.
        name: Display name.
        description: Free text for whoever reads or edits the status; the
            rules ignore it.
        modifiers: Stat modifiers active while the status lasts.
        periodic: Effects applied to the bearer at the start of each of its
            turns, in order.
        turns: How many starts of the bearer's turns the status lasts; None
            for no limit. With 1 it ends at the start of the bearer's next turn.
        consumed_by: An event that ends the status right after it happens;
            the status still applies to that event. None if no event ends it.

    Raises:
        ValueError: If turns is less than 1.
    """

    id: str
    name: str
    description: str = ""
    modifiers: tuple[StatModifier, ...] = ()
    periodic: tuple[EffectDef, ...] = ()
    turns: int | None = None
    consumed_by: Trigger | None = None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.turns is not None and self.turns < 1:
            raise ValueError(f"turns must be >= 1 or None, got {self.turns}")

    def new_status(self, source_id: str | None) -> Status:
        """Create a fresh instance of this status.

        Args:
            source_id: ID of the unit that applied it; None when a zone
                without a source applied it.

        Returns:
            A status with all its turns remaining.
        """
        return Status(definition=self, source_id=source_id, remaining_turns=self.turns)


@dataclass(frozen=True, kw_only=True)
class Status:
    """One status on a unit.

    Immutable: a change, such as one turn less, replaces the instance.

    Attributes:
        definition: What the status does.
        source_id: ID of the unit that applied it; None when a zone without
            a source applied it.
        remaining_turns: Starts of the bearer's turns left before it ends;
            None if the definition has no turn limit.
    """

    definition: StatusDef
    source_id: str | None
    remaining_turns: int | None
