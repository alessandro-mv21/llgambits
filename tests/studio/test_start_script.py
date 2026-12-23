"""Tests of `scripts/studio.sh` against a fake repository, without npm."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

SCRIPTS = Path(__file__).parents[2] / "scripts"

BUILD_STUB = """#!/usr/bin/env bash
echo "$@" >> "$(dirname "$0")/../build-ran"
touch "$(dirname "$0")/../studio/dist/index.html"
"""

SERVER_STUB = """#!/usr/bin/env bash
echo "$@" > "$(dirname "$0")/../server-ran"
"""


BUILD_INPUTS = [
    "index.html",
    "package.json",
    "package-lock.json",
    "vite.config.ts",
    "svelte.config.js",
    "tsconfig.json",
    "tsconfig.app.json",
]
"""The files at the top of `studio/` that a build reads, besides `src/`."""


def shift(path: Path, seconds: int) -> None:
    """Moves the modification time of `path` by `seconds`."""
    stamp = path.stat().st_mtime + seconds
    os.utime(path, (stamp, stamp))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with the real `studio.sh`, stubs for the build and the server."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPTS / "studio.sh", tmp_path / "scripts" / "studio.sh")
    for name, body in (
        ("studio-frontend.sh", BUILD_STUB),
        ("studio-backend.sh", SERVER_STUB),
    ):
        stub = tmp_path / "scripts" / name
        stub.write_text(body)
        stub.chmod(0o755)
    studio = tmp_path / "studio"
    (studio / "src").mkdir(parents=True)
    (studio / "dist").mkdir()
    (studio / "src" / "main.ts").write_text("")
    sources = [studio / "src" / "main.ts"]
    for name in BUILD_INPUTS:
        (studio / name).write_text("{}")
        sources.append(studio / name)
    for source in sources:
        shift(source, -20)
    (studio / "dist" / "index.html").write_text("")
    return tmp_path


def run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Runs the `studio.sh` of `repo` with `args` and captures its output."""
    return subprocess.run(
        ["bash", str(repo / "scripts" / "studio.sh"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_fresh_build_is_kept(repo: Path) -> None:
    result = run(repo, "--check-build")
    assert result.returncode == 0
    assert "Building" not in result.stdout
    assert not (repo / "build-ran").exists()


@pytest.mark.parametrize(
    "source", ["studio/src/main.ts", *(f"studio/{name}" for name in BUILD_INPUTS)]
)
def test_start_script_rebuilds_an_old_build(repo: Path, source: str) -> None:
    shift(repo / source, 40)
    result = run(repo, "--check-build")
    assert result.returncode == 0
    assert "Building the interface" in result.stdout
    assert (repo / "build-ran").read_text().strip() == "build"
    assert not (repo / "server-ran").exists()


def test_missing_build_is_built(repo: Path) -> None:
    (repo / "studio" / "dist" / "index.html").unlink()
    result = run(repo, "--check-build")
    assert result.returncode == 0
    assert "Building the interface" in result.stdout
    assert (repo / "studio" / "dist" / "index.html").exists()


def test_server_options_are_passed_on(repo: Path) -> None:
    result = run(repo, "--port", "9000", "--no-browser")
    assert result.returncode == 0
    assert (repo / "server-ran").read_text().strip() == "--port 9000 --no-browser"
