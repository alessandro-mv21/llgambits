"""Damage calculation: from a hit to the amount of HP the target should lose.

The calculation only reads the state, so it serves both DamageEffect, which
applies the result, and any preview of the damage. The result records each
step of the calculation, rounded down, so every step can be shown and checked.
Direct and indirect damage have separate formulas; see compute_damage.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.sim.modifiers import Stat
from src.sim.skills import DamageDef, MaxHpDamageDef
from src.sim.state import BattleState

MIN_DAMAGE = 1
"""Least damage a hit deals, whatever the defence and the multipliers."""


class DamageKind(StrEnum):
    """Where damage comes from, which decides the formula used."""

    DIRECT = "direct"
    """A hit from a unit's skill; it can consume statuses."""
    INDIRECT = "indirect"
    """Damage with no hit behind it, such as a status at turn start or, in the
    future, the environment."""


class DamageStepName(StrEnum):
    """Label of each step of a damage calculation."""

    BASE = "base"
    """The damage from the definition: a share of ATTACK or of max HP."""
    DEFENCE = "defence"
    """The target's DEFENCE subtracted, never below 0."""
    # TODO: roll
    MULTIPLIER = "multiplier"
    """The global multiplier: the source's OUTGOING_DAMAGE and the target's
    INCOMING_DAMAGE percentages, applied together."""
    # TODO: crit
    MINIMUM = "minimum"
    """Raised to MIN_DAMAGE, only when the steps before end below it."""


@dataclass(frozen=True, kw_only=True)
class DamageHit:
    """One instance of damage about to be dealt.

    Attributes:
        source_id: ID of the unit dealing the damage; for indirect damage, the
            unit that caused it, such as the one that applied a poison.
        target_id: ID of the unit receiving it.
        kind: Whether it is a direct hit, which decides the formula.
        damage_definition: How the base damage is computed; read when the hit
            is resolved, so it uses the stats of that moment.
    """

    source_id: str
    target_id: str
    kind: DamageKind
    damage_definition: DamageDef | MaxHpDamageDef


@dataclass(frozen=True, kw_only=True)
class DamageStep:
    """One step of a damage calculation.

    Attributes:
        label: What the step applied.
        total: Damage after this step.
    """

    label: DamageStepName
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


def _base_damage(state: BattleState, hit: DamageHit) -> int:
    """Compute the base damage of a hit from its definition.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.

    Returns:
        The source's effective ATTACK times the definition's power, or the
        target's effective max HP times the definition's percentage, rounded
        down.
    """
    match hit.damage_definition:
        case DamageDef(power=power):
            return state.unit(hit.source_id).stat(Stat.ATTACK) * power // 100
        case MaxHpDamageDef(max_hp_percent=percent):
            return state.unit(hit.target_id).stat(Stat.MAX_HP) * percent // 100


def _direct_damage(state: BattleState, hit: DamageHit) -> list[DamageStep]:
    """Compute the steps of a direct hit.

    1. base: from the damage definition;
    2. defence: minus the target's DEFENCE, never below 0;
    3. multiplier: times the source's OUTGOING_DAMAGE and the target's
       INCOMING_DAMAGE percentages together, rounded down once.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.

    Returns:
        The steps, before the minimum is applied.
    """
    source = state.unit(hit.source_id)
    target = state.unit(hit.target_id)
    steps: list[DamageStep] = []

    base = _base_damage(state, hit)
    steps.append(DamageStep(label=DamageStepName.BASE, total=base))

    after_defence = max(0, base - target.stat(Stat.DEFENCE))
    steps.append(DamageStep(label=DamageStepName.DEFENCE, total=after_defence))

    outgoing = source.stat(Stat.OUTGOING_DAMAGE)
    incoming = target.stat(Stat.INCOMING_DAMAGE)
    multiplied = after_defence * outgoing * incoming // (100 * 100)
    steps.append(DamageStep(label=DamageStepName.MULTIPLIER, total=multiplied))

    return steps


def _indirect_damage(state: BattleState, hit: DamageHit) -> list[DamageStep]:
    """Compute the steps of indirect damage, such as a poison.

    1. base: from the damage definition;
    2. multiplier: times the target's INCOMING_DAMAGE percentage, rounded
       down. No defence, and no OUTGOING_DAMAGE: no hit is being dealt.

    Args:
        state: The battle state the damage happens in.
        hit: The damage to evaluate.

    Returns:
        The steps, before the minimum is applied.
    """
    target = state.unit(hit.target_id)
    steps: list[DamageStep] = []

    base = _base_damage(state, hit)
    steps.append(DamageStep(label=DamageStepName.BASE, total=base))

    incoming = target.stat(Stat.INCOMING_DAMAGE)
    multiplied = base * incoming // 100
    steps.append(DamageStep(label=DamageStepName.MULTIPLIER, total=multiplied))

    return steps


def compute_damage(state: BattleState, hit: DamageHit) -> DamageResult:
    """Compute how much damage a hit deals, without modifying the state.

    Direct and indirect damage follow separate formulas, _direct_damage and
    _indirect_damage; both end with at least MIN_DAMAGE.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.

    Returns:
        The steps of the calculation; the final amount is at least MIN_DAMAGE
        and can exceed the target's remaining HP.
    """
    match hit.kind:
        case DamageKind.DIRECT:
            steps = _direct_damage(state, hit)
        case DamageKind.INDIRECT:
            steps = _indirect_damage(state, hit)
    if steps[-1].total < MIN_DAMAGE:
        steps.append(DamageStep(label=DamageStepName.MINIMUM, total=MIN_DAMAGE))
    return DamageResult(steps=tuple(steps))
