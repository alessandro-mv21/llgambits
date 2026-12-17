"""Helpers shared by the studio tests."""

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
