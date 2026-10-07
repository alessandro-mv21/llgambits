"""Battle lab page: panels, selection, command modes and callbacks.

The view only reads the battle state; every change to the battle goes through
DebugSession.
"""

import json
from dataclasses import asdict, dataclass, field, is_dataclass, replace
from enum import Flag
from functools import partial
from typing import Any, Literal

from nicegui import ui

from src.content.scenarios import ScenarioError
from src.describe import (
    describe_event,
    describe_outcome,
    describe_status,
    describe_zone,
    team_name,
)
from src.gui.presentation import (
    describe_command,
    max_hp_text,
    record_to_json,
    unit_color,
    zone_color,
)
from src.gui.session import DamagePreview, DebugSession, StaleInputError
from src.gui.widgets import button, hp_bar, stat
from src.sim.board import BoardPosition
from src.sim.commands import (
    Command,
    EndTurnCommand,
    IllegalCommandError,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.config import BASE_DAMAGE_MULTIPLIER
from src.sim.elements import RESISTANCES
from src.sim.events import MovedEvent
from src.sim.modifiers import DAMAGE_MULTIPLIERS, Stat
from src.sim.skills import TargetingShape
from src.sim.state import BattleState
from src.sim.timeline import preview_turns, turn_delay
from src.sim.unit import BattleUnit

Mode = Literal["inspect", "move", "skill"]
"""Command mode: what a click on the board does."""

MODE_HINTS: dict[Mode, str] = {
    "inspect": "Select a unit to inspect it. Commands always act on the unit whose turn it is.",
    "move": "Choose a highlighted cell: the number is the movement it costs. Hover it to see the path.",
    "skill": "Choose a highlighted unit as the target.",
}

AREA_HINT = (
    "Choose a highlighted cell; hover it to see the area and the damage on "
    "each unit hit."
)
"""Hint of skill mode for a skill with an area."""

TRAIL_STEP_MS = 180
"""Delay between two steps of the trail animation of a move, in milliseconds."""


def _json_default(value: Any) -> Any:
    """Convert values json cannot encode, for the debug sections.

    Sets become lists sorted by repr, so the output is stable; dataclasses
    left inside them by asdict become dicts; flags, such as a TargetSide,
    become the lowercase names of their members.

    Raises:
        TypeError: For any other value.
    """
    if isinstance(value, Flag):
        return [(member.name or "").lower() for member in value]
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=repr)
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _state_data(state: BattleState) -> dict[str, Any]:
    """Describe the battle state as JSON-compatible data.

    Like asdict, except that the zones, whose keys are cells, become a list
    of objects with their cell, and the dice are left out.

    Args:
        state: The battle state.

    Returns:
        The data, ready for json.dumps with _json_default.
    """
    data = asdict(replace(state, zones={}))
    del data["dice"]
    data["zones"] = [
        {"cell": asdict(cell), **asdict(zone)} for cell, zone in state.zones.items()
    ]
    return data


@dataclass
class ViewState:
    """Presentation state of one page, separate from the battle.

    Attributes:
        selected_id: ID of the unit shown in the inspector.
        mode: Active command mode; decides what clicks on the board do.
        skill_id: ID of the skill used in skill mode; empty in other modes.
        error: Message of the last rejected command, empty if none.
        open_sections: Keys of the JSON sections the user has expanded.
        skills_only: Whether the command log shows only skill uses.
    """

    selected_id: str = ""
    mode: Mode = "inspect"
    skill_id: str = ""
    error: str = ""
    open_sections: set[str] = field(default_factory=set)
    skills_only: bool = False


class BattleView:
    """The battle tab of the lab, sharing its DebugSession with the skills tab.

    Attributes:
        session: The battle and its history.
        ui_state: Presentation state of the page.
        destinations: Cells the current unit can move to now, with their cost;
            computed at every render.
        skill_targets: Cells the current unit can aim each of its skills at
            now, by skill ID; computed at every render.
        hovered_aim: The valid aim under the mouse in skill mode, whose area
            is previewed; None otherwise.
        hovered_path: The path to the destination under the mouse in move
            mode, previewed step by step; empty otherwise.
        trail: The cells entered by the last move, in order, animated by the
            next render only; empty otherwise.
        trail_color: Color of the unit that made the last move.
        mode_buttons: The mode buttons of the last render, by mode and skill ID
            (empty for modes other than skill).
        cells: The board cells of the last render, by position.
        empty_labels: The labels of the empty cells of the last render.
        preview_labels: The damage preview of the unit cells of the last
            render, shown on the targets of the active skill: the container,
            the central damage and the range of the roll.
        error_label: The error notice of the last render.
        hint: The label explaining the active mode, from the last render.
        render: Refreshable that draws the whole page; call render.refresh()
            to redraw it.
    """

    def __init__(self, session: DebugSession) -> None:
        """Select the unit whose turn it is.

        Args:
            session: The lab session.
        """
        self.session = session
        self.ui_state = self._fresh_view()
        self.destinations: dict[BoardPosition, int] = {}
        self.skill_targets: dict[str, list[BoardPosition]] = {}
        self.hovered_aim: BoardPosition | None = None
        self.hovered_path: tuple[BoardPosition, ...] = ()
        self.trail: tuple[BoardPosition, ...] = ()
        self.trail_color = ""
        self.mode_buttons: dict[tuple[Mode, str], ui.element] = {}
        self.cells: dict[BoardPosition, ui.element] = {}
        self.empty_labels: dict[BoardPosition, ui.label] = {}
        self.preview_labels: dict[
            BoardPosition, tuple[ui.element, ui.label, ui.label]
        ] = {}
        self.render = ui.refreshable(self._render)

    def _fresh_view(self) -> ViewState:
        """Return the presentation state of a newly loaded page."""
        return ViewState(selected_id=self.session.current_unit_id)

    def select(self, unit_id: str) -> None:
        """Show a unit in the inspector and go back to inspect mode.

        Args:
            unit_id: ID of the unit to select.
        """
        self.ui_state.selected_id = unit_id
        self.ui_state.mode = "inspect"
        self.ui_state.skill_id = ""
        self.render.refresh()

    def set_mode(self, mode: Mode, skill_id: str = "") -> None:
        """Switch command mode, updating the existing elements in place.

        The board is not re-rendered, so a click the browser has already sent
        still reaches its cell.

        Args:
            mode: The mode to activate.
            skill_id: The skill to use, in skill mode; empty otherwise.
        """
        self.ui_state.mode = mode
        self.ui_state.skill_id = skill_id
        self.ui_state.error = ""
        self.error_label.set_visibility(False)
        self.hint.set_text(self._hint())
        for key, control in self.mode_buttons.items():
            control.classes(remove="active")
            if key == (mode, skill_id):
                control.classes(add="active")
        self.hovered_aim = None
        self.hovered_path = ()
        self._update_cells()

    def hover_cell(self, position: BoardPosition | None) -> None:
        """Preview what a click on the cell under the mouse would do.

        In skill mode a valid aim previews the area of the active skill; in
        move mode a destination previews the path to it. Any other cell, or
        None when the mouse leaves a cell, clears the preview.

        Args:
            position: The cell under the mouse, or None.
        """
        aim = position if position in self._active_targets() else None
        path = ()
        if self.ui_state.mode == "move" and position in self.destinations:
            path = self.session.path_to(position)
        if aim != self.hovered_aim or path != self.hovered_path:
            self.hovered_aim = aim
            self.hovered_path = path
            self._update_cells()

    def _update_cells(self) -> None:
        """Update highlights, labels and damage previews of the drawn cells."""
        for position, cell in self.cells.items():
            unit = self.session.state.unit_at(position)
            cell.classes(remove="reachable on-path targetable in-area")
            if option_classes := self._option_classes(position):
                cell.classes(add=" ".join(option_classes))
            if position in self.empty_labels:
                text, css = self._empty_cell(position)
                label = self.empty_labels[position]
                label.classes(remove="move-hint path-step empty-cell")
                label.set_text(text)
                label.classes(add=css)
            if position in self.preview_labels and unit:
                self._show_damage_preview(position, self._damage_preview(unit))

    def run_command(self, command: Command, revision: int) -> None:
        """Execute a command through the session and redraw the page.

        A rejected command is shown as an error. After a successful command the
        view returns to inspect mode, and the new current unit is selected when
        the turn has passed to another unit.

        Args:
            command: The command to execute.
            revision: Session revision the page was rendered with.
        """
        turn_before = self.session.current_unit_id
        try:
            events = self.session.execute(command, revision=revision)
        except (IllegalCommandError, StaleInputError) as error:
            self.ui_state.error = str(error)
        else:
            self.trail = tuple(
                event.destination for event in events if isinstance(event, MovedEvent)
            )
            self.trail_color = unit_color(self.session.state.unit(command.actor_id))
            self.ui_state.mode = "inspect"
            self.ui_state.skill_id = ""
            self.ui_state.error = ""
            if self.session.current_unit_id != turn_before:
                self.ui_state.selected_id = self.session.current_unit_id
        self.render.refresh()

    def cell_clicked(self, position: BoardPosition, revision: int) -> None:
        """Handle a click on a board cell according to the active mode.

        In move mode a highlighted cell moves the current unit there along
        the previewed shortest path; in skill
        mode a highlighted cell becomes the aim; otherwise clicking a unit
        selects it. Clicking an empty, non-highlighted cell outside inspect mode shows an
        error.

        Args:
            position: The clicked cell.
            revision: Session revision the page was rendered with.
        """
        try:
            self.session.check_revision(revision)
        except StaleInputError as error:
            self._show_error(str(error))
            return
        actor_id = self.session.current_unit_id
        unit = self.session.state.unit_at(position)
        mode = self.ui_state.mode
        if mode == "move" and position in self.destinations:
            self.run_command(
                MoveCommand.to(self.session.state, actor_id, position), revision
            )
        elif position in self._active_targets():
            self.run_command(self._targeted_command(position), revision)
        elif unit:
            self.select(unit.id)
        elif mode != "inspect":
            self._show_error("Choose a highlighted cell or target.")

    def confirm_reset(self) -> None:
        """Open a dialog asking to confirm the scenario restart."""
        with ui.dialog() as dialog, ui.card().classes("reset-dialog"):
            ui.label("Restart the scenario?").classes("dialog-title")
            ui.label("The battle and the log of this page will be cleared.")
            with ui.row().classes("dialog-actions"):
                ui.button("Cancel", on_click=dialog.close).props("flat")
                ui.button("Confirm restart", on_click=lambda: self.reset(dialog))
        dialog.on("hide", dialog.delete)
        dialog.open()

    def reset(self, dialog: ui.dialog) -> None:
        """Restart the scenario with a new battle and a fresh view state.

        Args:
            dialog: The confirmation dialog to close.
        """
        dialog.close()
        try:
            self.session.reset()
        except ScenarioError as error:
            self._show_error(f"Cannot restart {self.session.scenario.name}: {error}")
            return
        self.restarted()

    def restarted(self) -> None:
        """Redraw the tab for a battle the session has just started."""
        self.ui_state = self._fresh_view()
        self.render.refresh()

    def _scenario_summary(self) -> str:
        """Scenario name, units per team and board size, for the page heading."""
        state = self.session.state
        teams: dict[str, int] = {}
        for unit in state.units.values():
            teams[unit.team] = teams.get(unit.team, 0) + 1
        versus = " versus ".join(str(count) for count in teams.values())
        board = state.board
        return (
            f"{self.session.scenario.name} · {versus} · "
            f"{board.width} × {board.height} grid"
        )

    def toggle_skill_filter(self) -> None:
        """Switch the command log between all commands and skill uses only."""
        self.ui_state.skills_only = not self.ui_state.skills_only
        self.render.refresh()

    def remember_section(self, key: str, is_open: bool) -> None:
        """Record whether a JSON section is expanded, to keep it across renders.

        Args:
            key: Identifier of the section.
            is_open: Whether the section is now expanded.
        """
        if is_open:
            self.ui_state.open_sections.add(key)
        else:
            self.ui_state.open_sections.discard(key)

    def _show_error(self, message: str) -> None:
        """Show an error message and redraw the page.

        Args:
            message: The text to show.
        """
        self.ui_state.error = message
        self.render.refresh()

    def _active_targets(self) -> list[BoardPosition]:
        """Cells the active skill can be aimed at; empty in other modes."""
        if self.ui_state.mode != "skill":
            return []
        return self.skill_targets.get(self.ui_state.skill_id, [])

    def _targeted_command(self, position: BoardPosition) -> Command:
        """Build the command that aims the active skill at a cell.

        Args:
            position: The chosen cell.

        Returns:
            A UseSkillCommand of the current unit.
        """
        return UseSkillCommand(
            actor_id=self.session.current_unit_id,
            skill_id=self.ui_state.skill_id,
            target_position=position,
        )

    def _hint(self) -> str:
        """Explanation of the active mode; in skill mode it names the skill.

        Skills with an area, or with effects on cells, ask for a cell rather
        than a unit.
        """
        if self.ui_state.mode == "skill":
            skill = self.session.state.skills[self.ui_state.skill_id]
            area = skill.targeting.targeting_area
            if area.shape != TargetingShape.POINT or skill.has_cell_effects:
                return f"{skill.name}: {AREA_HINT}"
            return f"{skill.name}: {MODE_HINTS['skill']}"
        return MODE_HINTS[self.ui_state.mode]

    def _option_classes(self, position: BoardPosition) -> list[str]:
        """CSS classes that highlight a cell as a choice of the active mode.

        Args:
            position: The cell.

        Returns:
            In move mode "reachable" for a destination and "on-path" for a
            cell of the previewed path; in skill mode "targetable" for a valid
            aim and "in-area" for a cell of the previewed area; otherwise an
            empty list.
        """
        classes = []
        if self.ui_state.mode == "move":
            if position in self.destinations:
                classes.append("reachable")
            if position in self.hovered_path:
                classes.append("on-path")
            return classes
        if position in self._active_targets():
            classes.append("targetable")
        if position in self._previewed_area()[0]:
            classes.append("in-area")
        return classes

    def _previewed_area(self) -> tuple[list[BoardPosition], list[str]]:
        """Cells and recipients of the active skill around the hovered aim.

        Returns:
            Both empty when no valid aim is hovered in skill mode.
        """
        if self.ui_state.mode != "skill" or self.hovered_aim is None:
            return [], []
        return self.session.area_preview(self.ui_state.skill_id, self.hovered_aim)

    def _damage_preview(self, unit: BattleUnit) -> DamagePreview | None:
        """Predicted damage of the active skill on a unit it would affect.

        A skill that affects only the aimed cell shows the damage on every
        unit it can be aimed at; an area skill only on the units in the area
        around the hovered aim.

        Args:
            unit: The unit on the cell.

        Returns:
            The prediction, or None when the skill would not affect the unit
            or deals no damage.
        """
        if self.ui_state.mode != "skill":
            return None
        skill = self.session.state.skills[self.ui_state.skill_id]
        if skill.targeting.targeting_area.shape == TargetingShape.POINT:
            if unit.position not in self._active_targets():
                return None
        elif unit.id not in self._previewed_area()[1]:
            return None
        return self.session.damage_preview(self.ui_state.skill_id, unit.id)

    def _show_damage_preview(
        self, position: BoardPosition, preview: DamagePreview | None
    ) -> None:
        """Fill the damage preview of a unit cell, or hide it.

        The central damage is shown as "−15", the range of the roll after it,
        dimmed, as "14–16"; the range is left out when it is a single value.

        Args:
            position: A unit cell of the last render.
            preview: The prediction, or None to hide the preview.
        """
        container, central, spread = self.preview_labels[position]
        container.set_visibility(preview is not None)
        if preview is None:
            return
        central.set_text(f"−{preview.central}")
        spread.set_text(
            "" if preview.low == preview.high else f"{preview.low}–{preview.high}"
        )

    def _empty_cell(self, position: BoardPosition) -> tuple[str, str]:
        """Text and CSS class of the label of a cell without units.

        Args:
            position: The empty cell.

        Returns:
            In move mode, the step number when the cell is on the previewed
            path, else the movement it costs when it is a destination; otherwise a
            dot. With the matching CSS class.
        """
        if position in self.hovered_path:
            return f"step {self.hovered_path.index(position) + 1}", "path-step"
        if self.ui_state.mode == "move" and position in self.destinations:
            return f"＋ cost {self.destinations[position]}", "move-hint"
        return "·", "empty-cell"

    def _render(self) -> None:
        """Draw the whole page from the current session and view state."""
        self.mode_buttons.clear()
        self.cells.clear()
        self.empty_labels.clear()
        self.preview_labels.clear()
        self.destinations = self.session.destinations()
        self.skill_targets = self.session.skill_targets()
        self.hovered_aim = None
        self.hovered_path = ()
        state = self.session.state
        current = state.unit(self.session.current_unit_id)
        selected = state.unit(self.ui_state.selected_id)
        with ui.element("main").classes("lab-main"):
            with ui.element("div").classes("page-heading"):
                with ui.element("div"):
                    ui.label("MANUAL COMBAT / DEBUG").classes("eyebrow")
                    ui.label("The proving ground.").classes("page-title")
                    ui.label(self._scenario_summary()).classes("muted")
                button("Restart scenario", self.confirm_reset)
            self.error_label = (
                ui.label(self.ui_state.error)
                .classes("notice error")
                .props("role=alert")
            )
            self.error_label.set_visibility(bool(self.ui_state.error))
            if state.outcome:
                ui.label(f"Battle over · {describe_outcome(state.outcome)}").classes(
                    "notice victory"
                ).props("role=status")
            self.turn_bar(current)
            with ui.element("div").classes("workspace"):
                self.roster()
                self.arena()
                self.inspector(selected)
            self.timeline()
            with ui.element("div").classes("debug-grid"):
                self.event_log()
                self.state_panel()
            ui.label(
                "One independent session per page · reloading the page restarts the battle · Ctrl+C in the terminal to quit"
            ).classes("footer-note")
        self.trail = ()

    def debug_json(self, key: str, title: str, data: Any) -> None:
        """Draw an expandable section showing data as indented JSON.

        Args:
            key: Identifier used to remember whether the section is expanded.
            title: Heading of the section.
            data: Data to show: JSON-serializable, apart from sets and the
                dataclasses inside them.
        """
        with ui.expansion(
            title,
            value=key in self.ui_state.open_sections,
            on_value_change=lambda e: self.remember_section(key, e.value),
        ).classes("debug-expansion"):
            ui.label(
                json.dumps(data, indent=2, ensure_ascii=False, default=_json_default)
            ).classes("json-data")

    def turn_bar(self, unit: BattleUnit) -> None:
        """Draw the bar with the current unit, its turn resources and its time.

        Args:
            unit: The unit whose turn it is, or that acted last if the battle is over.
        """
        state = self.session.state
        turn = state.turn_state
        with (
            ui.element("section")
            .classes("turn-bar")
            .style(f"--unit-color: {unit_color(unit)}")
        ):
            with ui.element("div").classes("turn-identity"):
                ui.label("LAST TO ACT" if state.is_over else "CURRENT UNIT").classes(
                    "eyebrow"
                )
                ui.label(unit.id).classes("current-name").props(
                    "data-testid=current-unit"
                )
                ui.label(team_name(unit.team)).classes("muted")
            for label, spent in [
                ("Move", turn.has_moved),
                ("Action", turn.has_acted),
            ]:
                ui.label(f"{label} · {'spent' if spent else 'available'}").classes(
                    "resource spent" if spent else "resource"
                )
            ui.label(f"AP · {unit.current_ap}/{unit.base_stats.max_ap}").classes(
                "resource"
            )
            time = state.next_turn_time.get(unit.id, "—")
            ui.label(f"t {time}").classes("turn-time")

    def roster(self) -> None:
        """Draw the list of units grouped by team, with alive counts."""
        state = self.session.state
        with ui.element("aside").classes("panel roster"):
            ui.label("Units on the field").classes("panel-title")
            for team in dict.fromkeys(unit.team for unit in state.units.values()):
                members = [unit for unit in state.units.values() if unit.team == team]
                alive = sum(unit.is_alive for unit in members)
                ui.label(f"{team_name(team)} · {alive}/{len(members)}").classes(
                    "team-heading"
                )
                for unit in members:
                    self.unit_card(unit)
            ui.label("Knocked out bodies stay as obstacles.").classes("scenario-note")

    def unit_card(self, unit: BattleUnit) -> None:
        """Draw a clickable card with a unit's HP, position, speed and AP.

        Args:
            unit: The unit to show.
        """
        selected = unit.id == self.ui_state.selected_id
        with (
            button(
                "",
                partial(self.select, unit.id),
                css="unit-card selected" if selected else "unit-card",
            )
            .style(f"--unit-color: {unit_color(unit)}")
            .props(f'aria-label="Inspect {unit.id}"')
        ):
            with ui.element("div").classes("unit-card-line"):
                ui.label(unit.id).classes("unit-name")
                ui.label(
                    f"{unit.current_hp}/{max_hp_text(unit)} HP"
                    if unit.is_alive
                    else "KO"
                ).classes("mono")
            hp_bar(unit)
            ui.label(
                f"({unit.position.x}, {unit.position.y}) · speed {unit.stat(Stat.SPEED)}"
                f" · {unit.current_ap}/{unit.base_stats.max_ap} AP"
            ).classes("muted small")
            for status in unit.statuses.values():
                ui.label(describe_status(status)).classes("status-line")

    def arena(self) -> None:
        """Draw the board panel: mode commands, hint and cells."""
        state = self.session.state
        with ui.element("section").classes("panel arena"):
            with ui.element("div").classes("panel-top"):
                ui.label("Battlefield").classes("panel-title")
                ui.label("Solid border: turn · dashed: selection").classes(
                    "muted small"
                )
            self.command_bar()
            self.hint = ui.label(
                "Scenario over. You can inspect the state or restart."
                if state.is_over
                else self._hint()
            ).classes("command-hint")
            with (
                ui.element("div").classes("board-scroll"),
                ui.element("div")
                .classes("board")
                .style(
                    f"grid-template-columns: 22px repeat({state.board.width}, minmax(64px, 1fr))"
                ),
            ):
                ui.label("y/x").classes("axis")
                for x in range(state.board.width):
                    ui.label(str(x)).classes("axis")
                for y in range(state.board.height):
                    ui.label(str(y)).classes("axis")
                    for x in range(state.board.width):
                        self.cell(BoardPosition(x, y))

    def command_bar(self) -> None:
        """Draw the mode buttons, with the number of choices, and the end turn button.

        Besides inspect and move there is one button per skill of the current
        unit, in the unit's order.
        """
        skills = self.session.state.skills
        modes: list[tuple[str, Mode, str, int]] = [
            ("Inspect", "inspect", "", 1),
            ("Move", "move", "", len(self.destinations)),
            *(
                (skills[skill_id].name, "skill", skill_id, len(targets))
                for skill_id, targets in self.skill_targets.items()
            ),
        ]
        active = (self.ui_state.mode, self.ui_state.skill_id)
        with ui.element("div").classes("command-bar"):
            for name, mode, skill_id, choices in modes:
                self.mode_buttons[(mode, skill_id)] = button(
                    name if mode == "inspect" else f"{name} · {choices}",
                    partial(self.set_mode, mode, skill_id),
                    enabled=choices > 0,
                    css="active" if active == (mode, skill_id) else "",
                )
            end_turn = EndTurnCommand(actor_id=self.session.current_unit_id)
            button(
                "End turn →",
                partial(self.run_command, end_turn, self.session.revision),
                enabled=not self.session.state.is_over,
                css="primary end-turn",
            )

    def cell(self, position: BoardPosition) -> None:
        """Draw one board cell with its unit or obstacle, highlights and click handler.

        Args:
            position: The cell to draw.
        """
        state = self.session.state
        unit = state.unit_at(position)
        obstacle = state.board.is_blocked(position)
        classes = ["cell", *self._option_classes(position)]
        style = f"--unit-color: {unit_color(unit) if unit else '#91cdb0'}"
        if position in self.trail:
            step = self.trail.index(position)
            classes.append("trail")
            style += (
                f"; --trail-color: {self.trail_color}"
                f"; --trail-delay: {step * TRAIL_STEP_MS}ms"
            )
            if step == len(self.trail) - 1:
                classes.append("arrived")
        if obstacle:
            classes.append("obstacle-cell")
        zone = state.zones.get(position)
        if zone:
            classes.append("zone-cell")
            style += f"; --zone-color: {zone_color(zone.definition.id)}"
        if unit:
            if unit.id == self.session.current_unit_id and not state.is_over:
                classes.append("current-cell")
            if unit.id == self.ui_state.selected_id:
                classes.append("selected-cell")
            if not unit.is_alive:
                classes.append("ko-cell")
        x, y = position.x, position.y
        label = f"Cell {x}, {y}" + (
            f": {unit.id}" if unit else ": obstacle" if obstacle else ""
        )
        if zone:
            label += f", zone {describe_zone(zone)}"
        with (
            button(
                "",
                partial(self.cell_clicked, position, self.session.revision),
                css=" ".join(classes),
            )
            .props(f'aria-label="{label}" data-testid=cell-{x}-{y}')
            .on("mouseenter", partial(self.hover_cell, position))
            .on("mouseleave", partial(self.hover_cell, None))
            .style(style)
        ) as cell:
            self.cells[position] = cell
            ui.label(f"{x},{y}").classes("coordinate")
            if zone:
                turns = zone.remaining_turns
                ui.label(
                    zone.definition.name + ("" if turns is None else f" · {turns}")
                ).classes("zone-tag")
            if unit:
                ui.label(unit.id[:2].upper() if unit.is_alive else "× KO").classes(
                    "unit-token"
                )
                ui.label(unit.id).classes("piece-name")
                hp_bar(unit)
                ui.label(f"{unit.current_hp}/{max_hp_text(unit)} HP").classes(
                    "piece-hp"
                )
                if unit.statuses:
                    ui.label(
                        " ".join(s.definition.name for s in unit.statuses.values())
                    ).classes("piece-statuses")
                with ui.element("div").classes("damage-preview") as container:
                    central = ui.label().classes("damage-central")
                    spread = ui.label().classes("damage-range")
                self.preview_labels[position] = (container, central, spread)
                self._show_damage_preview(position, self._damage_preview(unit))
            elif obstacle:
                ui.label("Obstacle").classes("obstacle-label")
            else:
                text, css = self._empty_cell(position)
                self.empty_labels[position] = ui.label(text).classes(css)

    def inspector(self, unit: BattleUnit) -> None:
        """Draw the details of the selected unit.

        Args:
            unit: The selected unit.
        """
        state = self.session.state
        with ui.element("aside").classes("panel inspector"):
            ui.label("Inspector · selected unit").classes("panel-title")
            ui.label(unit.id).classes("inspector-name").style(
                f"color: {unit_color(unit)}"
            ).props("data-testid=selected-unit")
            ui.label(team_name(unit.team)).classes("muted")
            ui.label("ON THE FIELD" if unit.is_alive else "KO · OBSTACLE").classes(
                "badge"
            )
            stat("Current / max HP", f"{unit.current_hp} / {max_hp_text(unit)}")
            stat("Current / max AP", f"{unit.current_ap} / {unit.base_stats.max_ap}")
            stat("Position", f"({unit.position.x}, {unit.position.y})")
            for name, base in asdict(unit.base_stats).items():
                value = unit.stat(Stat(name)) if name in Stat else base
                if name in RESISTANCES.values() and base == value == 0:
                    continue
                stat(name, base if value == base else f"{base} → {value}")
            for multiplier in DAMAGE_MULTIPLIERS:
                if (value := unit.stat(multiplier)) != BASE_DAMAGE_MULTIPLIER:
                    stat(multiplier.value, f"{value}%")
            for status in unit.statuses.values():
                stat("Status", describe_status(status))
            if not unit.statuses:
                stat("Statuses", "—")
            stat(
                "Skills",
                ", ".join(state.skills[skill_id].name for skill_id in unit.skill_ids)
                or "—",
            )
            stat("Delay per turn", turn_delay(unit))
            stat(
                "Next turn",
                state.next_turn_time.get(unit.id, "— out of the timeline"),
            )
            if unit.id == self.session.current_unit_id:
                stat("has_moved", state.turn_state.has_moved)
                stat("has_acted", state.turn_state.has_acted)
            self.debug_json(
                "unit", "Unit JSON", {**asdict(unit), "is_alive": unit.is_alive}
            )

    def timeline(self) -> None:
        """Draw the next 10 turns, or a notice when the battle is over."""
        state = self.session.state
        with ui.element("section").classes("panel timeline"):
            ui.label("Turn order · next 10 turns").classes("panel-title")
            if state.is_over:
                ui.label("Battle over: no more turns.").classes("muted")
                return
            with ui.element("div").classes("timeline-strip"):
                for index, unit_id in enumerate(preview_turns(state, 10)):
                    unit = state.unit(unit_id)
                    button(
                        f"{'NOW' if index == 0 else index + 1} · {unit_id}",
                        partial(self.select, unit_id),
                        css="timeline-chip",
                    ).style(f"color: {unit_color(unit)}")

    def event_log(self) -> None:
        """Draw the executed commands, newest first, with their events."""
        skills_only = self.ui_state.skills_only
        with ui.element("section").classes("panel event-log"):
            with ui.element("div").classes("panel-top"):
                ui.label(f"Command log · {len(self.session.history)}").classes(
                    "panel-title"
                )
                button(
                    "Show all" if skills_only else "Skills only",
                    self.toggle_skill_filter,
                    css="small",
                )
            records = [
                record
                for record in reversed(self.session.history)
                if not skills_only or isinstance(record.command, UseSkillCommand)
            ]
            with ui.element("div").classes("log-entries"):
                if not records:
                    ui.label(
                        "No skills used yet."
                        if skills_only
                        else "Waiting for the first command."
                    ).classes("empty-log")
                for record in records:
                    with ui.element("div").classes("log-record"):
                        ui.label(describe_command(record)).classes("log-heading")
                        for event in record.events:
                            ui.label(describe_event(event)).classes("log-message")
                        self.debug_json(
                            f"command-{record.number}",
                            "Command and event details",
                            record_to_json(record),
                        )
                if not skills_only:
                    with ui.element("div").classes("log-record"):
                        ui.label("#000 · Battle start · t 0").classes("log-heading")
                        for event in self.session.start_events:
                            ui.label(describe_event(event)).classes("log-message")

    def state_panel(self) -> None:
        """Draw a summary of the engine state and its full JSON."""
        state = self.session.state
        alive = sum(unit.is_alive for unit in state.units.values())
        with ui.element("section").classes("panel state-panel"):
            ui.label("Engine state").classes("panel-title")
            stat("Commands executed", len(self.session.history))
            stat("Units alive / KO", f"{alive} / {len(state.units) - alive}")
            stat(
                "Outcome",
                describe_outcome(state.outcome) if state.outcome else "in progress",
            )
            stat("has_moved", state.turn_state.has_moved)
            stat("has_acted", state.turn_state.has_acted)
            self.debug_json("state", "Full state · JSON", _state_data(state))
            self.debug_json(
                "available",
                "Available options · JSON",
                {
                    "destinations": [
                        {**asdict(p), "cost": cost}
                        for p, cost in self.destinations.items()
                    ],
                    "skill_targets": self.skill_targets,
                    "can_end_turn": not state.is_over,
                },
            )
