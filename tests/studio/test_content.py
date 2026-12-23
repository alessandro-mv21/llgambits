"""Tests of the tolerant loading of the open project and the routes that read it."""

import json
import os
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.content.loading import ROOT
from src.studio import project as project_module
from src.studio.config import Settings
from src.studio.project import Project, ProjectFile

EXAMPLE_CONTENT = ROOT / "examples" / "sampler" / "content"


def open_sampler(client: TestClient) -> Path:
    """Opens a fresh copy of the example project and gives its folder."""
    response = client.post("/api/projects/example", json={"name": "Copy"})
    assert response.status_code == 200
    return Path(response.json()["path"])


def edit(folder: Path, kind: str, content_id: str, **changes: object) -> None:
    """Rewrites a content file of the project with some fields changed."""
    path = folder / "content" / kind / f"{content_id}.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | changes))


def test_the_revision_route_names_the_project_it_is_about(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    body = client.get("/api/project/revision").json()
    assert body == {"revision": 1, "path": str(folder)}


def library(client: TestClient) -> dict[tuple[str, str], dict]:
    response = client.get("/api/library")
    assert response.status_code == 200
    return {(entry["kind"], entry["id"]): entry for entry in response.json()}


def test_the_library_lists_every_file_with_its_problems(client: TestClient) -> None:
    folder = open_sampler(client)
    summary = client.get("/api/project").json()
    assert summary["name"] == "Copy"
    assert summary["path"] == str(folder)
    assert summary["revision"] == 1 and summary["problems"] == 0
    assert list(summary["counts"]) == [
        "elements",
        "resources",
        "statuses",
        "passives",
        "skills",
        "zones",
        "units",
        "scenarios",
    ]
    on_disk = len(list((EXAMPLE_CONTENT / "skills").glob("*.json")))
    assert summary["counts"]["skills"] == on_disk and summary["counts"]["zones"] == 0

    entries = client.get("/api/library").json()
    assert len(entries) == sum(summary["counts"].values())
    kinds = [entry["kind"] for entry in entries]
    assert kinds == sorted(kinds, key=list(summary["counts"]).index)
    fireball = next(e for e in entries if e["id"] == "fireball")
    assert fireball == {
        "kind": "skills",
        "id": "fireball",
        "path": "content/skills/fireball.json",
        "name": "Fireball",
        "problems": 0,
        "playable": None,
        "unplayable_reason": None,
    }
    scenarios = [e for e in entries if e["kind"] == "scenarios"]
    assert all(e["playable"] is True for e in scenarios)

    edit(folder, "skills", "fireball", colour="red")
    entry = library(client)[("skills", "fireball")]
    assert entry["problems"] == 1 and entry["name"] == "Fireball"
    problems = client.get("/api/problems").json()
    own = [p for p in problems if p["path"] == "content/skills/fireball.json"]
    assert [(p["kind"], p["id"], p["field"]) for p in own] == [
        ("skills", "fireball", "colour")
    ]
    assert {p["path"] for p in problems} == {
        "content/skills/fireball.json",
        "content/scenarios/two_vs_two.json",
    }
    assert client.get("/api/project").json()["problems"] == len(problems)


def test_a_broken_unrelated_file_leaves_a_scenario_playable(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit(folder, "statuses", "stunned", skips_turn="yes")
    scenarios = {k: v for k, v in library(client).items() if k[0] == "scenarios"}
    assert scenarios[("scenarios", "two_vs_two")]["playable"] is True
    assert scenarios[("scenarios", "break_bar")]["playable"] is False
    assert library(client)[("statuses", "stunned")]["problems"] == 1


def test_a_broken_file_a_scenario_uses_makes_it_unplayable_with_the_reason(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit(folder, "skills", "fireball", max_distance="far")
    two_vs_two = library(client)[("scenarios", "two_vs_two")]
    assert two_vs_two["playable"] is False
    reason = two_vs_two["unplayable_reason"]
    assert reason.startswith("content/scenarios/two_vs_two.json: ")
    assert "fireball" in reason
    assert library(client)[("scenarios", "incendiario")]["playable"] is True


def test_a_scenario_whose_own_file_does_not_load_says_why(client: TestClient) -> None:
    folder = open_sampler(client)
    (folder / "content" / "scenarios" / "tower.json").write_text("{")
    edit(folder, "scenarios", "wiegraf", board="big")
    entries = library(client)
    tower = entries[("scenarios", "tower")]
    assert tower["name"] is None and tower["problems"] == 1
    assert tower["playable"] is False
    assert tower["unplayable_reason"].startswith(
        "content/scenarios/tower.json: invalid JSON"
    )
    wiegraf = entries[("scenarios", "wiegraf")]
    assert wiegraf["name"] is not None and wiegraf["playable"] is False
    assert wiegraf["unplayable_reason"].startswith(
        "content/scenarios/wiegraf.json: board: "
    )


def test_invalid_json_and_a_wrong_file_name_and_a_duplicate_id_are_problems(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    skills = folder / "content" / "skills"
    (skills / "broken.json").write_text("{")
    (skills / "mystery.json").write_bytes(b"\xff\xfe")
    shutil.copy(skills / "attack.json", skills / "attack_again.json")
    problems = client.get("/api/problems").json()
    found = {(p["path"], p["id"]): p for p in problems}
    broken = found[("content/skills/broken.json", "broken")]
    assert broken["kind"] == "skills" and broken["message"].startswith("invalid JSON")
    assert ("content/skills/mystery.json", "mystery") in found
    again = found[("content/skills/attack_again.json", "attack_again")]
    assert again["field"] == "id"
    assert again["message"] == 'file name "attack_again" does not match id "attack"'
    assert [(p["path"], p["field"]) for p in problems] == sorted(
        (p["path"], p["field"]) for p in problems
    )
    entries = library(client)
    assert entries[("skills", "attack_again")]["name"] == "Attack"
    assert entries[("skills", "attack_again")]["problems"] == 1
    assert entries[("skills", "broken")]["name"] is None
    assert entries[("skills", "attack")]["problems"] == 0


def test_an_empty_project_and_one_without_content_open_with_no_entries(
    client: TestClient,
) -> None:
    created = client.post("/api/projects", json={"name": "Empty"}).json()
    assert created["problems"] == 0 and set(created["counts"].values()) == {0}
    assert client.get("/api/library").json() == []
    assert client.get("/api/problems").json() == []

    folder = Path(created["path"])
    (folder / "content").rmdir()
    client.get("/api/project")
    assert client.get("/api/library").json() == []

    opened = client.post("/api/project/open", json={"path": str(folder)})
    assert opened.status_code == 200 and opened.json()["problems"] == 0
    assert client.get("/api/library").json() == []


def test_uses_and_used_by(client: TestClient) -> None:
    open_sampler(client)
    skill = client.get("/api/content/skills/mark").json()
    assert skill["uses"] == [{"kind": "statuses", "id": "mark"}]
    assert {"kind": "scenarios", "id": "two_vs_two"} in skill["used_by"]

    attack = client.get("/api/content/skills/attack").json()
    assert {"kind": "scenarios", "id": "incendiario"} in attack["used_by"]
    scenario = client.get("/api/content/scenarios/incendiario").json()
    assert {"kind": "skills", "id": "attack"} in scenario["uses"]
    assert {"kind": "passives", "id": "burning_mark"} in scenario["uses"]
    assert {"kind": "statuses", "id": "mark"} in scenario["uses"]
    assert scenario["used_by"] == []
    kinds = [ref["kind"] for ref in scenario["uses"]]
    order = ["statuses", "passives", "skills"]
    assert kinds == sorted(kinds, key=order.index)

    status = client.get("/api/content/statuses/mark").json()
    assert {"kind": "skills", "id": "mark"} in status["used_by"]
    assert {"kind": "passives", "id": "burning_mark"} in status["used_by"]


def test_a_definition_that_did_not_load_uses_nothing_but_is_still_used(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    edit(folder, "skills", "attack", colour="red")
    attack = client.get("/api/content/skills/attack").json()
    assert attack["uses"] == []
    assert {"kind": "scenarios", "id": "incendiario"} in attack["used_by"]
    assert len(attack["problems"]) == 1
    mark = client.get("/api/content/skills/mark").json()
    assert mark["uses"] != []


def test_a_file_changed_added_or_deleted_on_disk_bumps_the_revision(
    client: TestClient,
) -> None:
    folder = open_sampler(client)

    def revision() -> int:
        return client.get("/api/project/revision").json()["revision"]

    assert revision() == 1 and revision() == 1
    assert client.get("/api/project").json()["revision"] == 1

    edit(folder, "skills", "fireball", name="Big Fireball")
    assert revision() == 2 and revision() == 2
    assert library(client)[("skills", "fireball")]["name"] == "Big Fireball"

    elements = client.get("/api/project").json()["counts"]["elements"]
    added = folder / "content" / "elements" / "testium.json"
    added.write_text(json.dumps({"format": 2, "id": "testium", "name": "Testium"}))
    assert revision() == 3
    assert ("elements", "testium") in library(client)
    assert client.get("/api/project").json()["counts"]["elements"] == elements + 1

    added.unlink()
    assert revision() == 4
    assert ("elements", "testium") not in library(client)

    (folder / "project.json").write_text('{"format": 1, "name": "Renamed"}')
    assert revision() == 5
    assert client.get("/api/project").json()["name"] == "Renamed"

    (folder / "project.json").write_text("{")
    assert revision() == 6
    problems = client.get("/api/problems").json()
    assert problems[0]["path"] == "project.json" and problems[0]["kind"] is None
    assert client.get("/api/project").json()["name"] == "Renamed"


def test_the_content_view_returns_text_data_and_problems(client: TestClient) -> None:
    folder = open_sampler(client)
    path = folder / "content" / "skills" / "fireball.json"
    view = client.get("/api/content/skills/fireball").json()
    assert view["kind"] == "skills" and view["id"] == "fireball"
    assert view["path"] == "content/skills/fireball.json"
    assert view["text"] == path.read_text()
    assert view["data"] == json.loads(path.read_text())
    assert view["problems"] == []

    path.write_text('{"id": "fireball",}')
    view = client.get("/api/content/skills/fireball").json()
    assert view["text"] == '{"id": "fireball",}' and view["data"] is None
    assert view["problems"][0]["message"].startswith("invalid JSON")

    path.write_bytes(b'{"name": "Fire\xffball"}')
    view = client.get("/api/content/skills/fireball").json()
    assert view["text"] == '{"name": "Fire�ball"}' and view["data"] is None

    path.write_text('{"max_distance": NaN}')
    assert client.get("/api/content/skills/fireball").json()["data"] is None


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("/api/content/skills/nope", 'No skills named "nope"'),
        ("/api/content/spells/fireball", 'No kind of content named "spells"'),
    ],
)
def test_an_unknown_content_is_a_404_in_words(
    client: TestClient, url: str, message: str
) -> None:
    open_sampler(client)
    response = client.get(url)
    assert response.status_code == 404
    assert response.json()["error"]["message"] == message


@pytest.mark.parametrize(
    "url",
    [
        "/api/project",
        "/api/project/revision",
        "/api/library",
        "/api/problems",
        "/api/content/skills/attack",
    ],
)
def test_content_routes_without_an_open_project_say_so(
    client: TestClient, url: str
) -> None:
    response = client.get(url)
    assert response.status_code == 409
    assert response.json()["error"]["message"] == "No project is open"


def test_opening_a_project_answers_with_its_summary(
    client: TestClient, settings: Settings
) -> None:
    folder = open_sampler(client)
    response = client.post("/api/project/open", json={"path": str(folder)})
    assert response.json() == client.get("/api/project").json()


def test_a_file_nested_too_deeply_is_a_problem_and_the_project_still_opens(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    deep = folder / "content" / "skills" / "deep.json"
    deep.write_text("[" * 100_000)
    assert client.get("/api/project").json()["revision"] == 2
    entry = library(client)[("skills", "deep")]
    assert entry["problems"] == 1 and entry["name"] is None
    view = client.get("/api/content/skills/deep")
    assert view.status_code == 200
    assert view.json()["data"] is None
    assert view.json()["problems"][0]["message"].startswith("invalid JSON")

    opened = client.post("/api/project/open", json={"path": str(folder)})
    assert opened.status_code == 200 and opened.json()["problems"] == 1


def test_a_failed_load_changes_nothing_and_the_next_refresh_retries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "project"
    shutil.copytree(Settings().example_dir, folder)
    project = Project(folder, ProjectFile.read(folder))
    edit(folder, "skills", "fireball", name="Big Fireball")

    real: Callable = project_module.read_documents

    def fail(roots: list[Path]) -> object:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(project_module, "read_documents", fail)
    with pytest.raises(RuntimeError):
        project.refresh()
    assert project.state().revision == 1
    assert {e.id: e.name for e in project.state().entries}["fireball"] == "Fireball"

    monkeypatch.setattr(project_module, "read_documents", real)
    assert project.refresh() is True
    assert project.state().revision == 2
    assert {e.id: e.name for e in project.state().entries}["fireball"] == "Big Fireball"
    assert project.refresh() is False


def test_files_the_loader_does_not_read_do_not_bump_the_revision(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    skills = folder / "content" / "skills"
    (skills / ".fireball.json.swp").write_text("swap")
    (skills / "fireball.json~").write_text("backup")
    (skills / "notes.txt").write_text("notes")
    (folder / "content" / "notes").mkdir()
    (folder / "content" / "notes" / "idea.json").write_text("{}")
    (folder / "README.md").write_text("hello")
    assert client.get("/api/project/revision").json()["revision"] == 1
    assert client.get("/api/problems").json() == []

    (skills / "fireball.json.swp").unlink(missing_ok=True)
    (skills / "extra.json").write_text("{}")
    assert client.get("/api/project/revision").json()["revision"] == 2


def test_a_symlinked_kind_folder_is_followed_like_the_loader_does(
    client: TestClient, tmp_path: Path
) -> None:
    folder = open_sampler(client)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "testium.json").write_text(
        json.dumps({"format": 2, "id": "testium", "name": "Testium"})
    )
    shutil.rmtree(folder / "content" / "elements")
    (folder / "content" / "elements").symlink_to(elsewhere)
    assert ("elements", "testium") in library(client)
    assert client.get("/api/project/revision").json()["revision"] == 2

    (elsewhere / "testium.json").write_text(
        json.dumps({"format": 2, "id": "testium", "name": "Renamed"})
    )
    assert client.get("/api/project/revision").json()["revision"] == 3


def test_a_save_in_the_same_tick_and_size_is_still_a_change(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "project"
    shutil.copytree(Settings().example_dir, folder)
    project = Project(folder, ProjectFile.read(folder))
    path = folder / "content/skills/fireball.json"
    before = path.stat()

    text = path.read_text()
    assert "Fireball" in text
    replacement = path.with_suffix(".tmp")
    replacement.write_text(text.replace("Fireball", "Fireboll"))
    os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
    os.replace(replacement, path)
    after = path.stat()
    assert (after.st_mtime_ns, after.st_size) == (before.st_mtime_ns, before.st_size)
    assert after.st_ino != before.st_ino

    assert project.refresh() is True
    assert {e.id: e.name for e in project.state().entries}["fireball"] == "Fireboll"
