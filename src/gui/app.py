"""Entry point of the debug GUI: uv run python -m src.gui.app.

Serves the battle lab at http://127.0.0.1:8080 until Ctrl+C.
"""

import argparse
from pathlib import Path

from nicegui import ui

from src.gui.scenario_editor import ScenarioEditor
from src.gui.session import DebugSession
from src.gui.skill_editor import SkillEditor
from src.gui.status_editor import StatusEditor
from src.gui.view import BattleView
from src.gui.zone_editor import ZoneEditor

STYLES = Path(__file__).with_name("styles.css").read_text()
"""Contents of styles.css, added to every page."""


@ui.page("/")
def index() -> None:
    """Serve the battle lab page, with battle, scenarios, skills, statuses and zones tabs.

    Every page load creates its own DebugSession, shared by the tabs, so
    browser tabs do not share state.
    """
    ui.add_css(STYLES)
    session = DebugSession()
    battle = BattleView(session)
    with ui.element("div").classes("lab-shell"):
        with ui.element("header").classes("lab-header"):
            ui.label("▦  llgambits / Battle lab").classes("brand")
            with ui.tabs().classes("lab-tabs") as tabs:
                battle_tab = ui.tab("battle", label="Battle")
                scenarios_tab = ui.tab("scenarios", label="Scenarios")
                skills_tab = ui.tab("skills", label="Skills")
                statuses_tab = ui.tab("statuses", label="Statuses")
                zones_tab = ui.tab("zones", label="Zones")
            ui.label("PYTHON · NICEGUI").classes("eyebrow")

        def show_battle() -> None:
            battle.restarted()
            tabs.set_value(battle_tab)

        with ui.tab_panels(tabs, value=battle_tab).classes("lab-panels"):
            with ui.tab_panel(battle_tab):
                battle.render()
            with ui.tab_panel(scenarios_tab):
                ScenarioEditor(session, on_try=show_battle).render()
            with ui.tab_panel(skills_tab):
                SkillEditor(session, on_try=show_battle).render()
            with ui.tab_panel(statuses_tab):
                StatusEditor(session, on_try=show_battle).render()
            with ui.tab_panel(zones_tab):
                ZoneEditor(session, on_try=show_battle).render()


def main() -> None:
    """Parse the command line and start the NiceGUI server.

    Options: --port sets the port (default 8080); --no-browser does not open
    a browser tab.
    """
    parser = argparse.ArgumentParser(description="llgambits · debug GUI")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    ui.run(
        host="127.0.0.1",
        port=args.port,
        title="llgambits · Battle lab",
        favicon="▦",
        dark=True,
        language="en-US",
        show=not args.no_browser,
        reload=False,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
