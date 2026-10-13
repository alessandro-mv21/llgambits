import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import UseSkillCommand
from src.sim.conditions import HasStatus, HitContext, HpBelow, SkillIs, Subject
from src.sim.damage import DamageHit, DamageKind, compute_damage
from src.sim.events import DamagedEvent
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.passives import PassiveDef
from src.sim.skills import DamageDef, MaxHpDamageDef, Relation, SkillDef, UnitsInArea
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.testing import ATTACK, create_test_unit, effects_on
from src.sim.unit import BattleUnit, Team

BURN = StatusDef(id="burn", name="Burn")
SLASH = SkillDef(
    id="slash",
    name="Slash",
    max_distance=1,
    effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=10)),
)


def double_if(condition) -> PassiveDef:
    return PassiveDef(
        id="double",
        name="Double",
        modifiers=(
            StatModifier(
                stat=Stat.OUTGOING_DAMAGE,
                op=ModifierOp.MULTIPLY,
                value=200,
                condition=condition,
            ),
        ),
    )


def battle() -> BattleState:
    # "a" (ATTACK 100) next to "b" (100 HP, no defence)
    return new_battle_state(
        Board(3, 1),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", skill_ids=("attack", "slash")
            ),
            create_test_unit(
                BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT, max_hp=100
            ),
        ],
        [ATTACK, SLASH],
        [BURN],
    )


def damage_dealt(state: BattleState, skill_id: str) -> int:
    events = execute_command(
        state,
        UseSkillCommand(actor_id="a", skill_id=skill_id, aim=BoardPosition(1, 0)),
    )
    return next(e.damage for e in events if isinstance(e, DamagedEvent))


def unit(hp: int = 10) -> BattleUnit:
    created = create_test_unit(BoardPosition(0, 0))
    created.current_hp = hp
    return created


@pytest.mark.parametrize(("hp", "expected"), [(9, True), (10, False)])
def test_hp_below_is_strict(hp: int, expected: bool) -> None:
    # 10% of 100 max HP is 10: below means 9 or less
    bearer = create_test_unit(BoardPosition(0, 0), max_hp=100)
    bearer.current_hp = hp

    assert HpBelow(subject=Subject.BEARER, percent=10).holds(bearer, None) is expected


@pytest.mark.parametrize("percent", [0, 101])
def test_hp_below_percent_out_of_range_is_rejected(percent: int) -> None:
    with pytest.raises(ValueError):
        HpBelow(subject=Subject.BEARER, percent=percent)


def test_conditions_on_the_hit_are_false_outside_a_hit() -> None:
    bearer = unit()

    assert not SkillIs(skill_id="attack").holds(bearer, None)
    assert not HasStatus(subject=Subject.OTHER, status_id="burn").holds(bearer, None)


def test_conditions_on_the_other_unit_read_the_hit() -> None:
    other = unit(hp=1)
    other.add_status(BURN.new_status(None, turns=None))
    hit = HitContext(other=other, skill_id="attack")

    assert HasStatus(subject=Subject.OTHER, status_id="burn").holds(unit(), hit)
    assert HpBelow(subject=Subject.OTHER, percent=50).holds(unit(), hit)
    assert not HasStatus(subject=Subject.BEARER, status_id="burn").holds(unit(), hit)


def test_max_hp_modifier_cannot_have_a_condition() -> None:
    with pytest.raises(ValueError):
        StatModifier(
            stat=Stat.MAX_HP,
            op=ModifierOp.ADD,
            value=5,
            condition=HpBelow(subject=Subject.BEARER, percent=50),
        )


def test_condition_on_the_bearer_shows_in_its_stats() -> None:
    bearer = unit(hp=10)
    bearer.passives = (double_if(HpBelow(subject=Subject.BEARER, percent=10)),)
    assert bearer.stat(Stat.OUTGOING_DAMAGE) == 100

    bearer.current_hp = 0
    assert bearer.stat(Stat.OUTGOING_DAMAGE) == 200


def test_condition_on_the_skill_is_left_out_of_the_stats() -> None:
    bearer = unit()
    bearer.passives = (double_if(SkillIs(skill_id="attack")),)

    assert bearer.stat(Stat.OUTGOING_DAMAGE) == 100
    assert (
        bearer.stat(Stat.OUTGOING_DAMAGE, HitContext(other=None, skill_id="attack"))
        == 200
    )


def test_skill_condition_applies_only_to_that_skill() -> None:
    state = battle()
    state.unit("a").passives = (double_if(SkillIs(skill_id="attack")),)

    assert damage_dealt(state, "attack") == 2 * 2  # ATTACK deals 2

    state = battle()
    state.unit("a").passives = (double_if(SkillIs(skill_id="attack")),)
    assert damage_dealt(state, "slash") == 10


def test_condition_on_the_target_applies_when_it_holds() -> None:
    state = battle()
    state.unit("a").passives = (
        double_if(HasStatus(subject=Subject.OTHER, status_id="burn")),
    )
    assert damage_dealt(state, "slash") == 10

    state = battle()
    state.unit("a").passives = (
        double_if(HasStatus(subject=Subject.OTHER, status_id="burn")),
    )
    state.unit("b").add_status(BURN.new_status(None, turns=None))
    assert damage_dealt(state, "slash") == 20


def test_target_sees_the_source_as_the_other_unit() -> None:
    # "b" takes double damage from units at 50% HP or less
    state = battle()
    state.unit("b").passives = (
        PassiveDef(
            id="fragile",
            name="Fragile",
            modifiers=(
                StatModifier(
                    stat=Stat.INCOMING_DAMAGE,
                    op=ModifierOp.MULTIPLY,
                    value=200,
                    condition=HpBelow(subject=Subject.OTHER, percent=51),
                ),
            ),
        ),
    )
    state.unit("a").current_hp = 5

    assert damage_dealt(state, "slash") == 20


def test_indirect_damage_has_no_skill() -> None:
    state = battle()
    state.unit("a").passives = (double_if(SkillIs(skill_id="attack")),)
    hit = DamageHit(
        source_id="a",
        target_id="b",
        kind=DamageKind.INDIRECT,
        damage_definition=MaxHpDamageDef(max_hp_percent=10),
    )

    # an indirect hit reads only the target's INCOMING_DAMAGE, but neither
    # side can see a skill
    assert hit.seen_by_source(state).skill_id is None
    assert compute_damage(state, hit).final == 10
