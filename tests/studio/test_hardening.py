"""Every route answers bad input in words: a 4xx in the error shape, never a 500."""

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.studio.app import create_app
from src.studio.config import Settings
from src.studio.routes.battles import Sessions
from src.studio.routes.replays import OpenProject as ReplaysProject
from tests.studio.helpers import (
    local_client,
    open_sampler,
    open_sampler_without_replays,
    start,
)

DESCRIPTION: dict[str, Any] = create_app(Settings()).openapi()

OPERATIONS: dict[str, tuple[str, str, dict[str, Any]]] = {
    operation["operationId"]: (method, path, operation)
    for path, operations in DESCRIPTION["paths"].items()
    for method, operation in operations.items()
}
"""Every operation of the API by id: its method, path and OpenAPI description."""

UNKNOWN_IDS = ("nosuchid", "..%2Fx", "x" * 300)
"""What a path parameter is replaced with: an id nothing has, a path traversal
and a name longer than a file system allows."""

FILLERS = {"kind": "skills", "content_id": "attack", "seed": "1"}
"""Values for the path parameters other than the one under test, so that a
request gets as far as the parameter it is about; any other is unknown."""


def _resolve(node: dict[str, Any]) -> dict[str, Any]:
    """Follows `$ref`s of the OpenAPI description until a schema is reached."""
    while "$ref" in node:
        target: Any = DESCRIPTION
        for part in node["$ref"].removeprefix("#/").split("/"):
            target = target[part]
        node = target
    return node


def _takes_text(node: dict[str, Any]) -> bool:
    """Tells whether a schema accepts a string."""
    node = _resolve(node)
    if node.get("type") == "string":
        return True
    return any(_takes_text(option) for option in node.get("anyOf", []))


def _json_body(operation: dict[str, Any]) -> dict[str, Any] | None:
    """The schema of the operation's JSON body, None if it has none."""
    content = operation.get("requestBody", {}).get("content", {})
    if "application/json" not in content:
        return None
    return _resolve(content["application/json"]["schema"])


def _example(node: dict[str, Any], folder: Path) -> Any:
    """A value of the right types for a schema, as a client could send.

    Its content is meaningless (ids nothing has, empty lists), but a request
    built from it passes the validation of types and reaches the route.
    """
    node = _resolve(node)
    if "anyOf" in node or "oneOf" in node:
        options = node.get("anyOf") or node["oneOf"]
        return _example(
            next(o for o in options if _resolve(o).get("type") != "null"), folder
        )
    if "enum" in node:
        return node["enum"][0]
    if "const" in node:
        return node["const"]
    match node.get("type"):
        case "string":
            return "x"
        case "integer" | "number":
            return max(node.get("minimum", 1), 1)
        case "boolean":
            return False
        case "array":
            if "prefixItems" in node:
                return [_example(o, folder) for o in node["prefixItems"]]
            return [_example(node["items"], folder)] if node.get("minItems") else []
        case "object":
            properties = node.get("properties", {})
            required = [
                name
                for name, value in properties.items()
                if name in node.get("required", []) or "const" in value
            ]
            return {
                name: str(folder)
                if name == "project"
                else _example(properties[name], folder)
                for name in required
            }
    return None


def _requests(
    method: str, path: str, operation: dict[str, Any], folder: Path
) -> Iterator[tuple[str, dict[str, Any]]]:
    """Bad requests for an operation, as a label and the arguments of the call.

    An unknown id and a path traversal in each path parameter; for a JSON body,
    invalid JSON, an empty object, each top-level field of the wrong type and
    each text field but a display name too long and holding a path traversal,
    the other fields being well formed; for an image body, nothing and bytes
    that are no image; for a request about a project, another project.
    """
    parameters = operation.get("parameters", [])
    names = [p["name"] for p in parameters if p["in"] == "path"]
    queries = (
        {"project": str(folder)}
        if any(p["name"] == "project" for p in parameters)
        else {}
    )
    schema = _json_body(operation)
    valid = _example(schema, folder) if schema is not None else None

    def url(under_test: str | None = None, value: str = "") -> str:
        filled = {
            name: value if name == under_test else FILLERS.get(name, "nosuchid")
            for name in names
        }
        return path.format(**filled)

    base: dict[str, Any] = {"url": url(), "params": queries}
    for name in names:
        for value in UNKNOWN_IDS:
            request = base | {"url": url(name, value)}
            yield f"{name}={value}", request | ({"json": valid} if schema else {})
    if schema is not None:
        yield (
            "invalid JSON",
            base
            | {
                "content": b"{not json",
                "headers": {"content-type": "application/json"},
            },
        )
        yield "empty object", base | {"json": {}}
        for field, node in schema.get("properties", {}).items():
            wrong: Any = [1] if _takes_text(node) else "wrong"
            yield f"{field} of the wrong type", base | {"json": valid | {field: wrong}}
            if _takes_text(node) and field != "name":  # a display name is not an id
                yield f"{field} too long", base | {"json": valid | {field: "x" * 300}}
                yield f"{field}=../x", base | {"json": valid | {field: "../x"}}
    elif "requestBody" in operation:
        yield "empty body", base | {"content": b""}
        yield (
            "not an image",
            base
            | {
                "content": b"not an image",
                "headers": {"content-type": "image/png"},
            },
        )
    if queries:
        yield "another project", base | {"params": {"project": str(folder) + "-other"}}


def _snapshot(folder: Path) -> dict[str, str]:
    """The files under a folder and a digest of each one's contents."""
    return {
        str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def _assert_error_shape(response: Any, label: str) -> None:
    assert 400 <= response.status_code < 500, (
        f"{label}: status {response.status_code}: {response.text[:300]}"
    )
    error = response.json()["error"]
    assert set(error) == {"message", "path", "field", "details"}, label
    assert isinstance(error["message"], str) and error["message"], label
    assert "Traceback" not in response.text, label


@pytest.mark.parametrize("operation_id", sorted(OPERATIONS))
def test_every_route_refuses_bad_input(
    operation_id: str, client: TestClient, tmp_path: Path
) -> None:
    folder = open_sampler(client)
    method, path, operation = OPERATIONS[operation_id]
    quiet = local_client(client.app, raise_server_exceptions=False)  # type: ignore[arg-type]
    before = _snapshot(tmp_path)
    for label, arguments in _requests(method, path, operation, folder):
        response = quiet.request(method.upper(), **arguments)
        _assert_error_shape(response, f"{method.upper()} {path} ({label})")
    assert _snapshot(tmp_path) == before, "bad input changed files"


def test_every_session_route_names_its_project() -> None:
    """The sweep sends a request about another project only to the operations
    that take a `project` query: every battle, batch and replay route does."""
    session = [
        (method, path)
        for method, path, _ in OPERATIONS.values()
        if path.startswith(("/api/battles", "/api/batches", "/api/replays"))
    ]
    assert len(session) >= 20
    for method, path, operation in OPERATIONS.values():
        if (method, path) in session:
            names = [p["name"] for p in operation.get("parameters", [])]
            assert "project" in names, f"{method.upper()} {path}"


def test_unknown_routes_and_methods_use_the_error_shape(client: TestClient) -> None:
    quiet = local_client(client.app, raise_server_exceptions=False)  # type: ignore[arg-type]
    for method, url in [
        ("GET", "/api/nosuchroute"),
        ("DELETE", "/api/project"),
        ("POST", "/api/battles/..%2Fx/step"),
        ("GET", "/api/assets/%00"),
    ]:
        response = quiet.request(method, url)
        _assert_error_shape(response, f"{method} {url}")


def test_session_routes_name_the_open_project_in_any_parameter_order(
    settings: Settings,
) -> None:
    """The 409 of a request for another project has the path of the route's own
    project check, whichever of the project and the sessions is declared first."""
    app = create_app(settings)

    @app.post("/api/sessions-first")
    def sessions_first(sessions: Sessions, project: ReplaysProject) -> dict[str, str]:
        return {}

    @app.post("/api/project-first")
    def project_first(project: ReplaysProject, sessions: Sessions) -> dict[str, str]:
        return {}

    client = local_client(app)
    folder = open_sampler(client)
    for route in ("sessions-first", "project-first"):
        response = client.post(
            f"/api/{route}", params={"project": str(folder) + "-other"}
        )
        assert response.status_code == 409
        assert response.json()["error"]["path"] == "replays", route


def test_saving_a_replay_under_a_name_too_long_for_a_file_is_refused(
    client: TestClient,
) -> None:
    folder = open_sampler_without_replays(client)
    battle = start(client, folder)
    response = client.put(
        f"/api/replays/{'x' * 300}",
        params={"project": str(folder)},
        json={"battle": battle["id"]},
    )
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "name"
    assert not list((folder / "replays").glob("*"))
