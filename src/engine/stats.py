"""Effective statistics: the base of a unit changed by its modifiers.

Effective statistics are never stored: they are computed every time they are
read, from the base statistics and the modifiers of the unit's passives and
statuses. A modifier whose condition does not hold at that moment does not
count, so a statistic can change in the middle of a chain of hits.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from math import prod
from typing import Literal

from src.engine.conditions import Context, amount, holds
from src.engine.defs.reactions import ModifierDef
from src.engine.defs.stats import BASE_STATS, stat_limits
from src.engine.events import HitSnapshot
from src.engine.numbers import note_overflow
from src.engine.state import BattleState, UnitState

_PERCENT = 100
"""A `mul` modifier multiplies by its value read as a percentage."""


def _base(unit: UnitState, name: str) -> int:
    """Gives the base value of a statistic: 0 if the unit has none.

    A unit has no `movement_range` in a battle without a grid, and no
    resistance to an element its statistics do not list.
    """
    if name in BASE_STATS:
        return getattr(unit.stats, name) or 0
    return unit.stats.resistances.get(name.removeprefix("resistance."), 0)


@dataclass(frozen=True)
class StatPart:
    """One modifier that counts toward a statistic.

    Attributes:
        source: Where the modifier comes from: `"passive:<id>"` or
            `"status:<id>"`.
        op: `add` or `mul`, as in the modifier.
        value: For `add`, the value of the modifier times the quantity it reads
            (`per`), or the value itself if it has none; 0 if the quantity is
            missing. For `mul`, the percentage.
        modifier: The modifier itself, so that it can be put into words
            (`describe_modifier`).
    """

    source: str
    op: Literal["add", "mul"]
    value: int
    modifier: ModifierDef


@dataclass(frozen=True)
class StatBreakdown:
    """The effective value of a statistic and what it is made of.

    Attributes:
        name: Name of the statistic.
        base: The base value, before any modifier.
        parts: The modifiers of this statistic whose condition holds, in the
            order they are applied: passives, then statuses.
        unlimited: The value before the limits of the statistic.
        value: The effective value, the one `stat` gives.
    """

    name: str
    base: int
    parts: list[StatPart]
    unlimited: int
    value: int


def _modifiers(
    state: BattleState, unit: UnitState
) -> Iterator[tuple[str, ModifierDef]]:
    """Lists the modifiers of a unit with their source: passives, then statuses.

    The source is `"passive:<id>"` or `"status:<id>"`. The statuses come in the
    order they were applied.
    """
    for passive in unit.passives:
        for modifier in state.catalog.passives[passive].modifiers:
            yield f"passive:{passive}", modifier
    for status in unit.statuses:
        for modifier in state.catalog.statuses[status.status].modifiers:
            yield f"status:{status.status}", modifier


def stat(
    state: BattleState,
    unit_id: str,
    name: str,
    *,
    other: str | None = None,
    hit: HitSnapshot | None = None,
) -> int:
    """Computes the effective value of a statistic of a unit.

    See `stat_breakdown` for the rules and what the value is made of.

    Args:
        state: The battle.
        unit_id: Id of the unit.
        name: Name of the statistic, as accepted by `stat_limits`.
        other: Id of the other unit the value is read against, if any.
        hit: The hit the value is read for, if any.

    Returns:
        The effective value.

    Raises:
        ValueError: If `name` is not a statistic.
    """
    return stat_breakdown(state, unit_id, name, other=other, hit=hit).value


def stat_breakdown(
    state: BattleState,
    unit_id: str,
    name: str,
    *,
    other: str | None = None,
    hit: HitSnapshot | None = None,
) -> StatBreakdown:
    """Computes the effective value of a statistic of a unit, and its parts.

    The modifiers that count are those of its passives and statuses whose
    condition, if any, holds for `Context(me=unit_id, other=other, hit=hit)`.
    The value is then:

    1. the base, plus the value of every `add` modifier, each one multiplied
       by the quantity it reads (`per`) if it has one, and by 0 if that
       quantity is missing;
    2. times the value of every `mul` modifier, all at once, then divided by
       100 once for each of them. The division rounds toward minus infinity
       (floor), as Python's `//` does, and the value can be negative here. A
       port in a language whose integer division truncates toward zero
       (GDScript, C#) must floor explicitly: base 10 with `add` -35 and `mul`
       150 gives -25 * 150 = -3750, and -3750 / 100 is -38, not -37;
    3. limited to the range of the statistic (`stat_limits`).

    Rounding once at the end keeps the result the same whatever the order of
    the modifiers: base 20, `add` 5, `mul` 150 and `mul` 80 give
    25 * 150 * 80 / 100^2 = 30, where rounding after each step would give 29.

    Three kinds of number are checked against 64 bits and, if one goes beyond,
    noted for the calculation `"<name> of <unit_id>"` (`"attack of a"`): each `add`
    value times its `per` quantity, the product of step 2 (the sum of step 1
    times the percentages) and its divisor (100 to the power of the number of
    `mul` modifiers). Nine `mul` modifiers give a divisor of 100^9, which
    fits; ten give 100^10, which does not. A base of 1000 with eight `mul` of
    150 gives a product of 1000 * 150^8, about 2.6e20, beyond 9.2e18. The
    value is the exact integer either way.

    A percentage of hit points in a condition reads the effective `max_hp`.
    Its modifiers have neither condition nor `per`, so computing it never
    evaluates a condition and a statistic never depends on itself.

    The parts are the modifiers that count, in the order they are applied, with
    the value each one contributes: they are what a player needs to see why a
    statistic is what it is. `unlimited` is the result of step 3 below
    without the limits, `value` with them.

    Args:
        state: The battle.
        unit_id: Id of the unit.
        name: Name of the statistic, as accepted by `stat_limits`.
        other: Id of the other unit the value is read against, if any.
        hit: The hit the value is read for, if any.

    Returns:
        The breakdown; its `value` is the effective value.

    Raises:
        ValueError: If `name` is not a statistic.
    """
    low, high = stat_limits(name)
    unit = state.units[unit_id]
    context = Context(me=unit_id, other=other, hit=hit)
    base = _base(unit, name)
    total = base
    where = f"{name} of {unit_id}"
    percentages: list[int] = []
    parts: list[StatPart] = []
    for source, modifier in _modifiers(state, unit):
        if modifier.stat != name:
            continue
        if modifier.if_ is not None and not holds(state, modifier.if_, context):
            continue
        if modifier.op == "mul":
            percentages.append(modifier.value)
            parts.append(StatPart(source, "mul", modifier.value, modifier))
        elif modifier.per is None:
            total += modifier.value
            parts.append(StatPart(source, "add", modifier.value, modifier))
        else:
            read = amount(state, modifier.per, context)
            term = modifier.value * (read.value if read is not None else 0)
            note_overflow(state, where, term)
            total += term
            parts.append(StatPart(source, "add", term, modifier))
    product = total * prod(percentages)
    divisor = _PERCENT ** len(percentages)
    note_overflow(state, where, product, divisor)
    unlimited = product // divisor
    value = max(unlimited, low)
    value = value if high is None else min(value, high)
    return StatBreakdown(name, base, parts, unlimited, value)
