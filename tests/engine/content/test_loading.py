import json
from pathlib import Path

import pytest

from src.engine.content.errors import ContentErrors
from src.engine.content.loading import (
    Document,
    build_catalog,
    check_documents,
    load_catalog,
    read_documents,
)
from src.engine.defs.base import Team
from tests.engine.helpers import (
    enemies,
    make_catalog,
    scenario,
    skill,
    stats,
    unit,
)

HIT = {"sides": ["enemy"], "effect": {"type": "damage", "power": 100}}


def write(root: Path, kind: str, data: dict, name: str | None = None) -> Path:
    path = root / kind / f"{name or data['id']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"format": 2} | data))
    return path


def errors_of(roots: list[Path]) -> list[str]:
    with pytest.raises(ContentErrors) as raised:
        load_catalog(roots)
    return [str(e) for e in raised.value.errors]


def test_the_catalog_is_the_union_of_the_roots(tmp_path):
    write(tmp_path / "content", "elements", {"id": "fire", "name": "Fire"})
    write(
        tmp_path / "user",
        "resources",
        {
            "id": "ap",
            "name": "AP",
            "max": 10,
            "start": 3,
            "per_turn": 1,
            "all_units": True,
        },
    )
    (tmp_path / "content" / "__pycache__").mkdir()
    catalog = load_catalog([tmp_path / "content", tmp_path / "user"])
    assert list(catalog.elements) == ["fire"] and catalog.resources["ap"].start == 3


def test_every_error_comes_with_file_and_field(tmp_path):
    root = tmp_path / "content"
    fireball = write(
        root,
        "skills",
        {
            "id": "fireball",
            "name": "Fireball",
            "max_distance": 3,
            "area": {"shape": "ball", "radius": 0},
            "effects": [HIT],
        },
    )
    typo = write(
        root,
        "skills",
        {
            "id": "typo",
            "name": "Typo",
            "effects": [
                {"sides": ["enemy"], "effect": {"type": "damage", "powr": 100}}
            ],
        },
    )
    lines = errors_of([root])
    assert f"{fireball}: area.radius: a ball area needs radius >= 1" in lines
    assert any(line.startswith(f"{typo}: effects[0].effect.powr: ") for line in lines)


def test_files_match_their_ids_their_format_and_each_other(tmp_path):
    content, user = tmp_path / "content", tmp_path / "user"
    first = write(content, "elements", {"id": "fire", "name": "Fire"})
    again = write(user, "elements", {"id": "fire", "name": "Fire"})
    renamed = write(content, "elements", {"id": "ice", "name": "Ice"}, name="frost")
    old = content / "elements" / "wind.json"
    old.write_text(json.dumps({"format": 1, "id": "wind", "name": "Wind"}))
    broken = content / "elements" / "earth.json"
    broken.write_text("{")
    lines = errors_of([content, user])
    assert f'{again}: id: id "fire" is already defined in {first}' in lines
    assert f'{renamed}: id: file name "frost" does not match id "ice"' in lines
    assert f"{old}: format: format 1, expected 2" in lines
    assert any(line.startswith(f"{broken}: invalid JSON") for line in lines)


def test_documents_in_memory_load_like_files():
    catalog = make_catalog(
        skills=[skill("attack", enemies({"type": "damage", "power": 100}))]
    )
    assert catalog.skills["attack"].max_distance == 1
    assert catalog.paths[("skills", "attack")] == "skills/attack.json"


def test_documents_that_are_not_objects_or_lack_a_format_are_reported():
    documents = [
        Document("elements", "elements/a.json", [1]),
        Document("elements", "elements/b.json", {"id": "b", "name": "B"}),
    ]
    with pytest.raises(ContentErrors) as raised:
        build_catalog(documents)
    assert [str(e) for e in raised.value.errors] == [
        "elements/a.json: expected a JSON object",
        "elements/b.json: format: format missing, expected 2",
    ]


@pytest.mark.parametrize("value", ["80", True, 100.0])
def test_a_value_of_the_wrong_type_is_a_load_error(value):
    with pytest.raises(ContentErrors) as raised:
        make_catalog(
            units=[{"id": "goblin", "name": "Goblin", "stats": stats(max_hp=value)}]
        )
    assert [(e.path, e.field) for e in raised.value.errors] == [
        ("units/goblin.json", "stats.max_hp")
    ]


@pytest.mark.parametrize("value", [1, "true"])
def test_a_boolean_field_takes_only_a_boolean(value):
    with pytest.raises(ContentErrors) as raised:
        make_catalog(
            statuses=[{"id": "stun", "name": "Stun", "skips_turn": value}],
        )
    assert [(e.path, e.field) for e in raised.value.errors] == [
        ("statuses/stun.json", "skips_turn")
    ]


def test_cells_and_enums_load_from_json_values():
    catalog = make_catalog(
        scenario(
            unit("a"),
            reserve=[unit("r", team=Team.OPPONENT, at=None)],
            objectives=[
                {
                    "id": "win",
                    "result": "victory",
                    "text": "Win",
                    "condition": {"unit_state": "ko", "of": "a"},
                }
            ],
            direction=[
                {
                    "trigger": {"event": "battle_started"},
                    "effects": [
                        {"effect": {"type": "enter", "unit": "r", "cell": (4, 4)}}
                    ],
                }
            ],
        )
    )
    loaded = catalog.scenarios["test"]
    assert loaded.reserve[0].team is Team.OPPONENT
    assert loaded.direction[0].effects[0].effect.cell == (4, 4)


def test_check_documents_returns_what_loads_and_every_error():
    def document(data: dict) -> Document:
        return Document("skills", f"skills/{data['id']}.json", {"format": 2} | data)

    hit = enemies({"type": "damage", "power": 100})
    burn = enemies({"type": "apply_status", "status": "burn", "turns": 2})
    documents = [
        document(skill("attack", hit)),
        document(skill("typo", hit, colour="red")),
        document(skill("scorch", burn)),
    ]
    catalog, errors = check_documents(documents)
    assert list(catalog.skills) == ["attack", "scorch"]
    assert [(e.path, e.field) for e in errors] == [
        ("skills/typo.json", "colour"),
        ("skills/scorch.json", "effects[0].effect.status"),
    ]
    with pytest.raises(ContentErrors) as raised:
        build_catalog(documents)
    assert raised.value.errors == errors


def test_a_file_nested_too_deeply_is_an_invalid_json_error(tmp_path):
    folder = tmp_path / "skills"
    folder.mkdir()
    deep = folder / "deep.json"
    deep.write_text("[" * 100_000)
    documents, errors = read_documents([tmp_path])
    assert documents == []
    assert [(e.path, e.field) for e in errors] == [(str(deep), "")]
    assert errors[0].reason.startswith("invalid JSON")
