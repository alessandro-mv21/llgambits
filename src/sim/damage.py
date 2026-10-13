"""Damage calculation: from a hit to the amount of HP the target should lose.

The calculation only reads the state, so it serves both DamageEffect, which
applies the result, and any preview of the damage. The result records each
step of the calculation, rounded down, so every step can be shown and checked.
Direct and indirect damage have separate formulas, and the element of the
damage decides how it is reduced; see compute_damage. Every stat is read with
the hit as context, so conditional modifiers that look at the other unit or
at the skill apply. Only direct hits have
a random part, the roll and the critical hit: it is drawn by draw_roll and
passed to the calculation, which stays free of randomness.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.sim.conditions import HitContext
from src.sim.config import CRIT_MULTIPLIER
from src.sim.elements import RESISTANCES, Element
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
    """The target's DEFENCE subtracted, never below 0; only for physical
    direct hits."""
    ELEMENT = "element"
    """The target's resistance to the element applied, as a percentage
    removed; only for elements other than physical."""
    ROLL = "roll"
    """The random percentage of DamageRoll applied; only for direct hits."""
    MULTIPLIER = "multiplier"
    """The global multiplier: the source's OUTGOING_DAMAGE and the target's
    INCOMING_DAMAGE percentages, applied together."""
    CRIT = "crit"
    """CRIT_MULTIPLIER applied; only for critical direct hits."""
    MINIMUM = "minimum"
    """Raised to MIN_DAMAGE, only when the steps before end below it."""


@dataclass(frozen=True, kw_only=True)
class DamageHit:
    """One instance of damage about to be dealt.

    Attributes:
        source_id: ID of the unit dealing the damage; for indirect damage, the
            unit that caused it, such as the one that applied a poison, or
            None when nobody did, as for a zone without a source.
        target_id: ID of the unit receiving it.
        kind: Whether it is a direct hit, which decides the formula.
        damage_definition: How the base damage is computed; read when the hit
            is resolved, so it uses the stats of that moment.
        skill_id: ID of the skill dealing a direct hit, for the conditions
            that look at it; None for indirect damage.

    Raises:
        ValueError: If source_id is None for a direct hit or a DamageDef,
            which both need a source unit.
    """

    source_id: str | None
    target_id: str
    kind: DamageKind
    damage_definition: DamageDef | MaxHpDamageDef
    skill_id: str | None = None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.source_id is None:
            if self.kind == DamageKind.DIRECT:
                raise ValueError("A direct hit needs a source unit.")
            if isinstance(self.damage_definition, DamageDef):
                raise ValueError("A damage definition needs a source unit.")

    @property
    def element(self) -> Element:
        """The element of the damage, from its definition."""
        return self.damage_definition.element

    def seen_by_source(self, state: BattleState) -> HitContext:
        """The hit as the source sees it, for its conditional modifiers."""
        return HitContext(other=state.unit(self.target_id), skill_id=self.skill_id)

    def seen_by_target(self, state: BattleState) -> HitContext:
        """The hit as the target sees it, for its conditional modifiers."""
        source = None if self.source_id is None else state.unit(self.source_id)
        return HitContext(other=source, skill_id=self.skill_id)


@dataclass(frozen=True, kw_only=True)
class DamageRoll:
    """The random part of a direct hit, drawn before the calculation.

    Attributes:
        percent: Percentage applied by the roll step; 100 changes nothing.
        critical: Whether the hit is critical.
    """

    percent: int = 100
    critical: bool = False


NO_ROLL = DamageRoll()
"""A roll that changes nothing: 100%, not critical."""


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

    @property
    def is_critical(self) -> bool:
        """Whether the hit was critical."""
        return any(step.label == DamageStepName.CRIT for step in self.steps)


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
    match hit.damage_definition, hit.source_id:
        case DamageDef(power=power), str(source_id):
            attack = state.unit(source_id).stat(Stat.ATTACK, hit.seen_by_source(state))
            return attack * power // 100
        case DamageDef(), None:
            raise ValueError("A damage definition needs a source unit.")
        case MaxHpDamageDef(max_hp_percent=percent), _:
            return state.unit(hit.target_id).stat(Stat.MAX_HP) * percent // 100


def _resisted(state: BattleState, hit: DamageHit, damage: int) -> int:
    """Remove from some damage the target's resistance to the hit's element.

    Args:
        state: The battle state the hit happens in.
        hit: The hit being evaluated; its element must have a resistance.
        damage: The damage before the resistance.

    Returns:
        damage times (100 - resistance) percent, rounded down: a resistance
        of 50 halves it, one of -50 raises it by half.
    """
    resistance = state.unit(hit.target_id).stat(
        RESISTANCES[hit.element], hit.seen_by_target(state)
    )
    return damage * (100 - resistance) // 100


def draw_roll(state: BattleState, hit: DamageHit) -> DamageRoll:
    """Draw the random part of a hit from the battle's dice.

    Args:
        state: The battle state the hit happens in; its dice advance.
        hit: The hit about to be dealt.

    Returns:
        For a direct hit, a roll between ROLL_MIN and ROLL_MAX and a critical
        hit with the source's CRIT_CHANCE; NO_ROLL, without drawing, for
        indirect damage.
    """
    if hit.kind == DamageKind.INDIRECT or hit.source_id is None:
        return NO_ROLL
    chance = state.unit(hit.source_id).stat(Stat.CRIT_CHANCE, hit.seen_by_source(state))
    return DamageRoll(
        percent=state.dice.damage_roll(), critical=state.dice.critical(chance)
    )


def _direct_damage(
    state: BattleState, hit: DamageHit, roll: DamageRoll
) -> list[DamageStep]:
    """Compute the steps of a direct hit.

    1. base: from the damage definition;
    2. for physical damage, defence: minus the target's DEFENCE, never below
       0; for any other element, element: minus the target's resistance to
       it, see _resisted;
    3. roll: times the roll's percentage;
    4. multiplier: times the source's OUTGOING_DAMAGE and the target's
       INCOMING_DAMAGE percentages together, rounded down once;
    5. crit, only for a critical hit: times CRIT_MULTIPLIER percent.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.
        roll: The random part of the hit.

    Returns:
        The steps, before the minimum is applied.

    Raises:
        ValueError: If the hit has no source unit.
    """
    if hit.source_id is None:
        raise ValueError("A direct hit needs a source unit.")
    source = state.unit(hit.source_id)
    target = state.unit(hit.target_id)
    by_source = hit.seen_by_source(state)
    by_target = hit.seen_by_target(state)
    steps: list[DamageStep] = []

    base = _base_damage(state, hit)
    steps.append(DamageStep(label=DamageStepName.BASE, total=base))

    if hit.element == Element.PHYSICAL:
        reduced = max(0, base - target.stat(Stat.DEFENCE, by_target))
        steps.append(DamageStep(label=DamageStepName.DEFENCE, total=reduced))
    else:
        reduced = _resisted(state, hit, base)
        steps.append(DamageStep(label=DamageStepName.ELEMENT, total=reduced))

    rolled = reduced * roll.percent // 100
    steps.append(DamageStep(label=DamageStepName.ROLL, total=rolled))

    outgoing = source.stat(Stat.OUTGOING_DAMAGE, by_source)
    incoming = target.stat(Stat.INCOMING_DAMAGE, by_target)
    multiplied = rolled * outgoing * incoming // (100 * 100)
    steps.append(DamageStep(label=DamageStepName.MULTIPLIER, total=multiplied))

    if roll.critical:
        critical = multiplied * CRIT_MULTIPLIER // 100
        steps.append(DamageStep(label=DamageStepName.CRIT, total=critical))

    return steps


def _indirect_damage(state: BattleState, hit: DamageHit) -> list[DamageStep]:
    """Compute the steps of indirect damage, such as a poison.

    1. base: from the damage definition;
    2. for any element other than physical, element: minus the target's
       resistance to it, see _resisted;
    3. multiplier: times the target's INCOMING_DAMAGE percentage, rounded
       down. No defence, no OUTGOING_DAMAGE, no roll and no critical hit: no
       hit is being dealt.

    Args:
        state: The battle state the damage happens in.
        hit: The damage to evaluate.

    Returns:
        The steps, before the minimum is applied.
    """
    target = state.unit(hit.target_id)
    steps: list[DamageStep] = []

    damage = _base_damage(state, hit)
    steps.append(DamageStep(label=DamageStepName.BASE, total=damage))

    if hit.element != Element.PHYSICAL:
        damage = _resisted(state, hit, damage)
        steps.append(DamageStep(label=DamageStepName.ELEMENT, total=damage))

    incoming = target.stat(Stat.INCOMING_DAMAGE, hit.seen_by_target(state))
    multiplied = damage * incoming // 100
    steps.append(DamageStep(label=DamageStepName.MULTIPLIER, total=multiplied))

    return steps


def compute_damage(
    state: BattleState, hit: DamageHit, roll: DamageRoll = NO_ROLL
) -> DamageResult:
    """Compute how much damage a hit deals, without modifying the state.

    Direct and indirect damage follow separate formulas, _direct_damage and
    _indirect_damage; both end with at least MIN_DAMAGE, even when a
    resistance removes all the damage.

    Args:
        state: The battle state the hit happens in.
        hit: The hit to evaluate.
        roll: The random part of a direct hit, from draw_roll; ignored for
            indirect damage. The default changes nothing, as for a preview.

    Returns:
        The steps of the calculation; the final amount is at least MIN_DAMAGE
        and can exceed the target's remaining HP.
    """
    match hit.kind:
        case DamageKind.DIRECT:
            steps = _direct_damage(state, hit, roll)
        case DamageKind.INDIRECT:
            steps = _indirect_damage(state, hit)
    if steps[-1].total < MIN_DAMAGE:
        steps.append(DamageStep(label=DamageStepName.MINIMUM, total=MIN_DAMAGE))
    return DamageResult(steps=tuple(steps))
