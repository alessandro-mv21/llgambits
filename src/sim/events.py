"""Events: observable facts produced while effects are applied.

Events only report what happened, for interfaces and logs; the engine never
reads them back to change the state.
"""

from abc import ABC
from dataclasses import dataclass
from enum import StrEnum

from src.sim.board import BoardPosition
from src.sim.damage import DamageResult
from src.sim.elements import Element
from src.sim.unit import Team


@dataclass(frozen=True, kw_only=True)
class Event(ABC):
    """Base class of every event."""


@dataclass(frozen=True, kw_only=True)
class MovedEvent(Event):
    """A unit changed cell.

    Attributes:
        unit_id: ID of the unit that moved.
        origin: The cell the unit left.
        destination: The cell the unit now occupies.
    """

    unit_id: str
    origin: BoardPosition
    destination: BoardPosition


@dataclass(frozen=True, kw_only=True)
class DamagedEvent(Event):
    """A unit lost hit points to another unit.

    Attributes:
        source_id: ID of the unit that dealt the damage; None for damage from
            a zone without a source.
        target_id: ID of the unit that was hit.
        damage: HP actually lost; lower than result.final when the target had
            fewer HP left.
        remaining_hp: The target's HP after the hit.
        element: The kind of damage dealt.
        result: How the damage amount was computed.
    """

    source_id: str | None
    target_id: str
    damage: int
    remaining_hp: int
    element: Element
    result: DamageResult


@dataclass(frozen=True, kw_only=True)
class HealedEvent(Event):
    """A unit regained hit points from another unit or from itself.

    Attributes:
        source_id: ID of the unit that healed; None for a heal from a zone
            without a source.
        target_id: ID of the unit that was healed.
        amount_healed: HP actually restored; 0 when the target was already
            at full health.
        remaining_hp: The target's HP after the heal.
    """

    source_id: str | None
    target_id: str
    amount_healed: int
    remaining_hp: int


@dataclass(frozen=True, kw_only=True)
class HpLostEvent(Event):
    """A unit lost hit points to an effect that is not damage, such as a price.

    Nothing reduces it and it is not a hit, but it can knock the unit out.

    Attributes:
        source_id: ID of the unit whose skill or status caused it; None for
            a zone without a source.
        target_id: ID of the unit that lost the HP.
        hp_lost: HP actually removed; lower than requested when the unit had
            fewer HP left.
        remaining_hp: The unit's HP afterwards.
    """

    source_id: str | None
    target_id: str
    hp_lost: int
    remaining_hp: int


@dataclass(frozen=True, kw_only=True)
class KOEvent(Event):
    """A unit was knocked out and removed from the turn order.

    Attributes:
        unit_id: ID of the knocked out unit.
    """

    unit_id: str


@dataclass(frozen=True, kw_only=True)
class TurnEndedEvent(Event):
    """A unit ended its turn.

    Attributes:
        unit_id: ID of the unit whose turn ended.
    """

    unit_id: str


@dataclass(frozen=True, kw_only=True)
class BattleEndedEvent(Event):
    """The battle ended: at most one team is left undefeated.

    Attributes:
        winner: The team left undefeated, or None for a draw.
    """

    winner: Team | None


@dataclass(frozen=True, kw_only=True)
class HpCappedEvent(Event):
    """A unit lost HP because its effective max HP fell below its current HP.

    It is not damage: nothing reduces it and it never knocks a unit out.

    Attributes:
        unit_id: ID of the unit.
        hp_lost: HP removed.
        remaining_hp: The unit's HP afterwards, equal to its max HP.
    """

    unit_id: str
    hp_lost: int
    remaining_hp: int


@dataclass(frozen=True, kw_only=True)
class ReactionFiredEvent(Event):
    """A reaction of a unit's passive fired; its effects follow.

    Attributes:
        unit_id: ID of the unit carrying the passive.
        passive_id: ID of the passive definition.
    """

    unit_id: str
    passive_id: str


@dataclass(frozen=True, kw_only=True)
class StatusAppliedEvent(Event):
    """A unit received a status, replacing any previous one of the same kind.

    Attributes:
        source_id: ID of the unit that applied the status; None for a zone
            without a source.
        target_id: ID of the unit that received it.
        status_id: ID of the status definition.
    """

    source_id: str | None
    target_id: str
    status_id: str


class RemovalReason(StrEnum):
    """Why a status was removed from a unit."""

    EXPIRED = "expired"
    """Its turns ran out."""
    CONSUMED = "consumed"
    """The event in its consumed_by happened, or an effect removed it."""


@dataclass(frozen=True, kw_only=True)
class TurnStartedEvent(Event):
    """A unit's turn started, before its statuses act.

    Attributes:
        unit_id: ID of the unit whose turn started.
    """

    unit_id: str


@dataclass(frozen=True, kw_only=True)
class ZoneCreatedEvent(Event):
    """A zone was put on a cell, replacing the one there, if any.

    Attributes:
        cell: The cell of the zone.
        zone_id: ID of the zone definition.
        source_id: ID of the unit that created it; None for a zone without a
            source.
        replaced_id: ID of the definition of the zone that was on the cell
            and is gone, without acting; None if the cell had no zone.
    """

    cell: BoardPosition
    zone_id: str
    source_id: str | None
    replaced_id: str | None


@dataclass(frozen=True, kw_only=True)
class ZoneRemovedEvent(Event):
    """A zone ran out of turns and left its cell.

    Attributes:
        cell: The cell the zone was on.
        zone_id: ID of the zone definition.
    """

    cell: BoardPosition
    zone_id: str


@dataclass(frozen=True, kw_only=True)
class StatusRemovedEvent(Event):
    """A status was removed from a unit.

    A knockout clears statuses without this event.

    Attributes:
        unit_id: ID of the unit that carried the status.
        status_id: ID of the status definition.
        reason: Why it was removed.
    """

    unit_id: str
    status_id: str
    reason: RemovalReason


@dataclass(frozen=True, kw_only=True)
class APSpentEvent(Event):
    """A unit spent action points.

    Attributes:
        unit_id: ID of the unit that spent AP.
        amount: How many AP were spent.
        remaining_ap: The unit's AP after the spend.
    """

    unit_id: str
    amount: int
    remaining_ap: int


@dataclass(frozen=True, kw_only=True)
class APGainedEvent(Event):
    """A unit gained action points.

    Attributes:
        unit_id: ID of the unit that gained AP.
        amount: How many AP were gained; never more than max_ap allowed.
        remaining_ap: The unit's AP after the gain.
    """

    unit_id: str
    amount: int
    remaining_ap: int
