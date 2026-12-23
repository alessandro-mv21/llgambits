"""Command line of the studio: `uv run python -m src.studio`."""

import argparse
import errno
import socket
import sys
import threading
import time
import webbrowser
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from src.studio.app import create_app
from src.studio.config import Settings
from src.studio.projects import seed_example


def parse_args(argv: Sequence[str] | None = None) -> Settings:
    """Reads the command line into settings.

    Args:
        argv: Arguments without the program name; `sys.argv` when None.

    Returns:
        The defaults of `Settings`, overridden by the given options.
    """
    defaults = Settings()
    parser = argparse.ArgumentParser(
        prog="python -m src.studio", description="Run the llgambits studio."
    )
    parser.add_argument("--host", default=defaults.host, help="address to listen on")
    parser.add_argument("--port", type=int, default=defaults.port, help="port")
    parser.add_argument(
        "--projects-dir",
        type=Path,
        default=defaults.projects_dir,
        help="folder that holds the projects (created if missing); `~` and relative paths are resolved",
    )
    parser.add_argument(
        "--allow-host",
        action="append",
        default=[],
        metavar="NAME",
        help="also answer to this host name (repeatable); the local names and "
        "--host are always answered to",
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="do not open the browser"
    )
    args = parser.parse_args(argv)
    return Settings(
        host=args.host,
        port=args.port,
        projects_dir=args.projects_dir.expanduser().resolve(),
        frontend_dir=defaults.frontend_dir,
        open_browser=not args.no_browser,
        allowed_hosts=tuple(args.allow_host),
    )


def _open_browser_when_up(server: uvicorn.Server, url: str) -> None:
    """Opens `url` once `server` accepts connections; gives up if it stops."""
    while not server.started:
        if server.should_exit:
            return
        time.sleep(0.05)
    webbrowser.open(url)


def _exit_if_port_in_use(host: str, port: int) -> None:
    """Exits with status 1 and a one-line message when `host:port` is taken.

    The check binds the address the way the server does and releases it at
    once, so the message comes from here and not from the server's logs. Other
    bind failures are left to the server to report.

    Args:
        host: Address the server is about to listen on.
        port: TCP port the server is about to listen on.

    Raises:
        SystemExit: With status 1 when the port is already in use.
    """
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    try:
        socket.create_server((host, port), family=family).close()
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            return
        print(
            f"Port {port} is already in use: stop the program that holds it "
            "or choose another port with --port.",
            file=sys.stderr,
        )
        raise SystemExit(1) from error


def main(argv: Sequence[str] | None = None) -> None:
    """Prepares the projects folder, starts the server and opens the browser.

    The projects folder is created when missing and gets a copy of the example
    project when it has none (`src.studio.projects.seed_example`).

    Exits with status 1 and a one-line message when the port is in use.
    """
    settings = parse_args(argv)
    _exit_if_port_in_use(settings.host, settings.port)
    settings.projects_dir.mkdir(parents=True, exist_ok=True)
    seed_example(settings)
    server = uvicorn.Server(
        uvicorn.Config(create_app(settings), host=settings.host, port=settings.port)
    )
    if settings.open_browser:
        # A wildcard listening address is not one a browser can visit.
        host = "localhost" if settings.host in ("0.0.0.0", "::") else settings.host
        if ":" in host:
            host = f"[{host}]"
        url = f"http://{host}:{settings.port}/"
        threading.Thread(
            target=_open_browser_when_up, args=(server, url), daemon=True
        ).start()
    server.run()


if __name__ == "__main__":
    main()
