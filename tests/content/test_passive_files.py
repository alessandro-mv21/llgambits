import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import ContentFileError
from src.content.passive_files import (
    CONTENT_PASSIVES_DIR,
    load_passive,
    load_passive_catalog,
    save_passive,
)
from src.sim.conditions import HasStatus, HpBelow, SkillIs, Subject
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.passives import PassiveDef


def valid_data(passive_id: str = "glass_cannon") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": passive_id,
        "name": "Glass Cannon",
        "description": "Più danni, più fragile.",
        "modifiers": [
            {"stat": "outgoing_damage", "op": "multiply", "value": 125},
            {"stat": "incoming_damage", "op": "multiply", "value": 125},
        ],
    }


def with_condition(condition: dict[str, Any]) -> dict[str, Any]:
    data = valid_data()
    data["modifiers"][0]["condition"] = condition
    return data


def write(directory: Path, data: Any, name: str = "glass_cannon.json") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(data))
    return path


def test_project_passives_load() -> None:
    passives, errors = load_passive_catalog([CONTENT_PASSIVES_DIR])

    assert errors == []
    catalog = {passive.id: passive for passive in passives}
    assert set(catalog) == {
        "glass_cannon",
        "energising_turn",
        "at_deaths_door",
        "augmented_attack",
    }
    assert catalog["energising_turn"].modifiers == (
        StatModifier(stat=Stat.AP_PER_TURN, op=ModifierOp.ADD, value=1),
    )


def test_file_is_read_into_a_definition(tmp_path: Path) -> None:
    passive = load_passive(write(tmp_path, valid_data()))

    assert passive == PassiveDef(
        id="glass_cannon",
        name="Glass Cannon",
        description="Più danni, più fragile.",
        modifiers=(
            StatModifier(stat=Stat.OUTGOING_DAMAGE, op=ModifierOp.MULTIPLY, value=125),
            StatModifier(stat=Stat.INCOMING_DAMAGE, op=ModifierOp.MULTIPLY, value=125),
        ),
    )


def test_saved_passive_reads_back_equal(tmp_path: Path) -> None:
    passive = load_passive(write(tmp_path, valid_data()))

    path = save_passive(passive, tmp_path / "saved")

    assert load_passive(path) == passive


def test_optional_fields_may_be_absent(tmp_path: Path) -> None:
    passive = load_passive(
        write(tmp_path, {"schema": 1, "id": "glass_cannon", "name": "Glass Cannon"})
    )

    assert passive.description == ""
    assert passive.modifiers == ()


@pytest.mark.parametrize(
    ("data", "field"),
    [
        (valid_data() | {"periodic": []}, "periodic"),
        (valid_data() | {"name": ""}, "name"),
        (
            valid_data()
            | {"modifiers": [{"stat": "attack", "op": "multiply", "value": -1}]},
            "modifiers[0]",
        ),
        (valid_data("other"), "id"),
        (
            with_condition({"type": "hp_below", "subject": "bearer"}),
            "modifiers[0].condition.percent",
        ),
        (
            with_condition({"type": "hp_below", "subject": "bearer", "percent": 0}),
            "modifiers[0]",
        ),
        (
            with_condition({"type": "skill_is", "skill_id": "Bad Id"}),
            "modifiers[0].condition.skill_id",
        ),
        (
            with_condition(
                {"type": "has_status", "subject": "self", "status_id": "burn"}
            ),
            "modifiers[0].condition.subject",
        ),
        (
            valid_data()
            | {
                "modifiers": [
                    {
                        "stat": "max_hp",
                        "op": "add",
                        "value": 1,
                        "condition": {"type": "skill_is", "skill_id": "attack"},
                    }
                ]
            },
            "modifiers[0]",
        ),
    ],
)
def test_invalid_files_report_the_field(tmp_path: Path, data: Any, field: str) -> None:
    with pytest.raises(ContentFileError) as caught:
        load_passive(write(tmp_path, data))

    assert caught.value.field == field


@pytest.mark.parametrize(
    ("condition", "expected"),
    [
        (
            {"type": "hp_below", "subject": "bearer", "percent": 10},
            HpBelow(subject=Subject.BEARER, percent=10),
        ),
        (
            {"type": "has_status", "subject": "other", "status_id": "burn"},
            HasStatus(subject=Subject.OTHER, status_id="burn"),
        ),
        ({"type": "skill_is", "skill_id": "attack"}, SkillIs(skill_id="attack")),
    ],
)
def test_conditions_are_read_and_saved(
    tmp_path: Path, condition: dict[str, Any], expected: Any
) -> None:
    passive = load_passive(write(tmp_path, with_condition(condition)))

    assert passive.modifiers[0].condition == expected
    assert passive.modifiers[1].condition is None
    assert load_passive(save_passive(passive, tmp_path / "saved")) == passive
