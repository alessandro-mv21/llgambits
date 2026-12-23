"""Helpers shared by the studio tests."""

import json
import shutil
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

LOCAL_URL = "http://localhost"
"""Where test clients appear to come from: the studio answers to `localhost`,
not to the `testserver` that `TestClient` sends by default."""


def local_client(app: FastAPI, raise_server_exceptions: bool = True) -> TestClient:
    """Builds a test client whose requests carry the `Host` of `localhost`.

    Args:
        app: The application to call.
        raise_server_exceptions: Whether an exception of the app is raised in
            the test rather than answered with a 500.
    """
    return TestClient(
        app, base_url=LOCAL_URL, raise_server_exceptions=raise_server_exceptions
    )


def open_sampler(client: TestClient) -> Path:
    """Opens a fresh copy of the example project and gives its folder."""
    response = client.post("/api/projects/example", json={"name": "Copy"})
    assert response.status_code == 200
    return Path(response.json()["path"])


def open_sampler_without_replays(client: TestClient) -> Path:
    """Opens a fresh copy of the example project with its replays taken away."""
    folder = open_sampler(client)
    shutil.rmtree(folder / "replays")
    return folder


MANUAL = {"player": "manual", "opponent": "manual"}
BASIC = {"player": "basic", "opponent": "basic"}


def start(
    client: TestClient,
    folder: Path,
    scenario: str = "two_vs_two",
    controllers: dict[str, str] = MANUAL,
    seed: int = 7,
) -> dict:
    response = client.post(
        "/api/battles",
        params={"project": str(folder)},
        json={"scenario": scenario, "seed": seed, "controllers": controllers},
    )
    assert response.status_code == 200, response.text
    return response.json()


def call(client: TestClient, folder: Path, method: str, path: str, **body):
    return client.request(
        method, f"/api/battles{path}", params={"project": str(folder)}, **body
    )


def view(client: TestClient, folder: Path, battle: dict) -> dict:
    response = call(client, folder, "GET", f"/{battle['id']}")
    assert response.status_code == 200
    return response.json()


def end_turn(battle: dict) -> dict:
    """An end-of-turn command of the unit in turn, from the legal ones of the view."""
    unit = battle["state"]["turn"]["unit"]
    return {
        "type": "end_turn",
        "unit": unit,
        "facing": battle["commands"]["end_turn"][0],
    }


def play(client: TestClient, folder: Path, battle: dict, command: dict):
    return call(
        client, folder, "POST", f"/{battle['id']}/commands", json={"command": command}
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


def edit_skill(folder: Path, skill: str, **changes: object) -> None:
    path = folder / "content" / "skills" / f"{skill}.json"
    data = json.loads(path.read_text())
    path.write_text(json.dumps({**data, **changes}))
