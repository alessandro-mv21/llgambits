"""Scenarios tab of the lab: scenario catalog and scenario form.

"Try in battle" plays the draft as it is, saved or not; saving writes it to
user/scenarios/.
"""

from collections.abc import Mapping
from copy import deepcopy
from functools import partial
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.scenario_files import scenario_to_data
from src.describe import team_name
from src.gui.draft_editor import ContentItem, DraftEditor
from src.gui.presentation import zone_color
from src.gui.widgets import button
from src.sim.config import DEFAULT_AP_PER_TURN, DEFAULT_CRIT_CHANCE, DEFAULT_MAX_AP
from src.sim.modifiers import MAX_RESISTANCE, MIN_RESISTANCE
from src.sim.unit import Team

NEW_UNIT_STATS = {
    "max_hp": 100,
    "movement_range": 3,
    "attack": 20,
    "defence": 0,
    "speed": 100,
    "max_ap": DEFAULT_MAX_AP,
    "ap_per_turn": DEFAULT_AP_PER_TURN,
    "crit_chance": DEFAULT_CRIT_CHANCE,
    "fire_resistance": 0,
    "ice_resistance": 0,
    "lightning_resistance": 0,
    "wind_resistance": 0,
}
"""Statistics of a unit added to a new scenario."""

NEW_UNIT_SKILLS = ("attack",)
"""Skills of a unit added to a new scenario."""

STAT_LABELS = {
    "max_hp": "Max HP",
    "movement_range": "Move",
    "attack": "Attack",
    "defence": "Defence",
    "speed": "Speed",
    "max_ap": "Max AP",
    "ap_per_turn": "AP per turn",
    "crit_chance": "Crit %",
}
"""Label of each statistic in the unit form other than the resistances, in
display order."""

RESISTANCE_LABELS = {
    "fire_resistance": "Fire res. %",
    "ice_resistance": "Ice res. %",
    "lightning_resistance": "Lightning res. %",
    "wind_resistance": "Wind res. %",
}
"""Label of each resistance in the unit form, in display order; they have a
row of their own."""


def _new_unit(unit_id: str, team: Team, x: int, y: int) -> dict[str, Any]:
    """Draft of a unit at full health, not a boss, with NEW_UNIT_STATS and NEW_UNIT_SKILLS."""
    return {
        "id": unit_id,
        "team": team.value,
        "boss": False,
        "position": {"x": x, "y": y},
        "stats": dict(NEW_UNIT_STATS),
        "current_hp": NEW_UNIT_STATS["max_hp"],
        "skills": list(NEW_UNIT_SKILLS),
    }


OBSTACLE_BRUSH = "obstacle"
"""Value of the board brush that adds and removes obstacles; the other values
are zone IDs."""


class ScenarioEditor(DraftEditor):
    """The scenarios tab: create, change, delete and play scenarios.

    Attributes:
        brush: What a click on the board preview places: OBSTACLE_BRUSH or the
            ID of a zone.
    """

    brush = OBSTACLE_BRUSH

    KIND = "scenarios"
    NOUN = "scenario"
    EYEBROW = "LAB / SCENARIOS"
    TITLE = "Setting up battles."
    SUBTITLE = (
        "Board, units, stats and skills. Try in battle plays the draft as it is; "
        "saving writes it to user/scenarios/."
    )

    def new_draft(self) -> dict[str, Any]:
        """Return the draft of a duel on a 5 x 4 board."""
        return {
            "schema": 1,
            "id": "",
            "name": "",
            "description": "",
            "board": {"width": 5, "height": 4, "obstacles": []},
            "units": [
                _new_unit("hero", Team.PLAYER, 1, 1),
                _new_unit("rival", Team.OPPONENT, 3, 2),
            ],
            "zones": [],
        }

    def catalog(self) -> Mapping[str, ContentItem]:
        """Return the valid scenarios, by ID."""
        return self.session.scenarios

    def catalog_errors(self) -> list[ContentFileError]:
        """Return the problems of the scenario files left out of the catalog."""
        return self.session.scenario_errors

    def to_data(self, item_id: str) -> dict[str, Any]:
        """Return a catalog scenario as content of its file."""
        return scenario_to_data(self.session.scenarios[item_id])

    def save_draft(self, data: dict[str, Any], *, is_new: bool) -> ContentItem:
        """Save a scenario draft through the session."""
        return self.session.save_scenario_draft(data, is_new=is_new)

    def delete_item(self, item_id: str) -> None:
        """Delete a user scenario through the session."""
        self.session.delete_scenario(item_id)

    def start_battle(self) -> None:
        """Play the draft, saved or not, with the current skills."""
        self.session.start_scenario(self.session.scenario_from_draft(self.state.draft))

    def add_unit(self) -> None:
        """Append a copy of the last unit, not a boss, on the first free cell of the board.

        A free cell has neither a unit nor an obstacle.
        """
        units = self.state.draft["units"]
        board = self.state.draft["board"]
        taken = {(u["position"].get("x"), u["position"].get("y")) for u in units}
        taken |= self._obstacle_cells()
        free = next(
            (
                (x, y)
                for y in range(board.get("height") or 0)
                for x in range(board.get("width") or 0)
                if (x, y) not in taken
            ),
            (0, 0),
        )
        unit = deepcopy(units[-1]) if units else _new_unit("unit", Team.PLAYER, 0, 0)
        existing = {u["id"] for u in units}
        number = len(units) + 1
        while f"unit_{number}" in existing:
            number += 1
        unit["id"] = f"unit_{number}"
        unit["position"] = {"x": free[0], "y": free[1]}
        unit["boss"] = False
        units.append(unit)
        self.render.refresh()

    def remove_unit(self, index: int) -> None:
        """Remove a unit from the draft.

        Args:
            index: Position of the unit in the draft.
        """
        del self.state.draft["units"][index]
        self.render.refresh()

    def toggle_skill(self, index: int, skill_id: str, has_skill: bool) -> None:
        """Give or take a skill from a unit of the draft.

        Skills are kept in catalog order, followed by any unknown ones.

        Args:
            index: Position of the unit in the draft.
            skill_id: ID of the skill.
            has_skill: Whether the unit should have it.
        """
        unit = self.state.draft["units"][index]
        chosen = set(unit.get("skills", []))
        if has_skill:
            chosen.add(skill_id)
        else:
            chosen.discard(skill_id)
        known = [s for s in self.session.skills if s in chosen]
        unknown = [s for s in unit.get("skills", []) if s in chosen and s not in known]
        unit["skills"] = known + unknown

    def set_position(self, index: int, axis: str, value: Any) -> None:
        """Store a coordinate of a unit and redraw the board preview.

        Args:
            index: Position of the unit in the draft.
            axis: "x" or "y".
            value: The new coordinate.
        """
        self.set_field(("units", index, "position", axis), value)
        self.board_preview.refresh()

    def _obstacle_cells(self) -> set[tuple[Any, Any]]:
        """The (x, y) of every obstacle of the draft."""
        return {
            (o.get("x"), o.get("y"))
            for o in self.state.draft["board"].get("obstacles", [])
        }

    def toggle_obstacle(self, x: int, y: int) -> None:
        """Add an obstacle on a cell of the draft, or remove the ones already there.

        Args:
            x: Column of the cell.
            y: Row of the cell.
        """
        obstacles = self.state.draft["board"].setdefault("obstacles", [])
        kept = [o for o in obstacles if (o.get("x"), o.get("y")) != (x, y)]
        if len(kept) == len(obstacles):
            kept.append({"x": x, "y": y})
        obstacles[:] = kept
        zones = self.state.draft.setdefault("zones", [])
        zones[:] = [z for z in zones if self._zone_cell(z) != (x, y)]
        self.board_preview.refresh()

    @staticmethod
    def _zone_cell(zone: dict[str, Any]) -> tuple[Any, Any]:
        """The (x, y) of a zone of the draft."""
        return zone["position"].get("x"), zone["position"].get("y")

    def toggle_zone(self, x: int, y: int) -> None:
        """Put the brush's zone on a cell of the draft, or remove it if already there.

        Another zone on the cell is replaced; an obstacle there is removed.

        Args:
            x: Column of the cell.
            y: Row of the cell.
        """
        zones = self.state.draft.setdefault("zones", [])
        here = [z for z in zones if self._zone_cell(z) == (x, y)]
        zones[:] = [z for z in zones if self._zone_cell(z) != (x, y)]
        if not any(z.get("zone") == self.brush for z in here):
            zones.append({"position": {"x": x, "y": y}, "zone": self.brush})
        obstacles = self.state.draft["board"].setdefault("obstacles", [])
        obstacles[:] = [o for o in obstacles if (o.get("x"), o.get("y")) != (x, y)]
        self.board_preview.refresh()

    def paint(self, x: int, y: int) -> None:
        """Apply the brush to a cell of the board preview.

        Args:
            x: Column of the cell.
            y: Row of the cell.
        """
        if self.brush == OBSTACLE_BRUSH:
            self.toggle_obstacle(x, y)
        else:
            self.toggle_zone(x, y)

    def set_brush(self, value: str) -> None:
        """Choose what clicks on the board preview place, and redraw it.

        The preview is redrawn because the cells with units are clickable only
        with a zone brush.

        Args:
            value: OBSTACLE_BRUSH or the ID of a zone.
        """
        self.brush = value
        self.board_preview.refresh()

    def form(self) -> None:
        """Draw the board size, its preview and the units of the draft."""
        units = self.state.draft["units"]
        ui.label("Board").classes("form-heading")
        with ui.element("div").classes("form-row"):
            self.number("Width", ("board", "width"), min=1)
            self.number("Height", ("board", "height"), min=1)
        self.field_error("board")
        self.board_preview = ui.refreshable(self._board_preview)
        self.board_preview()
        error = self.state.error
        if error and error.field.startswith(("board.obstacles", "zones")):
            ui.label(f"{error.field}: {error.reason}").classes("field-error")
        ui.label(f"Units · {len(units)}").classes("form-heading")
        self.field_error("units")
        for index, unit in enumerate(units):
            self.unit_card(index, unit)
        if not self.read_only:
            button("+ Unit", self.add_unit, css="small")

    def _board_preview(self) -> None:
        """Draw the board from the draft, with each unit's number on its cell.

        Obstacles are hatched and zones tinted, with their ID on empty cells.
        Unless the form is read only, a brush chooses what clicks place: with
        the obstacle brush, clicking a cell without units adds or removes an
        obstacle; with a zone, clicking any cell puts or removes that zone.
        """
        board = self.state.draft["board"]
        width, height = board.get("width"), board.get("height")
        if not (isinstance(width, int) and isinstance(height, int)):
            return
        if not (0 < width <= 20 and 0 < height <= 20):
            return
        on_cell = {
            (u["position"].get("x"), u["position"].get("y")): (index + 1, u["id"])
            for index, u in enumerate(self.state.draft["units"])
        }
        obstacles = self._obstacle_cells()
        zones = {
            self._zone_cell(z): z.get("zone", "")
            for z in self.state.draft.get("zones", [])
        }
        if not self.read_only:
            brushes = {OBSTACLE_BRUSH: "Obstacle"} | {
                zone_id: f"Zone · {zone.name}"
                for zone_id, zone in self.session.zones.items()
            }
            if self.brush not in brushes:
                self.brush = OBSTACLE_BRUSH
            with ui.element("div").classes("form-row"):
                ui.select(
                    brushes,
                    label="Click places",
                    value=self.brush,
                    on_change=lambda e: self.set_brush(e.value),
                ).props('data-testid="board-brush"')
            ui.label(
                "Click an empty cell to add or remove an obstacle, or any cell "
                "to add or remove the chosen zone."
            ).classes("muted small")
        with (
            ui.element("div")
            .classes("board-preview")
            .style(f"grid-template-columns: repeat({width}, 1fr)")
        ):
            for y in range(height):
                for x in range(width):
                    zone_id = zones.get((x, y))
                    zone_note = f" · zone {zone_id}" if zone_id else ""
                    if (x, y) in on_cell:
                        number, unit_id = on_cell[(x, y)]
                        cell = ui.label(str(number)).classes("preview-cell occupied")
                        cell.props(f'title="{unit_id} · {x}, {y}{zone_note}"')
                        clickable = self.brush != OBSTACLE_BRUSH
                    else:
                        obstacle = (x, y) in obstacles
                        text = "▦" if obstacle else zone_id[:4] if zone_id else "·"
                        cell = ui.label(text).classes(
                            "preview-cell obstacle" if obstacle else "preview-cell"
                        )
                        cell.props(
                            f'title="{x}, {y}'
                            + (" · obstacle" if obstacle else zone_note)
                            + '"'
                        )
                        clickable = True
                    if zone_id:
                        cell.classes("zoned").style(
                            f"--zone-color: {zone_color(zone_id)}"
                        )
                    if not self.read_only and clickable:
                        cell.classes("editable").on("click", partial(self.paint, x, y))

    def unit_card(self, index: int, unit: dict[str, Any]) -> None:
        """Draw the fields of one unit: identity, position, HP, stats and skills.

        Args:
            index: Position of the unit in the draft.
            unit: The unit, as content of a scenario file.
        """
        prefix = f"units[{index}]"
        with ui.element("div").classes("unit-form"):
            with ui.element("div").classes("unit-form-top"):
                ui.label(f"{index + 1}. {unit.get('id') or 'unit'}").classes(
                    "panel-title"
                )
                if not self.read_only:
                    button(
                        "✕",
                        partial(self.remove_unit, index),
                        enabled=len(self.state.draft["units"]) > 1,
                        css="small",
                    ).props(f'aria-label="Remove unit {index + 1}"')
            with ui.element("div").classes("form-row"):
                self.mark(
                    ui.input(
                        "Unit ID",
                        value=unit.get("id", ""),
                        on_change=lambda e: self.set_field(
                            ("units", index, "id"), e.value
                        ),
                    ),
                    f"{prefix}.id",
                )
                self.mark(
                    ui.select(
                        {team.value: team_name(team) for team in Team},
                        label="Team",
                        value=unit.get("team"),
                        on_change=lambda e: self.set_field(
                            ("units", index, "team"), e.value
                        ),
                    ),
                    f"{prefix}.team",
                )
                self.mark(
                    ui.checkbox(
                        "Boss",
                        value=bool(unit.get("boss", False)),
                        on_change=lambda e: self.set_field(
                            ("units", index, "boss"), bool(e.value)
                        ),
                    ),
                    f"{prefix}.boss",
                )
                for axis in ("x", "y"):
                    self.mark(
                        ui.number(
                            axis,
                            value=unit["position"].get(axis),
                            min=0,
                            precision=0,
                            on_change=lambda e, axis=axis: self.set_position(
                                index, axis, e.value
                            ),
                        ),
                        f"{prefix}.position.{axis}",
                    )
                self.number("HP at start", ("units", index, "current_hp"), min=1)
            self.field_error(f"{prefix}.position")
            with ui.element("div").classes("form-row"):
                for key, label in STAT_LABELS.items():
                    self.number(label, ("units", index, "stats", key))
            with ui.element("div").classes("form-row"):
                for key, label in RESISTANCE_LABELS.items():
                    self.number(
                        label,
                        ("units", index, "stats", key),
                        min=MIN_RESISTANCE,
                        max=MAX_RESISTANCE,
                    )
            self.field_error(f"{prefix}.stats")
            with ui.element("div").classes("unit-skills"):
                owned = unit.get("skills", [])
                for skill_id, skill in self.session.skills.items():
                    self.mark(
                        ui.checkbox(
                            skill.name,
                            value=skill_id in owned,
                            on_change=lambda e, s=skill_id: self.toggle_skill(
                                index, s, bool(e.value)
                            ),
                        ).props(f'data-testid="skill-{index}-{skill_id}"'),
                        f"{prefix}.skills",
                    )
            errors = [
                error
                for error in [self.state.error]
                if error and error.field.startswith(f"{prefix}.skills")
            ]
            for error in errors:
                ui.label(error.reason).classes("field-error")
