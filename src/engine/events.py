r"""The events of a battle and their fingerprint.

Effects change the state of a battle and emit events; the interface, the log and
the reactions read them. Every event has a kind, a cause (who provoked it), a
subject (who it happens to), the data that triggers and conditions read, the
reaction it descends from and, for the damage of a hit, a snapshot of the hit.

A list of events has a fingerprint: the first 12 hexadecimal digits of the
SHA-256 of its canonical JSON. Two engines that follow the same rules produce the
same fingerprint for the same battle, which is how a port is checked against the
simulator.

The canonical JSON is the list of `Event.to_json()` written as follows:

- the keys of every object in alphabetical order (by code point);
- `,` and `:` as the only separators, with no whitespace anywhere;
- cells and tuples as lists, enums as their string value, all numbers as
  integers, `true`, `false` and `null` in lowercase;
- the whole text encoded in UTF-8 before hashing;
- strings between double quotes, where exactly these characters are escaped:
  `"` as `\"`, `\` as `\\`, backspace, form feed, line feed, carriage return and
  tab as `\b`, `\f`, `\n`, `\r` and `\t`, and every other character from U+0000
  to U+001F as `\u00xx` with `xx` two lowercase hexadecimal digits
  (`\u0001`, `\u000b`, `\u001f`).
  Every other character is written as it is: `/`, `'`, `<`, `>`, `&`, `+`,
  DEL (U+007F), U+2028, U+2029 and all the non-ASCII ones (`Città`, not
  `Citt\u00e0`). A port must not escape anything else: many serializers escape
  HTML-sensitive characters or quotes by default, which changes the hash of a
  line such as `Ramza's`.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum, StrEnum
from hashlib import sha256
from types import MappingProxyType
from typing import Any, Self

from src.engine.defs.base import Direction

FINGERPRINT_LENGTH = 12
"""Number of hexadecimal digits of a fingerprint."""


class EventKind(StrEnum):
    """What happened. The value is the name used in files, logs and fingerprints.

    Next to each kind, the cause, the subject and the keys of `Event.data`.
    Where a hit is written, the event carries `Event.hit`. "Unit" and "bearer"
    are unit ids; a cell is `(x, y)`; `null` is `None`. Kinds of the same line
    of the specification table share the same layout.
    """

    # Battle and turns.
    BATTLE_STARTED = "battle_started"
    # subject: unit. data: battle_turns, unit_turns, extra.
    TURN_STARTED = "turn_started"
    # subject: unit. data: status (the one that skips the turn).
    TURN_SKIPPED = "turn_skipped"
    # Announcement. subject: unit. data: cell (null without a grid).
    TURN_CLOSING = "turn_closing"
    # subject: unit.
    TURN_ENDED = "turn_ended"
    # data: result, reason, objectives (ids of the objectives that hold).
    BATTLE_ENDED = "battle_ended"

    # Skills and charges.
    # Announcement. cause: who uses it. data: skill, aim (cell or null), target
    # (unit or null), recipients (unit ids), from_reaction, from_charge.
    SKILL_USED = "skill_used"
    # cause: who casts. data: charge (number), skill, aim, target, wait
    # (readiness wait at creation).
    CHARGE_STARTED = "charge_started"
    # cause: who casts. data: charge, skill, reason (ko, exited, canceled).
    CHARGE_CANCELED = "charge_canceled"

    # Facing and movement.
    # subject: unit. data: before (or null), after, reason (step, skill,
    # end_turn, entered).
    UNIT_TURNED = "unit_turned"
    # subject: who moves. data: from, to.
    STEP = "step"

    # Hits. cause: the source. subject: the target. The hit is in `hit`.
    HIT_EVADED = "hit_evaded"
    # Announcement.
    HIT_INCOMING = "hit_incoming"
    HIT_ABSORBED = "hit_absorbed"
    # data: outcome (evaded, absorbed, landed, missed).
    HIT_CONCLUDED = "hit_concluded"

    # Hit points. subject: the unit. cause: the source, if any.
    # data: amount, element, hp (remaining), steps (pairs [name, value] of the
    # computation), immune. With `hit` if the damage comes from a hit.
    DAMAGE = "damage"
    # data: amount, hp.
    HEAL = "heal"
    # Loss without defences. data: amount, hp.
    HP_LOST = "hp_lost"
    # Maximum HP fell below the HP. cause: always null. data: amount, hp.
    HP_CAPPED = "hp_capped"
    # cause: the source of the damage that caused it, if any.
    KNOCKED_OUT = "knocked_out"
    # cause: the source of the effect, if any. data: amount (the hit points
    # given), hp (now).
    REVIVED = "revived"

    # Statuses. subject: the bearer.
    # cause: who applies it, if any. data: status, turns (null = permanent),
    # charges (null without charges). Also when it is applied again.
    STATUS_APPLIED = "status_applied"
    # data: status, reason (expired, consumed, replaced, removed, no_charges,
    # ko, exited).
    STATUS_REMOVED = "status_removed"
    # data: status, before, after.
    CHARGES_CHANGED = "charges_changed"

    # Zones. No subject.
    # cause: who creates it, if any. data: zone, cell, turns.
    ZONE_CREATED = "zone_created"
    # data: zone, cell, reason (expired, replaced).
    ZONE_REMOVED = "zone_removed"

    # Resources and readiness. subject: the unit. cause: who made it change, if
    # any.
    # data: resource, before, after, reason (cost, gain, loss, recovery, set).
    RESOURCE_CHANGED = "resource_changed"
    # data: before, after.
    READINESS_CHANGED = "readiness_changed"
    # No data.
    EXTRA_TURN = "extra_turn"

    # Script and objectives. No cause, no subject.
    # data: id (or null), lines (each {"speaker", "unit", "text"}).
    DIALOGUE = "dialogue"
    # data: variable, before, after.
    VARIABLE_CHANGED = "variable_changed"
    # data: objective, active.
    OBJECTIVE_CHANGED = "objective_changed"

    # Units entering and leaving. subject: the unit.
    # data: cell (or null).
    UNIT_ENTERED = "unit_entered"
    # cause: who makes it leave, if any. data: reason.
    UNIT_EXITED = "unit_exited"

    # Only in the log: no trigger listens to them. No cause, no subject.
    # data: instance, event (index in the log).
    REACTION_FIRED = "reaction_fired"
    # data: instance, event.
    REACTION_BLOCKED = "reaction_blocked"
    # data: effect (type), recipient, why (condition, chance, no_recipient,
    # out_of_reach, not_fighting, not_ko, occupied).
    EFFECT_SKIPPED = "effect_skipped"
    # data: where.
    NUMERIC_OVERFLOW = "numeric_overflow"
    # data: unit, why.
    ENTRY_FAILED = "entry_failed"


LOG_ONLY = frozenset(
    {
        EventKind.REACTION_FIRED,
        EventKind.REACTION_BLOCKED,
        EventKind.EFFECT_SKIPPED,
        EventKind.NUMERIC_OVERFLOW,
        EventKind.ENTRY_FAILED,
    }
)
"""Kinds that only tell the log what the engine did: no trigger listens to
them, not even "any event"."""


@dataclass(frozen=True)
class HitSnapshot:
    """What an event says about the hit it belongs to.

    Attributes:
        id: Number of the hit, unique in a battle.
        source: Id of the unit that makes the hit.
        target: Id of the unit that receives it.
        skill: Id of the skill that made it.
        tags: Labels of the hit; `("reaction",)` for a hit made by a reaction.
        direction: Where the hit comes from, relative to the target.
        critical: Whether the hit is a critical one.
        element: Element of the damage.
        crit_chance: The `crit_chance` of the source that the hit read to
            decide whether it is critical, read before the hit is known to be
            critical; `None` while it is being read.
        dodge_chance: The `dodge_chance` of the target that the hit read to
            decide whether it is dodged, read knowing whether the hit is
            critical; `None` until it has been read.
    """

    id: int
    source: str
    target: str
    skill: str
    tags: tuple[str, ...]
    direction: Direction
    critical: bool
    element: str
    crit_chance: int | None = None
    dodge_chance: int | None = None

    def to_json(self) -> dict[str, object]:
        """Returns the snapshot as plain JSON values.

        Returns:
            A dictionary with the keys `id`, `source`, `target`, `skill`,
            `tags` (a list), `direction` (its string value), `critical`,
            `element`, `crit_chance` and `dodge_chance`.
        """
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "skill": self.skill,
            "tags": list(self.tags),
            "direction": self.direction.value,
            "critical": self.critical,
            "element": self.element,
            "crit_chance": self.crit_chance,
            "dodge_chance": self.dodge_chance,
        }


@dataclass(frozen=True)
class Event:
    """A fact of the battle.

    Attributes:
        kind: What happened.
        cause: Id of the unit that provoked it, if any.
        subject: Id of the unit it happens to, if any.
        data: What triggers and conditions read; the keys depend on the kind
            (see `EventKind`). Values are integers, strings, booleans, `None`,
            enums, cells (tuples), and lists, tuples and mappings of those.
            The event keeps a read-only shallow copy of the mapping it is
            given, so changing that mapping later does not change the event;
            the values themselves are never modified by the engine.
        hit: The hit, for the events that belong to one.
        reaction: Index in the log of the `reaction_fired` report of the
            nearest reaction the event descends from, `None` if it descends
            from none. Set by the battle when the event is logged; see
            `Battle.drain`.

    Events compare by value but cannot be hashed, because of `data`. They are
    immutable by contract, so a deep copy of the state of a battle shares them
    instead of copying them (a read-only mapping cannot be deep-copied anyway).
    """

    kind: EventKind
    cause: str | None = None
    subject: str | None = None
    data: Mapping[str, object] = field(default_factory=dict)
    hit: HitSnapshot | None = None
    reaction: int | None = None

    def __post_init__(self) -> None:
        """Replaces `data` with a read-only copy of it."""
        object.__setattr__(self, "data", MappingProxyType(dict(self.data)))

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Self:
        """Returns the event itself, which is safe to share.

        Args:
            memo: Objects already copied, unused.

        Returns:
            This same object.
        """
        return self

    def to_json(self) -> dict[str, object]:
        """Returns the event as plain JSON values.

        Returns:
            A dictionary with the keys `kind` (its string value), `cause`,
            `subject`, `data`, `hit` (the snapshot as `HitSnapshot.to_json`,
            or `None`) and `reaction`. Inside `data` cells and other tuples
            become lists, enums their string value and mappings dictionaries.
        """
        return {
            "kind": self.kind.value,
            "cause": self.cause,
            "subject": self.subject,
            "data": _plain(self.data),
            "hit": None if self.hit is None else self.hit.to_json(),
            "reaction": self.reaction,
        }


def _plain(value: object) -> object:
    """Converts tuples to lists, enums to their value and mappings to dicts."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value


def canonical_json(value: object) -> str:
    """Writes a JSON value in the single form used for fingerprints.

    Keys of every object in alphabetical order, `,` and `:` as the only
    separators (no spaces), strings escaped as described in the module
    docstring, non-ASCII characters as they are.

    Args:
        value: Dictionaries, lists, strings, integers, booleans and `None`.

    Returns:
        The JSON text; encode it in UTF-8 to hash it.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint(events: Sequence[Event]) -> str:
    """Summarizes a list of events in a short, portable string.

    Args:
        events: The events, in order.

    Returns:
        The first 12 hexadecimal digits (lowercase) of the SHA-256 of the
        canonical JSON of the list of `Event.to_json()`, encoded in UTF-8. The
        fingerprint of no events is that of `[]`, `4f53cda18c2b`.
    """
    text = canonical_json([event.to_json() for event in events])
    return sha256(text.encode("utf-8")).hexdigest()[:FINGERPRINT_LENGTH]
