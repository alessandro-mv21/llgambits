"""The browser adapter delegates decisions and content validation to Python."""

import copy

import pytest
from fastapi.testclient import TestClient

from src.content.files import CONTENT_ROOT
from src.content.scenario_files import scenario_to_data
from src.sim.commands import UseSkillCommand
from src.web.app import create_app
from src.web.session import ArenaSession


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(user_root=tmp_path / "user")) as client:
        yield client


def begin(client):
    result = client.post("/api/session").json()
    return result, {"X-Session": result["token"]}


def test_session_isolation_and_revision(client):
    first, headers = begin(client)
    other, other_headers = begin(client)
    data = {"action": "end", "revision": first["revision"]}
    response = client.post("/api/command", json=data, headers=headers)
    assert response.status_code == 200
    assert response.json()["revision"] == first["revision"] + 1
    assert (
        client.post("/api/state", json={}, headers=other_headers).json()["battle"]
        == other["battle"]
    )
    assert client.post("/api/command", json=data, headers=headers).status_code == 400
    assert client.post("/api/state", json={}).status_code == 401


def test_commands_match_engine_and_preview_is_read_only(tmp_path):
    session = ArenaSession(user_root=tmp_path)
    actor = session.current_unit_id
    skill_id, aims = next(
        (key, cells) for key, cells in session.skill_targets().items() if cells
    )
    cell = aims[0]
    before = copy.deepcopy(session.state)
    session.preview(
        {
            "revision": session.revision,
            "skill": skill_id,
            "cell": {"x": cell.x, "y": cell.y},
        }
    )
    assert session.state == before
    direct = ArenaSession(user_root=tmp_path)
    events = direct.execute(
        UseSkillCommand(actor_id=actor, skill_id=skill_id, target_position=cell),
        revision=direct.revision,
    )
    response = session.command(
        {
            "action": "skill",
            "revision": session.revision,
            "skill": skill_id,
            "cell": {"x": cell.x, "y": cell.y},
        }
    )
    assert session.state == direct.state
    assert [e["type"] for e in response["events"]] == [type(e).__name__ for e in events]
    assert response["battle"]["units"] == direct.snapshot()["battle"]["units"]


def test_illegal_command_does_not_change_state(client):
    initial, headers = begin(client)
    response = client.post(
        "/api/command",
        headers=headers,
        json={
            "revision": initial["revision"],
            "action": "move",
            "cell": {"x": -1, "y": -1},
        },
    )
    assert response.status_code == 400
    state = client.post("/api/state", headers=headers, json={}).json()
    assert state["battle"] == initial["battle"]
    assert state["revision"] == initial["revision"]


def test_empty_catalog_and_arbitrary_scenario(tmp_path):
    with TestClient(create_app(tmp_path / "empty", tmp_path / "user")) as client:
        initial, headers = begin(client)
        assert initial["battle"] is None
        assert initial["catalog"]["scenarios"] == []
        source = ArenaSession(CONTENT_ROOT, tmp_path / "unused")
        draft = scenario_to_data(source.scenario)
        draft["id"] = "entirely_new"
        for i, unit in enumerate(draft["units"]):
            unit["id"] = f"new_unit_{i}"
            unit["skills"] = []
        draft["zones"] = []
        result = client.post(
            "/api/start",
            headers=headers,
            json={"draft": draft, "revision": initial["revision"]},
        )
        assert result.status_code == 200
        assert result.json()["battle"]["scenario"]["id"] == "entirely_new"
        assert len(result.json()["battle"]["units"]) == len(draft["units"])


def test_create_content_assign_and_play(client, tmp_path):
    initial, headers = begin(client)
    draft = copy.deepcopy(initial["catalog"]["skills"][0]["data"])
    draft["id"] = "new_skill"
    draft["name"] = "A completely new skill"
    result = client.post(
        "/api/save",
        headers=headers,
        json={
            "kind": "skills",
            "draft": draft,
            "is_new": True,
            "revision": initial["revision"],
        },
    )
    assert result.status_code == 200
    assert (tmp_path / "user" / "skills" / "new_skill.json").is_file()
    scenario = copy.deepcopy(initial["battle"]["scenario"])
    scenario["id"] = "new_scenario"
    for unit in scenario["units"]:
        unit["skills"] = ["new_skill"]
    result = client.post(
        "/api/start",
        headers=headers,
        json={"draft": scenario, "revision": initial["revision"]},
    )
    assert result.status_code == 200
    assert all(u["skills"] == ["new_skill"] for u in result.json()["battle"]["units"])
    # Saving content does not replace definitions in an already running battle.
    draft["name"] = "Changed later"
    client.post(
        "/api/save",
        headers=headers,
        json={
            "kind": "skills",
            "draft": draft,
            "is_new": False,
            "revision": result.json()["revision"],
        },
    )
    state = client.post("/api/state", headers=headers, json={}).json()
    assert state["battle"]["skills"]["new_skill"]["name"] == "A completely new skill"


def test_project_content_and_paths_are_protected(client):
    initial, headers = begin(client)
    item = initial["catalog"]["skills"][0]["data"]
    for operation, payload in [
        ("save", {"draft": item, "is_new": False}),
        ("delete", {"id": item["id"]}),
        ("delete", {"id": "../../outside"}),
        ("save", {"draft": {**item, "id": "../outside"}, "is_new": True}),
    ]:
        result = client.post(
            f"/api/{operation}",
            headers=headers,
            json={"kind": "skills", "revision": initial["revision"], **payload},
        )
        assert result.status_code == 400
    assert client.get("/static/../../pyproject.toml").status_code == 404


def test_static_app_uses_no_nicegui(client):
    result = client.get("/")
    assert result.status_code == 200
    assert "NICEGUI" not in result.text
    assert "frame-ancestors 'none'" in result.headers["content-security-policy"]
    assert client.get("/static/app.js").status_code == 200
