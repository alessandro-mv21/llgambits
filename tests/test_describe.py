from src.describe import describe_skill
from src.sim.skills import DamageDef, HealDef, SkillDef, TargetSide, UnitTargeting


def test_skill_description_lists_targeting_and_effects() -> None:
    skill = SkillDef(
        id="drain",
        name="Drain",
        targeting=UnitTargeting(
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
        targeting=UnitTargeting(side=TargetSide.SELF, max_distance=0),
        effects=(HealDef(max_hp_percent=10),),
    )

    assert describe_skill(skill) == "Rest (rest): self · heals 10% of max HP"
