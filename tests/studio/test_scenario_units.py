"""Tests of the route that lists the units of a scenario with their sources."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from tests.studio.helpers import open_sampler


def edit_scenario(folder: Path, scenario: str, change) -> None:
    """Rewrites a scenario file of the project, applying `change` to its data."""
    path = folder / "content" / "scenarios" / f"{scenario}.json"
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


def units_of(client: TestClient, scenario: str = "two_vs_two") -> dict:
    response = client.get(f"/api/content/scenarios/{scenario}/units")
    assert response.status_code == 200
    return response.json()


def test_the_units_of_close_quarters_with_their_sources(client: TestClient) -> None:
    open_sampler(client)
    body = units_of(client)
    assert body["revision"] == 1
    assert body["reserve"] == []
    assert [unit["id"] for unit in body["units"]] == [
        "pippo",
        "pluto",
        "paperino",
        "paperina",
    ]
    pippo = body["units"][0]
    assert pippo["index"] == 0
    assert pippo["name"] == "Pippo"
    assert pippo["team"] == "player"
    assert pippo["model"] == "fighter"
    assert pippo["position"] == [1, 1]
    assert pippo["facing"] is None
    assert pippo["problems"] == []
    assert pippo["values"]["stats.attack"] == 20
    assert pippo["values"]["skills"] == ["attack", "poison_dart", "guard", "heal_half"]
    assert pippo["values"]["hp"] == 100
    assert pippo["values"]["resources.ap.max"] == 10
    assert pippo["values"]["boss"] is False
    assert pippo["sources"]["name"] == "scenario"
    assert pippo["sources"]["stats.attack"] == "model"
    assert pippo["sources"]["skills"] == "scenario"
    assert pippo["sources"]["hp"] == "default"
    assert pippo["sources"]["resources.ap.max"] == "every_unit"
    assert pippo["values"].keys() == pippo["sources"].keys()
    assert body["units"][3]["position"] == [2, 1]
    assert body["units"][3]["team"] == "opponent"


def test_a_unit_with_a_missing_model_is_listed_with_its_problem(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit_scenario(
        folder, "two_vs_two", lambda data: data["units"][1].update(unit="ghost")
    )
    body = units_of(client)
    ghost = body["units"][1]
    assert ghost["id"] == "pluto"
    assert ghost["name"] == "Pluto"
    assert ghost["model"] == "ghost"
    assert ghost["position"] == [1, 2]
    assert ghost["values"] == {} and ghost["sources"] == {}
    assert ghost["problems"] == ['unit: unknown unit model "ghost"']
    assert body["units"][0]["problems"] == []
    assert body["units"][0]["values"]["stats.attack"] == 20


def test_a_unit_that_does_not_validate_keeps_the_others(client: TestClient) -> None:
    folder = open_sampler(client)
    edit_scenario(
        folder, "two_vs_two", lambda data: data["units"][1].update(team="nobody")
    )
    body = units_of(client)
    broken = body["units"][1]
    assert broken["index"] == 1
    assert broken["id"] == "pluto"
    assert broken["team"] is None
    assert broken["position"] == [1, 2] and broken["model"] == "fighter"
    assert broken["values"] == {} and broken["sources"] == {}
    assert len(broken["problems"]) == 1
    assert broken["problems"][0].startswith("team: ")
    assert [unit["problems"] for unit in body["units"] if unit["index"] != 1] == [
        [],
        [],
        [],
    ]
    assert body["units"][2]["values"]["name"] == "Paperino"


def test_a_unit_that_is_not_an_object_is_listed_without_an_id(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit_scenario(folder, "two_vs_two", lambda data: data["units"].insert(1, 7))
    body = units_of(client)
    odd = body["units"][1]
    assert odd["index"] == 1 and odd["id"] == "" and odd["name"] == ""
    assert odd["team"] is None and odd["model"] is None and odd["position"] is None
    assert odd["values"] == {} and odd["problems"]
    assert [unit["id"] for unit in body["units"]][2:] == [
        "pluto",
        "paperino",
        "paperina",
    ]


def test_the_reserve_is_listed_apart(client: TestClient) -> None:
    folder = open_sampler(client)
    reinforcement = {"id": "rinforzo", "unit": "fighter", "team": "opponent"}
    edit_scenario(
        folder, "two_vs_two", lambda data: data.update(reserve=[reinforcement])
    )
    body = units_of(client)
    assert len(body["units"]) == 4
    [reserve] = body["reserve"]
    assert reserve["index"] == 0
    assert reserve["id"] == "rinforzo"
    assert reserve["name"] == "Fighter"
    assert reserve["position"] is None
    assert reserve["sources"]["name"] == "model"
    assert reserve["values"]["stats.max_hp"] == 100


def test_a_scenario_that_does_not_load_has_no_units(client: TestClient) -> None:
    folder = open_sampler(client)
    path = folder / "content" / "scenarios" / "two_vs_two.json"
    path.write_text("{ not json")
    assert units_of(client) == {"units": [], "reserve": [], "revision": 2}


def test_an_unknown_scenario_is_404(client: TestClient) -> None:
    open_sampler(client)
    response = client.get("/api/content/scenarios/nowhere/units")
    assert response.status_code == 404
    assert response.json()["error"]["message"] == 'No scenarios named "nowhere"'


def test_resistances_and_resources_a_unit_gives_come_from_the_scenario(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit_scenario(
        folder,
        "two_vs_two",
        lambda data: data["units"][0].update(
            stats={"resistances": {"fire": 50}},
            resources={"ap": {"start": 5}},
            hp=40,
            facing="left",
            boss=True,
        ),
    )
    pippo = units_of(client)["units"][0]
    assert pippo["problems"] == []
    assert pippo["values"].keys() == pippo["sources"].keys()
    assert pippo["values"]["stats.resistances.fire"] == 50
    assert pippo["sources"]["stats.resistances.fire"] == "scenario"
    assert pippo["values"]["resources.ap.start"] == 5
    assert pippo["sources"]["resources.ap.start"] == "scenario"
    assert pippo["sources"]["resources.ap.max"] == "every_unit"
    assert pippo["values"]["hp"] == 40 and pippo["sources"]["hp"] == "scenario"
    assert pippo["values"]["facing"] == "left" and pippo["facing"] == "left"
    assert pippo["values"]["boss"] is True and pippo["sources"]["boss"] == "scenario"
