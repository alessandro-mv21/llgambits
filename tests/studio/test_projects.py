"""Tests of the project routes: list, create, copy the example, open, recent."""

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import get_args

import pytest
from fastapi.testclient import TestClient

from src.engine.catalog import KINDS
from src.studio.app import create_app
from src.studio.config import Settings
from src.studio.project import Kind, ProjectFile
from src.studio.projects import seed_example
from tests.studio.helpers import local_client


def _make_project(folder: Path, name: str = "Existing") -> Path:
    folder.mkdir(parents=True)
    (folder / "project.json").write_text(json.dumps({"format": 1, "name": name}))
    return folder


def test_creating_a_project_makes_its_folder_and_opens_it(
    client: TestClient, settings: Settings
) -> None:
    response = client.post("/api/projects", json={"name": "My Game"})
    assert response.status_code == 200
    folder = settings.projects_dir / "my-game"
    assert response.json()["name"] == "My Game"
    assert response.json()["path"] == str(folder)
    assert json.loads((folder / "project.json").read_text()) == {
        "format": 1,
        "name": "My Game",
        "seed": 1,
        "team_colours": {"player": "#2f7fd0", "opponent": "#d4552f"},
    }
    assert (folder / "project.json").read_text().endswith("\n")
    assert (folder / "content").is_dir()
    assert list((folder / "content").iterdir()) == []
    assert client.app.state.workspace.project.root == folder  # type: ignore[attr-defined]


def test_two_projects_with_the_same_name_get_different_folders(
    client: TestClient, settings: Settings
) -> None:
    first = client.post("/api/projects", json={"name": "My Game"}).json()
    second = client.post("/api/projects", json={"name": "My Game"}).json()
    third = client.post("/api/projects", json={"name": "my game!"}).json()
    assert first["path"] == str(settings.projects_dir / "my-game")
    assert second["path"] == str(settings.projects_dir / "my-game-2")
    assert third["path"] == str(settings.projects_dir / "my-game-3")


def test_a_name_without_ascii_letters_or_digits_slugs_to_project(
    client: TestClient, settings: Settings
) -> None:
    paths = []
    for name in ("日本", "!!!", "日本"):
        response = client.post("/api/projects", json={"name": name})
        assert response.status_code == 200
        assert response.json()["name"] == name
        paths.append(response.json()["path"])
    assert paths == [
        str(settings.projects_dir / slug)
        for slug in ("project", "project-2", "project-3")
    ]
    saved = json.loads((settings.projects_dir / "project" / "project.json").read_text())
    assert saved["name"] == "日本"


def test_a_name_of_the_wrong_length_is_an_invalid_request(client: TestClient) -> None:
    for name in ("", "x" * 81):
        response = client.post("/api/projects", json={"name": name})
        assert response.status_code == 422
        assert response.json()["error"]["field"] == "body.name"


def test_copying_the_example_keeps_its_content_and_takes_the_new_name(
    client: TestClient, settings: Settings
) -> None:
    response = client.post("/api/projects/example", json={"name": "Playground"})
    assert response.status_code == 200
    folder = settings.projects_dir / "playground"
    assert response.json()["name"] == "Playground"
    assert response.json()["path"] == str(folder)
    project_file = json.loads((folder / "project.json").read_text())
    assert project_file["name"] == "Playground"
    assert project_file["format"] == 1
    example = settings.example_dir

    def files(root: Path) -> set[Path]:
        return {p.relative_to(root) for p in (root / "content").rglob("*")}

    assert files(example)
    assert files(folder) == files(example)
    assert json.loads((example / "project.json").read_text())["name"] == "Sampler"


def test_opening_a_missing_folder_says_so(client: TestClient, tmp_path: Path) -> None:
    missing = tmp_path / "nowhere"
    response = client.post("/api/project/open", json={"path": str(missing)})
    assert response.status_code == 404
    error = response.json()["error"]
    assert error["message"] == f"No folder at {missing}"
    assert error["path"] == str(missing)


def test_opening_a_folder_without_project_json_says_so(
    client: TestClient, tmp_path: Path
) -> None:
    folder = tmp_path / "empty"
    folder.mkdir()
    response = client.post("/api/project/open", json={"path": str(folder)})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["message"] == f"{folder} is not a project: it has no project.json"
    assert error["path"] == str(folder)


def test_an_invalid_project_json_names_the_field(
    client: TestClient, tmp_path: Path
) -> None:
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / "project.json").write_text(json.dumps({"format": 1, "name": ""}))
    response = client.post("/api/project/open", json={"path": str(folder)})
    assert response.status_code == 400
    message = response.json()["error"]["message"]
    assert message.startswith("project.json is not valid: name: ")

    (folder / "project.json").write_text("{not json")
    response = client.post("/api/project/open", json={"path": str(folder)})
    assert response.status_code == 400
    assert response.json()["error"]["message"].startswith("project.json is not valid: ")


def test_opening_expands_the_home_and_resolves_the_path(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    folder = _make_project(tmp_path / "home-project", "Home")
    response = client.post(
        "/api/project/open", json={"path": "~/home-project/../home-project"}
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Home"
    assert response.json()["path"] == str(folder)


def test_recent_projects_are_most_recent_first_and_forget_missing_folders(
    client: TestClient, tmp_path: Path
) -> None:
    one = _make_project(tmp_path / "one", "One")
    two = _make_project(tmp_path / "two", "Two")
    three = _make_project(tmp_path / "three", "Three")
    for folder in (one, two, three, one):
        client.post("/api/project/open", json={"path": str(folder)})
    recent = client.get("/api/projects").json()["recent"]
    assert recent == [
        {"name": "One", "path": str(one)},
        {"name": "Three", "path": str(three)},
        {"name": "Two", "path": str(two)},
    ]
    (two / "project.json").unlink()
    two.rmdir()
    recent = client.get("/api/projects").json()["recent"]
    assert [item["path"] for item in recent] == [str(one), str(three)]


def test_recent_keeps_at_most_ten_projects(client: TestClient, tmp_path: Path) -> None:
    folders = [_make_project(tmp_path / f"p{i}", f"P{i}") for i in range(12)]
    for folder in folders:
        client.post("/api/project/open", json={"path": str(folder)})
    recent = client.get("/api/projects").json()["recent"]
    assert [item["path"] for item in recent] == [str(f) for f in reversed(folders[2:])]


def test_an_unreadable_recent_file_counts_as_empty(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    settings.projects_dir.mkdir(parents=True)
    record = settings.projects_dir / ".studio.json"
    record.write_text("{not json")
    assert client.get("/api/projects").json()["recent"] == []
    folder = _make_project(tmp_path / "fresh", "Fresh")
    client.post("/api/project/open", json={"path": str(folder)})
    assert json.loads(record.read_text()) == {"recent": [str(folder)]}


def test_the_list_shows_the_projects_of_the_projects_directory(
    client: TestClient, settings: Settings
) -> None:
    assert client.get("/api/projects").json() == {
        "projects_dir": str(settings.projects_dir),
        "projects": [],
        "recent": [],
    }
    _make_project(settings.projects_dir / "b", "Bravo")
    _make_project(settings.projects_dir / "a", "alpha")
    (settings.projects_dir / "not-a-project").mkdir()
    broken = settings.projects_dir / "broken"
    broken.mkdir()
    (broken / "project.json").write_text("{}")
    listing = client.get("/api/projects").json()
    assert listing["projects"] == [
        {"name": "alpha", "path": str(settings.projects_dir / "a")},
        {"name": "Bravo", "path": str(settings.projects_dir / "b")},
    ]


def test_an_unwritable_recent_record_does_not_fail_the_open(
    client: TestClient, settings: Settings, tmp_path: Path
) -> None:
    (settings.projects_dir / ".studio.json").mkdir(parents=True)
    folder = _make_project(tmp_path / "ok", "Ok")
    response = client.post("/api/project/open", json={"path": str(folder)})
    assert response.status_code == 200
    created = client.post("/api/projects", json={"name": "Made"})
    assert created.status_code == 200
    assert client.app.state.workspace.project.root == settings.projects_dir / "made"  # type: ignore[attr-defined]


def test_a_missing_example_is_reported_and_leaves_no_folder(
    settings: Settings, tmp_path: Path
) -> None:
    missing = tmp_path / "no-example"
    app_settings = replace(settings, example_dir=missing)
    client = local_client(create_app(app_settings))
    response = client.post("/api/projects/example", json={"name": "Copy"})
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["message"] == f"The example project is missing at {missing}"
    assert not (settings.projects_dir / "copy").exists()


def test_a_failed_copy_removes_its_folder(settings: Settings, tmp_path: Path) -> None:
    broken = tmp_path / "broken-example"
    broken.mkdir()
    (broken / "project.json").write_text("{}")
    client = local_client(create_app(replace(settings, example_dir=broken)))
    response = client.post("/api/projects/example", json={"name": "Copy"})
    assert response.status_code == 400
    assert not (settings.projects_dir / "copy").exists()


def test_paths_that_cannot_be_resolved_are_a_missing_folder(
    client: TestClient,
) -> None:
    for path in ("~nosuchuser-xyz/a", "bad\x00path"):
        response = client.post("/api/project/open", json={"path": path})
        assert response.status_code == 404
        assert response.json()["error"]["message"] == f"No folder at {path}"


def test_project_json_is_strict(client: TestClient, settings: Settings) -> None:
    for text in (
        '{"format": 1, "name": "X", "seed": "5"}',
        '{"format": 1, "name": "X", "seed": 1.5}',
        '{"format": 1, "name": "X", "seed": true}',
        '{"format": 1, "name": "X", "colour": "red"}',
        '{"format": 1, "name": "X", "team_colours": {"player": "#112233"}}',
    ):
        folder = settings.projects_dir / "strict"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "project.json").write_text(text)
        response = client.post("/api/project/open", json={"path": str(folder)})
        assert response.status_code == 400, text
        assert response.json()["error"]["message"].startswith(
            "project.json is not valid: "
        )


def test_the_examples_project_json_is_what_the_server_writes(
    settings: Settings, tmp_path: Path
) -> None:
    example = settings.example_dir
    ProjectFile.read(example).write(tmp_path)
    assert (tmp_path / "project.json").read_text() == (
        example / "project.json"
    ).read_text()


def test_the_kind_type_lists_the_engine_kinds() -> None:
    assert get_args(Kind) == tuple(KINDS)


def _files(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def test_the_example_is_seeded_into_a_projects_folder_without_it(
    client: TestClient, settings: Settings
) -> None:
    seed_example(settings)
    folder = settings.projects_dir / "sampler"
    assert _files(folder) == _files(settings.example_dir)
    projects = client.get("/api/projects").json()["projects"]
    assert {"name": "Sampler", "path": str(folder)} in projects


def test_a_seeded_example_keeps_the_users_edits(settings: Settings) -> None:
    seed_example(settings)
    project_file = settings.projects_dir / "sampler" / "project.json"
    project_file.write_text(json.dumps({"format": 1, "name": "Mine"}))
    seed_example(settings)
    assert json.loads(project_file.read_text())["name"] == "Mine"


def test_a_deleted_example_comes_back_and_a_missing_one_is_skipped(
    settings: Settings, tmp_path: Path
) -> None:
    seed_example(settings)
    shutil.rmtree(settings.projects_dir / "sampler")
    seed_example(settings)
    assert (settings.projects_dir / "sampler" / "project.json").is_file()
    missing = replace(settings, example_dir=tmp_path / "none" / "sampler")
    seed_example(missing)
    assert not (missing.projects_dir / "none").exists()
