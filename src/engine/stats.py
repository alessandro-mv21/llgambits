"""Effective statistics: the base of a unit changed by its modifiers.

Effective statistics are never stored: they are computed every time they are
read, from the base statistics and the modifiers of the unit's passives and
statuses. A modifier whose condition does not hold at that moment does not
count, so a statistic can change in the middle of a chain of hits.
"""

from collections.abc import Iterator
from math import prod

from src.engine.conditions import Context, amount, holds
from src.engine.defs.reactions import ModifierDef
from src.engine.defs.stats import BASE_STATS, stat_limits
from src.engine.events import HitSnapshot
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


def _modifiers(state: BattleState, unit: UnitState) -> Iterator[ModifierDef]:
    """Lists the modifiers of a unit: its passives, then its statuses.

    The statuses come in the order they were applied.
    """
    for passive in unit.passives:
        yield from state.catalog.passives[passive].modifiers
    for status in unit.statuses:
        yield from state.catalog.statuses[status.status].modifiers


def stat(
    state: BattleState,
    unit_id: str,
    name: str,
    *,
    other: str | None = None,
    hit: HitSnapshot | None = None,
) -> int:
    """Computes the effective value of a statistic of a unit.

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

    A percentage of hit points in a condition reads the effective `max_hp`.
    Its modifiers have neither condition nor `per`, so computing it never
    evaluates a condition and a statistic never depends on itself.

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
    low, high = stat_limits(name)
    unit = state.units[unit_id]
    context = Context(me=unit_id, other=other, hit=hit)
    total = _base(unit, name)
    percentages: list[int] = []
    for modifier in _modifiers(state, unit):
        if modifier.stat != name:
            continue
        if modifier.if_ is not None and not holds(state, modifier.if_, context):
            continue
        if modifier.op == "mul":
            percentages.append(modifier.value)
        elif modifier.per is None:
            total += modifier.value
        else:
            read = amount(state, modifier.per, context)
            total += modifier.value * (read.value if read is not None else 0)
    value = total * prod(percentages) // _PERCENT ** len(percentages)
    value = max(value, low)
    return value if high is None else min(value, high)
