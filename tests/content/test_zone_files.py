import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import ContentFileError
from src.content.zone_files import load_zone, load_zone_catalog, save_zone
from src.sim.elements import Element
from src.sim.skills import ApplyStatusDef, MaxHpDamageDef
from src.sim.zones import ZoneDef


def valid_data(zone_id: str = "fire") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": zone_id,
        "name": "Fire",
        "description": "Brucia chi entra o resta.",
        "on_enter": [
            {"type": "max_hp_damage", "max_hp_percent": 10, "element": "fire"}
        ],
        "on_stay": [{"type": "apply_status", "status_id": "burn", "turns": 2}],
        "move_cost": 2,
    }


def write(directory: Path, data: Any, name: str = "fire.json") -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(json.dumps(data))
    return path


def test_zone_file_is_read(tmp_path: Path) -> None:
    zone = load_zone(write(tmp_path, valid_data()))

    assert zone == ZoneDef(
        id="fire",
        name="Fire",
        description="Brucia chi entra o resta.",
        on_enter=(MaxHpDamageDef(max_hp_percent=10, element=Element.FIRE),),
        on_stay=(ApplyStatusDef(status_id="burn", turns=2),),
        move_cost=2,
    )


def test_saved_zone_writes_every_field_and_loads_back(tmp_path: Path) -> None:
    zone = load_zone(write(tmp_path, valid_data()))

    path = save_zone(zone, tmp_path / "out")

    assert load_zone(path) == zone
    assert json.loads(path.read_text()) == valid_data()


def test_optional_fields_have_defaults(tmp_path: Path) -> None:
    data = {"schema": 1, "id": "fire", "name": "Fire"}

    assert load_zone(write(tmp_path, data)) == ZoneDef(id="fire", name="Fire")


def changed(field: str, value: Any) -> dict[str, Any]:
    return valid_data() | {field: value}


@pytest.mark.parametrize(
    ("data", "field"),
    [
        # the duration belongs to whoever creates the zone
        (changed("turns", 3), "turns"),
        (changed("move_cost", 0), "move_cost"),
        (changed("on_stay", [{"type": "heal", "max_hp_percent": 150}]), "on_stay[0]"),
        (changed("on_enter", [{"type": "explode"}]), "on_enter[0]"),
        (changed("id", "Fire"), "id"),
    ],
)
def test_invalid_files_report_the_field(
    tmp_path: Path, data: dict[str, Any], field: str
) -> None:
    with pytest.raises(ContentFileError) as caught:
        load_zone(write(tmp_path, data))

    assert caught.value.field == field


def test_catalog_collects_errors(tmp_path: Path) -> None:
    write(tmp_path, valid_data())
    write(tmp_path, changed("move_cost", 0) | {"id": "mud"}, "mud.json")

    zones, errors = load_zone_catalog([tmp_path, tmp_path / "missing"])

    assert [zone.id for zone in zones] == ["fire"]
    assert [error.field for error in errors] == ["move_cost"]


@pytest.mark.parametrize("field", ["on_enter", "on_stay"])
def test_zones_cannot_create_zones(tmp_path: Path, field: str) -> None:
    data = changed(field, [{"type": "create_zone", "zone_id": "fire", "turns": 2}])

    with pytest.raises(ContentFileError) as caught:
        load_zone(write(tmp_path, data))

    assert caught.value.field == f"{field}[0]"
    assert caught.value.reason == "only skills can act on cells"


def test_zone_effects_have_no_recipient(tmp_path: Path) -> None:
    # the unit on the cell receives them; only skills say who receives an effect
    effect = {"type": "heal", "max_hp_percent": 10, "recipient": "self"}

    with pytest.raises(ContentFileError) as caught:
        load_zone(write(tmp_path, changed("on_stay", [effect])))

    assert caught.value.field == "on_stay[0].recipient"
