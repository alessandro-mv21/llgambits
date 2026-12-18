"""Tests of the log, the preview, the statistic breakdowns and the stale notice."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from src.engine.events import LOG_ONLY
from tests.studio.helpers import (
    call,
    end_turn,
    open_sampler,
    play,
    start,
    view,
)


def attack(battle: dict) -> dict:
    """The attack of the unit in turn on the first aim the view offers."""
    skill = next(s for s in battle["commands"]["skills"] if s["skill"] == "attack")
    return {
        "type": "skill",
        "unit": battle["state"]["turn"]["unit"],
        "skill": "attack",
        "aim": skill["aims"][0]["aim"],
    }


def preview(client: TestClient, folder: Path, battle: dict, command: dict):
    return call(
        client, folder, "POST", f"/{battle['id']}/preview", json={"command": command}
    )


def test_log_groups_by_command(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    facing = battle["commands"]["end_turn"][0]
    battle = play(client, folder, battle, end_turn(battle)).json()
    battle = play(client, folder, battle, end_turn(battle)).json()
    log = battle["log"]
    assert [g["index"] for g in log] == [None, 0, 1]
    assert log[0]["label"] == "Start" and log[0]["unit"] is None
    assert [g["unit"] for g in log[1:]] == ["pippo", "pluto"]
    assert log[1]["label"] == f"Ends the turn facing {facing}"
    numbers = [event["n"] for group in log for event in group["events"]]
    assert numbers == list(range(len(numbers)))
    assert log[0]["events"][0]["kind"] == "battle_started"
    first = log[1]["events"][0]
    assert set(first) == {
        "n",
        "kind",
        "text",
        "cause",
        "subject",
        "reaction",
        "log_only",
        "data",
        "hit",
    }
    assert first["text"]
    back = call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 1})
    assert [g["index"] for g in back.json()["log"]] == [None, 0]


def test_log_labels_say_the_command(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    unit = battle["state"]["turn"]["unit"]
    move = battle["commands"]["moves"][0]
    battle = play(
        client, folder, battle, {"type": "move", "unit": unit, "path": move["path"]}
    ).json()
    x, y = move["path"][-1]
    assert battle["log"][1]["label"] == f"Moves to ({x}, {y})"
    fireball = {"type": "skill", "unit": "pluto", "skill": "fireball"}
    battle = play(client, folder, battle, end_turn(battle)).json()
    aims = next(s for s in battle["commands"]["skills"] if s["skill"] == "fireball")
    cell = aims["aims"][0]["aim"]
    battle = play(client, folder, battle, {**fireball, "aim": cell}).json()
    assert battle["log"][3]["label"] == f"Fireball at ({cell[0]}, {cell[1]})"
    duel = start(client, folder, scenario="duel")
    target = duel["commands"]["skills"][0]["aims"][0]["target"]
    command = {"type": "skill", "unit": "pippo", "skill": "attack", "target": target}
    duel = play(client, folder, duel, command).json()
    name = "Paperino" if target == "paperino" else "Pippo"
    assert duel["log"][1]["label"] == f"Attack on {name}"


def test_log_nests_reactions(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    battle = play(client, folder, battle, attack(battle)).json()
    group = battle["log"][1]
    by_n = {event["n"]: event for event in group["events"]}
    nested = [e for e in group["events"] if e["reaction"] is not None]
    assert nested
    for event in nested:
        assert by_n[event["reaction"]]["kind"] == "reaction_fired"
    assert any(e["kind"] == "status_applied" for e in nested)


def test_log_only_flag(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    battle = play(client, folder, battle, attack(battle)).json()
    events = [e for g in battle["log"] for e in g["events"]]
    flagged = {e["kind"] for e in events if e["log_only"]}
    assert "reaction_fired" in flagged
    assert flagged <= {kind.value for kind in LOG_ONLY}
    assert all(not e["log_only"] for e in events if e["kind"] == "hit_dealt")


def test_hit_events_carry_the_hit(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    battle = play(client, folder, battle, attack(battle)).json()
    hits = [e for g in battle["log"] for e in g["events"] if e["hit"] is not None]
    assert hits
    assert hits[0]["hit"]["source"] == "incendiario"
    assert hits[0]["hit"]["target"] == "boss"
    assert hits[0]["hit"]["skill"] == "attack"
    assert hits[0]["hit"]["direction"] in ("front", "side", "back")
    assert set(hits[0]["hit"]) == {
        "source",
        "target",
        "skill",
        "direction",
        "critical",
        "element",
        "crit_chance",
        "dodge_chance",
    }


def test_preview_neutral_dice(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    command = attack(battle)
    first = preview(client, folder, battle, command)
    assert first.status_code == 200
    assert preview(client, folder, battle, command).json() == first.json()
    assert view(client, folder, battle) == battle
    result = first.json()
    assert set(result) == {"events", "units"}
    assert result["events"][0]["n"] == len(battle["log"][0]["events"])
    boss = next(u for u in result["units"] if u["id"] == "boss")
    assert boss["hp"] < 70
    hit = next(e for e in result["events"] if e["hit"] is not None)
    assert hit["hit"]["crit_chance"] is not None
    assert hit["hit"]["dodge_chance"] is not None
    # What really happens starts from the same cursor: the preview did not move it.
    played = play(client, folder, battle, command).json()
    assert played["cursor"] == 1


def test_preview_of_an_illegal_command_422(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    response = preview(
        client, folder, battle, {"type": "end_turn", "unit": "pluto", "facing": None}
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"] == (
        '"pluto" is not the unit in turn ("pippo")'
    )


def test_stats_breakdown_route(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    stats = call(client, folder, "GET", f"/{battle['id']}/units/boss/stats").json()
    assert [s["name"] for s in stats] == [
        "max_hp",
        "attack",
        "defence",
        "speed",
        "movement_range",
        "jump",
        "dodge_chance",
        "crit_chance",
        "outgoing_damage",
        "incoming_damage",
        "resistance.fire",
    ]
    by_name = {s["name"]: s for s in stats}
    boss = next(u for u in battle["state"]["units"] if u["id"] == "boss")
    assert by_name["max_hp"]["value"] == boss["max_hp"] == 100
    assert by_name["max_hp"]["parts"] == []
    incoming = by_name["incoming_damage"]
    assert incoming["value"] == incoming["base"] * 2
    assert incoming["parts"] == [
        {
            "source": "status:mark",
            "name": "Mark",
            "op": "mul",
            "value": 200,
            "text": incoming["parts"][0]["text"],
        }
    ]
    assert "200%" in incoming["parts"][0]["text"]


def test_stats_breakdown_follows_the_cursor(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="incendiario")
    played = play(client, folder, battle, attack(battle)).json()
    # The hit consumed the mark and, below half its HP, the boss went into a fury.
    stats = call(client, folder, "GET", f"/{battle['id']}/units/boss/stats").json()
    by_name = {s["name"]: s for s in stats}
    assert by_name["incoming_damage"]["parts"] == []
    assert [p["source"] for p in by_name["attack"]["parts"]] == ["status:fury"]
    boss = next(u for u in played["state"]["units"] if u["id"] == "boss")
    assert by_name["attack"]["value"] > by_name["attack"]["base"]
    assert boss["max_hp"] == by_name["max_hp"]["value"]
    missing = call(client, folder, "GET", f"/{battle['id']}/units/ghost/stats")
    assert missing.status_code == 404


def edit_skill(folder: Path, skill: str, **changes: object) -> None:
    path = folder / "content" / "skills" / f"{skill}.json"
    data = json.loads(path.read_text())
    path.write_text(json.dumps({**data, **changes}))


def test_stale_after_edit(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder)
    assert battle["stale"] is False
    edit_skill(folder, "attack", name="Slash")
    battle = view(client, folder, battle)
    assert battle["stale"] is True
    battle = play(client, folder, battle, end_turn(battle)).json()
    assert battle["cursor"] == 1 and battle["stale"] is True
    skill = next(s for s in battle["commands"]["skills"] if s["skill"] == "attack")
    assert skill["name"] == "Attack"
    # A change to something the scenario does not use leaves the battle fresh.
    other = start(client, folder, scenario="incendiario")
    edit_skill(folder, "blast", name="Burst")
    assert view(client, folder, other)["stale"] is False


def test_stale_when_unplayable(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, scenario="duel")
    path = folder / "content" / "scenarios" / "duel.json"
    path.write_text("{ broken")
    battle = view(client, folder, battle)
    assert battle["stale"] is True
    battle = play(client, folder, battle, end_turn(battle)).json()
    assert battle["cursor"] == 1 and battle["stale"] is True
    call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    assert view(client, folder, battle)["cursor"] == 0


def test_log_of_a_played_out_battle(client: TestClient) -> None:
    folder = open_sampler(client)
    battle = start(client, folder, controllers={"player": "basic", "opponent": "basic"})
    done = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert len(done["log"]) == done["cursor"] + 1
    events = [e for g in done["log"] for e in g["events"]]
    assert [e["n"] for e in events] == list(range(len(events)))
    assert all(e["text"] for e in events)
