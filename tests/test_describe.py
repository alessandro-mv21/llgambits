import pytest

from src.describe import describe_effect, describe_event, describe_side, describe_skill
from src.sim.damage import DamageResult, DamageStep, DamageStepName
from src.sim.elements import Element
from src.sim.events import DamagedEvent, HpLostEvent
from src.sim.skills import (
    DamageDef,
    EffectRecipient,
    GainAPDef,
    HealDef,
    LoseHpDef,
    MaxHpDamageDef,
    SkillDef,
    TargetingArea,
    TargetingRule,
    TargetingShape,
    TargetSide,
)


def test_skill_description_lists_targeting_and_effects() -> None:
    skill = SkillDef(
        id="drain",
        name="Drain",
        targeting=TargetingRule(
            side=TargetSide.ENEMY, max_distance=2, requires_alive=False
        ),
        effects=(DamageDef(power=3), HealDef(max_hp_percent=25)),
    )

    assert describe_skill(skill) == (
        "Drain (drain): an enemy within 2, KO included · damage 3% of attack"
        " · heals 25% of max HP"
    )


def test_self_skill_has_no_range() -> None:
    skill = SkillDef(
        id="rest",
        name="Rest",
        targeting=TargetingRule(side=TargetSide.SELF, max_distance=0),
        effects=(HealDef(max_hp_percent=10),),
    )

    assert describe_skill(skill) == "Rest (rest): self · heals 10% of max HP"


@pytest.mark.parametrize(
    ("side", "text"),
    [
        (TargetSide.ENEMY, "an enemy"),
        (TargetSide.SELF, "self"),
        (TargetSide.SELF | TargetSide.ALLY, "an ally or self"),
        (TargetSide.ENEMY | TargetSide.SELF, "an enemy or self"),
        (TargetSide.ALLY | TargetSide.ENEMY, "any other unit"),
        (TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY, "any unit"),
    ],
)
def test_side_names_follow_the_combination(side: TargetSide, text: str) -> None:
    assert describe_side(side) == text


def test_area_skill_names_its_shape() -> None:
    skill = SkillDef(
        id="blast",
        name="Blast",
        targeting=TargetingRule(
            side=TargetSide.ENEMY,
            max_distance=4,
            targeting_area=TargetingArea(shape=TargetingShape.BALL, radius=1),
        ),
        effects=(DamageDef(power=100),),
    )

    assert describe_skill(skill) == (
        "Blast (blast): an enemy within 4, ball of radius 1 around the aimed cell"
        " · damage 100% of attack"
    )


def test_skill_with_a_cost_ends_with_it() -> None:
    skill = SkillDef(
        id="recharge",
        name="Recharge",
        targeting=TargetingRule(side=TargetSide.ALLY, max_distance=2),
        effects=(GainAPDef(amount=3),),
        cost_ap=2,
    )

    assert describe_skill(skill) == (
        "Recharge (recharge): an ally within 2 · gives 3 AP · costs 2 AP"
    )


def test_elemental_damage_names_its_element() -> None:
    assert describe_effect(DamageDef(power=150, element=Element.FIRE)) == (
        "fire damage 150% of attack"
    )
    assert describe_effect(MaxHpDamageDef(max_hp_percent=5)) == ("damage 5% of max HP")


def test_damage_event_names_its_element() -> None:
    event = DamagedEvent(
        source_id="a",
        target_id="b",
        damage=7,
        remaining_hp=3,
        element=Element.ICE,
        result=DamageResult(steps=(DamageStep(label=DamageStepName.BASE, total=7),)),
    )

    assert describe_event(event) == "a deals 7 ice damage to b. HP left: 3."


def test_critical_hit_is_named() -> None:
    event = DamagedEvent(
        source_id="a",
        target_id="b",
        damage=15,
        remaining_hp=0,
        element=Element.PHYSICAL,
        result=DamageResult(
            steps=(
                DamageStep(label=DamageStepName.BASE, total=10),
                DamageStep(label=DamageStepName.CRIT, total=15),
            )
        ),
    )

    assert describe_event(event) == "a deals 15 critical damage to b. HP left: 0."


def test_effect_on_the_user_is_marked() -> None:
    effect = LoseHpDef(max_hp_percent=20, recipient=EffectRecipient.SELF)

    assert describe_effect(effect) == "self: loses 20% of max HP"
    assert describe_effect(LoseHpDef(max_hp_percent=5)) == "loses 5% of max HP"


def test_hp_lost_names_the_source_only_when_it_is_another_unit() -> None:
    own = HpLostEvent(source_id="a", target_id="a", hp_lost=2, remaining_hp=8)
    other = HpLostEvent(source_id="a", target_id="b", hp_lost=2, remaining_hp=8)

    assert describe_event(own) == "a loses 2 HP. HP left: 8."
    assert describe_event(other) == "b loses 2 HP to a. HP left: 8."
