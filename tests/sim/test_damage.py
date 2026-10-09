from copy import deepcopy
from dataclasses import replace

import pytest

from src.sim.battle import apply_effects, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.config import CRIT_MULTIPLIER, ROLL_MAX, ROLL_MIN
from src.sim.damage import (
    NO_ROLL,
    DamageHit,
    DamageKind,
    DamageRoll,
    DamageStep,
    DamageStepName,
    compute_damage,
    draw_roll,
)
from src.sim.dice import Dice
from src.sim.effects import DamageEffect
from src.sim.elements import Element
from src.sim.events import DamagedEvent
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import DamageDef, MaxHpDamageDef
from src.sim.state import BattleState
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import FixedDice, create_test_unit
from src.sim.unit import Team

BASE = DamageStepName.BASE
DEFENCE = DamageStepName.DEFENCE
MULTIPLIER = DamageStepName.MULTIPLIER
MINIMUM = DamageStepName.MINIMUM
ELEMENT = DamageStepName.ELEMENT
ROLL = DamageStepName.ROLL
CRIT = DamageStepName.CRIT


@pytest.fixture
def state() -> BattleState:
    # "a" has ATTACK 20; "b" has DEFENCE 5 and 100 max HP
    return new_battle_state(
        Board(3, 3),
        [
            create_test_unit(BoardPosition(0, 0), unit_id="a", attack=20),
            create_test_unit(
                BoardPosition(1, 0),
                unit_id="b",
                team=Team.OPPONENT,
                max_hp=100,
                defence=5,
            ),
        ],
    )


def hit(
    definition: DamageDef | MaxHpDamageDef, kind: DamageKind = DamageKind.DIRECT
) -> DamageHit:
    return DamageHit(
        source_id="a", target_id="b", kind=kind, damage_definition=definition
    )


def give(
    state: BattleState, unit_id: str, stat: Stat, op: ModifierOp, value: int
) -> None:
    modifier = StatModifier(stat=stat, op=op, value=value)
    status = StatusDef(id=f"{stat}_{value}", name="Test", modifiers=(modifier,))
    state.unit(unit_id).statuses[status.id] = status.new_status("a", turns=None)


def totals(state: BattleState, damage_hit: DamageHit) -> list[tuple[str, int]]:
    return [
        (step.label, step.total) for step in compute_damage(state, damage_hit).steps
    ]


def test_direct_hit_goes_through_every_step(state: BattleState) -> None:
    before = deepcopy(state)

    result = compute_damage(state, hit(DamageDef(power=150)))

    assert result.steps == (
        DamageStep(label=BASE, total=30),
        DamageStep(label=DEFENCE, total=25),
        DamageStep(label=ROLL, total=25),
        DamageStep(label=MULTIPLIER, total=25),
    )
    assert result.final == 25
    assert state == before


def test_outgoing_and_incoming_multiply_together_after_defence(
    state: BattleState,
) -> None:
    # (20 - 5) x 150% x 150% = 33.75: rounded down once, not 22 then 33
    give(state, "a", Stat.OUTGOING_DAMAGE, ModifierOp.MULTIPLY, 150)
    give(state, "b", Stat.INCOMING_DAMAGE, ModifierOp.MULTIPLY, 150)

    assert totals(state, hit(DamageDef(power=100))) == [
        (BASE, 20),
        (DEFENCE, 15),
        (ROLL, 15),
        (MULTIPLIER, 33),
    ]


def test_defence_above_the_hit_leaves_the_minimum(state: BattleState) -> None:
    give(state, "b", Stat.DEFENCE, ModifierOp.ADD, 50)

    assert totals(state, hit(DamageDef(power=100)))[-4:] == [
        (DEFENCE, 0),
        (ROLL, 0),
        (MULTIPLIER, 0),
        (MINIMUM, 1),
    ]


def test_indirect_damage_skips_outgoing_and_defence(state: BattleState) -> None:
    give(state, "a", Stat.OUTGOING_DAMAGE, ModifierOp.MULTIPLY, 200)
    give(state, "b", Stat.INCOMING_DAMAGE, ModifierOp.MULTIPLY, 50)
    indirect = hit(MaxHpDamageDef(max_hp_percent=10), kind=DamageKind.INDIRECT)

    assert totals(state, indirect) == [(BASE, 10), (MULTIPLIER, 5)]


def test_base_reads_the_effective_attack(state: BattleState) -> None:
    give(state, "a", Stat.ATTACK, ModifierOp.ADD, 10)

    assert totals(state, hit(DamageDef(power=100)))[0] == (BASE, 30)


@pytest.mark.parametrize(
    ("kind", "definition"),
    [
        (DamageKind.DIRECT, MaxHpDamageDef(max_hp_percent=10)),
        (DamageKind.INDIRECT, DamageDef(power=100)),
    ],
)
def test_hit_without_a_source_needs_indirect_max_hp_damage(
    kind: DamageKind, definition: DamageDef | MaxHpDamageDef
) -> None:
    with pytest.raises(ValueError, match="needs a source unit"):
        DamageHit(
            source_id=None, target_id="b", kind=kind, damage_definition=definition
        )


def test_indirect_max_hp_damage_without_a_source_is_computed(
    state: BattleState,
) -> None:
    hit = DamageHit(
        source_id=None,
        target_id="b",
        kind=DamageKind.INDIRECT,
        damage_definition=MaxHpDamageDef(max_hp_percent=50),
    )

    assert compute_damage(state, hit).final > 0


def resist(state: BattleState, unit_id: str, **resistances: int) -> None:
    unit = state.unit(unit_id)
    unit.base_stats = replace(unit.base_stats, **resistances)


def test_elemental_hit_uses_resistance_instead_of_defence(state: BattleState) -> None:
    resist(state, "b", fire_resistance=50)

    assert totals(state, hit(DamageDef(power=150, element=Element.FIRE))) == [
        (BASE, 30),
        (ELEMENT, 15),
        (ROLL, 15),
        (MULTIPLIER, 15),
    ]


def test_negative_resistance_is_a_weakness(state: BattleState) -> None:
    resist(state, "b", ice_resistance=-50)

    assert totals(state, hit(DamageDef(power=150, element=Element.ICE)))[1] == (
        ELEMENT,
        45,
    )


def test_resistance_to_another_element_does_not_apply(state: BattleState) -> None:
    resist(state, "b", ice_resistance=100)

    assert totals(state, hit(DamageDef(power=150, element=Element.FIRE)))[1] == (
        ELEMENT,
        30,
    )


def test_full_resistance_still_deals_the_minimum(state: BattleState) -> None:
    resist(state, "b", wind_resistance=100)

    assert totals(state, hit(DamageDef(power=150, element=Element.WIND)))[1:] == [
        (ELEMENT, 0),
        (ROLL, 0),
        (MULTIPLIER, 0),
        (MINIMUM, 1),
    ]


def test_resistance_modifiers_add_to_the_base_within_the_limits(
    state: BattleState,
) -> None:
    resist(state, "b", lightning_resistance=30)
    give(state, "b", Stat.LIGHTNING_RESISTANCE, ModifierOp.ADD, 20)

    assert state.unit("b").stat(Stat.LIGHTNING_RESISTANCE) == 50

    give(state, "b", Stat.LIGHTNING_RESISTANCE, ModifierOp.ADD, 100)

    assert state.unit("b").stat(Stat.LIGHTNING_RESISTANCE) == 100


def test_indirect_elemental_damage_is_resisted(state: BattleState) -> None:
    resist(state, "b", fire_resistance=50)
    burn = hit(
        MaxHpDamageDef(max_hp_percent=10, element=Element.FIRE),
        kind=DamageKind.INDIRECT,
    )

    assert totals(state, burn) == [(BASE, 10), (ELEMENT, 5), (MULTIPLIER, 5)]


def test_resisted_hit_still_counts_as_a_hit(state: BattleState) -> None:
    resist(state, "b", fire_resistance=100)
    mark = StatusDef(id="mark", name="Mark", consumed_by=Trigger.HIT_RECEIVED)
    state.unit("b").statuses["mark"] = mark.new_status("a", turns=None)

    events = apply_effects(
        state, [DamageEffect(hit=hit(DamageDef(power=150, element=Element.FIRE)))]
    )

    damaged = [event for event in events if isinstance(event, DamagedEvent)]
    assert [(event.damage, event.element) for event in damaged] == [(1, Element.FIRE)]
    assert "mark" not in state.unit("b").statuses


def test_roll_scales_the_damage_after_the_reduction(state: BattleState) -> None:
    result = compute_damage(state, hit(DamageDef(power=150)), DamageRoll(percent=90))

    assert [(step.label, step.total) for step in result.steps] == [
        (BASE, 30),
        (DEFENCE, 25),
        (ROLL, 22),
        (MULTIPLIER, 22),
    ]


def test_critical_hit_is_the_last_step_before_the_minimum(state: BattleState) -> None:
    give(state, "a", Stat.OUTGOING_DAMAGE, ModifierOp.MULTIPLY, 200)
    critical = DamageRoll(critical=True)

    result = compute_damage(state, hit(DamageDef(power=150)), critical)

    assert [(step.label, step.total) for step in result.steps][-2:] == [
        (MULTIPLIER, 50),
        (CRIT, 50 * CRIT_MULTIPLIER // 100),
    ]
    assert result.is_critical


def test_indirect_damage_ignores_the_roll(state: BattleState) -> None:
    poison = hit(MaxHpDamageDef(max_hp_percent=10), kind=DamageKind.INDIRECT)
    roll = DamageRoll(percent=50, critical=True)

    result = compute_damage(state, poison, roll)

    assert [(step.label, step.total) for step in result.steps] == [
        (BASE, 10),
        (MULTIPLIER, 10),
    ]
    assert not result.is_critical


def test_indirect_damage_draws_nothing(state: BattleState) -> None:
    state.dice = Dice(7)
    poison = hit(MaxHpDamageDef(max_hp_percent=10), kind=DamageKind.INDIRECT)
    untouched = deepcopy(state.dice)

    assert draw_roll(state, poison) == NO_ROLL
    assert state.dice.damage_roll() == untouched.damage_roll()


def test_direct_roll_stays_in_the_range_and_crits_with_the_chance(
    state: BattleState,
) -> None:
    state.dice = Dice(7)
    give(state, "a", Stat.CRIT_CHANCE, ModifierOp.ADD, 100)

    rolls = [draw_roll(state, hit(DamageDef(power=100))) for _ in range(200)]

    assert all(ROLL_MIN <= roll.percent <= ROLL_MAX for roll in rolls)
    assert all(roll.critical for roll in rolls)


def test_zero_crit_chance_never_crits(state: BattleState) -> None:
    state.dice = Dice(7)
    give(state, "a", Stat.CRIT_CHANCE, ModifierOp.MULTIPLY, 0)

    rolls = [draw_roll(state, hit(DamageDef(power=100))) for _ in range(200)]

    assert not any(roll.critical for roll in rolls)


def test_same_seed_draws_the_same_hits(state: BattleState) -> None:
    other = deepcopy(state)
    state.dice, other.dice = Dice(3), Dice(3)

    first = [draw_roll(state, hit(DamageDef(power=100))) for _ in range(20)]
    second = [draw_roll(other, hit(DamageDef(power=100))) for _ in range(20)]

    assert first == second


def test_drawing_on_a_copy_leaves_the_original_dice(state: BattleState) -> None:
    state.dice = Dice(3)
    copy = deepcopy(state)

    on_copy = [draw_roll(copy, hit(DamageDef(power=100))) for _ in range(5)]
    on_original = [draw_roll(state, hit(DamageDef(power=100))) for _ in range(5)]

    assert on_copy == on_original


def test_damage_effect_applies_the_drawn_roll(state: BattleState) -> None:
    state.dice = FixedDice(roll=ROLL_MAX, always_critical=True)

    events = apply_effects(state, [DamageEffect(hit=hit(DamageDef(power=150)))])

    damaged = next(event for event in events if isinstance(event, DamagedEvent))
    rolled = 25 * ROLL_MAX // 100
    assert damaged.result.steps[-2:] == (
        DamageStep(label=MULTIPLIER, total=rolled),
        DamageStep(label=CRIT, total=rolled * CRIT_MULTIPLIER // 100),
    )
