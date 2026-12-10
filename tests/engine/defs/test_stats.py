import copy

import pytest
from pydantic import ValidationError

from src.engine.defs.stats import Stats, StatsPatch, is_stat_name, stat_limits

BASE = {"max_hp": 80, "attack": 10, "defence": 5, "speed": 90}


def test_defaults():
    stats = Stats.model_validate(BASE)
    assert (
        stats.movement_range,
        stats.jump,
        stats.dodge_chance,
        stats.crit_chance,
    ) == (None, 2, 0, 10)
    assert (stats.outgoing_damage, stats.incoming_damage, stats.resistances) == (
        100,
        100,
        {},
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"max_hp": 0},
        {"dodge_chance": 101},
        {"speed": -1},
        {"resistances": {"fire": 101}},
    ],
)
def test_base_values_respect_the_limits(bad):
    with pytest.raises(ValidationError):
        Stats.model_validate(BASE | bad)


def test_a_patch_overrides_only_what_it_names():
    patch = StatsPatch.model_validate({"max_hp": 80})
    assert patch.model_dump(exclude_unset=True) == {"max_hp": 80}
    assert patch.attack is None and patch.jump is None and patch.resistances is None


@pytest.mark.parametrize(
    "bad", [{"max_hp": 0}, {"crit_chance": 101}, {"resistances": {"fire": -101}}]
)
def test_patched_values_respect_the_limits(bad):
    with pytest.raises(ValidationError):
        StatsPatch.model_validate(bad)


def test_limits_and_names():
    assert stat_limits("speed") == (0, None)
    assert stat_limits("crit_chance") == (0, 100)
    assert stat_limits("resistance.fire") == (-100, 100)
    assert is_stat_name("attack") and is_stat_name("resistance.fire")
    assert not is_stat_name("ap_per_turn") and not is_stat_name("resistance.")


def test_definitions_are_frozen_and_shared_by_copies():
    stats = Stats.model_validate(BASE)
    with pytest.raises(ValidationError):
        stats.attack = 3
    assert copy.deepcopy(stats) is stats
