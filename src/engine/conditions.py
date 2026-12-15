"""Evaluation of conditions and the quantities they compare.

A condition is evaluated in a `Context`, which says who "I" (the bearer) and
"the other" are and which event and hit the question is about. Evaluation is
pure: it reads the state and changes nothing, and it draws no random numbers.

Data that is missing makes a simple condition false: an unknown "I" or "other",
a hit when there is none, a unit that has no cell. `not` turns that false into
true, so "the hit is not a reaction" holds outside a hit as well.

Quantities are compared without any division: a quantity is an `Amount`, a
numerator over a scale, and `value op threshold` is checked as
`amount.value op threshold * amount.scale`. A percentage of hit points is
exact, then: with 80 maximum hit points, 7 hit points are `Amount(700, 80)`,
and "below 10%" is `700 < 10 * 80`.
"""

import operator
from collections.abc import Callable
from dataclasses import dataclass
from typing import assert_never

from src.engine.defs.base import Op, Relation
from src.engine.defs.conditions import (
    AllCond,
    AnyCond,
    ChargesQ,
    ChargingQ,
    CompareCond,
    Condition,
    CountQ,
    ElevationDiffQ,
    HasStatusCond,
    HitCond,
    HitFilter,
    HpQ,
    NotCond,
    Quantity,
    RelationCond,
    ResourceQ,
    TurnsQ,
    UnitStateCond,
    VariableQ,
)
from src.engine.events import Event, HitSnapshot
from src.engine.numbers import note_overflow
from src.engine.state import BattleState, UnitState

_PERCENT = 100
"""A percentage of a quantity is read as the quantity times 100 over the maximum."""


def _where(unit_id: str) -> str:
    """Names the calculations of a condition on a unit, for `note_overflow`."""
    return f"condition of {unit_id}"


_COMPARISONS: dict[Op, Callable[[int, int], bool]] = {
    Op.LT: operator.lt,
    Op.LE: operator.le,
    Op.EQ: operator.eq,
    Op.GE: operator.ge,
    Op.GT: operator.gt,
}


@dataclass(frozen=True)
class Context:
    """What a condition is asked about.

    Attributes:
        me: Id of the unit whose point of view it is (the bearer of a modifier
            or reaction); None where there is no "I", as in objectives.
        other: Id of the other unit involved, if any.
        event: The event a reaction answers, whose cause and subject
            conditions can name.
        hit: The hit the question is about, if any. A caller that answers an
            event with a hit passes `event.hit` here.
    """

    me: str | None = None
    other: str | None = None
    event: Event | None = None
    hit: HitSnapshot | None = None


@dataclass(frozen=True)
class Amount:
    """A quantity as a fraction, so that no comparison needs a division.

    Attributes:
        value: Numerator. For a plain quantity it is the quantity itself; for
            a percentage it is the amount times 100.
        scale: Denominator, at least 1: 1 for a plain quantity, the maximum
            for a percentage. A resource with a maximum of 0 is always at
            100%, so it is `Amount(100, 1)`.
        unit: Id of the unit a percentage was read from; None for a plain
            quantity. It names the calculation in an overflow note.
    """

    value: int
    scale: int = 1
    unit: str | None = None

    def limit(self, threshold: int) -> int:
        """Gives the number the quantity is compared with.

        Args:
            threshold: Number on the right; for a percentage, the percentage.

        Returns:
            `threshold * scale`: 800 for 10% of 80.
        """
        return threshold * self.scale

    def compare(self, op: Op, threshold: int) -> bool:
        """Compares the quantity with a number.

        Args:
            op: The comparison.
            threshold: Number on the right; for a percentage, the percentage.

        Returns:
            `value op threshold * scale`. With 7 of 80 hit points as a
            percentage (`Amount(700, 80)`), `<` 10 holds (700 < 800) and `<` 9
            holds too (700 < 720), but `<` 8 does not (700 < 640 is false).
        """
        return _COMPARISONS[op](self.value, self.limit(threshold))


def other_of(me: str | None, event: Event) -> str | None:
    """Tells who the other unit of an event is, for one of its units.

    Args:
        me: Id of the unit whose point of view it is, if any.
        event: The event.

    Returns:
        The subject if I am the cause; the cause if I am the subject (the
        first rule wins if I am both); otherwise the subject, or the cause if
        there is no subject. None where the rule points at a missing unit.
        With no "I" the first two rules may match a missing cause or subject,
        and give what the last one would: the other one of the two.
    """
    if me == event.cause:
        return event.subject
    if me == event.subject:
        return event.cause
    return event.subject if event.subject is not None else event.cause


def event_context(me: str | None, event: Event) -> Context:
    """Builds the context of a question about an event.

    Every question about an event is asked through this function, so that the
    other unit, the event and its hit always agree.

    Args:
        me: Id of the unit whose point of view it is, if any.
        event: The event.

    Returns:
        The context with `me`, the other unit of the event for `me`
        (`other_of`), the event and the hit of the event.
    """
    return Context(me, other_of(me, event), event, event.hit)


def who(context: Context, of: str) -> str | None:
    """Resolves how a condition names a unit.

    Args:
        context: What the condition is asked about.
        of: `bearer`, `other`, `cause`, `subject` or the id of a unit.

    Returns:
        The id of the unit; None when the context has no such unit. The cause
        and the subject are those of the event of the context.
    """
    match of:
        case "bearer":
            return context.me
        case "other":
            return context.other
        case "cause":
            return context.event.cause if context.event else None
        case "subject":
            return context.event.subject if context.event else None
        case _:
            return of


def relation(state: BattleState, me: str, other: str) -> Relation:
    """Tells what a unit is to another one.

    Args:
        state: The battle.
        me: Id of the first unit.
        other: Id of the second unit.

    Returns:
        `SELF` for the same unit, `ALLY` for another one of the same team,
        `ENEMY` for one of the other team.
    """
    if me == other:
        return Relation.SELF
    if state.units[me].team is state.units[other].team:
        return Relation.ALLY
    return Relation.ENEMY


def _unit(state: BattleState, context: Context, of: str) -> UnitState | None:
    """Finds the unit a condition names; None if the context has none."""
    unit_id = who(context, of)
    return None if unit_id is None else state.units[unit_id]


def _effective_max_hp(state: BattleState, unit: UnitState) -> int:
    """Gives the effective `max_hp` of a unit, which no condition affects."""
    # `stats` imports this module to evaluate conditions: importing it at the
    # top would be circular.
    from src.engine.stats import stat

    return stat(state, unit.id, "max_hp")


def _count(state: BattleState, group: CountQ, me: str | None) -> Amount | None:
    """Counts the units of a group: by team, or by their relation to me."""
    if group.team is not None:
        members = [unit for unit in state.units.values() if unit.team is group.team]
    elif group.sides is not None and me is not None:
        members = [
            unit
            for unit in state.units.values()
            if relation(state, me, unit.id) in group.sides
        ]
    else:
        return None  # a count by sides needs an "I"
    return Amount(
        sum(
            unit.unit_state is group.state
            and (group.cells is None or unit.position in group.cells)
            for unit in members
        )
    )


def _elevation_diff(state: BattleState, context: Context) -> Amount | None:
    """Elevation of my cell minus the other unit's; 0 without a grid."""
    me = _unit(state, context, "bearer")
    other = _unit(state, context, "other")
    if me is None or other is None:
        return None
    if state.grid is None:
        return Amount(0)
    if me.position is None or other.position is None:
        return None
    return Amount(
        state.grid.height_at(me.position) - state.grid.height_at(other.position)
    )


def amount(state: BattleState, quantity: Quantity, context: Context) -> Amount | None:
    """Reads a quantity from the state.

    Args:
        state: The battle.
        quantity: What to read.
        context: Who "I" and "the other" are.

    Returns:
        The quantity; None if data is missing: the unit it is about is not in
        the context, a count by sides has no "I", or the elevation difference
        lacks one of the units or a cell. Not having a resource or a status
        is not missing data: both read 0. A percentage of hit points is of
        the effective `max_hp`, which no condition affects.
    """
    match quantity:
        case HpQ():
            unit = _unit(state, context, quantity.of)
            if unit is None:
                return None
            if not quantity.percent:
                return Amount(unit.hp)
            product = unit.hp * _PERCENT
            note_overflow(state, _where(unit.id), product)
            return Amount(product, _effective_max_hp(state, unit), unit.id)
        case ResourceQ():
            unit = _unit(state, context, quantity.of)
            if unit is None:
                return None
            held = unit.resources.get(quantity.resource)
            if held is None:
                return Amount(0)
            if not quantity.percent:
                return Amount(held.value)
            if held.max == 0:
                return Amount(100)
            product = held.value * _PERCENT
            note_overflow(state, _where(unit.id), product)
            return Amount(product, held.max, unit.id)
        case ChargesQ():
            unit = _unit(state, context, quantity.of)
            if unit is None:
                return None
            return Amount(
                next(
                    (
                        status.charges or 0
                        for status in unit.statuses
                        if status.status == quantity.status
                    ),
                    0,
                )
            )
        case ChargingQ():
            unit = _unit(state, context, quantity.of)
            if unit is None:
                return None
            return Amount(
                sum(entry.unit == unit.id for entry in state.timeline.charges)
            )
        case VariableQ():
            return Amount(state.variables[quantity.variable])
        case TurnsQ():
            if quantity.of is None:
                return Amount(state.battle_turns)
            unit = _unit(state, context, quantity.of)
            return None if unit is None else Amount(unit.turns)
        case CountQ():
            return _count(state, quantity, context.me)
        case ElevationDiffQ():
            return _elevation_diff(state, context)
        case _:
            assert_never(quantity)


def _hit_matches(wanted: HitFilter, hit: HitSnapshot | None) -> bool:
    """Tells whether a hit exists and matches every field of the filter."""
    return (
        hit is not None
        and (wanted.skill is None or hit.skill == wanted.skill)
        and (wanted.tag is None or wanted.tag in hit.tags)
        and (wanted.from_ is None or hit.direction in wanted.from_)
        and (wanted.critical is None or hit.critical == wanted.critical)
        and (wanted.element is None or hit.element == wanted.element)
    )


def holds(state: BattleState, condition: Condition, context: Context) -> bool:
    """Tells whether a condition holds.

    Args:
        state: The battle.
        condition: The condition.
        context: Who "I" and "the other" are, and what event and hit it is
            about.

    Returns:
        True if it holds. `all` holds if every condition does, so it always
        does when empty; `any` holds if one does, so never when empty; `not`
        inverts. A simple condition about something missing from the context
        (see the module docstring) does not hold.
    """
    match condition:
        case AllCond():
            return all(holds(state, item, context) for item in condition.all)
        case AnyCond():
            return any(holds(state, item, context) for item in condition.any)
        case NotCond():
            return not holds(state, condition.not_, context)
        case CompareCond():
            read = amount(state, condition.compare, context)
            if read is None:
                return False
            if read.unit is not None:
                where = _where(read.unit)
                note_overflow(state, where, read.limit(condition.value))
            return read.compare(condition.op, condition.value)
        case HasStatusCond():
            unit = _unit(state, context, condition.of)
            return unit is not None and any(
                status.status == condition.has_status for status in unit.statuses
            )
        case UnitStateCond():
            unit = _unit(state, context, condition.of)
            return unit is not None and unit.unit_state is condition.unit_state
        case RelationCond():
            if context.me is None or context.other is None:
                return False
            return relation(state, context.me, context.other) in condition.relation
        case HitCond():
            return _hit_matches(condition.hit, context.hit)
        case _:
            assert_never(condition)
