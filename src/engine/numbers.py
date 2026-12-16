"""Limits of the integers the rules are computed with.

The engine computes with Python integers, which have no upper bound. A game
engine working with signed 64-bit integers wraps around silently instead, so
any value beyond that range marks a computation where the two would disagree.
The engine never changes a result because of it: it reports the computation
and goes on with the exact value.

What is checked: every product and every divisor (a power of 100) that can
take a value of the content beyond the range, and nothing else. Sums and
differences are not checked. A checked product that reads a sum beyond the range
is worked out on the exact sum, so it is reported in its turn; a sum that is
only compared, clamped or divided is not reported, although a 64-bit engine
would give another result there. The checked calculations, with the name each
one is noted under:

- `"<stat> of <unit>"`: in `stat`, the value of an `add` modifier times its
  `per` quantity, the sum times the percentages of the `mul` modifiers, and
  the divisor 100^n of those percentages (`"attack of a"`).
- `"damage to <unit>"`: every product of a damage (`hit_damage` and
  `indirect_damage`), including the numerator and the denominator after each
  reduction.
- `"hit points of <unit>"`: a percentage of the maximum hit points in a heal
  or a loss of hit points.
- `"turn of <unit>"`: the percentage of the threshold in `delay_turn` and
  `advance_turn`, for the unit whose readiness it changes.
- `"condition of <unit>"`: the hit points or resource of a unit times 100 and
  the threshold times the maximum, when a condition compares a percentage;
  the unit is the one the quantity is read from.

Deliberately not checked:

- sums: a resource gain (`resources.py`), `add_variable` (`direction.py`), the
  per-turn recovery of resources (`turn.py`) and a plain `add` modifier in
  `stat`;
- the timeline: `speed * delta` in `timeline.py` and `turn.py` advances the
  readiness by a number of time units that is the least to bring one entry to
  the threshold, so each product is less than the missing readiness plus the
  speed of that entry (a sum), and `wait` only adds and divides;
- the grid (`space.py`): coordinates and steps of a board that is a few cells
  wide.

A calculation is reported when it is made inside the battle: while an effect
is applied and its events answered, when a command is validated by `execute`,
when `consequences` checks the objectives, and at the setup of the battle.
Questions a caller asks on its own (`legal_commands`, `aims_for`,
`recipients_for`, `skill_problem`, `turn_order`, `validate`) are not reported
once the battle has started: what they note is dropped before the next report.
Those asked between `Battle.create` and `Battle.start` are the exception, since
`start` reports everything noted so far, the setup included.

A computation reports itself with `note_overflow`, naming itself in `where`.
The battle collects the names and writes one `numeric_overflow` event for each
different name at the places above, so a name stands for a calculation of one
unit, not for one multiplication of it: the same name noted twice is reported
once.
"""

from src.engine.state import BattleState

I64_MAX = 2**63 - 1
"""Largest value of a signed 64-bit integer."""

_PERCENT = 100


def exceeds_i64(*values: int) -> bool:
    """Tells whether any value is too large for a signed 64-bit integer.

    The test is on the absolute value, so -2**63 counts as too large although a
    signed 64-bit integer holds it: the range checked is symmetric, from
    -`I64_MAX` to `I64_MAX`.

    Args:
        *values: Integers to check, typically the intermediate results of one
            computation.

    Returns:
        True if the absolute value of at least one of them is greater than
        `I64_MAX`. False otherwise, including when no value is given.
    """
    return any(abs(value) > I64_MAX for value in values)


def note_overflow(state: BattleState, where: str, *values: int) -> None:
    """Notes that a calculation went beyond 64 bits, if one of its values did.

    Args:
        state: The battle; the name goes at the end of `state.overflows`.
        where: Name of the calculation. It is written as it is in the
            `numeric_overflow` event, so it says what was being computed and
            for whom.
        *values: The results of the multiplications and the divisor of the
            calculation, one for each step that could grow beyond the range.
    """
    if exceeds_i64(*values):
        state.overflows.append(where)


def percent_of(state: BattleState, where: str, value: int, percent: int) -> int:
    """Takes a percentage of a value, rounding down.

    `value` and `percent` are both 0 or more (an attack, a maximum of hit
    points, the result of a step; a power, a percentage of the maximum, 100
    minus a resistance of 0 to 200), so rounding down and truncating toward
    zero, as GDScript and C# do, give the same result: 7 x 150 / 100 is 10
    (10.5). The product is checked with `note_overflow`.

    Args:
        state: The battle.
        where: Name of the calculation, for `note_overflow`.
        value: Value to scale, 0 or more.
        percent: Percentage, 0 or more.

    Returns:
        `value` times `percent` divided by 100, rounded down.
    """
    product = value * percent
    note_overflow(state, where, product)
    return product // _PERCENT
