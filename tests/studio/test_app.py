"""Tests of the studio server: start-up, errors and frontend serving."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.studio import openapi
from src.studio.__main__ import parse_args
from src.studio.app import create_app
from src.studio.config import Settings
from src.studio.errors import StudioError
from tests.studio.helpers import local_client


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_a_studio_error_has_the_error_shape(settings: Settings) -> None:
    app = create_app(settings)

    def fail() -> None:
        raise StudioError("Not a project", status=404, path="/p", field="path")

    app.add_api_route("/api/test-studio-error", fail)
    response = local_client(app).get("/api/test-studio-error")
    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "message": "Not a project",
            "path": "/p",
            "field": "path",
            "details": None,
        }
    }


def test_an_unexpected_error_hides_the_traceback(settings: Settings) -> None:
    app = create_app(settings)

    def fail() -> None:
        raise RuntimeError("the disk is on fire")

    app.add_api_route("/api/test-unexpected-error", fail)
    response = local_client(app, raise_server_exceptions=False).get(
        "/api/test-unexpected-error"
    )
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["message"] == "Something went wrong"
    assert error["details"] == "the disk is on fire"
    assert "Traceback" not in response.text


def test_invalid_requests_use_the_error_shape(settings: Settings) -> None:
    app = create_app(settings)

    def echo(count: int) -> int:
        return count

    app.add_api_route("/api/test-echo", echo)
    response = local_client(app).get("/api/test-echo?count=many")
    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "message": "Invalid request",
            "path": None,
            "field": "query.count",
            "details": None,
        }
    }


def test_an_unknown_api_path_is_a_404_in_the_error_shape(client: TestClient) -> None:
    response = client.get("/api/nothing-here")
    assert response.status_code == 404
    assert response.json()["error"]["message"] == "Not found"


def test_without_a_build_the_root_says_how_to_build(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "npm --prefix studio ci" in response.text
    assert "npm --prefix studio run build" in response.text
    assert client.get("/api/health").status_code == 200


def test_with_a_build_the_root_and_unknown_paths_serve_the_app(
    settings: Settings,
) -> None:
    dist = settings.frontend_dir
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app</html>")
    (dist / "assets" / "app.js").write_text("console.log('app')")
    (settings.frontend_dir.parent / "secret.txt").write_text("secret")
    client = local_client(create_app(settings))

    assert client.get("/").text == "<html>the app</html>"
    assert client.get("/projects/some/page").text == "<html>the app</html>"
    assert client.get("/assets/app.js").text == "console.log('app')"
    for path in ("/../secret.txt", "/%2e%2e/secret.txt"):
        response = client.get(path)
        assert response.status_code == 404
        assert "secret" not in response.text
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/nothing-here").status_code == 404


def test_the_app_page_is_never_cached(settings: Settings) -> None:
    dist = settings.frontend_dir
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app</html>")
    (dist / "assets" / "app.js").write_text("console.log('app')")
    client = local_client(create_app(settings))

    for path in ("/", "/index.html", "/projects/some/page"):
        assert client.get(path).headers["cache-control"] == "no-cache"
    assert "no-cache" not in client.get("/assets/app.js").headers.get(
        "cache-control", ""
    )


def test_a_missing_file_is_a_404_in_the_error_shape_not_the_app(
    settings: Settings,
) -> None:
    dist = settings.frontend_dir
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app</html>")
    client = local_client(create_app(settings))

    for path in ("/assets/old-1a2b.js", "/assets/nested/x", "/favicon.ico", "/a/b.css"):
        response = client.get(path)
        assert response.status_code == 404, path
        assert response.json() == {
            "error": {
                "message": "Not found",
                "path": None,
                "field": None,
                "details": None,
            }
        }
    assert client.get("/projects/some/page").status_code == 200


def test_framework_pages_do_not_shadow_the_app(settings: Settings) -> None:
    dist = settings.frontend_dir
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app</html>")
    client = local_client(create_app(settings))

    for path in ("/docs", "/redoc"):
        assert client.get(path).text == "<html>the app</html>"
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/api/openapi.json").json()["openapi"].startswith("3.")
    assert client.get("/api/docs").status_code == 200


def test_a_null_byte_in_the_path_serves_the_app(settings: Settings) -> None:
    dist = settings.frontend_dir
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app</html>")
    client = local_client(create_app(settings))

    for path in ("/%00", "/a%00b"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.text == "<html>the app</html>"


def test_the_arguments_set_host_port_and_projects_dir(tmp_path: Path) -> None:
    defaults = parse_args([])
    assert defaults == Settings()
    assert defaults.open_browser

    parsed = parse_args(
        [
            "--host",
            "0.0.0.0",
            "--port",
            "9000",
            "--projects-dir",
            str(tmp_path),
            "--no-browser",
        ]
    )
    assert parsed == replace(
        Settings(),
        host="0.0.0.0",
        port=9000,
        projects_dir=tmp_path,
        open_browser=False,
    )


def test_the_projects_dir_is_made_absolute(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))

    assert parse_args(["--projects-dir", "games"]).projects_dir == tmp_path / "games"
    assert parse_args(["--projects-dir", "~/games"]).projects_dir == (
        tmp_path / "home" / "games"
    )
    assert parse_args(["--projects-dir", "a/../b"]).projects_dir == tmp_path / "b"


def test_the_openapi_description_is_printed(
    capsys: pytest.CaptureFixture[str],
) -> None:
    openapi.main()
    description = json.loads(capsys.readouterr().out)
    assert description["openapi"].startswith("3.")
    assert "/api/health" in description["paths"]
