"""Damage calculation: from a hit to the amount of HP the target should lose.

The calculation only reads the state, so it serves both DamageEffect, which
applies the result, and any preview of the damage. The result records each
step of the calculation, starting from the base amount; the only step
currently computed is the base.
"""

from dataclasses import dataclass

from src.sim.state import BattleState


@dataclass(frozen=True, kw_only=True)
class DamageHit:
    """One instance of damage about to be dealt.

    Attributes:
        source_id: ID of the unit dealing the damage.
        target_id: ID of the unit receiving it.
        base: Damage before any modifier.
    """

    source_id: str
    target_id: str
    base: int


@dataclass(frozen=True, kw_only=True)
class DamageStep:
    """One step of a damage calculation.

    Attributes:
        label: What the step applied, such as "base".
        total: Damage after this step.
    """

    label: str
    total: int


@dataclass(frozen=True, kw_only=True)
class DamageResult:
    """The outcome of a damage calculation.

    Attributes:
        steps: Every step in order, starting from the base amount; never empty.
    """

    steps: tuple[DamageStep, ...]

    @property
    def final(self) -> int:
        """Damage after the last step, before clamping to the target's HP."""
        return self.steps[-1].total


def compute_damage(state: BattleState, hit: DamageHit) -> DamageResult:
    """Compute how much damage a hit deals, without modifying the state.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.

    Returns:
        The steps of the calculation; the final amount can exceed the
        target's remaining HP.
    """
    steps = [DamageStep(label="base", total=hit.base)]
    return DamageResult(steps=tuple(steps))
