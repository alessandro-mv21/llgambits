"""Command line of the studio: `uv run python -m src.studio`."""

import argparse
import threading
import time
import webbrowser
from collections.abc import Sequence
from pathlib import Path

import uvicorn

from src.studio.app import create_app
from src.studio.config import Settings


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


def main(argv: Sequence[str] | None = None) -> None:
    """Creates the projects folder, starts the server and opens the browser."""
    settings = parse_args(argv)
    settings.projects_dir.mkdir(parents=True, exist_ok=True)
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
