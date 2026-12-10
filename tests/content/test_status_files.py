import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import ContentFileError
from src.content.skill_files import load_skill, save_skill
from src.content.status_files import (
    CONTENT_STATUSES_DIR,
    load_status,
    load_status_catalog,
    save_status,
)
from src.sim.conditions import SkillIs
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import (
    ApplyStatusDef,
    DamageDef,
    MaxHpDamageDef,
    Relation,
    SkillDef,
    UnitsInArea,
)
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import effects_on


def valid_data(status_id: str = "burn") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": status_id,
        "name": "Burn",
        "description": "Brucia a ogni turno.",
        "modifiers": [{"stat": "incoming_damage", "op": "multiply", "value": 120}],
        "periodic": [{"type": "max_hp_damage", "max_hp_percent": 5}],
        "consumed_by": None,
    }


def write(directory: Path, data: Any, name: str = "burn.json") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(data))
    return path


def test_project_statuses_load() -> None:
    statuses, errors = load_status_catalog([CONTENT_STATUSES_DIR])

    assert errors == []
    catalog = {status.id: status for status in statuses}
    assert set(catalog) == {"poison", "guard", "mark", "focus", "burn", "immaculate"}
    assert catalog["mark"] == StatusDef(
        id="mark",
        name="Mark",
        modifiers=(
            StatModifier(stat=Stat.INCOMING_DAMAGE, op=ModifierOp.MULTIPLY, value=200),
        ),
        consumed_by=Trigger.HIT_RECEIVED,
    )


def test_status_file_is_read(tmp_path: Path) -> None:
    status = load_status(write(tmp_path, valid_data()))

    assert status == StatusDef(
        id="burn",
        name="Burn",
        description="Brucia a ogni turno.",
        modifiers=(
            StatModifier(stat=Stat.INCOMING_DAMAGE, op=ModifierOp.MULTIPLY, value=120),
        ),
        periodic=(MaxHpDamageDef(max_hp_percent=5),),
    )


def test_saved_status_loads_back_unchanged(tmp_path: Path) -> None:
    status = StatusDef(
        id="focus",
        name="Focus",
        modifiers=(
            StatModifier(stat=Stat.OUTGOING_DAMAGE, op=ModifierOp.MULTIPLY, value=200),
            StatModifier(stat=Stat.SPEED, op=ModifierOp.ADD, value=-10),
        ),
        periodic=(DamageDef(power=10), ApplyStatusDef(status_id="focus", turns=None)),
        consumed_by=Trigger.HIT_DEALT,
    )

    assert load_status(save_status(status, tmp_path)) == status


def test_skill_applying_a_status_loads_back_unchanged(tmp_path: Path) -> None:
    skill = SkillDef(
        id="dart",
        name="Dart",
        max_distance=3,
        effects=effects_on(
            UnitsInArea(side=Relation.ENEMY),
            DamageDef(power=50),
            ApplyStatusDef(status_id="poison", turns=3),
        ),
    )

    assert load_skill(save_skill(skill, tmp_path)) == skill


def changed(path: list[str | int], value: Any) -> dict[str, Any]:
    data = valid_data()
    target: Any = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


@pytest.mark.parametrize(
    ("data", "field"),
    [
        # the duration belongs to the effects applying the status
        (changed(["turns"], 2), "turns"),
        (changed(["consumed_by"], "hit"), "consumed_by"),
        (changed(["modifiers", 0, "stat"], "luck"), "modifiers[0].stat"),
        (changed(["modifiers", 0, "value"], -5), "modifiers[0]"),
        (changed(["periodic", 0, "max_hp_percent"], 150), "periodic[0]"),
        (changed(["periodic", 0, "type"], "explode"), "periodic[0]"),
    ],
)
def test_invalid_files_report_the_field(
    tmp_path: Path, data: dict[str, Any], field: str
) -> None:
    with pytest.raises(ContentFileError) as caught:
        load_status(write(tmp_path, data))

    assert caught.value.field == field


def test_statuses_cannot_create_zones(tmp_path: Path) -> None:
    data = changed(
        ["periodic", 0], {"type": "create_zone", "zone_id": "fire", "turns": 2}
    )

    with pytest.raises(ContentFileError) as caught:
        load_status(write(tmp_path, data))

    assert caught.value.field == "periodic[0]"


def test_status_effects_have_no_recipient(tmp_path: Path) -> None:
    # the bearer receives them; only skills say who receives an effect
    data = changed(["periodic", 0, "recipient"], "self")

    with pytest.raises(ContentFileError) as caught:
        load_status(write(tmp_path, data))

    assert caught.value.field == "periodic[0].recipient"


def test_status_modifiers_can_have_conditions(tmp_path: Path) -> None:
    data = valid_data()
    data["modifiers"][0]["condition"] = {"type": "skill_is", "skill_id": "attack"}
    status = load_status(write(tmp_path, data))

    assert status.modifiers[0].condition == SkillIs(skill_id="attack")
    assert load_status(save_status(status, tmp_path / "saved")) == status


def test_invalid_condition_of_a_status_reports_the_field(tmp_path: Path) -> None:
    data = valid_data()
    data["modifiers"][0]["condition"] = {"type": "skill_is"}

    with pytest.raises(ContentFileError) as caught:
        load_status(write(tmp_path, data))

    assert caught.value.field == "modifiers[0].condition.skill_id"
