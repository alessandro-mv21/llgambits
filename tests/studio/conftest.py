"""Fixtures of the studio server tests."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.studio.app import create_app
from src.studio.config import Settings
from tests.studio.helpers import local_client


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Settings whose projects and frontend folders live in ``tmp_path``.

    The frontend folder is not created: it stands for a missing build.
    """
    return Settings(
        projects_dir=tmp_path / "projects",
        frontend_dir=tmp_path / "dist",
        open_browser=False,
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    """A client of the app built from ``settings``."""
    return local_client(create_app(settings))
