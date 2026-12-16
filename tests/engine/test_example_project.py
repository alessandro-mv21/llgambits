from src.engine.battle import Battle
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.controller import play_out

SCENARIOS = {"two_vs_two", "incendiario", "break_bar", "wiegraf"}


def test_the_example_project_loads_without_problems():
    catalog = load_catalog(DEFAULT_ROOTS)
    assert set(catalog.scenarios) == SCENARIOS


def test_every_example_scenario_plays_to_an_outcome():
    catalog = load_catalog(DEFAULT_ROOTS)
    for scenario in sorted(SCENARIOS):
        fight = Battle.create(catalog, scenario, seed=1)
        fight.start()
        assert play_out(fight).reason in {"objective", "turn_limit", "no_one_can_act"}
