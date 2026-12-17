"""Tests of the host check: the server answers only to the names it is given."""

from dataclasses import replace

import pytest

from src.studio.__main__ import parse_args
from src.studio.app import create_app
from src.studio.config import Settings
from src.studio.hosts import host_name
from tests.studio.helpers import local_client


def ask(settings: Settings, host: str) -> int:
    """Asks the health route with the given `Host` header; gives the status."""
    client = local_client(create_app(settings))
    return client.get("/api/health", headers={"Host": host}).status_code


def test_a_foreign_host_is_refused_in_the_error_shape(settings: Settings) -> None:
    client = local_client(create_app(settings))
    response = client.get("/api/health", headers={"Host": "evil.example:8765"})
    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "message": "This server does not answer to evil.example",
            "path": None,
            "field": None,
            "details": None,
        }
    }


def test_a_foreign_host_is_refused_whatever_the_route(settings: Settings) -> None:
    client = local_client(create_app(settings))
    for method, path in (("GET", "/"), ("GET", "/api/nothing"), ("PUT", "/api/health")):
        response = client.request(method, path, headers={"Host": "evil.example"})
        assert response.status_code == 400, (method, path)
        assert "does not answer" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    "host",
    ["localhost", "localhost:8765", "LocalHost:80", "127.0.0.1", "127.0.0.1:8765"]
    + ["[::1]", "[::1]:8765"],
)
def test_the_local_names_are_answered(settings: Settings, host: str) -> None:
    assert ask(settings, host) == 200


def test_an_allowed_host_is_answered_whatever_its_case(settings: Settings) -> None:
    settings = replace(settings, allowed_hosts=("Studio.lan",))
    assert ask(settings, "studio.lan:8765") == 200
    assert ask(settings, "STUDIO.LAN") == 200
    assert ask(settings, "other.lan") == 400


def test_the_listening_address_is_answered_unless_it_is_a_wildcard(
    settings: Settings,
) -> None:
    assert ask(replace(settings, host="192.168.1.5"), "192.168.1.5:8765") == 200
    assert ask(replace(settings, host="fe80::1"), "[fe80::1]:8765") == 200
    assert ask(replace(settings, host="0.0.0.0"), "evil.example") == 400
    assert ask(replace(settings, host="0.0.0.0"), "0.0.0.0:8765") == 400
    assert ask(replace(settings, host="::"), "evil.example") == 400


def test_host_name_drops_the_port_and_the_brackets() -> None:
    assert host_name("Studio.lan:8765") == "studio.lan"
    assert host_name("studio.lan") == "studio.lan"
    assert host_name("[::1]:8765") == "::1"
    assert host_name("[::1]") == "::1"


def test_allow_host_can_be_given_several_times() -> None:
    assert parse_args([]).allowed_hosts == ()
    parsed = parse_args(["--allow-host", "studio.lan", "--allow-host", "box"])
    assert parsed.allowed_hosts == ("studio.lan", "box")
