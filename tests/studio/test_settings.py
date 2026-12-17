"""Tests of the project settings: the saved file, the answer and the colours."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.studio.project import ProjectFile
from tests.studio.helpers import open_sampler

TOKENS = Path(__file__).parents[2] / "studio/src/lib/styles/tokens.css"
"""The stylesheet that holds the two `--paper` values."""

MIN_CONTRAST = 3
"""WCAG 1.4.11: the least contrast of a graphic that must be seen."""


def settings_body(folder: Path, **changes: object) -> dict:
    """The body of a settings save that changes `changes` of the example's."""
    body = {
        "project": str(folder),
        "name": "Renamed",
        "seed": 7,
        "team_colours": {"player": "#112233", "opponent": "#445566"},
    }
    return body | changes


def paper_colours() -> list[str]:
    """The `--paper` of the light and of the dark theme, read from the tokens."""
    found = re.findall(r"--paper:\s*(#[0-9a-f]{6})", TOKENS.read_text())
    assert len(found) == 2
    return found


def luminance(colour: str) -> float:
    """The relative luminance of a `#rrggbb` colour (WCAG 2)."""
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    """The WCAG contrast ratio of two colours."""
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_settings_are_saved_and_read_back(client: TestClient) -> None:
    folder = open_sampler(client)
    response = client.put("/api/project/settings", json=settings_body(folder))
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Renamed"
    assert response.json()["seed"] == 7
    colours = {"player": "#112233", "opponent": "#445566"}
    assert response.json()["team_colours"] == colours
    assert json.loads((folder / "project.json").read_text()) == {
        "format": 1,
        "name": "Renamed",
        "seed": 7,
        "team_colours": {"player": "#112233", "opponent": "#445566"},
    }
    assert client.get("/api/project").json() == response.json()


def test_a_settings_save_bumps_the_revision(client: TestClient) -> None:
    folder = open_sampler(client)
    before = client.get("/api/project").json()["revision"]
    response = client.put("/api/project/settings", json=settings_body(folder))
    assert response.json()["revision"] == before + 1


def test_settings_for_another_project_are_refused(client: TestClient) -> None:
    folder = open_sampler(client)
    before = (folder / "project.json").read_bytes()
    response = client.put(
        "/api/project/settings", json=settings_body(folder.parent / "other")
    )
    assert response.status_code == 409
    assert response.json()["error"]["message"] == "Another project is open: Copy"
    assert (folder / "project.json").read_bytes() == before


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "x" * 81},
        {"seed": "5"},
        {"seed": 1.5},
        {"team_colours": {"player": "red", "opponent": "#445566"}},
        {"team_colours": {"player": "#ABCDEF", "opponent": "#445566"}},
        {"team_colours": {"player": "#112233"}},
        {"team_colours": {"opponent": "#445566"}},
        {"team_colours": {}},
    ],
)
def test_invalid_settings_are_refused_and_change_nothing(
    client: TestClient, changes: dict
) -> None:
    folder = open_sampler(client)
    before = (folder / "project.json").read_bytes()
    response = client.put(
        "/api/project/settings", json=settings_body(folder, **changes)
    )
    assert response.status_code == 422
    assert (folder / "project.json").read_bytes() == before


def test_the_settings_file_has_the_layout_of_the_other_files(
    client: TestClient,
) -> None:
    folder = open_sampler(client)
    client.put("/api/project/settings", json=settings_body(folder))
    assert (folder / "project.json").read_text() == (
        "{\n"
        '  "format": 1,\n'
        '  "name": "Renamed",\n'
        '  "seed": 7,\n'
        '  "team_colours": {"player": "#112233", "opponent": "#445566"}\n'
        "}\n"
    )
    assert list(folder.glob(".project.json*")) == []


@pytest.mark.parametrize("paper", paper_colours())
def test_the_default_team_colours_read_on_both_papers(paper: str) -> None:
    colours = ProjectFile(format=1, name="X").team_colours
    for colour in (colours.player, colours.opponent):
        assert contrast(colour, paper) >= MIN_CONTRAST, (colour, paper)
