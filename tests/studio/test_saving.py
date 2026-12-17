"""Tests of saving a content: the file written, the answer, and what is refused."""

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.content.writing import content_hash, format_document
from tests.studio.helpers import open_sampler

SKILL = "/api/content/skills/fireball"
FILE = "content/skills/fireball.json"


def save(
    client: TestClient,
    data: dict,
    *,
    base_hash: str | None = None,
    force: bool = False,
    url: str = SKILL,
) -> object:
    """Saves `data` over the content at `url`, from the version now on disk."""
    view = client.get(url).json()
    return client.put(
        url,
        json={
            "project": str(view_project(client)),
            "base_hash": view["hash"] if base_hash is None else base_hash,
            "data": data,
            "force": force,
        },
    )


def view_project(client: TestClient) -> str:
    return client.get("/api/project").json()["path"]


def fireball(client: TestClient) -> dict:
    """The data of the example's `fireball`."""
    return client.get(SKILL).json()["data"]


def test_saving_writes_the_canonical_file_and_returns_the_new_hash_and_revision(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    before = client.get(SKILL).json()
    data = fireball(client) | {"max_distance": 7}
    response = save(client, data)

    assert response.status_code == 200
    text = format_document("skills", data)
    assert (folder / FILE).read_text() == text
    body = response.json()
    assert body["text"] == text
    assert body["data"] == json.loads(text)
    assert body["hash"] == content_hash(text) != before["hash"]
    assert body["revision"] == client.get("/api/project/revision").json()["revision"]
    assert body["revision"] == 2
    assert body["problems"] == []
    assert client.get(SKILL).json() | {"revision": body["revision"]} == body
    assert list(folder.glob("content/skills/*.tmp")) == []
    assert list(folder.glob("content/skills/.*")) == []


def test_a_write_that_fails_leaves_the_file_and_no_temporary_file(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    before = (folder / FILE).read_text()

    def fail(source: object, target: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", fail)
    response = save(client, fireball(client) | {"name": "Mine"})
    assert response.status_code == 500
    assert response.json()["error"]["path"] == FILE
    assert (folder / FILE).read_text() == before
    assert sorted(p.name for p in (folder / "content/skills").iterdir()) == sorted(
        p.name
        for p in (
            Path(__file__).parents[2] / "examples/sampler/content/skills"
        ).iterdir()
    )


def test_a_save_with_errors_is_written_and_reported(client: TestClient) -> None:
    folder = open_sampler(client)
    heavy = "/api/content/skills/heavy_blow"
    data = client.get(heavy).json()["data"] | {"max_distance": -1}
    response = save(client, data, url=heavy)

    assert response.status_code == 200
    body = response.json()
    written = json.loads((folder / "content/skills/heavy_blow.json").read_text())
    assert written["max_distance"] == -1
    assert [p["field"] for p in body["problems"]] == ["max_distance"]
    assert body["summary"] is None
    assert body["sentences"]["effects[0]"] is not None
    assert body["sentences"]["effects[1]"] is not None
    assert body["sentences"]["costs[0]"] is not None


def test_a_half_filled_entry_has_no_sentence(client: TestClient) -> None:
    open_sampler(client)
    data = fireball(client)
    data["effects"].append({"effect": {"type": "damage"}})
    body = save(client, data).json()

    assert body["sentences"]["effects[0]"] is not None
    assert body["sentences"]["effects[1]"] is None
    assert body["problems"] != []


def test_a_stale_base_hash_is_a_conflict_unless_forced(client: TestClient) -> None:
    folder = open_sampler(client)
    stale = client.get(SKILL).json()["hash"]
    other = fireball(client) | {"name": "Elsewhere"}
    (folder / FILE).write_text(json.dumps(other))
    mine = fireball(client) | {"name": "Mine"}

    refused = save(client, mine, base_hash=stale)
    assert refused.status_code == 409
    error = refused.json()["error"]
    assert error["field"] is None and error["path"] == FILE
    assert error["message"] == f"{FILE} changed on disk"
    assert json.loads((folder / FILE).read_text())["name"] == "Elsewhere"

    forced = save(client, mine, base_hash=stale, force=True)
    assert forced.status_code == 200
    assert json.loads((folder / FILE).read_text())["name"] == "Mine"


def test_the_base_hash_is_compared_with_the_file_not_with_the_loaded_state(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    stale = client.get(SKILL).json()["hash"]
    (folder / FILE).write_text(json.dumps(fireball(client) | {"name": "Other"}))
    # No request has refreshed the project since the edit.
    response = client.put(
        SKILL,
        json={"project": str(folder), "base_hash": stale, "data": fireball(client)},
    )
    assert response.status_code == 409


def test_a_save_for_another_project_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    view = client.get(SKILL).json()
    before = (folder / FILE).read_text()
    response = client.put(
        SKILL,
        json={
            "project": str(folder.parent / "elsewhere"),
            "base_hash": view["hash"],
            "data": view["data"] | {"name": "Mine"},
        },
    )
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["path"] == FILE and error["field"] is None
    assert error["message"] == "Another project is open: Copy"
    assert (folder / FILE).read_text() == before


def test_another_project_is_refused_before_the_content_is_looked_up(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    response = client.put(
        "/api/content/skills/comet",
        json={"project": str(folder.parent / "elsewhere"), "base_hash": "0" * 16}
        | {"data": {"id": "comet"}},
    )
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["message"] == "Another project is open: Copy"
    assert error["path"] == "content/skills/comet.json"


def test_the_id_cannot_change_through_a_save(client: TestClient) -> None:
    folder = open_sampler(client)
    before = (folder / FILE).read_text()
    response = save(client, fireball(client) | {"id": "comet"})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["message"] == "The id changes only through Rename"
    assert error["field"] == "data.id"
    assert (folder / FILE).read_text() == before
    assert not (folder / "content/skills/comet.json").exists()


def test_a_save_without_an_id_is_written_as_it_is(client: TestClient) -> None:
    folder = open_sampler(client)
    data = {"name": "Half"}
    assert save(client, data).status_code == 200
    assert json.loads((folder / FILE).read_text()) == data


def test_a_number_that_is_not_json_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    before = (folder / FILE).read_text()
    view = client.get(SKILL).json()
    body = (
        f'{{"project": {json.dumps(view_project(client))}, '
        f'"base_hash": "{view["hash"]}", "data": {{"id": "fireball", "x": NaN}}}}'
    )
    response = client.put(
        SKILL, content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 400
    assert response.json()["error"]["field"] == "data"
    assert (folder / FILE).read_text() == before


def test_saving_a_missing_file_is_404(client: TestClient) -> None:
    folder = open_sampler(client)
    body = {"project": str(folder), "base_hash": "0" * 16, "data": {"id": "comet"}}
    missing = client.put("/api/content/skills/comet", json=body)
    assert missing.status_code == 404
    assert missing.json()["error"]["path"] == "content/skills/comet.json"
    unknown = client.put("/api/content/gadgets/comet", json=body)
    assert unknown.status_code == 404
    assert not (folder / "content/skills/comet.json").exists()


def test_a_file_deleted_since_the_last_load_is_404(client: TestClient) -> None:
    folder = open_sampler(client)
    view = client.get(SKILL).json()
    # The library still lists it: nothing has refreshed since the deletion.
    (folder / FILE).unlink()
    response = client.put(
        SKILL,
        json={"project": str(folder), "base_hash": view["hash"], "data": view["data"]},
    )
    assert response.status_code == 404
    assert not (folder / FILE).exists()


def test_the_content_view_has_hash_summary_and_sentences(client: TestClient) -> None:
    folder = open_sampler(client)
    view = client.get("/api/content/skills/heavy_blow").json()
    assert view["hash"] == content_hash(view["text"])
    assert view["text"] == (folder / "content/skills/heavy_blow.json").read_text()
    assert isinstance(view["summary"], str) and view["summary"]
    assert set(view["sentences"]) == {"costs[0]", "effects[0]", "effects[1]"}
    assert all(isinstance(s, str) for s in view["sentences"].values())

    element = client.get("/api/content/elements/fire").json()
    assert element["sentences"] == {}


def test_a_file_that_is_not_json_has_no_summary_and_no_sentences(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    (folder / FILE).write_text("{")
    view = client.get(SKILL).json()
    assert view["data"] is None
    assert view["summary"] is None and view["sentences"] == {}
    assert view["hash"] == content_hash("{")


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("PUT", SKILL),
        ("POST", f"{SKILL}/rename"),
        ("POST", f"{SKILL}/duplicate"),
        ("POST", "/api/content/skills"),
        ("DELETE", SKILL),
        ("PUT", "/api/project/settings"),
        ("POST", "/api/trash/temp--20261217T101500Z.json/restore"),
    ],
)
def test_a_write_that_is_not_json_is_refused(
    client: TestClient, method: str, url: str
) -> None:
    """A page of another site can send a form or `text/plain` without asking the
    browser's leave; only a JSON body, which needs a preflight, is accepted."""
    folder = open_sampler(client)
    project = json.dumps({"project": str(folder), "name": "X", "new_id": "x"})
    before = (folder / FILE).read_bytes()
    for content_type in ("text/plain", "application/x-www-form-urlencoded"):
        response = client.request(
            method, url, content=project, headers={"Content-Type": content_type}
        )
        assert response.status_code == 422, (content_type, response.text)
    assert (folder / FILE).read_bytes() == before
    assert not list((folder / "content/skills").glob("x*.json"))
