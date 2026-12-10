import pytest
from pydantic import TypeAdapter, ValidationError

from src.engine.defs.conditions import AllCond, Condition, HpQ

CONDITION = TypeAdapter(Condition)


def test_the_spec_draft_parses():
    cond = CONDITION.validate_python(
        {
            "all": [
                {"has_status": "mark", "of": "other"},
                {"not": {"hit": {"tag": "reaction"}}},
                {
                    "compare": {"quantity": "hp", "of": "bearer", "percent": True},
                    "op": "<",
                    "value": 10,
                },
                {
                    "compare": {
                        "quantity": "resource",
                        "resource": "ap",
                        "of": "bearer",
                    },
                    "op": ">=",
                    "value": 1,
                },
                {
                    "compare": {
                        "quantity": "count",
                        "team": "opponent",
                        "state": "on_field",
                    },
                    "op": "=",
                    "value": 0,
                },
                {"hit": {"from": ["side", "back"]}},
            ]
        }
    )
    assert isinstance(cond, AllCond)
    assert [type(c).__name__ for c in cond.all] == [
        "HasStatusCond",
        "NotCond",
        "CompareCond",
        "CompareCond",
        "CompareCond",
        "HitCond",
    ]
    assert isinstance(cond.all[2].compare, HpQ) and cond.all[2].compare.percent


def test_every_node_survives_a_round_trip_through_the_file_format():
    data = {
        "any": [
            {"unit_state": "ko", "of": "rafa"},
            {"relation": ["enemy"]},
            {
                "not": {
                    "hit": {
                        "skill": "attack",
                        "from": ["back"],
                        "critical": True,
                        "element": "fire",
                    }
                }
            },
            {
                "compare": {"quantity": "charges", "status": "foretell", "of": "other"},
                "op": "<=",
                "value": 2,
            },
            {
                "compare": {"quantity": "charging", "of": "bearer"},
                "op": ">",
                "value": 0,
            },
            {
                "compare": {"quantity": "variable", "variable": "phase"},
                "op": "=",
                "value": 2,
            },
            {"compare": {"quantity": "turns"}, "op": "=", "value": 4},
            {"compare": {"quantity": "turns", "of": "cause"}, "op": "=", "value": 1},
            {
                "compare": {
                    "quantity": "count",
                    "sides": ["ally"],
                    "state": "ko",
                    "cells": [[5, 0]],
                },
                "op": ">=",
                "value": 1,
            },
            {"compare": {"quantity": "elevation_diff"}, "op": ">", "value": 1},
        ]
    }
    cond = CONDITION.validate_python(data)
    dumped = CONDITION.dump_python(cond, mode="json", by_alias=True, exclude_unset=True)
    assert dumped == data
    assert CONDITION.validate_python(cond) == cond


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        ({"has_status": "mark", "of": "other", "extra": 1}, "extra"),
        ({"compare": {"quantity": "hp", "of": "bearer"}, "op": "!=", "value": 1}, "op"),
        (
            {
                "compare": {"quantity": "count", "team": "player", "sides": ["ally"]},
                "op": "=",
                "value": 0,
            },
            "team",
        ),
        ({"compare": {"quantity": "count"}, "op": "=", "value": 0}, "team"),
        (
            {
                "compare": {
                    "quantity": "charges",
                    "status": "x",
                    "of": "a",
                    "percent": True,
                },
                "op": "=",
                "value": 0,
            },
            "percent",
        ),
        ({"unit_state": "sleeping", "of": "a"}, "unit_state"),
        ({"has_status": "Mark", "of": "other"}, "has_status"),
        ({"maybe": True}, "unknown condition"),
        ({"compare": {"quantity": "mana"}, "op": "=", "value": 0}, "unknown quantity"),
    ],
)
def test_invalid_conditions_are_rejected(data, fragment):
    with pytest.raises(ValidationError) as error:
        CONDITION.validate_python(data)
    assert fragment in str(error.value)
