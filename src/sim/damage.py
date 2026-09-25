"""Damage calculation: from a hit to the amount the target will lose.

The pipeline is pure: it reads the state and never changes it, so the same
function serves both DamageEffect and previews. Stages, in order:
base -> attacker modifiers -> defender modifiers -> mitigation.
"""

from dataclasses import dataclass

from src.sim.state import BattleState


@dataclass(frozen=True, kw_only=True)
class DamageHit:
    """One instance of damage about to be dealt."""

    source_id: str
    target_id: str
    base: int


@dataclass(frozen=True, kw_only=True)
class DamageStep:
    label: str
    total: int  # running total after this step


@dataclass(frozen=True, kw_only=True)
class DamageResult:
    steps: tuple[DamageStep, ...]  # first the base, then each modifier applied

    @property
    def final(self) -> int:
        return self.steps[-1].total


def compute_damage(state: BattleState, hit: DamageHit) -> DamageResult:
    steps = [DamageStep(label="base", total=hit.base)]
    # attacker modifiers, defender modifiers and mitigation will append here
    return DamageResult(steps=tuple(steps))
