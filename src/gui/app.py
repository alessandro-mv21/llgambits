"""Entry point of the debug GUI: uv run python -m src.gui.app.

Serves the battle lab at http://127.0.0.1:8080 until Ctrl+C.
"""

import argparse
from pathlib import Path

from nicegui import ui

from src.gui.view import BattleView

STYLES = Path(__file__).with_name("styles.css").read_text()
"""Contents of styles.css, added to every page."""


@ui.page("/")
def index() -> None:
    """Serve the battle lab page.

    Every page load creates its own BattleView and battle, so browser tabs
    do not share state.
    """
    ui.add_css(STYLES)
    BattleView().render()


def main() -> None:
    """Parse the command line and start the NiceGUI server.

    Options: --port sets the port (default 8080); --no-browser does not open
    a browser tab.
    """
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
