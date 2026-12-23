"""Tests of the battle sessions and their routes."""

import json
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.battle import Battle
from src.engine.controller import CONTROLLERS
from tests.studio.helpers import (
    BASIC,
    MANUAL,
    call,
    end_turn,
    open_sampler,
    play,
    start,
    view,
)


def test_controllers(client: TestClient) -> None:
    open_sampler(client)
    assert client.get("/api/controllers").json() == ["basic"]


def test_create_manual_battle(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    assert battle["scenario"] == "two_vs_two"
    assert battle["seed"] == 7
    assert battle["controllers"] == MANUAL
    assert battle["due"] == "manual"
    assert battle["cursor"] == 0 and battle["total"] == 0
    state = battle["state"]
    assert state["board"]["width"] == 5
    assert state["outcome"] is None
    turn = state["turn"]
    assert turn["unit"] == "pippo"
    # The forecast starts after the turn in progress.
    assert [e["key"] for e in battle["forecast"][:4]] == [
        "pluto",
        "paperino",
        "paperina",
        "pippo",
    ]
    assert battle["forecast"][0] == {
        "key": "pluto",
        "unit": "pluto",
        "charge_skill": None,
    }
    assert len(battle["forecast"]) == 12
    unit = next(u for u in state["units"] if u["id"] == turn["unit"])
    assert unit["status"] == "on_field"
    assert unit["resources"]["ap"] == {"value": 4, "max": 10}
    assert unit["hp"] == unit["max_hp"] == 100
    commands = battle["commands"]
    assert commands["moves"] and commands["end_turn"][0] == unit["facing"]
    attack = next(s for s in commands["skills"] if s["skill"] == "attack")
    assert attack["name"] == "Attack" and attack["problem"] is None
    aim = attack["aims"][0]
    assert aim["target"] is None and aim["area"] == [aim["aim"]]
    recipient = aim["recipients"][0]
    assert recipient["direction"] in ("front", "side", "back")
    assert {u["id"] for u in state["units"]} == {
        "pippo",
        "pluto",
        "paperino",
        "paperina",
    }


def test_command_advances(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    first = battle["state"]["turn"]
    response = play(client, folder, battle, end_turn(battle))
    assert response.status_code == 200
    after = response.json()
    assert after["cursor"] == 1 and after["total"] == 1
    assert after["state"]["turn"]["unit"] != first["unit"]
    assert after["id"] == battle["id"]
    assert view(client, folder, battle) == after


def test_illegal_command_422(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    wrong = next(
        u["id"]
        for u in battle["state"]["units"]
        if u["id"] != battle["state"]["turn"]["unit"]
    )
    response = play(
        client, folder, battle, {"type": "end_turn", "unit": wrong, "facing": None}
    )
    assert response.status_code == 422
    turn = battle["state"]["turn"]["unit"]
    assert response.json()["error"]["message"] == (
        f'"{wrong}" is not the unit in turn ("{turn}")'
    )
    assert view(client, folder, battle)["cursor"] == 0


def test_step_controller_and_manual_409(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(
        client, folder, controllers={"player": "basic", "opponent": "manual"}
    )
    first = battle["state"]["turn"]["unit"]
    team = next(u["team"] for u in battle["state"]["units"] if u["id"] == first)
    # Step until the team that is manual is due.
    while team == "player":
        battle = call(client, folder, "POST", f"/{battle['id']}/step").json()
        assert battle["cursor"] == battle["total"]
        first = battle["state"]["turn"]["unit"]
        team = next(u["team"] for u in battle["state"]["units"] if u["id"] == first)
        assert battle["due"] == ("controller" if team == "player" else "manual")
    assert battle["commands"]["end_turn"]
    response = call(client, folder, "POST", f"/{battle['id']}/step")
    assert response.status_code == 409
    assert response.json()["error"]["message"] == "It is a manual team's turn"


def test_run_stops_when_over(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, controllers=BASIC)
    assert battle["due"] == "controller" and battle["commands"]["moves"] == []
    response = call(client, folder, "POST", f"/{battle['id']}/run")
    assert response.status_code == 200
    done = response.json()
    assert done["due"] == "over"
    assert done["state"]["outcome"]["result"] in ("victory", "defeat", "draw")
    assert done["state"]["turn"] is None
    assert done["total"] == done["cursor"] > 0
    assert done["commands"] == {"moves": [], "skills": [], "end_turn": []}
    assert call(client, folder, "POST", f"/{battle['id']}/step").status_code == 409


def test_run_stops_at_a_manual_team(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(
        client, folder, controllers={"player": "manual", "opponent": "basic"}
    )
    done = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert done["due"] == "manual" and done["cursor"] == 0
    second = play(client, folder, battle, end_turn(battle)).json()
    third = play(client, folder, second, end_turn(second)).json()
    assert third["state"]["turn"]["unit"] == "paperino"
    done = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert done["due"] == "manual" and done["cursor"] > 3
    assert done["state"]["turn"]["unit"] == "pippo"


def test_goto_and_redo(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, controllers=BASIC)
    steps = [
        call(client, folder, "POST", f"/{battle['id']}/step").json() for _ in range(3)
    ]
    back = call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    assert back.status_code == 200
    assert back.json() == {**battle, "total": 3}
    for expected in steps:
        redone = call(client, folder, "POST", f"/{battle['id']}/step").json()
        assert redone == {**expected, "total": 3}
    for index in (4, -1):
        response = call(
            client, folder, "POST", f"/{battle['id']}/goto", json={"index": index}
        )
        assert response.status_code == 422
        assert response.json()["error"]["field"] == "index"


def test_run_goes_through_stored_commands(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(
        client, folder, controllers={"player": "manual", "opponent": "basic"}
    )
    play(client, folder, battle, end_turn(battle))
    ahead = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert ahead["due"] == "manual"
    last = ahead["cursor"]
    call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    again = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert again["cursor"] == last and again["total"] == last
    assert again["state"] == ahead["state"]


def test_new_command_discards_future(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    first = play(client, folder, battle, end_turn(battle)).json()
    play(client, folder, first, end_turn(first))
    back = call(
        client, folder, "POST", f"/{battle['id']}/goto", json={"index": 1}
    ).json()
    assert back["cursor"] == 1 and back["total"] == 2
    refused = play(client, folder, back, {"type": "end_turn", "unit": "ghost"})
    assert refused.status_code == 422
    assert view(client, folder, battle)["total"] == 2
    replaced = play(client, folder, back, end_turn(back)).json()
    assert replaced["cursor"] == 2 and replaced["total"] == 2
    again = call(
        client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0}
    ).json()
    cut = play(client, folder, again, end_turn(again)).json()
    assert cut["cursor"] == 1 and cut["total"] == 1


def test_disabled_skill_reason(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    unit = battle["state"]["turn"]["unit"]
    heal = {"type": "skill", "unit": unit, "skill": "heal_half", "aim": None}
    heal_aim = next(
        s for s in battle["commands"]["skills"] if s["skill"] == "heal_half"
    )["aims"][0]["aim"]
    after = play(client, folder, battle, {**heal, "aim": heal_aim}).json()
    attack = next(s for s in after["commands"]["skills"] if s["skill"] == "attack")
    assert attack["problem"] == f'"{unit}" has already acted'
    assert attack["aims"] == []
    assert len(after["commands"]["skills"]) == 4


def test_gridless_duel(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="duel")
    state = battle["state"]
    assert state["board"] is None
    assert all(u["position"] is None and u["facing"] is None for u in state["units"])
    assert battle["commands"]["moves"] == []
    assert battle["commands"]["end_turn"] == [None]
    attack = next(s for s in battle["commands"]["skills"] if s["skill"] == "attack")
    aim = attack["aims"][0]
    assert aim["aim"] is None and aim["target"] in ("pippo", "paperino")
    assert aim["area"] == []
    assert aim["recipients"] == [{"unit": aim["target"], "direction": None}]
    command = {
        "type": "skill",
        "unit": state["turn"]["unit"],
        "skill": "attack",
        "target": aim["target"],
    }
    assert play(client, folder, battle, command).status_code == 200


def test_unplayable_scenario_422(client: TestClient) -> None:
    folder = open_sampler(client)
    path = folder / "content" / "scenarios" / "duel.json"
    data = json.loads(path.read_text())
    data["units"][0]["unit"] = "ghost"
    path.write_text(json.dumps(data))
    response = client.post(
        "/api/battles",
        params={"project": str(folder)},
        json={"scenario": "duel", "seed": 1, "controllers": MANUAL},
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("content/scenarios/duel.json")
    missing = client.post(
        "/api/battles",
        params={"project": str(folder)},
        json={"scenario": "nothing", "seed": 1, "controllers": MANUAL},
    )
    assert missing.status_code == 404


def test_unknown_controller_422(client: TestClient) -> None:
    folder = open_sampler(client)
    response = client.post(
        "/api/battles",
        params={"project": str(folder)},
        json={
            "scenario": "duel",
            "seed": 1,
            "controllers": {"player": "genius", "opponent": "manual"},
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "controllers.player"


def test_other_project_409(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    response = client.get(
        f"/api/battles/{battle['id']}", params={"project": "/elsewhere"}
    )
    assert response.status_code == 409
    assert response.json()["error"]["message"] == "Another project is open: Copy"
    response = client.post(
        "/api/battles",
        params={"project": "/elsewhere"},
        json={"scenario": "duel", "seed": 1, "controllers": MANUAL},
    )
    assert response.status_code == 409


def test_sessions_dropped_on_close(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    assert call(client, folder, "GET", f"/{battle['id']}").status_code == 200
    reopened = client.post("/api/project/open", json={"path": str(folder)})
    assert reopened.status_code == 200
    assert call(client, folder, "GET", f"/{battle['id']}").status_code == 404
    second = start(client, folder)
    assert call(client, folder, "DELETE", f"/{second['id']}").status_code == 204
    assert call(client, folder, "GET", f"/{second['id']}").status_code == 404


def test_same_seed_same_battle(client: TestClient) -> None:
    folder = open_sampler(client)
    runs = []
    for _ in range(2):
        battle = start(client, folder, controllers=BASIC)
        done = call(client, folder, "POST", f"/{battle['id']}/run").json()
        runs.append({**done, "id": None})
    assert runs[0] == runs[1]


def test_a_failing_controller_keeps_the_last_good_state(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, controllers=BASIC)
    call(client, folder, "POST", f"/{battle['id']}/step")
    expected = view(client, folder, battle)

    def broken(state):
        raise RuntimeError("boom")

    monkeypatch.setitem(CONTROLLERS, "basic", broken)
    response = call(client, folder, "POST", f"/{battle['id']}/step")
    assert response.status_code == 500
    error = response.json()["error"]
    assert "basic" in error["message"] and error["details"] == "boom"
    assert view(client, folder, battle) == expected


@pytest.mark.parametrize(
    "scenario", ["two_vs_two", "incendiario", "break_bar", "wiegraf", "duel"]
)
def test_every_example_scenario_can_be_played_out(
    client: TestClient, scenario: str
) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario=scenario, controllers=BASIC)
    while battle["due"] != "over":
        response = call(client, folder, "POST", f"/{battle['id']}/step")
        assert response.status_code == 200
        battle = response.json()
    assert battle["state"]["outcome"] is not None
    assert all(o["text"] for o in battle["state"]["objectives"])
    assert battle["total"] == battle["cursor"]


def add_content(folder: Path, kind: str, data: dict) -> None:
    path = folder / "content" / kind / f"{data['id']}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({"format": 2, **data}))


def give_pippo(folder: Path, skills: list[str]) -> None:
    path = folder / "content" / "scenarios" / "two_vs_two.json"
    data = json.loads(path.read_text())
    data["units"][0]["skills"] = skills
    path.write_text(json.dumps(data))


def unit_of(battle: dict, unit: str = "pippo") -> dict:
    return next(u for u in battle["state"]["units"] if u["id"] == unit)


def use(battle: dict, skill: str) -> dict:
    """The skill of the unit in turn, aimed at the first aim the view offers."""
    option = next(s for s in battle["commands"]["skills"] if s["skill"] == skill)
    return {
        "type": "skill",
        "unit": battle["state"]["turn"]["unit"],
        "skill": skill,
        "aim": option["aims"][0]["aim"],
    }


def test_view_model_max_hp_and_statuses(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    pippo = unit_of(battle)
    assert pippo["model"] == "fighter" and pippo["max_hp"] == 100
    assert pippo["statuses"] == [] and pippo["charging"] is None
    battle = play(client, folder, battle, use(battle, "guard")).json()
    assert unit_of(battle)["statuses"] == [
        {
            "status": "guard",
            "name": "Guard",
            "summary": "A temporary condition with 1 modifier.",
            "description": "Damage taken is halved.",
            "turns": 1,
            "charges": None,
            "source": "pippo",
        }
    ]
    duel = start(client, folder, scenario="incendiario")
    assert unit_of(duel, "boss")["model"] is None
    assert unit_of(duel, "boss")["statuses"] == [
        {
            "status": "mark",
            "name": "Mark",
            "summary": "A temporary condition with 1 modifier and 1 reaction.",
            "description": "Damage taken is doubled; the first hit taken consumes the mark.",
            "turns": None,
            "charges": None,
            "source": None,
        }
    ]


def test_view_tells_what_skills_and_passives_do(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="undertale_froggit")
    frisk = unit_of(battle, "frisk")
    compliment = next(s for s in frisk["skills"] if s["id"] == "compliment")
    assert compliment == {
        "id": "compliment",
        "name": "Compliment",
        "summary": "Gives an enemy 1 Mood within 1 cell.",
        "description": "",
    }
    assert frisk["passives"] == []
    option = next(s for s in battle["commands"]["skills"] if s["skill"] == "compliment")
    assert option["summary"] == compliment["summary"]
    froggit = unit_of(battle, "froggit")
    assert [p["id"] for p in froggit["passives"]] == ["froggit_replies"]
    assert froggit["passives"][0]["summary"] == "A permanent trait with 2 reactions."
    lamps = start(client, folder, scenario="lampmaster")
    free_aim = next(
        s for u in lamps["state"]["units"] for s in u["skills"] if s["id"] == "free_aim"
    )
    assert free_aim["description"].startswith("Shoots any cell of the board")


def test_view_zones(client: TestClient) -> None:
    folder = open_sampler(client)
    add_content(folder, "zones", {"id": "mud", "name": "Mud"})
    add_content(
        folder,
        "skills",
        {
            "id": "mudslide",
            "name": "Mudslide",
            "max_distance": 3,
            "effects": [
                {
                    "to": "cells",
                    "effect": {"type": "create_zone", "zone": "mud", "turns": 2},
                }
            ],
        },
    )
    give_pippo(folder, ["attack", "mudslide"])
    battle = start(client, folder)
    assert battle["state"]["zones"] == []
    mud = next(s for s in battle["commands"]["skills"] if s["skill"] == "mudslide")
    cell = mud["aims"][0]["aim"]
    battle = play(client, folder, battle, use(battle, "mudslide")).json()
    assert battle["state"]["zones"] == [
        {"zone": "mud", "name": "Mud", "cell": cell, "turns": 2, "source": "pippo"}
    ]


def test_view_charging_and_forecast(client: TestClient) -> None:
    folder = open_sampler(client)
    add_content(
        folder,
        "skills",
        {
            "id": "bolt",
            "name": "Bolt",
            "max_distance": 5,
            "charge_speed": 400,
            "effects": [
                {"effect": {"type": "damage", "power": 100}, "sides": ["enemy"]}
            ],
        },
    )
    give_pippo(folder, ["attack", "bolt"])
    battle = start(client, folder)
    battle = play(client, folder, battle, use(battle, "bolt")).json()
    assert unit_of(battle)["charging"] == {"skill": "bolt", "name": "Bolt"}
    charges = [e for e in battle["forecast"] if e["charge_skill"] is not None]
    assert charges
    assert charges[0]["key"].startswith("charge:")
    assert charges[0]["unit"] == "pippo" and charges[0]["charge_skill"] == "bolt"


def break_the_engine_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Makes the next command change a unit and then fail, as an engine bug could."""
    working = Battle.consequences

    def broken(self: Battle) -> None:
        monkeypatch.setattr(Battle, "consequences", working)
        self.state.units["pluto"].hp = 1
        raise RuntimeError("engine bug")

    monkeypatch.setattr(Battle, "consequences", broken)


def test_an_engine_error_leaves_the_session_as_it_was(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    battle = play(client, folder, battle, end_turn(battle)).json()
    expected = view(client, folder, battle)
    break_the_engine_once(monkeypatch)
    with pytest.raises(RuntimeError, match="engine bug"):
        play(client, folder, battle, end_turn(battle))
    assert view(client, folder, battle) == expected
    assert play(client, folder, battle, end_turn(battle)).status_code == 200


def test_a_controller_hitting_an_engine_error_leaves_the_session_as_it_was(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, controllers=BASIC)
    call(client, folder, "POST", f"/{battle['id']}/step")
    expected = view(client, folder, battle)
    break_the_engine_once(monkeypatch)
    response = call(client, folder, "POST", f"/{battle['id']}/step")
    assert response.status_code == 500
    assert view(client, folder, battle) == expected
    assert call(client, folder, "POST", f"/{battle['id']}/step").status_code == 200


def test_a_session_is_used_by_one_request_at_a_time(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    session = client.app.state.workspace.battles.get(battle["id"])
    answers: list[int] = []

    def ask() -> None:
        answers.append(call(client, folder, "GET", f"/{battle['id']}").status_code)

    with session.lock:
        thread = threading.Thread(target=ask)
        thread.start()
        thread.join(timeout=0.3)
        assert thread.is_alive() and answers == []
    thread.join(timeout=5)
    assert answers == [200]
