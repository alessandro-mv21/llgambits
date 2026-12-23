from src.engine.battle import Battle
from src.engine.content.loading import DEFAULT_ROOTS, ROOT, load_catalog
from src.engine.content.units import ResolvedUnit, ResourceSpec, resolve_unit
from src.engine.controller import play_out
from src.engine.defs.stats import Stats

SCENARIOS = {
    path.stem
    for path in (ROOT / "examples" / "sampler" / "content" / "scenarios").glob("*.json")
}
"""The scenarios of the example project: one for each file of its folder."""


def test_the_example_project_loads_without_problems():
    catalog = load_catalog(DEFAULT_ROOTS)
    assert set(catalog.scenarios) == SCENARIOS


def test_every_example_scenario_plays_to_an_outcome():
    catalog = load_catalog(DEFAULT_ROOTS)
    for scenario in sorted(SCENARIOS):
        fight = Battle.create(catalog, scenario, seed=1)
        fight.start()
        assert play_out(fight).reason in {"objective", "turn_limit", "no_one_can_act"}


def test_close_quarters_resolves_as_before():
    catalog = load_catalog(DEFAULT_ROOTS)
    scenario = catalog.scenarios["two_vs_two"]
    stats = Stats(max_hp=100, attack=20, defence=5, speed=100, movement_range=2)
    ap = {"ap": ResourceSpec(max=10, start=3, per_turn=1)}
    assert [resolve_unit(catalog, unit) for unit in scenario.units] == [
        ResolvedUnit(name, stats, skills, (), ap)
        for name, skills in [
            ("Pippo", ("attack", "poison_dart", "guard", "heal_half")),
            ("Pluto", ("attack", "fireball", "guard", "heal_half")),
            ("Paperino", ("attack", "mark", "focus", "heal_half")),
            ("Paperina", ("attack", "fireball", "mark", "heal_half")),
        ]
    ]
    assert {unit.unit for unit in scenario.units} == {"fighter"}
    assert catalog.units["fighter"].name == "Fighter"
