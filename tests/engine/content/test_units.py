from src.engine.catalog import Catalog
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.content.units import explain_unit, merge_unit
from src.engine.defs.base import Facing
from src.engine.defs.stats import BASE_STATS
from tests.engine.helpers import enemies, make_catalog, scenario, skill, unit

AP = {"id": "ap", "name": "AP", "max": 10, "start": 3, "per_turn": 1, "all_units": True}
RAGE = {"id": "rage", "name": "Rage", "max": 5, "start": 1, "per_turn": 2}
FIRE = {"id": "fire", "name": "Fire"}
ICE = {"id": "ice", "name": "Ice"}
GOBLIN = {
    "id": "goblin",
    "name": "Goblin",
    "stats": {
        "max_hp": 60,
        "attack": 12,
        "defence": 3,
        "speed": 90,
        "movement_range": 4,
        "resistances": {"fire": -20},
    },
    "skills": ["hit"],
    "passives": ["tough"],
    "resources": {"ap": {"start": 5}, "rage": {"max": 8}},
}
SKILL = skill("hit", enemies({"type": "heal", "amount": 5}))


def goblin_scenario(**fields) -> dict:
    """A scenario with one unit of the model `goblin`, given `fields`."""
    return scenario(
        {"id": "g", "unit": "goblin", "team": "opponent", "position": [1, 1]} | fields
    )


def goblin_catalog(**fields) -> Catalog:
    """A catalog whose one unit is the goblin, given `fields`."""
    return make_catalog(
        goblin_scenario(**fields),
        resources=[AP, RAGE],
        elements=[FIRE, ICE],
        units=[GOBLIN],
        skills=[SKILL, skill("bite", enemies({"type": "heal", "amount": 5}))],
        passives=[{"id": "tough", "name": "Tough"}, {"id": "lucky", "name": "Lucky"}],
    )


def explained(**fields):
    catalog = goblin_catalog(**fields)
    return explain_unit(catalog, catalog.scenarios["test"].units[0])


def test_a_patched_statistic_comes_from_the_scenario():
    explanation = explained(stats={"max_hp": 80})
    assert explanation.resolved is not None
    assert explanation.resolved.stats.max_hp == 80
    assert explanation.sources["stats.max_hp"] == "scenario"
    assert explanation.sources["stats.attack"] == "model"
    assert explanation.problems == ()


def test_a_statistic_nobody_gives_is_a_default():
    sources = explained().sources
    assert sources["stats.jump"] == "default"
    assert sources["stats.crit_chance"] == "default"
    assert sources["stats.defence"] == "model"
    assert sources["stats.movement_range"] == "model"


def test_a_unit_written_in_full_has_no_model_layer():
    catalog = make_catalog(scenario(unit("a", stats={"jump": 4})))
    sources = explain_unit(catalog, catalog.scenarios["test"].units[0]).sources
    assert sources["stats.max_hp"] == "scenario"
    assert sources["stats.jump"] == "scenario"
    assert sources["stats.crit_chance"] == "default"
    assert sources["name"] == "scenario"


def test_resistances_are_told_element_by_element():
    explanation = explained(stats={"resistances": {"ice": 30}})
    assert explanation.resolved is not None
    assert explanation.resolved.stats.resistances == {"fire": -20, "ice": 30}
    assert explanation.sources["stats.resistances.fire"] == "model"
    assert explanation.sources["stats.resistances.ice"] == "scenario"


def test_a_resource_every_unit_has():
    sources = explained().sources
    assert sources["resources.ap.max"] == "every_unit"
    assert sources["resources.ap.per_turn"] == "every_unit"
    assert sources["resources.ap.start"] == "model"


def test_a_resource_every_unit_has_is_told_so_for_its_three_fields():
    catalog = make_catalog(scenario(unit("a")), resources=[AP])
    sources = explain_unit(catalog, catalog.scenarios["test"].units[0]).sources
    assert [
        sources[f"resources.ap.{field}"] for field in ("max", "start", "per_turn")
    ] == ["every_unit"] * 3


def test_a_scenario_resource_patch_is_field_by_field():
    explanation = explained(resources={"rage": {"start": 4}})
    assert explanation.resolved is not None
    assert explanation.resolved.resources["rage"].start == 4
    assert explanation.sources["resources.rage.start"] == "scenario"
    assert explanation.sources["resources.rage.max"] == "model"
    assert explanation.sources["resources.rage.per_turn"] == "default"


def test_skills_given_by_the_scenario_replace_the_list():
    explanation = explained(skills=["bite"])
    assert explanation.resolved is not None
    assert explanation.resolved.skills == ("bite",)
    assert explanation.sources["skills"] == "scenario"
    assert explanation.sources["passives"] == "model"


def test_skills_of_a_unit_without_any_are_a_default():
    catalog = make_catalog(scenario(unit("a")))
    sources = explain_unit(catalog, catalog.scenarios["test"].units[0]).sources
    assert sources["skills"] == sources["passives"] == "default"


def test_a_model_with_no_skills_or_passives_gives_nothing():
    catalog = make_catalog(
        goblin_scenario(),
        resources=[AP, RAGE],
        elements=[FIRE],
        units=[{**GOBLIN, "skills": [], "passives": []}],
    )
    explanation = explain_unit(catalog, catalog.scenarios["test"].units[0])
    assert explanation.resolved is not None
    assert explanation.resolved.skills == explanation.resolved.passives == ()
    assert explanation.sources["skills"] == explanation.sources["passives"] == "default"


def test_the_name_comes_from_the_scenario_the_model_or_the_unit_id():
    assert explained(name="Grunt").sources["name"] == "scenario"
    assert explained().sources["name"] == "model"
    catalog = make_catalog(
        goblin_scenario(),
        resources=[AP, RAGE],
        elements=[FIRE],
        units=[{**GOBLIN, "name": ""}],
        skills=[SKILL],
        passives=[{"id": "tough", "name": "Tough"}],
    )
    explanation = explain_unit(catalog, catalog.scenarios["test"].units[0])
    assert explanation.sources["name"] == "default"
    assert explanation.resolved is not None
    assert explanation.resolved.name == "g"


def test_values_nobody_gives_are_defaults():
    sources = explained().sources
    assert [sources[key] for key in ("hp", "readiness", "facing", "boss")] == [
        "default"
    ] * 4


def test_values_the_scenario_gives_come_from_the_scenario():
    sources = explained(hp=10, readiness=30, facing=Facing.LEFT, boss=True).sources
    assert [sources[key] for key in ("hp", "readiness", "facing", "boss")] == [
        "scenario"
    ] * 4


def test_a_missing_model_is_a_problem_not_an_error():
    catalog = make_catalog(scenario(unit("a")))
    broken = catalog.scenarios["test"].units[0].model_copy(update={"unit": "nobody"})
    explanation = explain_unit(catalog, broken)
    assert explanation.resolved is None
    assert explanation.sources == {}
    assert [(p.field, str(p)) for p in explanation.problems] == [
        ("unit", 'unknown unit model "nobody"')
    ]


def test_the_problems_of_a_unit_are_kept_with_its_values():
    catalog = goblin_catalog()
    overhealed = catalog.scenarios["test"].units[0].model_copy(update={"hp": 500})
    explanation = explain_unit(catalog, overhealed)
    assert explanation.resolved is not None
    assert [problem.field for problem in explanation.problems] == ["hp"]
    assert explanation.sources["hp"] == "scenario"


def test_merge_and_explain_agree_on_every_example_unit():
    catalog = load_catalog(DEFAULT_ROOTS)
    seen = 0
    for scenario_def in catalog.scenarios.values():
        for entry in [*scenario_def.units, *scenario_def.reserve]:
            explanation = explain_unit(catalog, entry)
            resolved, problems = merge_unit(catalog, entry)
            assert resolved == explanation.resolved
            assert tuple(problems) == explanation.problems
            assert resolved is not None
            expected = {
                "name",
                "skills",
                "passives",
                "hp",
                "readiness",
                "facing",
                "boss",
                *(f"stats.{name}" for name in BASE_STATS),
                *(f"stats.resistances.{name}" for name in resolved.stats.resistances),
                *(
                    f"resources.{resource_id}.{field}"
                    for resource_id in resolved.resources
                    for field in ("max", "start", "per_turn")
                ),
            }
            assert set(explanation.sources) == expected
            seen += 1
    assert seen > 0
