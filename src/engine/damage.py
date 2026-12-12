"""The computation of damage, as a list of steps.

Damage is worked out in steps, each one working on the result of the one
before. A step is a name and the value the damage has after it; the list of
steps goes into the `damage` event, so that anybody can see how a number came
to be.

Every division in this module is by 100 and has operands that are 0 or more
(see `_scaled`), so rounding down, as Python's `//` does, and truncating toward
zero, as GDScript and C# do, give the same result.
"""

from dataclasses import dataclass

from src.engine.defs.effects import DamageEffect
from src.engine.state import BattleState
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
        steps: Name and value after each step, in order. The names are `base`,
            `element` (only for an element other than physical), `multiplier`
            and `minimum` (only when it raised the damage).
        immune: Whether the target is immune: a factor of the computation was
            zero by the rules (resistance 100, `incoming_damage` 0), so the
            damage stays 0.
        element: Element of the damage.
    """

    amount: int
    steps: tuple[tuple[str, int], ...]
    immune: bool
    element: str


def _scaled(value: int, percent: int) -> int:
    """Takes a percentage of a value, rounding down.

    `value` is 0 or more, as the attack, the maximum hit points and the
    results of the steps are, and `percent` too: a power, a percentage of
    maximum hit points, 100 minus a resistance (0 to 200) or an
    `incoming_damage`. Rounding down is then the same as truncating:
    7 x 150 / 100 is 10 (10.5).

    Args:
        value: Value to scale, 0 or more.
        percent: Percentage, 0 or more.

    Returns:
        `value` times `percent` divided by 100, rounded down.
    """
    product = value * percent
    return product // _PERCENT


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
    steps: list[tuple[str, int]] = []
    if effect.power is not None:
        assert source is not None, "damage by power needs a source"
        attack = stat(state, source, "attack", other=target)
        amount = _scaled(attack, effect.power)
    else:
        assert effect.max_hp_percent is not None
        maximum = stat(state, target, "max_hp")
        amount = _scaled(maximum, effect.max_hp_percent)
    steps.append(("base", amount))
    immune = False
    if effect.element != PHYSICAL:
        name = f"resistance.{effect.element}"
        resistance = stat(state, target, name, other=source)
        amount = _scaled(amount, _PERCENT - resistance)
        steps.append(("element", amount))
        immune = resistance == _IMMUNE_RESISTANCE
    incoming = stat(state, target, "incoming_damage", other=source)
    amount = _scaled(amount, incoming)
    steps.append(("multiplier", amount))
    immune = immune or incoming == 0
    if amount == 0 and not immune:
        amount = _MINIMUM
        steps.append(("minimum", amount))
    return DamageResult(amount, tuple(steps), immune, effect.element)
