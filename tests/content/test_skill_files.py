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
    Area,
    AreaShape,
    CellsInArea,
    CreateZoneDef,
    DamageDef,
    GainAPDef,
    HealDef,
    LoseHpDef,
    Relation,
    RemoveStatusDef,
    SkillDef,
    SkillEffect,
    SkillUser,
    UnitsInArea,
)
from src.sim.testing import effects_on


def valid_data(skill_id: str = "strike") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": skill_id,
        "name": "Colpo",
        "description": "Colpo da mischia.",
        "max_distance": 1,
        "area": {"shape": "point", "radius": 0},
        "effects": [
            {
                "on": {"type": "units", "side": ["enemy"], "requires_alive": True},
                "effect": {"type": "damage", "power": 3, "element": "wind"},
            }
        ],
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
            max_distance=1,
            effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=100)),
        ),
        "fireball": SkillDef(
            id="fireball",
            name="Fireball",
            max_distance=10,
            effects=effects_on(
                UnitsInArea(side=Relation.ENEMY),
                DamageDef(power=250, element=Element.FIRE),
            ),
        ),
        "heal_half": SkillDef(
            id="heal_half",
            name="Heal",
            max_distance=10,
            effects=effects_on(
                UnitsInArea(side=Relation.SELF | Relation.ALLY | Relation.ENEMY),
                HealDef(max_hp_percent=50),
            ),
        ),
    }


def test_saved_skill_loads_back_unchanged(tmp_path: Path) -> None:
    skill = SkillDef(
        id="drain",
        name="Risucchio",
        max_distance=2,
        effects=effects_on(
            UnitsInArea(side=Relation.SELF | Relation.ALLY, requires_alive=False),
            DamageDef(power=1),
            HealDef(max_hp_percent=25),
        ),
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
    data = with_change(["effects", 0, "effect"], {"type": "gain_ap", "amount": 2})
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effect_defs == (GainAPDef(amount=2),)
    assert saved == data


def test_remove_status_effect_is_loaded_and_saved(tmp_path: Path) -> None:
    effect = {"type": "remove_status", "status_id": "poison"}
    data = with_change(["effects", 0, "effect"], effect)
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effect_defs == (RemoveStatusDef(status_id="poison"),)
    assert saved == data


def test_requires_alive_defaults_to_true(tmp_path: Path) -> None:
    data = valid_data()
    del data["effects"][0]["on"]["requires_alive"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.effects[0].on == UnitsInArea(side=Relation.ENEMY, requires_alive=True)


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
        (with_change(["max_distance"], "3"), "max_distance"),
        (with_change(["max_distance"], -1), "max_distance"),
        (with_change(["max_distnce"], 1), "max_distnce"),
        (with_change(["area", "shape"], "cone"), "area.shape"),
        (with_change(["area", "radius"], 1), "area"),  # point
        (with_change(["area"], {"shape": "ball", "radius": 0}), "area"),
        (with_change(["effects"], []), "effects"),
        (with_change(["effects", 0, "on", "type"], "everyone"), "effects[0].on"),
        (with_change(["effects", 0, "on", "side"], "enemy"), "effects[0].on.side"),
        (with_change(["effects", 0, "on", "side"], []), "effects[0].on.side"),
        (
            with_change(["effects", 0, "on", "side"], ["friends"]),
            "effects[0].on.side[0]",
        ),
        (
            with_change(["effects", 0, "on", "side"], ["enemy", "enemy"]),
            "effects[0].on",
        ),
        (with_change(["effects", 0, "on"], ...), "effects[0].on"),
        (with_change(["effects", 0, "effect", "type"], "burn"), "effects[0].effect"),
        (
            with_change(["effects", 0, "effect", "power"], ...),
            "effects[0].effect.power",
        ),
        (
            with_change(["effects", 0, "effect", "power"], True),
            "effects[0].effect.power",
        ),
        (
            with_change(
                ["effects", 0, "effect"], {"type": "heal", "max_hp_percent": 150}
            ),
            "effects[0].effect",
        ),
        (
            with_change(["effects", 0, "effect"], {"type": "gain_ap", "amount": -1}),
            "effects[0].effect",
        ),
        (
            with_change(
                ["effects", 0, "effect"],
                {"type": "create_zone", "zone_id": "fire", "turns": 2},
            ),
            "effects[0]",
        ),
        (with_change(["effects", 0, "on"], {"type": "cells"}), "effects[0]"),
        (with_change(["effects", 0, "on"], {"type": "user"}), "effects"),
        (with_change(["effects", 0, "recipient"], "self"), "effects[0].recipient"),
        (with_change(["cost_ap"], -1), "cost_ap"),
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
        max_distance=0,
        effects=effects_on(UnitsInArea(side=Relation.SELF), HealDef(max_hp_percent=10)),
    )

    with pytest.raises(ContentFileError):
        save_skill(skill, tmp_path)

    assert list(tmp_path.iterdir()) == []


def test_side_is_saved_in_the_order_of_the_format(tmp_path: Path) -> None:
    data = with_change(["effects", 0, "on", "side"], ["enemy", "self"])
    skill = load_skill(write(tmp_path, "strike.json", data))

    path = save_skill(skill, tmp_path / "out")

    on = skill.effects[0].on
    assert isinstance(on, UnitsInArea)
    assert on.side == Relation.SELF | Relation.ENEMY
    saved = json.loads(path.read_text())
    assert saved["effects"][0]["on"]["side"] == ["self", "enemy"]


def test_area_defaults_to_the_aimed_cell(tmp_path: Path) -> None:
    data = valid_data()
    del data["area"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.area == POINT_AREA


def test_area_is_loaded(tmp_path: Path) -> None:
    data = with_change(["area"], {"shape": "cross", "radius": 2})

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.area == Area(shape=AreaShape.CROSS, radius=2)


def test_create_zone_effect_is_loaded_and_saved(tmp_path: Path) -> None:
    effect = {"type": "create_zone", "zone_id": "fire", "turns": 2}
    data = with_change(["effects", 0], {"on": {"type": "cells"}, "effect": effect})
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects == (
        SkillEffect(on=CellsInArea(), effect=CreateZoneDef(zone_id="fire", turns=2)),
    )
    assert saved == data


def test_description_defaults_to_empty(tmp_path: Path) -> None:
    data = valid_data()
    del data["description"]

    skill = load_skill(write(tmp_path, "strike.json", data))

    assert skill.description == ""


def test_lose_hp_on_the_user_is_loaded_and_saved(tmp_path: Path) -> None:
    data = valid_data()
    data["effects"].append(
        {
            "on": {"type": "user"},
            "effect": {"type": "lose_hp", "max_hp_percent": 20},
        }
    )
    skill = load_skill(write(tmp_path, "strike.json", data))

    saved = json.loads(save_skill(skill, tmp_path / "out").read_text())

    assert skill.effects[1] == SkillEffect(
        on=SkillUser(), effect=LoseHpDef(max_hp_percent=20)
    )
    assert saved == data
