from pathlib import Path

import pytest

from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.defs.base import Direction
from src.engine.defs.stats import BASE_STATS
from src.engine.events import HitSnapshot
from src.engine.setup import new_state
from src.engine.state import StatusInstance
from src.engine.stats import StatBreakdown, StatPart, stat, stat_breakdown
from tests.engine.helpers import make_catalog, make_state, scenario, unit

FIXTURES = Path(__file__).parent / "fixtures" / "content"
SIDE_ONLY = {"hit": {"from": ["side"]}}


def mod(name, op, value, **fields):
    return {"stat": name, "op": op, "value": value} | fields


def give(state, unit_id, *statuses):
    for number, status in enumerate(statuses, start=100):
        state.units[unit_id].statuses.append(
            StatusInstance(status, None, 2, None, number, 0)
        )


@pytest.fixture
def state():
    return make_state(
        make_catalog(
            passives=[
                {
                    "id": "augmented",
                    "name": "Augmented",
                    "modifiers": [mod("attack", "mul", 150)],
                },
                {
                    "id": "exposed",
                    "name": "Exposed",
                    "modifiers": [mod("dodge_chance", "mul", 50, **{"if": SIDE_ONLY})],
                },
            ],
            statuses=[
                {"id": "fury", "name": "Fury", "modifiers": [mod("attack", "add", 5)]},
                {"id": "weak", "name": "Weak", "modifiers": [mod("attack", "mul", 80)]},
                {
                    "id": "slippery",
                    "name": "Slippery",
                    "modifiers": [mod("dodge_chance", "add", 200)],
                },
            ],
            scenario=scenario(
                unit(
                    "ali",
                    at=(0, 0),
                    passives=["augmented", "exposed"],
                    stats={"attack": 20, "dodge_chance": 20},
                ),
            ),
        )
    )


def test_breakdown_matches_stat():
    catalog = load_catalog(DEFAULT_ROOTS)
    checked = 0
    for scenario_id in catalog.scenarios:
        battle = new_state(catalog, scenario_id, seed=1)
        names = [*BASE_STATS, *(f"resistance.{e}" for e in catalog.elements)]
        for unit_id in battle.units:
            for name in names:
                assert stat_breakdown(battle, unit_id, name).value == stat(
                    battle, unit_id, name
                )
                checked += 1
    assert len(catalog.scenarios) == 5
    assert checked > 100


def test_breakdown_lists_sources():
    catalog = load_catalog([FIXTURES])
    state = new_state(catalog, "incendiario", seed=1)
    give(state, "incendiario", "fury")
    breakdown = stat_breakdown(state, "incendiario", "attack")
    assert breakdown == StatBreakdown(
        name="attack",
        base=20,
        parts=[
            StatPart("status:fury", "mul", 130, catalog.statuses["fury"].modifiers[0])
        ],
        unlimited=26,
        value=26,
    )


def test_breakdown_names_passives(state):
    parts = stat_breakdown(state, "ali", "attack").parts
    assert [(p.source, p.op, p.value) for p in parts] == [
        ("passive:augmented", "mul", 150)
    ]


def test_breakdown_numeric_example(state):
    give(state, "ali", "fury", "weak")
    breakdown = stat_breakdown(state, "ali", "attack")
    assert breakdown.base == 20
    assert breakdown.unlimited == 30
    assert breakdown.value == 30 == stat(state, "ali", "attack")
    assert [(p.source, p.op, p.value) for p in breakdown.parts] == [
        ("passive:augmented", "mul", 150),
        ("status:fury", "add", 5),
        ("status:weak", "mul", 80),
    ]
    assert [p.op for p in breakdown.parts].count("mul") == 2


def test_breakdown_add_part_is_scaled_by_per():
    state = make_state(
        make_catalog(
            passives=[
                {
                    "id": "grade_bonus",
                    "name": "Grade",
                    "modifiers": [
                        mod(
                            "attack",
                            "add",
                            10,
                            per={
                                "quantity": "resource",
                                "resource": "grade",
                                "of": "bearer",
                            },
                        )
                    ],
                }
            ],
            resources=[
                {"id": "grade", "name": "Grade", "max": 4, "start": 3, "per_turn": 0}
            ],
            scenario=scenario(
                unit(
                    "verso",
                    at=(0, 0),
                    passives=["grade_bonus"],
                    resources={"grade": {}},
                    stats={"attack": 20},
                )
            ),
        )
    )
    breakdown = stat_breakdown(state, "verso", "attack")
    assert [p.value for p in breakdown.parts] == [30]
    assert breakdown.unlimited == 50


def test_breakdown_skips_false_conditions(state):
    assert stat_breakdown(state, "ali", "dodge_chance").parts == []
    hit = HitSnapshot(1, "x", "ali", "attack", (), Direction.SIDE, False, "physical")
    side = stat_breakdown(state, "ali", "dodge_chance", other="x", hit=hit)
    assert [(p.source, p.value) for p in side.parts] == [("passive:exposed", 50)]
    assert (side.base, side.unlimited, side.value) == (20, 10, 10)


def test_breakdown_reports_the_limit(state):
    give(state, "ali", "slippery")
    breakdown = stat_breakdown(state, "ali", "dodge_chance")
    assert (breakdown.unlimited, breakdown.value) == (220, 100)
