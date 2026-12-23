"""Tests of the command line of the studio."""

import socket
from pathlib import Path

import pytest
import uvicorn

from src.studio.__main__ import main


def test_port_in_use_is_one_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = holder.getsockname()[1]
        with pytest.raises(SystemExit) as raised:
            main(["--port", str(port), "--no-browser", "--projects-dir", str(tmp_path)])
    assert raised.value.code == 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1
    assert f"Port {port} is already in use" in lines[0]
    assert "--port" in lines[0]


def test_a_start_seeds_the_example_into_the_projects_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(uvicorn.Server, "run", lambda self: None)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    projects = tmp_path / "projects"
    main(["--port", str(port), "--no-browser", "--projects-dir", str(projects)])
    assert (projects / "sampler" / "project.json").is_file()
