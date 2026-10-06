"""Zones tab of the lab: zone catalog and zone form."""

from collections.abc import Mapping
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.zone_files import zone_to_data
from src.gui.draft_editor import ContentItem
from src.gui.effect_list import EffectListEditor


class ZoneEditor(EffectListEditor):
    """The zones tab: create, change and delete zones in user/zones/.

    "Try in battle" restarts the scenario being played, with the saved zones;
    scenarios place them on the board.
    """

    KIND = "zones"
    NOUN = "zone"
    EYEBROW = "LAB / ZONES"
    TITLE = "Shaping the terrain."
    SUBTITLE = (
        "Changes are saved to user/zones/; scenarios place zones on the board "
        "in the Scenarios tab."
    )

    def new_draft(self) -> dict[str, Any]:
        """Return the draft of a three-turn zone with no effect yet."""
        return {
            "schema": 1,
            "id": "",
            "name": "",
            "on_enter": [],
            "on_stay": [],
            "turns": 3,
            "move_cost": 1,
        }

    def catalog(self) -> Mapping[str, ContentItem]:
        """Return the valid zones, by ID."""
        return self.session.zones

    def catalog_errors(self) -> list[ContentFileError]:
        """Return the problems of the zone files left out of the catalog."""
        return self.session.zone_errors

    def to_data(self, item_id: str) -> dict[str, Any]:
        """Return a catalog zone as content of its file."""
        return zone_to_data(self.session.zones[item_id])

    def save_draft(self, data: dict[str, Any], *, is_new: bool) -> ContentItem:
        """Save a zone draft through the session."""
        return self.session.save_zone_draft(data, is_new=is_new)

    def delete_item(self, item_id: str) -> None:
        """Delete a user zone through the session."""
        self.session.delete_zone(item_id)

    def start_battle(self) -> None:
        """Restart the scenario being played, reading the content files again."""
        self.session.reset()

    def saved_message(self, item_id: str) -> str:
        """Confirmation shown after saving, with how to use the zone."""
        return (
            f"Saved to user/zones/{item_id}.json. "
            "Place it on the board of a scenario in the Scenarios tab."
        )

    def form(self) -> None:
        """Draw the duration, the move cost and the effects of the draft."""
        ui.label("Duration and cost").classes("form-heading")
        with ui.element("div").classes("form-row"):
            self.number("Turns of any unit (empty: no limit)", ("turns",), min=1)
            self.number("Move cost to enter", ("move_cost",), min=1)
        ui.label(
            "Zones placed by a scenario have no source: they cannot use damage "
            "based on attack, directly or through a status."
        ).classes("muted small")
        ui.label("Effects on a unit starting its turn here").classes("form-heading")
        self.effect_list("on_stay", min_count=0)
        ui.label("Effects on a unit entering the cell").classes("form-heading")
        ui.label(
            "Applied at every step into the cell, destination included. The "
            "move cost is saved, but not applied yet."
        ).classes("muted small")
        self.effect_list("on_enter", min_count=0)
