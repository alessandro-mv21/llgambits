"""Tests of the library operations: new, duplicate, rename, delete and the trash."""

import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.catalog import KINDS
from src.engine.content.writing import format_document
from src.studio.errors import StudioError
from src.studio.templates import MAX_ID_LENGTH, new_id
from src.studio.writes import check_id
from tests.studio.helpers import open_sampler


def project_of(client: TestClient) -> str:
    return client.get("/api/project").json()["path"]


def files_of(folder: Path) -> dict[str, bytes]:
    """Every file of a folder, hidden ones and temporary ones included."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def create(client: TestClient, kind: str, name: str, **extra: object) -> object:
    body = {"project": project_of(client), "name": name} | extra
    return client.post(f"/api/content/{kind}", json=body)


def rename(client: TestClient, kind: str, content_id: str, new: str, apply: bool):
    return client.post(
        f"/api/content/{kind}/{content_id}/rename",
        json={"project": project_of(client), "new_id": new, "apply": apply},
    )


def delete(client: TestClient, kind: str, content_id: str, project: str | None = None):
    return client.request(
        "DELETE",
        f"/api/content/{kind}/{content_id}",
        json={"project": project or project_of(client)},
    )


def restore(client: TestClient, entry: str, project: str | None = None):
    return client.post(
        f"/api/trash/{entry}/restore", json={"project": project or project_of(client)}
    )


def test_every_template_loads_without_problems(client: TestClient) -> None:
    folder = open_sampler(client)
    assert client.get("/api/problems").json() == []
    for kind in KINDS:
        response = create(client, kind, "Brand new")
        assert response.status_code == 200, (kind, response.json())
        body = response.json()
        assert body["id"] == "brand_new" and body["kind"] == kind
        assert body["path"] == f"content/{kind}/brand_new.json"
        assert body["problems"] == []
        assert body["data"]["name"] == "Brand new" and body["data"]["id"] == "brand_new"
        assert body["text"] == format_document(kind, body["data"])
        assert (folder / body["path"]).read_text() == body["text"]
        assert (
            body["revision"] == client.get("/api/project/revision").json()["revision"]
        )
    assert client.get("/api/problems").json() == []

    skill = client.get("/api/content/skills/brand_new").json()["data"]
    assert skill["max_distance"] == 1
    assert skill["effects"][0]["effect"]["type"] == "damage"
    assert skill["effects"][0]["sides"] == ["enemy"]


def test_a_new_scenario_uses_the_first_unit_model_when_there_is_one(
    client: TestClient,
) -> None:
    open_sampler(client)
    create(client, "units", "Zed")
    create(client, "units", "Abe")
    body = create(client, "scenarios", "Duel").json()
    assert body["problems"] == []
    assert [unit["unit"] for unit in body["data"]["units"]] == ["abe"]
    assert body["uses"] == [{"kind": "units", "id": "abe"}]


def test_new_ids_avoid_taken_ones(client: TestClient) -> None:
    assert new_id("Fire Bolt!", set()) == "fire_bolt"
    assert new_id("  --Città d'Oro--  ", set()) == "citta_d_oro"
    assert new_id("Wave_2", set()) == "wave_2"
    assert new_id("", set()) == "content"
    assert new_id("!!!", set()) == "content"
    assert new_id("Fire", {"fire"}) == "fire_2"
    assert new_id("Fire", {"fire", "fire_2", "fire_4"}) == "fire_3"
    assert new_id("", {"content"}) == "content_2"
    long = new_id("x" * 300, set())
    assert long == "x" * 56
    assert len(new_id("x" * 300, {long})) <= 64

    open_sampler(client)
    first = create(client, "skills", "Fire Bolt").json()
    second = create(client, "skills", "Fire Bolt").json()
    assert (first["id"], second["id"]) == ("fire_bolt", "fire_bolt_2")
    assert second["data"]["name"] == "Fire Bolt"
    assert create(client, "skills", "Whatever", id="comet").json()["id"] == "comet"


def test_creating_with_a_taken_or_invalid_id_or_an_unknown_kind_is_refused(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    taken = create(client, "skills", "Another", id="fireball")
    assert taken.status_code == 409
    assert taken.json()["error"]["message"] == "A skill named fireball exists"
    assert taken.json()["error"]["path"] == "content/skills/fireball.json"
    for bad in ("Fire Ball", "", "a-b", "../x", "a\n"):
        invalid = create(client, "skills", "Another", id=bad)
        assert invalid.status_code == 400, bad
        assert invalid.json()["error"]["field"] == "id"
    assert create(client, "gadgets", "Another").status_code == 404
    assert files_of(folder) == before


def test_duplicate_copies_with_a_new_id_and_name(client: TestClient) -> None:
    folder = open_sampler(client)
    source = client.get("/api/content/skills/fireball").json()
    response = client.post(
        "/api/content/skills/fireball/duplicate", json={"project": project_of(client)}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "fireball_copy" and body["path"].endswith("fireball_copy.json")
    assert body["data"] == source["data"] | {
        "id": "fireball_copy",
        "name": "Fireball (copy)",
    }
    assert body["problems"] == []
    assert (folder / body["path"]).read_text() == body["text"]
    assert body["text"] == format_document("skills", body["data"])
    assert (folder / source["path"]).read_text() == source["text"]

    again = client.post(
        "/api/content/skills/fireball/duplicate", json={"project": project_of(client)}
    ).json()
    assert again["id"] == "fireball_copy_2"
    assert again["data"]["name"] == "Fireball (copy)"
    missing = client.post(
        "/api/content/skills/nothing/duplicate", json={"project": project_of(client)}
    )
    assert missing.status_code == 404


def test_an_id_may_have_64_characters_and_not_65(client: TestClient) -> None:
    assert MAX_ID_LENGTH == 64
    check_id("a" * 64, "id")
    with pytest.raises(StudioError) as refused:
        check_id("a" * 65, "id")
    assert refused.value.field == "id"
    open_sampler(client)
    assert rename(client, "skills", "fireball", "a" * 65, apply=True).status_code == 400
    assert rename(client, "skills", "fireball", "a" * 64, apply=True).status_code == 200


@pytest.mark.parametrize("length", [56, 57, 60, 64])
def test_duplicate_of_a_long_id_keeps_the_copy_suffix(
    client: TestClient, length: int
) -> None:
    open_sampler(client)
    long = "f" * length
    assert rename(client, "skills", "fireball", long, apply=True).status_code == 200
    copies = []
    for _ in range(2):
        response = client.post(
            f"/api/content/skills/{long}/duplicate",
            json={"project": project_of(client)},
        )
        assert response.status_code == 200, response.text
        copies.append(response.json()["id"])
    first, second = copies
    assert first.endswith("_copy") and len(first) <= 64
    assert second == f"{first}_2"
    assert first.startswith("f" * 40)


def test_duplicate_of_a_file_that_is_not_json_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    (folder / "content/skills/fireball.json").write_text("{")
    response = client.post(
        "/api/content/skills/fireball/duplicate", json={"project": project_of(client)}
    )
    assert response.status_code == 400
    assert response.json()["error"]["path"] == "content/skills/fireball.json"
    assert not (folder / "content/skills/fireball_copy.json").exists()


def test_rename_dry_run_lists_files_and_the_unreadable_ones_that_name_it(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    broken = folder / "content/passives/burning_mark.json"
    broken.write_text(json.dumps(json.loads(broken.read_text()) | {"oops": 1}))
    other = folder / "content/skills/fireball.json"
    other.write_text(json.dumps(json.loads(other.read_text()) | {"oops": 1}))
    (folder / "content/skills/spark.json").write_text("{")
    before = files_of(folder)
    revision = client.get("/api/project/revision").json()["revision"]

    response = rename(client, "statuses", "burn", "scorch", apply=False)
    assert response.status_code == 200
    body = response.json()
    assert body["files"] == [
        {
            "path": "content/passives/healing_fire.json",
            "kind": "passives",
            "id": "healing_fire",
        }
    ]
    assert body["unreadable"] == [
        {
            "path": "content/passives/burning_mark.json",
            "kind": "passives",
            "id": "burning_mark",
        }
    ]
    assert body["revision"] == revision
    assert files_of(folder) == before


def test_rename_applies_everywhere_and_keeps_the_project_clean(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    assert client.get("/api/problems").json() == []
    old = client.get("/api/content/statuses/burn").json()
    assert old["used_by"]
    revision = client.get("/api/project/revision").json()["revision"]

    response = rename(client, "statuses", "burn", "scorch", apply=True)
    assert response.status_code == 200
    body = response.json()
    assert [file["path"] for file in body["files"]] == [
        f"content/{ref['kind']}/{ref['id']}.json" for ref in old["used_by"]
    ]
    assert body["unreadable"] == []
    assert body["revision"] == client.get("/api/project/revision").json()["revision"]
    assert body["revision"] > revision

    assert not (folder / "content/statuses/burn.json").exists()
    moved = json.loads((folder / "content/statuses/scorch.json").read_text())
    assert moved == json.loads(old["text"]) | {"id": "scorch"}
    assert (folder / "content/statuses/scorch.json").read_text() == format_document(
        "statuses", moved
    )
    assert client.get("/api/problems").json() == []
    assert client.get("/api/content/statuses/burn").status_code == 404
    new = client.get("/api/content/statuses/scorch").json()
    assert new["used_by"] == old["used_by"]
    for text in (path.read_text() for path in (folder / "content").rglob("*.json")):
        assert '"burn"' not in text
    assert [p for p in files_of(folder) if ".tmp" in p] == []


def test_renaming_an_element_rewrites_the_resistance_keys(client: TestClient) -> None:
    folder = open_sampler(client)
    users = client.get("/api/content/elements/fire").json()["used_by"]
    assert users
    assert rename(client, "elements", "fire", "flame", apply=True).status_code == 200
    assert client.get("/api/problems").json() == []
    assert client.get("/api/content/elements/flame").json()["used_by"] == users
    assert '"fire"' not in "".join(
        path.read_text() for path in (folder / "content").rglob("*.json")
    )


@pytest.mark.parametrize("failing_call", [2, 3])
def test_a_failed_rename_leaves_every_file_as_it_was(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, failing_call: int
) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    real_replace = os.replace
    calls = []

    def replace(source: object, target: object) -> None:
        calls.append(target)
        if len(calls) == failing_call:
            raise OSError(28, "No space left on device")
        real_replace(source, target)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "replace", replace)
    response = rename(client, "statuses", "burn", "scorch", apply=True)

    assert response.status_code == 500
    assert len(calls) >= failing_call
    assert files_of(folder) == before
    assert client.get("/api/problems").json() == []
    assert client.get("/api/content/statuses/burn").status_code == 200


def test_a_rename_whose_old_file_cannot_be_removed_is_undone(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    real_unlink = Path.unlink

    def unlink(self: Path, missing_ok: bool = False) -> None:
        if self.name == "burn.json":
            raise PermissionError(13, "Permission denied")
        real_unlink(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", unlink)
    response = rename(client, "statuses", "burn", "scorch", apply=True)

    assert response.status_code == 500
    assert response.json()["error"]["path"] == "content/statuses/burn.json"
    assert files_of(folder) == before


def test_rename_to_a_taken_or_invalid_id_is_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    for apply in (False, True):
        taken = rename(client, "statuses", "burn", "poison", apply)
        assert taken.status_code == 409
        assert taken.json()["error"]["message"] == "A status named poison exists"
        assert taken.json()["error"]["path"] == "content/statuses/poison.json"
        same = rename(client, "statuses", "burn", "burn", apply)
        assert same.status_code == 409
        for bad in ("", "Scorch", "a-b", "a b", "a/b", "..", "a\n"):
            invalid = rename(client, "statuses", "burn", bad, apply)
            assert invalid.status_code == 400, bad
            assert invalid.json()["error"]["field"] == "new_id"
        assert rename(client, "statuses", "nothing", "scorch", apply).status_code == 404
    assert files_of(folder) == before


def test_delete_refuses_while_used_and_names_the_users(client: TestClient) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    users = client.get("/api/content/statuses/burn").json()["used_by"]
    response = delete(client, "statuses", "burn")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["message"] == f"Burn is used by {len(users)} contents"
    assert error["path"] == "content/statuses/burn.json"
    assert error["details"].splitlines() == [f"{u['kind']}/{u['id']}" for u in users]
    assert files_of(folder) == before


def test_delete_moves_to_the_trash_and_restore_brings_it_back(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    created = create(client, "skills", "Temp").json()
    before = files_of(folder)
    revision = client.get("/api/project/revision").json()["revision"]
    assert client.get("/api/trash").json() == []

    response = delete(client, "skills", "temp")
    assert response.status_code == 200
    answer = response.json()
    assert re.fullmatch(r"temp--\d{8}T\d{6}Z\.json", answer["entry"])
    assert answer["revision"] == revision + 1
    assert not (folder / "content/skills/temp.json").exists()
    trashed = folder / ".trash/skills" / answer["entry"]
    assert trashed.read_text() == created["text"]
    assert client.get("/api/content/skills/temp").status_code == 404
    assert client.get("/api/problems").json() == []

    listing = client.get("/api/trash").json()
    assert len(listing) == 1
    item = listing[0]
    assert item["entry"] == answer["entry"]
    assert (item["kind"], item["id"], item["name"]) == ("skills", "temp", "Temp")
    deleted = datetime.fromisoformat(item["deleted_at"])
    assert deleted.tzinfo is not None
    assert abs((datetime.now(UTC) - deleted).total_seconds()) < 60

    restored = restore(client, answer["entry"])
    assert restored.status_code == 200
    view = restored.json()
    assert view["id"] == "temp" and view["text"] == created["text"]
    assert view["revision"] == client.get("/api/project/revision").json()["revision"]
    assert files_of(folder) == before
    assert client.get("/api/trash").json() == []


def test_the_trash_lists_newest_first_and_ignores_strangers(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    skills = folder / ".trash/skills"
    skills.mkdir(parents=True)
    (skills / "old--20260101T000000Z.json").write_text('{"id": "old", "name": "Old"}')
    (skills / "new--20261231T235959Z.json").write_text("{")
    (skills / "notes.txt").write_text("hello")
    (skills / "x--yesterday.json").write_text("{}")
    other = folder / ".trash/statuses"
    other.mkdir()
    (other / "mid--20260601T120000Z.json").write_text('{"name": "Mid"}')
    (folder / ".trash/stray--20260601T120000Z.json").write_text("{}")

    listing = client.get("/api/trash").json()
    assert [(i["entry"], i["kind"], i["id"], i["name"]) for i in listing] == [
        ("new--20261231T235959Z.json", "skills", "new", None),
        ("mid--20260601T120000Z.json", "statuses", "mid", "Mid"),
        ("old--20260101T000000Z.json", "skills", "old", "Old"),
    ]
    assert listing[0]["deleted_at"].startswith("2026-12-31T23:59:59")
    assert client.get("/api/problems").json() == []
    assert client.get("/api/project/revision").json()["revision"] == 1


def test_deleting_twice_in_a_second_keeps_both_entries(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = open_sampler(client)
    moment = datetime(2026, 12, 17, 10, 15, 0, tzinfo=UTC)
    monkeypatch.setattr("src.studio.writes._now", lambda: moment)
    create(client, "skills", "Temp")
    create(client, "statuses", "Temp")
    first = delete(client, "skills", "temp").json()["entry"]
    second = delete(client, "statuses", "temp").json()["entry"]
    assert first == "temp--20261217T101500Z.json"
    assert second == "temp--20261217T101501Z.json"
    create(client, "skills", "Temp")
    third = delete(client, "skills", "temp").json()["entry"]
    assert third == "temp--20261217T101502Z.json"
    assert len(list((folder / ".trash").rglob("*.json"))) == 3
    assert [i["entry"] for i in client.get("/api/trash").json()] == [
        third,
        second,
        first,
    ]


def test_restore_refuses_when_the_id_exists_again(client: TestClient) -> None:
    folder = open_sampler(client)
    create(client, "skills", "Temp")
    entry = delete(client, "skills", "temp").json()["entry"]
    create(client, "skills", "Temp")
    before = files_of(folder)

    response = restore(client, entry)
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["message"] == "A skill named temp exists: rename it first"
    assert error["path"] == "content/skills/temp.json"
    assert files_of(folder) == before


@pytest.mark.parametrize(
    "entry",
    [
        "..",
        "%2E%2E%2Fproject.json",
        "..%2F..%2Fproject.json",
        "..%2F..%2F..%2Fetc%2Fpasswd",
        "%2Fetc%2Fpasswd",
        "temp--20261217T101500Z",
        "temp--20261217T101500Z.json.bak",
        "Temp--20261217T101500Z.json",
        "nothing--20261217T101500Z.json",
        "project.json",
    ],
)
def test_restore_cannot_leave_the_trash(client: TestClient, entry: str) -> None:
    folder = open_sampler(client)
    (folder / ".trash/skills").mkdir(parents=True)
    (folder / ".trash/skills/temp--20261217T101500Z.json.bak").write_text("{}")
    before = files_of(folder)
    response = restore(client, entry)
    assert response.status_code == 404
    assert files_of(folder) == before


@pytest.mark.parametrize(
    "entry",
    [
        "..\\x--20261217T101500Z.json",
        ".--20261217T101500Z.json",
        "..--20261217T101500Z.json",
    ],
)
def test_a_backslash_or_dot_stem_cannot_leave_the_trash(
    client: TestClient, entry: str
) -> None:
    folder = open_sampler(client)
    (folder / ".trash/skills").mkdir(parents=True)
    (folder / ".trash/skills" / entry).write_text("{}")
    before = files_of(folder)
    response = restore(client, entry)
    assert response.status_code == 404
    assert files_of(folder) == before


def test_a_nul_stem_cannot_leave_the_trash(client: TestClient) -> None:
    folder = open_sampler(client)
    before = files_of(folder)
    response = restore(client, "a%00b--20261217T101500Z.json")
    assert response.status_code == 404
    assert files_of(folder) == before


def test_library_operations_for_another_project_are_refused(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    create(client, "skills", "Temp")
    entry = delete(client, "skills", "temp").json()["entry"]
    other = str(folder.parent / "elsewhere")
    before = files_of(folder)
    revision = client.get("/api/project/revision").json()["revision"]

    attempts = [
        client.post("/api/content/skills", json={"project": other, "name": "Mine"}),
        client.post("/api/content/gadgets", json={"project": other, "name": "Mine"}),
        client.post("/api/content/skills/fireball/duplicate", json={"project": other}),
        client.post("/api/content/skills/nothing/duplicate", json={"project": other}),
        client.post(
            "/api/content/statuses/burn/rename",
            json={"project": other, "new_id": "scorch", "apply": True},
        ),
        client.post(
            "/api/content/statuses/burn/rename",
            json={"project": other, "new_id": "scorch", "apply": False},
        ),
        delete(client, "skills", "attack", other),
        delete(client, "skills", "nothing", other),
        restore(client, entry, other),
        restore(client, "nothing", other),
    ]
    for response in attempts:
        assert response.status_code == 409
        assert response.json()["error"]["message"] == "Another project is open: Copy"
    assert files_of(folder) == before
    assert client.get("/api/project/revision").json()["revision"] == revision


def test_a_file_whose_name_is_not_an_id_can_be_deleted_and_restored(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    path = folder / "content/skills/Fire Bolt.json"
    path.write_text(json.dumps({"format": 2, "id": "Fire Bolt", "name": "Fire Bolt"}))
    assert client.get("/api/content/skills/Fire Bolt").status_code == 200

    entry = delete(client, "skills", "Fire Bolt").json()["entry"]
    assert re.fullmatch(r"Fire Bolt--\d{8}T\d{6}Z\.json", entry)
    assert not path.exists()
    listing = client.get("/api/trash").json()
    assert [(i["entry"], i["id"], i["name"]) for i in listing] == [
        (entry, "Fire Bolt", "Fire Bolt")
    ]

    assert restore(client, entry).status_code == 200
    assert path.exists()
    assert client.get("/api/trash").json() == []
