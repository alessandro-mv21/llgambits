import json
from pathlib import Path

import pytest

from src.engine.content.loading import DEFAULT_ROOTS, read_documents
from src.engine.content.refs import rename_references

FIXTURES = Path(__file__).parents[1] / "fixtures" / "content"


STATS = {"max_hp": 10, "attack": 1, "defence": 1, "speed": 100}
HEAL = {"to": "bearer", "effect": {"type": "heal", "max_hp_percent": 10}}


def skill(*effects: dict) -> dict:
    entries = [{"sides": ["enemy"], **effect} for effect in effects]
    return {"format": 2, "id": "s", "name": "S", "max_distance": 1, "effects": entries}


def test_renaming_a_status_updates_every_reference():
    documents, _ = read_documents(DEFAULT_ROOTS)
    changed = {}
    for document in documents:
        result = rename_references(
            document.kind, document.data, "statuses", "burn", "scorch"
        )
        if result is not None:
            changed[Path(document.path).stem] = (document.data, result)
    assert set(changed) == {"burning_mark", "healing_fire"}
    before, after = changed["burning_mark"]
    status = after["reactions"][0]["effects"][0]["effect"]["status"]
    assert status == "scorch"
    before_text = json.dumps(before).replace('"burn"', '"scorch"')
    assert json.dumps(after) == before_text
    _, after = changed["healing_fire"]
    assert after["reactions"][0]["condition"] == {"has_status": "scorch", "of": "other"}


def test_renaming_reaches_triggers_charges_and_removals():
    document = {
        "format": 2,
        "id": "p",
        "name": "P",
        "reactions": [
            {
                "trigger": {"event": "status_applied", "status": "old"},
                "condition": {
                    "compare": {"quantity": "charges", "status": "old", "of": "bearer"},
                    "op": ">",
                    "value": 1,
                },
                "effects": [
                    {
                        "to": "bearer",
                        "effect": {
                            "type": "remove_charges",
                            "status": "old",
                            "amount": 1,
                        },
                    },
                    {
                        "to": "bearer",
                        "effect": {"type": "remove_status", "status": "other"},
                    },
                ],
            }
        ],
    }
    result = rename_references("passives", document, "statuses", "old", "new")
    assert isinstance(result, dict)
    reaction = result["reactions"][0]
    assert reaction["trigger"]["status"] == "new"
    assert reaction["condition"]["compare"]["status"] == "new"
    assert reaction["effects"][0]["effect"]["status"] == "new"
    assert reaction["effects"][1]["effect"]["status"] == "other"
    assert document["reactions"][0]["trigger"]["status"] == "old"


def test_the_document_keeps_its_keys_in_the_order_they_have():
    document = skill({"effect": {"type": "apply_status", "status": "old", "turns": 2}})
    document = {"effects": document.pop("effects"), **document}
    result = rename_references("skills", document, "statuses", "old", "new")
    assert isinstance(result, dict)
    assert list(result) == list(document)
    assert result["effects"][0]["effect"]["status"] == "new"


def test_nothing_to_rename_gives_none():
    document = skill({"effect": {"type": "damage", "power": 100}})
    assert rename_references("skills", document, "statuses", "old", "new") is None
    assert rename_references("skills", document, "elements", "fire", "flame") is None


def test_renaming_an_element_updates_resistances():
    documents, _ = read_documents(DEFAULT_ROOTS)
    fireball = next(d for d in documents if d.path.endswith("fireball.json"))
    result = rename_references("skills", fireball.data, "elements", "fire", "flame")
    assert isinstance(result, dict)
    assert result["effects"][0]["effect"]["element"] == "flame"

    passive = {
        "format": 2,
        "id": "p",
        "name": "P",
        "modifiers": [
            {"stat": "resistance.fire", "op": "add", "value": 10},
            {"stat": "resistance.ice", "op": "add", "value": 10},
            {"stat": "attack", "op": "add", "value": 1},
        ],
        "reactions": [
            {
                "trigger": {"event": "hit_taken"},
                "condition": {"hit": {"element": "fire"}},
                "effects": [HEAL],
            }
        ],
    }
    result = rename_references("passives", passive, "elements", "fire", "flame")
    assert isinstance(result, dict)
    stats = [m["stat"] for m in result["modifiers"]]
    assert stats == ["resistance.flame", "resistance.ice", "attack"]
    assert result["reactions"][0]["condition"] == {"hit": {"element": "flame"}}

    stats_of = {**STATS, "resistances": {"ice": 5, "fire": 50, "wind": 1}}
    model = {"format": 2, "id": "m", "name": "M", "stats": stats_of}
    result = rename_references("units", model, "elements", "fire", "flame")
    assert isinstance(result, dict)
    assert list(result["stats"]["resistances"].items()) == [
        ("ice", 5),
        ("flame", 50),
        ("wind", 1),
    ]
    assert list(model["stats"]["resistances"]) == ["ice", "fire", "wind"]


def test_renaming_a_resource_a_skill_or_a_unit_model_in_a_scenario():
    scenario = {
        "format": 2,
        "id": "sc",
        "name": "Sc",
        "units": [
            {
                "id": "a",
                "team": "player",
                "position": [0, 0],
                "unit": "knight",
                "skills": ["old", "other"],
                "resources": {"ap": {"start": 1}, "old": {"start": 2}},
            }
        ],
    }
    by_skill = rename_references("scenarios", scenario, "skills", "old", "new")
    assert isinstance(by_skill, dict)
    assert by_skill["units"][0]["skills"] == ["new", "other"]
    by_resource = rename_references("scenarios", scenario, "resources", "old", "new")
    assert isinstance(by_resource, dict)
    assert list(by_resource["units"][0]["resources"]) == ["ap", "new"]
    by_model = rename_references("scenarios", scenario, "units", "knight", "paladin")
    assert isinstance(by_model, dict)
    assert by_model["units"][0]["unit"] == "paladin"


def test_renaming_in_a_document_that_does_not_validate_raises():
    with pytest.raises(ValueError, match="cannot read skills"):
        rename_references("skills", {"id": "x"}, "statuses", "a", "b")
    with pytest.raises(ValueError, match="cannot read passives"):
        rename_references("passives", [1], "statuses", "a", "b")


def test_only_content_kinds_can_be_renamed():
    with pytest.raises(ValueError, match="cannot rename who"):
        rename_references("skills", skill(), "who", "other", "x")
