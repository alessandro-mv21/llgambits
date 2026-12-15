"""The computation of damage, as a list of steps.

Damage is worked out in steps, each one working on the result of the one
before. A step is a name and the value the damage has after it; the list of
steps goes into the `damage` event, so that anybody can see how a number came
to be. There are two computations: `hit_damage` for the damage of a hit and
`indirect_damage` for damage that is not a hit (a status ticking, a zone, a
reaction), which has no defence, roll or critical.

Every division in this module has operands that are 0 or more, so rounding
down, as Python's `//` does, and truncating toward zero, as GDScript and C#
do, give the same result. The divisors are 100, 10000 and `100 ** n`, all
positive; the dividends are products of values that cannot be negative (the
defence step is floored at 0 before anything is multiplied, and a resistance
of at most 100 leaves 100 minus it at 0 or more).

Every multiplication is checked against 64 bits (`note_overflow`), and one that
goes beyond is noted for the calculation `"damage to <target>"`, whichever the
step: an attack of 8e16 at power 150 gives a product of 1.2e19, beyond 9.2e18,
and the damage is the exact one all the same. A reduction of p percent
multiplies the numerator by 100 - p and the denominator by 100, and both are
checked after each reduction: the denominator passes 9.2e18 with ten reductions
(100^10), the numerator earlier with a large amount.
"""

from dataclasses import dataclass

from src.engine.constants import CRIT_MULTIPLIER
from src.engine.defs.effects import DamageEffect
from src.engine.events import HitSnapshot
from src.engine.numbers import note_overflow, percent_of
from src.engine.state import BattleState, Hit
from src.engine.stats import stat

PHYSICAL = "physical"
"""The element that defence reduces; any other one is reduced by resistance."""

_PERCENT = 100
_IMMUNE_RESISTANCE = 100
"""Resistance that makes a unit immune to an element."""
_MINIMUM = 1
"""Damage that is dealt when the computation leaves nothing and nothing is immune."""


@dataclass(frozen=True)
class DamageResult:
    """What a damage computation came to.

    Attributes:
        amount: The damage, which can be more than the hit points left.
        steps: Name and value after each step, in order. The names are `base`;
            `defence` (a hit with the physical element) or `element` (any
            other); `roll` (a hit); `multiplier`; `crit` (a critical hit);
            `reduction` (a hit that reactions reduced); and `minimum` (only
            when it raised the damage).
        immune: Whether the target is immune: a factor of the computation was
            zero by the rules (resistance 100, `incoming_damage` or
            `outgoing_damage` 0, a reduction of 100%), so the damage stays 0.
        element: Element of the damage.
    """

    amount: int
    steps: tuple[tuple[str, int], ...]
    immune: bool
    element: str


def _where(target: str) -> str:
    """Names the damage calculation of a unit, for `note_overflow`."""
    return f"damage to {target}"


def _base_amount(
    state: BattleState,
    effect: DamageEffect,
    target: str,
    source: str | None,
    hit: HitSnapshot | None,
) -> int:
    """Computes the `base` step: the attack of the source or the maximum of the target.

    Args:
        state: The battle.
        effect: The damage; `power` needs a source.
        target: Id of the unit that takes it.
        source: Id of the unit it comes from, if any.
        hit: The hit the damage belongs to, if any, which the attack is read in.

    Returns:
        The effective attack of the source times the power, or the effective
        maximum hit points of the target times the percentage, rounded down.
        The maximum hit points have no condition, so the other unit and the
        hit never matter for them.
    """
    if effect.power is not None:
        assert source is not None, "damage by power needs a source"
        attack = stat(state, source, "attack", other=target, hit=hit)
        return percent_of(state, _where(target), attack, effect.power)
    assert effect.max_hp_percent is not None
    max_hp = stat(state, target, "max_hp")
    return percent_of(state, _where(target), max_hp, effect.max_hp_percent)


def _resisted(
    state: BattleState,
    amount: int,
    element: str,
    target: str,
    source: str | None,
    hit: HitSnapshot | None,
) -> tuple[int, bool]:
    """Computes the `element` step: the damage times 100 minus the resistance.

    Args:
        state: The battle.
        amount: Damage before the step.
        element: An element other than physical.
        target: Id of the unit that takes the damage; its resistance is read.
        source: Id of the unit it comes from, if any.
        hit: The hit the damage belongs to, if any.

    Returns:
        The damage after the step, and whether the target is immune to the
        element (resistance 100).
    """
    resistance = stat(state, target, f"resistance.{element}", other=source, hit=hit)
    scaled = percent_of(state, _where(target), amount, _PERCENT - resistance)
    return scaled, resistance == _IMMUNE_RESISTANCE


def indirect_damage(
    state: BattleState, effect: DamageEffect, target: str, source: str | None
) -> DamageResult:
    """Computes damage that does not come from a hit: no defence, no roll.

    The steps, in order:

    1. `base`: the effective attack of the source times the power, or the
       effective maximum hit points of the target times the percentage.
       10 attack and power 50 give 5; 60 maximum hit points and 7% give 4
       (4.2 rounded down).
    2. `element`, only if the element is not physical: times 100 minus the
       resistance of the target to it, as a percentage. A resistance of 50
       halves it, one of -50 makes it 150%, one of 100 takes it to 0:
       5 at resistance 33 gives 3 (3.35), 5 at -33 gives 6 (6.65).
    3. `multiplier`: times the `incoming_damage` of the target, as a
       percentage. Neither defence nor the `outgoing_damage` of the source
       count.
    4. `minimum`: if nothing is left and the target is not immune, 1. The
       target is immune if its resistance to the element is 100 or its
       `incoming_damage` is 0.

    Statistics of the source are read with the target as the other unit, and
    those of the target with the source as the other unit.

    Args:
        state: The battle.
        effect: The damage to do; `power` needs a source.
        target: Id of the unit that takes it.
        source: Id of the unit it comes from, if any.

    Returns:
        The damage and its steps. The hit points of the target are not touched.
    """
    amount = _base_amount(state, effect, target, source, None)
    steps = [("base", amount)]
    immune = False
    if effect.element != PHYSICAL:
        amount, immune = _resisted(state, amount, effect.element, target, source, None)
        steps.append(("element", amount))
    incoming = stat(state, target, "incoming_damage", other=source)
    amount = percent_of(state, _where(target), amount, incoming)
    steps.append(("multiplier", amount))
    immune = immune or incoming == 0
    if amount == 0 and not immune:
        amount = _MINIMUM
        steps.append(("minimum", amount))
    return DamageResult(amount, tuple(steps), immune, effect.element)


def hit_damage(state: BattleState, hit: Hit) -> DamageResult:
    """Computes the damage of a hit, as the reactions to its announcement left it.

    Each step works on the value of the one before and rounds down. The steps,
    in order, with a hit of power 100 from a source with 30 attack, on a target
    with defence 5, that rolled 100 and was reduced by one reaction by 30%:

    1. `base`: the effective attack of the source times the power, or the
       effective maximum hit points of the target times the percentage:
       30 x 100% = 30.
    2. `defence`, for the physical element: minus the effective defence of the
       target, never below 0: 30 - 5 = 25. A defence of 500 gives 0, not -470.
       For any other element it is `element` instead: times 100 minus the
       resistance of the target to it, as in `indirect_damage` (defence does
       not count then).
    3. `roll`: times the roll of the hit, a percentage from 95 to 105:
       25 x 100% = 25.
    4. `multiplier`: times the `outgoing_damage` of the source and the
       `incoming_damage` of the target, both percentages, rounded once:
       25 x 150 x 120 / 10000 = 45 (45.0); 25 x 130 x 100 / 10000 = 32
       (32.5).
    5. `crit`, only if the hit is critical: times 250%. 25 gives 62 (62.5).
    6. `reduction`, only if reactions reduced the hit: times, for each
       reduction of p percent, 100 - p percent, with one rounding for all of
       them. 25 reduced by 30% gives 17 (17.5); reduced by 30% and 20% it gives
       25 x 70 x 80 / 10000 = 14 (not 25 x 70% = 17, then 17 x 80% = 13: the
       rounding comes last).
    7. `minimum`: if nothing is left and the target is not immune, 1. The
       target is immune if one of the factors is zero: its resistance to the
       element is 100, the `outgoing_damage` of the source or its own
       `incoming_damage` is 0, or a reduction is 100%. Defence is not a
       factor: a defence of 500 still leaves the 1.

    Statistics of the source are read with the target as the other unit, and
    those of the target with the source as the other unit, all in the context
    of the hit (a modifier can ask where the hit comes from, or whether it is
    critical).

    Args:
        state: The battle.
        hit: The hit in progress, with its rolls, whether it is critical and
            the reductions so far.

    Returns:
        The damage and its steps. The hit points of the target are not touched.
    """
    snapshot = hit.snapshot()
    source, target, effect = hit.source, hit.target, hit.effect
    where = _where(target)
    amount = _base_amount(state, effect, target, source, snapshot)
    steps = [("base", amount)]
    immune = False
    if effect.element == PHYSICAL:
        defence = stat(state, target, "defence", other=source, hit=snapshot)
        amount = max(amount - defence, 0)
        steps.append(("defence", amount))
    else:
        amount, immune = _resisted(
            state, amount, effect.element, target, source, snapshot
        )
        steps.append(("element", amount))
    amount = percent_of(state, where, amount, hit.roll)
    steps.append(("roll", amount))
    outgoing = stat(state, source, "outgoing_damage", other=target, hit=snapshot)
    incoming = stat(state, target, "incoming_damage", other=source, hit=snapshot)
    product = amount * outgoing
    note_overflow(state, where, product)
    product = product * incoming
    note_overflow(state, where, product)
    amount = product // _PERCENT**2
    steps.append(("multiplier", amount))
    immune = immune or outgoing == 0 or incoming == 0
    if hit.critical:
        amount = percent_of(state, where, amount, CRIT_MULTIPLIER)
        steps.append(("crit", amount))
    if hit.reductions:
        numerator = amount
        denominator = 1
        for percent in hit.reductions:
            numerator = numerator * (_PERCENT - percent)
            denominator = denominator * _PERCENT
            note_overflow(state, where, numerator, denominator)
        amount = numerator // denominator
        steps.append(("reduction", amount))
        immune = immune or _PERCENT in hit.reductions
    if amount == 0 and not immune:
        amount = _MINIMUM
        steps.append(("minimum", amount))
    return DamageResult(amount, tuple(steps), immune, effect.element)
