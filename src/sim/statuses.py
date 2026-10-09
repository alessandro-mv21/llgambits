"""Statuses: temporary conditions a unit carries, such as poison or a guard.

A StatusDef describes a kind of status as data: the stat modifiers it grants,
the effects it applies at the start of each of its bearer's turns, and the
event that consumes it. A Status is one instance of it on a unit; its duration
is chosen by whoever applies it, not by the definition.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.sim.modifiers import StatModifier
from src.sim.skills import EffectDef, check_turns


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
    effects is a plain tag that other rules can check. A status ends when its
    turns run out, when consumed_by happens, when it is removed or when its
    bearer is knocked out, whichever comes first.

    Attributes:
        id: Unique identifier, used to reference the status from skills.
        name: Display name.
        description: Free text for whoever reads or edits the status; the
            rules ignore it.
        modifiers: Stat modifiers active while the status lasts.
        periodic: Effects applied to the bearer at the start of each of its
            turns, in order.
        consumed_by: An event that ends the status right after it happens;
            the status still applies to that event. None if no event ends it.
    """

    id: str
    name: str
    description: str = ""
    modifiers: tuple[StatModifier, ...] = ()
    periodic: tuple[EffectDef, ...] = ()
    consumed_by: Trigger | None = None

    def new_status(self, source_id: str | None, turns: int | None) -> Status:
        """Create a fresh instance of this status.

        Args:
            source_id: ID of the unit that applied it; None when a zone
                without a source applied it.
            turns: How many starts of the bearer's turns it lasts; None for
                no limit.

        Returns:
            A status with all its turns remaining.

        Raises:
            ValueError: If turns is less than 1.
        """
        check_turns(turns)
        return Status(definition=self, source_id=source_id, remaining_turns=turns)


@dataclass(frozen=True, kw_only=True)
class Status:
    """One status on a unit.

    Immutable: a change, such as one turn less, replaces the instance.

    Attributes:
        definition: What the status does.
        source_id: ID of the unit that applied it; None when a zone without
            a source applied it.
        remaining_turns: Starts of the bearer's turns left before it ends;
            None if it has no turn limit.
    """

    definition: StatusDef
    source_id: str | None
    remaining_turns: int | None


def longer_turns(first: int | None, second: int | None) -> int | None:
    """Pick the longer of two durations in turns.

    Args:
        first: A duration; None for no limit.
        second: Another duration; None for no limit.

    Returns:
        The longer duration; None, the longest, if either is None.
    """
    if first is None or second is None:
        return None
    return max(first, second)
