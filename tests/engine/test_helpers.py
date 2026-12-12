import pytest

from tests.engine.helpers import make_catalog, scenario, unit


def test_make_catalog_rejects_what_is_not_a_kind_of_content():
    with pytest.raises(TypeError, match="skill"):
        make_catalog(skill=[{"id": "s"}])


def test_make_catalog_rejects_scenario_together_with_scenarios():
    with pytest.raises(TypeError, match="scenario"):
        make_catalog(scenario(unit("a")), scenarios=[scenario(unit("b"))])
