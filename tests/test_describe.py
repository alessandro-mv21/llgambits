import pytest

from src.describe import (
    describe_effect,
    describe_event,
    describe_side,
    describe_skill,
    describe_skill_effect,
)
from src.sim.damage import DamageResult, DamageStep, DamageStepName
from src.sim.elements import Element
from src.sim.events import DamagedEvent, HpLostEvent
from src.sim.skills import (
    Area,
    AreaShape,
    CellsInArea,
    CreateZoneDef,
    DamageDef,
    GainAPDef,
    HealDef,
    LoseHpDef,
    MaxHpDamageDef,
    Relation,
    SkillDef,
    SkillEffect,
    SkillUser,
    UnitsInArea,
)
from src.sim.testing import effects_on


def test_skill_description_lists_targeting_and_effects() -> None:
    skill = SkillDef(
        id="drain",
        name="Drain",
        max_distance=2,
        effects=effects_on(
            UnitsInArea(side=Relation.ENEMY, requires_alive=False),
            DamageDef(power=3),
            HealDef(max_hp_percent=25),
        ),
    )

    assert describe_skill(skill) == (
        "Drain (drain): within 2 · an enemy, KO included: damage 3% of attack"
        " · an enemy, KO included: heals 25% of max HP"
    )


def test_self_skill_has_no_range() -> None:
    skill = SkillDef(
        id="rest",
        name="Rest",
        max_distance=0,
        effects=effects_on(UnitsInArea(side=Relation.SELF), HealDef(max_hp_percent=10)),
    )

    assert describe_skill(skill) == "Rest (rest): own cell · self: heals 10% of max HP"


@pytest.mark.parametrize(
    ("side", "text"),
    [
        (Relation.ENEMY, "an enemy"),
        (Relation.SELF, "self"),
        (Relation.SELF | Relation.ALLY, "an ally or self"),
        (Relation.ENEMY | Relation.SELF, "an enemy or self"),
        (Relation.ALLY | Relation.ENEMY, "any other unit"),
        (Relation.SELF | Relation.ALLY | Relation.ENEMY, "any unit"),
    ],
)
def test_side_names_follow_the_combination(side: Relation, text: str) -> None:
    assert describe_side(side) == text


def test_area_skill_names_its_shape() -> None:
    skill = SkillDef(
        id="blast",
        name="Blast",
        max_distance=4,
        area=Area(shape=AreaShape.BALL, radius=1),
        effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=100)),
    )

    assert describe_skill(skill) == (
        "Blast (blast): within 4, ball of radius 1 around the aimed cell"
        " · an enemy: damage 100% of attack"
    )


def test_skill_with_a_cost_ends_with_it() -> None:
    skill = SkillDef(
        id="recharge",
        name="Recharge",
        max_distance=2,
        effects=effects_on(UnitsInArea(side=Relation.ALLY), GainAPDef(amount=3)),
        cost_ap=2,
    )

    assert describe_skill(skill) == (
        "Recharge (recharge): within 2 · an ally: gives 3 AP · costs 2 AP"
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


def test_skill_effects_name_their_recipients() -> None:
    to_user = SkillEffect(on=SkillUser(), effect=LoseHpDef(max_hp_percent=20))
    to_cells = SkillEffect(
        on=CellsInArea(), effect=CreateZoneDef(zone_id="fire", turns=2)
    )
    to_dead = SkillEffect(
        on=UnitsInArea(side=Relation.ALLY, requires_alive=False),
        effect=HealDef(max_hp_percent=50),
    )

    assert describe_skill_effect(to_user) == "user: loses 20% of max HP"
    assert (
        describe_skill_effect(to_cells) == "cells: creates fire on the area for 2 turns"
    )
    assert describe_skill_effect(to_dead) == (
        "an ally, KO included: heals 50% of max HP"
    )
    assert describe_effect(LoseHpDef(max_hp_percent=5)) == "loses 5% of max HP"


def test_hp_lost_names_the_source_only_when_it_is_another_unit() -> None:
    own = HpLostEvent(source_id="a", target_id="a", hp_lost=2, remaining_hp=8)
    other = HpLostEvent(source_id="a", target_id="b", hp_lost=2, remaining_hp=8)

    assert describe_event(own) == "a loses 2 HP. HP left: 8."
    assert describe_event(other) == "b loses 2 HP to a. HP left: 8."
