"""Tests of the replays of a project: files, checks and replay with changes."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from tests.studio.helpers import (
    BASIC,
    attack,
    call,
    edit_skill,
    end_turn,
    open_sampler_without_replays,
    play,
    start,
)

WEAK_ATTACK = [{"effect": {"type": "damage", "power": 50}, "sides": ["enemy"]}]


def replays(client: TestClient, folder: Path, method: str, path: str = "", **kwargs):
    return client.request(
        method,
        f"/api/replays{path}",
        params={"project": str(folder)} | kwargs.pop("params", {}),
        **kwargs,
    )


def record(client: TestClient, folder: Path, name: str = "first") -> dict:
    """Plays an attack of the sampler's Incendiario and saves the battle."""
    battle = start(client, folder, scenario="incendiario")
    battle = play(client, folder, battle, attack(battle)).json()
    assert battle["cursor"] == 1
    saved = replays(client, folder, "PUT", f"/{name}", json={"battle": battle["id"]})
    assert saved.status_code == 200, saved.text
    return battle


def test_save_and_list(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    assert replays(client, folder, "GET").json() == []
    battle = record(client, folder, "second")
    record(client, folder, "first")
    assert (folder / "replays" / "first.json").is_file()
    listed = replays(client, folder, "GET").json()
    assert [r["name"] for r in listed] == ["first", "second"]
    assert listed[0] == {
        "name": "first",
        "scenario": "incendiario",
        "scenario_name": "Incendiario and the marked boss",
        "seed": battle["seed"],
        "commands": 1,
        "outcome": None,
        "problem": None,
    }


def test_save_saves_up_to_the_cursor(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    battle = record(client, folder)
    call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    saved = replays(
        client, folder, "PUT", "/start", json={"battle": battle["id"]}
    ).json()
    assert saved["commands"] == 0


def test_save_exists_409_and_replace(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    battle = record(client, folder)
    body = {"battle": battle["id"]}
    refused = replays(client, folder, "PUT", "/first", json=body)
    assert refused.status_code == 409
    assert refused.json()["error"]["message"] == "first already exists"
    call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    replaced = replays(
        client, folder, "PUT", "/first", json=body, params={"replace": "true"}
    )
    assert replaced.status_code == 200 and replaced.json()["commands"] == 0
    assert replays(client, folder, "GET").json()[0]["commands"] == 0
    assert [p.name for p in (folder / "replays").iterdir()] == ["first.json"]


def test_bad_name_422(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    battle = start(client, folder)
    response = replays(
        client, folder, "PUT", "/Not%20Ok", json={"battle": battle["id"]}
    )
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "name"
    assert not (folder / "replays").exists()
    gone = replays(client, folder, "PUT", "/ok", json={"battle": "nope"})
    assert gone.status_code == 404


def test_broken_replay_listed(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder, "good")
    (folder / "replays" / "garbled.json").write_text("{ nope")
    (folder / "replays" / "old.json").write_text(json.dumps({"format": 1}))
    listed = replays(client, folder, "GET").json()
    assert [r["name"] for r in listed] == ["garbled", "good", "old"]
    garbled, good, old = listed
    assert garbled["problem"] and garbled["scenario"] is None
    assert garbled["commands"] is None and garbled["seed"] is None
    assert old["problem"].startswith("format: ")
    assert good["problem"] is None and good["commands"] == 1


def test_delete_to_trash(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    assert replays(client, folder, "DELETE", "/first").status_code == 204
    assert not (folder / "replays" / "first.json").exists()
    (trashed,) = (folder / ".trash" / "replays").iterdir()
    assert trashed.name.startswith("first--") and trashed.suffix == ".json"
    assert json.loads(trashed.read_text())["format"] == 2
    assert replays(client, folder, "GET").json() == []
    assert replays(client, folder, "DELETE", "/first").status_code == 404


def test_open_replays_stored_commands(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    battle = start(client, folder, scenario="two_vs_two", controllers=BASIC)
    done = call(client, folder, "POST", f"/{battle['id']}/run").json()
    assert done["state"]["outcome"] is not None
    saved = replays(client, folder, "PUT", "/full", json={"battle": battle["id"]})
    assert saved.json()["outcome"] == done["state"]["outcome"]

    opened = replays(client, folder, "POST", "/full/open").json()
    assert opened["origin"] == "Replay full"
    assert opened["controllers"] == {"player": "manual", "opponent": "manual"}
    assert (opened["cursor"], opened["total"]) == (0, done["cursor"])
    assert opened["scenario"] == "two_vs_two" and opened["seed"] == battle["seed"]
    assert opened["stale"] is False
    reached = call(client, folder, "POST", f"/{opened['id']}/run").json()
    assert reached["cursor"] == reached["total"] == done["cursor"]
    assert reached["state"]["outcome"] == done["state"]["outcome"]
    assert [g["events"] for g in reached["log"]] == [g["events"] for g in done["log"]]


def test_open_uses_the_contents_of_the_replay(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    edit_skill(folder, "attack", name="Slash")
    opened = replays(client, folder, "POST", "/first/open").json()
    assert opened["stale"] is True
    skill = next(s for s in opened["commands"]["skills"] if s["skill"] == "attack")
    assert skill["name"] == "Attack"
    assert replays(client, folder, "POST", "/ghost/open").status_code == 404


def test_open_a_replay_whose_command_is_refused(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    path = folder / "replays" / "first.json"
    data = json.loads(path.read_text())
    data["commands"][0]["command"]["aim"] = [9, 9]
    path.write_text(json.dumps(data))
    opened = replays(client, folder, "POST", "/first/open").json()
    response = call(client, folder, "POST", f"/{opened['id']}/step")
    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith(
        "A command of the history is refused"
    )
    assert call(client, folder, "GET", f"/{opened['id']}").json()["cursor"] == 0


def test_a_broken_replay_cannot_be_opened(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    (folder / "replays").mkdir()
    (folder / "replays" / "bad.json").write_text("{ nope")
    response = replays(client, folder, "POST", "/bad/open")
    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("replays/bad.json ")


def test_check_same_both(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    same = {"status": "same", "index": None, "reason": None, "message": None}
    checked = replays(client, folder, "POST", "/first/check").json()
    assert checked == {"own": same, "current": same}


def test_check_after_edit(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    edit_skill(folder, "attack", effects=WEAK_ATTACK)
    checked = replays(client, folder, "POST", "/first/check").json()
    assert checked["own"]["status"] == "same"
    assert checked["current"] == {
        "status": "diverges",
        "index": 0,
        "reason": "events",
        "message": None,
    }


def test_check_refused_by_the_current_contents(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    edit_skill(folder, "attack", max_distance=0)
    current = replays(client, folder, "POST", "/first/check").json()["current"]
    assert current["status"] == "diverges"
    assert (current["index"], current["reason"]) == (0, "refused")
    assert current["message"]


def test_check_without_scenario(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    scenario = folder / "content" / "scenarios" / "incendiario.json"
    scenario.write_text("{ broken")
    checked = replays(client, folder, "POST", "/first/check").json()
    assert checked["own"]["status"] == "same"
    assert checked["current"]["status"] == "error"
    assert checked["current"]["message"].startswith(
        "content/scenarios/incendiario.json"
    )
    scenario.unlink()
    current = replays(client, folder, "POST", "/first/check").json()["current"]
    assert current["message"] == 'The project has no scenario "incendiario"'


def test_check_all(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder, "kept")
    record(client, folder, "stale")
    (folder / "replays" / "broken.json").write_text("{ nope")
    path = folder / "replays" / "kept.json"
    data = json.loads(path.read_text())
    data["content"]["skills"] = "none"
    path.write_text(json.dumps(data))
    edit_skill(folder, "attack", effects=WEAK_ATTACK)
    checked = replays(client, folder, "POST", "/check").json()
    assert [c["name"] for c in checked] == ["broken", "kept", "stale"]
    broken, kept, stale = checked
    assert broken["own"] == broken["current"]
    assert broken["own"]["status"] == "error"
    assert kept["own"]["message"] == "content: skills: expected a list"
    assert kept["current"]["status"] == "diverges"
    assert stale["own"]["status"] == "same"
    assert stale["current"]["index"] == 0


def test_changes_after_edit(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    edit_skill(folder, "attack", effects=WEAK_ATTACK)
    changes = replays(client, folder, "POST", "/first/changes").json()
    assert changes["index"] == 0 and changes["refused"] is None
    old, new = changes["old_events"], changes["new_events"]
    assert old and new and old != new
    assert old[0]["n"] == new[0]["n"]
    assert old[0]["n"] == len(
        next(g for g in changes["battle"]["log"] if g["index"] is None)["events"]
    )
    battle = changes["battle"]
    assert battle["origin"] == "Replay with changes"
    assert (battle["cursor"], battle["total"]) == (0, 1)
    assert battle["stale"] is False
    assert battle["controllers"] == {"player": "manual", "opponent": "manual"}
    stepped = call(client, folder, "POST", f"/{battle['id']}/step").json()
    assert stepped["cursor"] == 1
    assert stepped["log"][1]["events"] == new


def test_changes_at_start(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    path = folder / "content" / "scenarios" / "incendiario.json"
    data = json.loads(path.read_text())
    data["units"][1]["stats"]["speed"] = 1000
    path.write_text(json.dumps(data))
    changes = replays(client, folder, "POST", "/first/changes").json()
    assert changes["index"] is None and changes["refused"] is None
    assert changes["old_events"] and changes["new_events"]
    assert changes["old_events"] != changes["new_events"]
    assert changes["old_events"][0]["n"] == changes["new_events"][0]["n"] == 0
    battle = changes["battle"]
    assert battle["cursor"] == 0 and battle["total"] <= 1
    assert battle["state"]["turn"]["unit"] == "boss"


def test_changes_refused(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    edit_skill(folder, "attack", max_distance=0)
    changes = replays(client, folder, "POST", "/first/changes").json()
    assert changes["index"] == 0 and changes["refused"]
    assert changes["old_events"] and changes["new_events"] == []
    assert (changes["battle"]["cursor"], changes["battle"]["total"]) == (0, 0)


def test_changes_without_a_difference(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    changes = replays(client, folder, "POST", "/first/changes").json()
    assert changes["index"] is None and changes["refused"] is None
    assert changes["old_events"] == [] and changes["new_events"] == []
    assert (changes["battle"]["cursor"], changes["battle"]["total"]) == (1, 1)


def test_changes_when_the_project_cannot_play_it(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    (folder / "content" / "scenarios" / "incendiario.json").unlink()
    response = replays(client, folder, "POST", "/first/changes")
    assert response.status_code == 422
    assert response.json()["error"]["message"] == (
        'The project has no scenario "incendiario"'
    )


def test_battle_changes(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    battle = start(client, folder, scenario="incendiario")
    battle = play(client, folder, battle, attack(battle)).json()
    battle = play(client, folder, battle, end_turn(battle)).json()
    assert battle["cursor"] == 2
    edit_skill(folder, "attack", effects=WEAK_ATTACK)
    path = f"/{battle['id']}/changes"
    changes = call(client, folder, "POST", path).json()
    assert changes["index"] == 0
    assert changes["old_events"] != changes["new_events"]
    assert changes["battle"]["id"] != battle["id"]
    assert changes["battle"]["origin"] == "Replay with changes"
    # Up to the cursor only: before the attack there is nothing to differ.
    call(client, folder, "POST", f"/{battle['id']}/goto", json={"index": 0})
    before = call(client, folder, "POST", path).json()
    assert before["index"] is None and before["old_events"] == []
    assert before["battle"]["total"] == 0


def test_other_project_409(client: TestClient) -> None:
    folder = open_sampler_without_replays(client)
    record(client, folder)
    for method, path in [
        ("GET", ""),
        ("POST", "/check"),
        ("POST", "/first/open"),
        ("POST", "/first/changes"),
        ("DELETE", "/first"),
    ]:
        response = client.request(
            method, f"/api/replays{path}", params={"project": "/elsewhere"}
        )
        assert response.status_code == 409, (method, path)
        assert response.json()["error"]["path"] == "replays", (method, path)
    assert (folder / "replays" / "first.json").is_file()
