import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import ContentFileError
from src.content.skill_files import (
    CONTENT_SKILLS_DIR,
    load_skill,
    load_skill_catalog,
    load_skill_catalog_or_raise,
    save_skill,
)
from src.sim.elements import Element
from src.sim.skills import (
    POINT_AREA,
    CreateZoneDef,
    DamageDef,
    EffectRecipient,
    GainAPDef,
    HealDef,
    LoseHpDef,
    RemoveStatusDef,
    SkillDef,
    TargetingArea,
    TargetingRule,
    TargetingShape,
    TargetSide,
)


def valid_data(skill_id: str = "strike") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": skill_id,
        "name": "Colpo",
        "description": "Colpo da mischia.",
        "targeting": {
            "type": "cell",
            "side": ["enemy"],
            "max_distance": 1,
            "requires_alive": True,
            "area": {"shape": "point", "radius": 0},
        },
        "effects": [{"type": "damage", "power": 3, "element": "wind"}],
        "cost_ap": 2,
    }


def write(directory: Path, name: str, data: Any) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    text = data if isinstance(data, str) else json.dumps(data)
    path.write_text(text, encoding="utf-8")
    return path


def test_project_skills_load() -> None:
    skills, errors = load_skill_catalog([CONTENT_SKILLS_DIR])

    assert errors == []
    catalog = {skill.id: skill for skill in skills}
    assert set(catalog) == {
        "attack",
        "blast",
        "fireball",
        "heal_half",
        "poison_dart",
        "guard",
        "mark",
        "focus",
    }
    assert {
        skill_id: catalog[skill_id] for skill_id in ("attack", "fireball", "heal_half")
    } == {
        "attack": SkillDef(
            id="attack",
            name="Attack",
            targeting=TargetingRule(side=TargetSide.ENEMY, max_distance=1),
            effects=(DamageDef(power=100),),
        ),
        "fireball": SkillDef(
            id="fireball",
            name="Fireball",
            targeting=TargetingRule(side=TargetSide.ENEMY, max_distance=10),
            effects=(DamageDef(power=250, element=Element.FIRE),),
        ),
        "heal_half": SkillDef(
            id="heal_half",
            name="Heal",
            targeting=TargetingRule(
                side=TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY,
                max_distance=10,
            ),
            effects=(HealDef(max_hp_percent=50),),
        ),
    }


def test_saved_skill_loads_back_unchanged(tmp_path: Path) -> None:
    skill = SkillDef(
        id="drain",
        name="Risucchio",
        targeting=TargetingRule(
            side=TargetSide.SELF | TargetSide.ALLY, max_distance=2, requires_alive=False
        ),
        effects=(DamageDef(power=1), HealDef(max_hp_percent=25)),
    )

    path = save_skill(skill, tmp_path / "skills")

    assert path == tmp_path / "skills" / "drain.json"
    assert load_skill(path) == skill


def test_save_writes_every_field(tmp_path: Path) -> None:
    skill = load_skill(write(tmp_path, "strike.json", valid_data()))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert saved == valid_data()


def test_cost_ap_defaults_to_zero(tmp_path: Path) -> None:
    data = valid_data()
    del data["cost_ap"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.cost_ap == 0


def test_gain_ap_effect_is_loaded_and_saved(tmp_path: Path) -> None:
    data = with_change(["effects", 0], {"type": "gain_ap", "amount": 2})
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects == (GainAPDef(amount=2),)
    assert saved == data


def test_remove_status_effect_is_loaded_and_saved(tmp_path: Path) -> None:
    data = with_change(["effects", 0], {"type": "remove_status", "status_id": "poison"})
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects == (RemoveStatusDef(status_id="poison"),)
    assert saved == data


def test_requires_alive_defaults_to_true(tmp_path: Path) -> None:
    data = valid_data()
    del data["targeting"]["requires_alive"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.targeting.requires_alive


def with_change(path: list[str | int], value: Any) -> dict[str, Any]:
    """Valid data with the value at path replaced, or removed if value is ..."""
    data = valid_data()
    parent: Any = data
    for key in path[:-1]:
        parent = parent[key]
    if value is ...:
        del parent[path[-1]]
    else:
        parent[path[-1]] = value
    return data


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ("{ not json", ""),
        (with_change(["schema"], ...), "schema"),
        (with_change(["schema"], 2), "schema"),
        (with_change(["id"], "other"), "id"),
        (with_change(["name"], ""), "name"),
        (with_change(["targeting"], "unit"), "targeting"),
        (with_change(["targeting", "type"], "area"), "targeting.type"),
        (with_change(["targeting", "type"], "unit"), "targeting.type"),
        (with_change(["targeting", "area", "shape"], "cone"), "targeting.area.shape"),
        (with_change(["targeting", "area", "radius"], 1), "targeting"),  # point
        (
            with_change(["targeting", "area"], {"shape": "ball", "radius": 0}),
            "targeting",
        ),
        (with_change(["targeting", "side"], "enemy"), "targeting.side"),
        (with_change(["targeting", "side"], []), "targeting.side"),
        (with_change(["targeting", "side"], ["friends"]), "targeting.side[0]"),
        (with_change(["targeting", "side"], ["enemy", "enemy"]), "targeting"),
        (with_change(["targeting", "max_distance"], "3"), "targeting.max_distance"),
        (with_change(["targeting", "max_distance"], -1), "targeting"),
        (with_change(["targeting", "max_distnce"], 1), "targeting.max_distnce"),
        (with_change(["effects"], []), "effects"),
        (with_change(["effects", 0, "type"], "burn"), "effects[0]"),
        (with_change(["effects", 0, "power"], ...), "effects[0].power"),
        (with_change(["effects", 0, "power"], True), "effects[0].power"),
        (
            with_change(["effects", 0], {"type": "heal", "max_hp_percent": 150}),
            "effects[0]",
        ),
        (with_change(["cost_ap"], -1), "cost_ap"),
        (with_change(["effects", 0], {"type": "gain_ap", "amount": -1}), "effects[0]"),
        (with_change(["cooldown"], 2), "cooldown"),
    ],
)
def test_invalid_files_report_the_field(tmp_path: Path, data: Any, field: str) -> None:
    path = write(tmp_path, "strike.json", data)

    with pytest.raises(ContentFileError) as caught:
        load_skill(path)

    assert caught.value.path == path
    assert caught.value.field == field


def test_id_must_be_a_valid_file_name(tmp_path: Path) -> None:
    path = write(tmp_path, "Big-Strike.json", valid_data("Big-Strike"))

    with pytest.raises(ContentFileError) as caught:
        load_skill(path)

    assert caught.value.field == "id"


def test_catalog_keeps_valid_files_and_collects_errors(tmp_path: Path) -> None:
    write(tmp_path, "strike.json", valid_data())
    write(tmp_path, "broken.json", with_change(["id"], "broken") | {"schema": 9})
    write(tmp_path, "notes.txt", "not a skill")

    skills, errors = load_skill_catalog([tmp_path, tmp_path / "missing"])

    assert [skill.id for skill in skills] == ["strike"]
    assert [error.path.name for error in errors] == ["broken.json"]


def test_same_id_in_two_directories_loads_neither(tmp_path: Path) -> None:
    content = write(tmp_path / "content", "strike.json", valid_data())
    user = write(tmp_path / "user", "strike.json", valid_data())

    skills, errors = load_skill_catalog([tmp_path / "content", tmp_path / "user"])

    assert skills == []
    assert sorted(error.path for error in errors) == sorted([content, user])


def test_strict_catalog_raises_every_error(tmp_path: Path) -> None:
    write(tmp_path, "a.json", "{")
    write(tmp_path, "b.json", "{")

    with pytest.raises(ExceptionGroup) as caught:
        load_skill_catalog_or_raise([tmp_path])

    assert len(caught.value.exceptions) == 2


def test_save_rejects_ids_that_are_not_file_names(tmp_path: Path) -> None:
    skill = SkillDef(
        id="../escape",
        name="Fuga",
        targeting=TargetingRule(side=TargetSide.SELF, max_distance=0),
        effects=(HealDef(max_hp_percent=10),),
    )

    with pytest.raises(ContentFileError):
        save_skill(skill, tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_side_is_saved_in_the_order_of_the_format(tmp_path: Path) -> None:
    data = with_change(["targeting", "side"], ["enemy", "self"])
    skill = load_skill(write(tmp_path, "strike.json", data))

    path = save_skill(skill, tmp_path / "out")

    assert skill.targeting.side == TargetSide.SELF | TargetSide.ENEMY
    assert json.loads(path.read_text())["targeting"]["side"] == ["self", "enemy"]


def test_area_defaults_to_the_aimed_cell(tmp_path: Path) -> None:
    data = valid_data()
    del data["targeting"]["area"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.targeting.targeting_area == POINT_AREA


def test_area_is_loaded(tmp_path: Path) -> None:
    data = with_change(["targeting", "area"], {"shape": "cross", "radius": 2})

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.targeting.targeting_area == TargetingArea(
        shape=TargetingShape.CROSS, radius=2
    )


def test_create_zone_effect_is_loaded_and_saved(tmp_path: Path) -> None:
    effect = {"type": "create_zone", "zone_id": "fire", "turns": 2}
    data = with_change(["effects", 0], effect)
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects == (CreateZoneDef(zone_id="fire", turns=2),)
    assert skill.has_cell_effects
    assert saved == data


def test_description_defaults_to_empty(tmp_path: Path) -> None:
    data = valid_data()
    del data["description"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.description == ""


def test_lose_hp_on_the_user_is_loaded_and_saved(tmp_path: Path) -> None:
    effect = {"type": "lose_hp", "max_hp_percent": 20, "recipient": "self"}
    data = with_change(["effects", 0], effect)
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects == (
        LoseHpDef(max_hp_percent=20, recipient=EffectRecipient.SELF),
    )
    assert saved == data


def test_recipient_defaults_to_the_targets_and_is_not_written(
    tmp_path: Path,
) -> None:
    skill = load_skill(write(tmp_path, "strike.json", valid_data()))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects[0].recipient == EffectRecipient.TARGETS
    assert "recipient" not in saved["effects"][0]


def test_cell_effects_cannot_go_to_the_user(tmp_path: Path) -> None:
    effect = {
        "type": "create_zone",
        "zone_id": "fire",
        "turns": 2,
        "recipient": "self",
    }
    data = with_change(["effects", 0], effect)

    with pytest.raises(ContentFileError) as caught:
        load_skill(write(tmp_path, "strike.json", data))

    assert caught.value.field == "effects[0]"
