"""Tests of presentation.json: its state, its routes and its follow-up of renames."""

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.content.writing import content_hash
from tests.studio.helpers import open_sampler

EMPTY = {
    "format": 1,
    "units": {},
    "scenario_units": {},
    "statuses": {},
    "elements": {},
    "zones": {},
}
FILE = "presentation.json"


def files_of(folder: Path) -> dict[str, bytes]:
    """Every file of a folder, hidden ones and temporary ones included."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def project_of(client: TestClient) -> str:
    return client.get("/api/project").json()["path"]


def save(
    client: TestClient,
    data: dict,
    *,
    base_hash: str | None = None,
    force: bool = False,
    project: str | None = None,
):
    """Saves `data` as the presentation, from the version now on disk."""
    return client.put(
        "/api/presentation",
        json={
            "project": project or project_of(client),
            "base_hash": (
                client.get("/api/presentation").json()["hash"]
                if base_hash is None
                else base_hash
            ),
            "data": data,
            "force": force,
        },
    )


def rename(client: TestClient, kind: str, content_id: str, new: str, apply: bool):
    return client.post(
        f"/api/content/{kind}/{content_id}/rename",
        json={"project": project_of(client), "new_id": new, "apply": apply},
    )


def with_burn(**extra: object) -> dict:
    """A presentation that gives the look of the status `burn` and more."""
    return {
        "format": 1,
        "statuses": {"burn": {"colour": "#ff6600", "label": "BRN"}},
    } | extra


def test_no_file_is_an_empty_presentation(client: TestClient) -> None:
    folder = open_sampler(client)
    assert not (folder / FILE).exists()
    response = client.get("/api/presentation")

    assert response.status_code == 200
    assert response.json() == {
        "data": EMPTY,
        "hash": content_hash(""),
        "problems": [],
        "revision": 1,
    }
    assert client.get("/api/problems").json() == []


def test_save_and_read_back(client: TestClient) -> None:
    folder = open_sampler(client)
    before = client.get("/api/presentation").json()
    data = {
        "format": 1,
        "units": {
            "fighter": {"shape": "diamond", "colour": "#3366cc"},
            "mage": {"initials": "MG", "colour": "#aa33cc", "shape": "hexagon"},
        },
        "statuses": {"burn": {"colour": "#ff6600", "label": "BRN", "icon": "flame"}},
    }
    response = save(client, data)

    assert response.status_code == 200
    text = (folder / FILE).read_text()
    assert text == (
        "{\n"
        '  "format": 1,\n'
        '  "units": {\n'
        '    "fighter": {"shape": "diamond", "colour": "#3366cc"},\n'
        '    "mage": {"shape": "hexagon", "colour": "#aa33cc", "initials": "MG"}\n'
        "  },\n"
        '  "statuses": {"burn": {"colour": "#ff6600", "label": "BRN", "icon": "flame"}}\n'
        "}\n"
    )
    body = response.json()
    assert body["hash"] == content_hash(text)
    assert body["revision"] == before["revision"] + 1
    assert body["problems"] == []
    assert body["data"] == EMPTY | data
    assert client.get("/api/presentation").json() == body
    assert client.get("/api/project/revision").json()["revision"] == body["revision"]
    assert client.get("/api/problems").json() == []


def test_the_written_file_does_not_depend_on_the_order_of_the_keys(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    save(client, {"format": 1, "elements": {}, "units": {"a": {"colour": "#000000"}}})
    first = (folder / FILE).read_text()
    save(client, {"units": {"a": {"colour": "#000000"}}, "format": 1})
    assert (folder / FILE).read_text() == first


def test_a_stale_hash_is_a_conflict(client: TestClient) -> None:
    folder = open_sampler(client)
    stale = client.get("/api/presentation").json()["hash"]
    assert save(client, with_burn()).status_code == 200
    before = (folder / FILE).read_text()

    refused = save(client, {"format": 1}, base_hash=stale)
    assert refused.status_code == 409
    error = refused.json()["error"]
    assert error["message"] == "presentation.json changed on disk"
    assert error["path"] == FILE
    assert (folder / FILE).read_text() == before

    forced = save(client, {"format": 1}, base_hash=stale, force=True)
    assert forced.status_code == 200
    assert client.get("/api/presentation").json()["data"] == EMPTY


def test_a_save_for_another_project_is_refused_first(client: TestClient) -> None:
    folder = open_sampler(client)
    refused = save(client, with_burn(), project="/somewhere/else")
    assert refused.status_code == 409
    assert refused.json()["error"]["message"] == "Another project is open: Copy"
    assert not (folder / FILE).exists()


def test_data_that_does_not_validate_is_written_and_listed(client: TestClient) -> None:
    folder = open_sampler(client)
    data = {"format": 1, "statuses": {"burn": {"colour": "orange", "label": "TOOLONG"}}}
    response = save(client, data)

    assert response.status_code == 200
    assert json.loads((folder / FILE).read_text()) == data
    body = response.json()
    assert body["data"] == EMPTY
    assert [(p["path"], p["field"]) for p in body["problems"]] == [
        (FILE, "statuses.burn.colour"),
        (FILE, "statuses.burn.label"),
    ]
    assert body["problems"][0]["kind"] is None
    assert body["problems"][0]["id"] is None
    assert body["problems"] == [
        p for p in client.get("/api/problems").json() if p["path"] == FILE
    ]


def test_not_a_number_is_refused_and_nothing_is_written(client: TestClient) -> None:
    folder = open_sampler(client)
    response = client.put(
        "/api/presentation",
        content=(
            f'{{"project": {json.dumps(project_of(client))}, '
            f'"base_hash": "{content_hash("")}", "force": false, '
            '"data": {"format": 1, "units": {"a": {"initials": NaN}}}}'
        ),
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert not (folder / FILE).exists()


def test_a_broken_presentation_file_still_opens(client: TestClient) -> None:
    folder = open_sampler(client)
    (folder / FILE).write_text(
        json.dumps(
            {
                "format": 1,
                "units": {
                    "fighter": {"shape": "circle"},
                    "mage": {"shape": "star"},
                    "Bad Id": {"shape": "square"},
                },
                "scenario_units": {
                    "two_vs_two": {
                        "pippo": {"initials": "PI"},
                        "pluto": {"initials": "TOOLONG"},
                    },
                    "other": "not a map",
                },
                "statuses": {"burn": {"colour": "#FF0000"}, "poison": {"icon": "drop"}},
                "elements": {"fire": {"label": "FI", "weight": 3}},
                "zones": [],
                "palette": {},
            }
        )
    )
    response = client.get("/api/presentation")

    assert response.status_code == 200
    body = response.json()
    assert body["data"] == EMPTY | {
        "units": {"fighter": {"shape": "circle"}},
        "scenario_units": {"two_vs_two": {"pippo": {"initials": "PI"}}},
        "statuses": {"poison": {"icon": "drop"}},
    }
    assert [problem["field"] for problem in body["problems"]] == [
        "elements.fire.weight",
        "palette",
        "scenario_units.other",
        "scenario_units.two_vs_two.pluto.initials",
        "statuses.burn.colour",
        "units.Bad Id",
        "units.mage.shape",
        "zones",
    ]
    assert {problem["path"] for problem in body["problems"]} == {FILE}
    assert client.get("/api/problems").json() == body["problems"]
    assert client.get("/api/library").status_code == 200


def test_a_file_that_is_not_json_is_a_problem_and_an_empty_presentation(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    (folder / FILE).write_text("{ nope")
    body = client.get("/api/presentation").json()

    assert body["data"] == EMPTY
    assert body["hash"] == content_hash("{ nope")
    assert [(p["path"], p["field"]) for p in body["problems"]] == [(FILE, "")]
    assert "valid JSON" in body["problems"][0]["message"]


def test_the_format_must_be_one(client: TestClient) -> None:
    folder = open_sampler(client)
    (folder / FILE).write_text('{"format": 2, "units": {"a": {}}}')
    body = client.get("/api/presentation").json()

    assert body["data"] == EMPTY | {"units": {"a": {}}}
    assert [p["field"] for p in body["problems"]] == ["format"]


def test_an_external_edit_bumps_the_revision(client: TestClient) -> None:
    folder = open_sampler(client)
    first = client.get("/api/presentation").json()
    (folder / FILE).write_text(json.dumps(with_burn()))
    second = client.get("/api/presentation").json()

    assert second["revision"] == first["revision"] + 1
    assert second["hash"] != first["hash"]
    assert second["data"]["statuses"] == with_burn()["statuses"]

    (folder / FILE).unlink()
    third = client.get("/api/presentation").json()
    assert third["revision"] == second["revision"] + 1
    assert third["data"] == EMPTY


def test_rename_moves_the_look(client: TestClient) -> None:
    folder = open_sampler(client)
    other = {"colour": "#00aa00"}
    assert (
        save(
            client,
            with_burn(
                statuses={
                    "poison": other,
                    "burn": {"colour": "#ff6600"},
                    "focus": other,
                }
            ),
        ).status_code
        == 200
    )
    before = (folder / FILE).read_text()

    plan = rename(client, "statuses", "burn", "scorch", apply=False)
    assert plan.status_code == 200
    assert plan.json()["presentation"] is True
    assert FILE not in [file["path"] for file in plan.json()["files"]]
    assert (folder / FILE).read_text() == before

    applied = rename(client, "statuses", "burn", "scorch", apply=True)
    assert applied.status_code == 200
    assert applied.json()["presentation"] is True
    body = client.get("/api/presentation").json()
    assert list(body["data"]["statuses"]) == ["poison", "scorch", "focus"]
    assert body["data"]["statuses"]["scorch"] == {"colour": "#ff6600"}
    assert body["problems"] == []
    assert body["revision"] == applied.json()["revision"]


@pytest.mark.parametrize(
    ("kind", "old", "new", "where"),
    [
        ("units", "fighter", "knight", ["units"]),
        ("elements", "fire", "flame", ["elements"]),
        ("zones", "ember", "glow", ["zones"]),
        ("scenarios", "two_vs_two", "pairs", ["scenario_units"]),
    ],
)
def test_every_kind_with_a_look_is_renamed_in_its_map(
    client: TestClient, kind: str, old: str, new: str, where: list[str]
) -> None:
    open_sampler(client)
    if kind == "zones":
        client.post(
            "/api/content/zones",
            json={"project": project_of(client), "name": "Ember", "id": old},
        )
    looks = {
        "units": {old: {"shape": "circle"}},
        "elements": {old: {"label": "X"}},
        "zones": {old: {"pattern": "dots"}},
        "scenario_units": {old: {"pippo": {"initials": "PI"}}},
    }
    save(client, {"format": 1} | {name: looks[name] for name in where})
    assert rename(client, kind, old, new, apply=True).status_code == 200
    data = client.get("/api/presentation").json()["data"]
    assert old not in data[where[0]] and new in data[where[0]]


def test_renaming_a_content_without_a_look_leaves_the_file_alone(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    assert save(client, with_burn()).status_code == 200
    before = (folder / FILE).read_text()

    plan = rename(client, "statuses", "poison", "venom", apply=False)
    assert plan.json()["presentation"] is False
    assert rename(client, "statuses", "poison", "venom", apply=True).status_code == 200
    assert (folder / FILE).read_text() == before


@pytest.mark.parametrize("apply", [False, True])
def test_a_presentation_that_is_not_json_is_unreadable_when_it_may_name_the_content(
    client: TestClient, apply: bool
) -> None:
    folder = open_sampler(client)
    broken = '{"format": 1, "statuses": {"burn": {"label": '
    (folder / FILE).write_text(broken)

    body = rename(client, "statuses", "burn", "scorch", apply=apply).json()

    assert body["presentation"] is False
    assert body["unreadable_presentation"] is True
    assert (folder / FILE).read_text() == broken


def test_a_presentation_that_is_not_json_and_does_not_name_it_is_not_reported(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    (folder / FILE).write_text('{"format": 1, "statuses": {"poison": ')

    body = rename(client, "statuses", "burn", "scorch", apply=False).json()

    assert body["presentation"] is False
    assert body["unreadable_presentation"] is False


def test_no_presentation_file_is_made_by_a_rename(client: TestClient) -> None:
    folder = open_sampler(client)
    assert rename(client, "statuses", "burn", "scorch", apply=True).status_code == 200
    assert not (folder / FILE).exists()


def test_a_failure_on_the_content_side_leaves_the_presentation_as_it_was(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    assert save(client, with_burn()).status_code == 200
    before = files_of(folder)
    real_replace = os.replace
    replaced = []

    def replace(source: object, target: object) -> None:
        if Path(str(target)).name == "scorch.json":
            raise OSError(28, "No space left on device")
        replaced.append(Path(str(target)).name)
        real_replace(source, target)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", replace)
    response = rename(client, "statuses", "burn", "scorch", apply=True)

    assert response.status_code == 500
    assert FILE in replaced
    assert files_of(folder) == before
    assert "burn" in client.get("/api/presentation").json()["data"]["statuses"]


def test_delete_keeps_the_look(client: TestClient) -> None:
    folder = open_sampler(client)
    assert save(client, with_burn()).status_code == 200
    before = (folder / FILE).read_text()
    created = client.post(
        "/api/content/statuses",
        json={"project": project_of(client), "name": "Chill", "id": "chill"},
    )
    assert created.status_code == 200
    assert (
        save(client, with_burn(statuses={"chill": {"label": "CH"}})).status_code == 200
    )
    kept = (folder / FILE).read_text()
    assert kept != before

    deleted = client.request(
        "DELETE",
        "/api/content/statuses/chill",
        json={"project": project_of(client)},
    )
    assert deleted.status_code == 200
    assert (folder / FILE).read_text() == kept
    assert client.get("/api/presentation").json()["data"]["statuses"] == {
        "chill": {"label": "CH"}
    }

    restored = client.post(
        f"/api/trash/{deleted.json()['entry']}/restore",
        json={"project": project_of(client)},
    )
    assert restored.status_code == 200
    assert (folder / FILE).read_text() == kept
