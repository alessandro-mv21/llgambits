"""Entry point: uv run python -m src.gui.app. Ctrl+C stops the server."""

import argparse
from pathlib import Path

from nicegui import ui

from src.gui.view import BattleView


@ui.page("/")
def index() -> None:
    # A view owns its session: no mutable battle is shared between browser tabs.
    ui.add_css((Path(__file__).with_name("styles.css")).read_text())
    BattleView().render()


def main() -> None:
    parser = argparse.ArgumentParser(description="llgambits · GUI di debug")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    ui.run(
        host="127.0.0.1",
        port=args.port,
        title="llgambits · Battle lab",
        favicon="▦",
        dark=True,
        language="it",
        show=not args.no_browser,
        reload=False,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
