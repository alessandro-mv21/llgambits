"""Statuses tab of the lab: status catalog and status form."""

from collections.abc import Mapping
from functools import partial
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.status_files import status_to_data
from src.gui.draft_editor import ContentItem
from src.gui.effect_list import EffectListEditor
from src.gui.presentation import MODIFIER_OPS, TRIGGER_LABELS
from src.gui.widgets import button
from src.sim.modifiers import Stat

NEW_MODIFIER = {"stat": "incoming_damage", "op": "multiply", "value": 50}
"""Modifier added by the "+ Modifier" button: half the damage received."""


class StatusEditor(EffectListEditor):
    """The statuses tab: create, change and delete statuses in user/statuses/.

    "Try in battle" restarts the scenario being played, with the saved
    statuses; skills apply them.
    """

    KIND = "statuses"
    NOUN = "status"
    EYEBROW = "LAB / STATUSES"
    TITLE = "Composing statuses."
    SUBTITLE = (
        "Changes are saved to user/statuses/; skills apply statuses with the "
        "Apply status effect."
    )

    def new_draft(self) -> dict[str, Any]:
        """Return the draft of a one-turn status with no effect yet."""
        return {
            "schema": 1,
            "id": "",
            "name": "",
            "description": "",
            "modifiers": [],
            "periodic": [],
            "turns": 1,
            "consumed_by": None,
        }

    def catalog(self) -> Mapping[str, ContentItem]:
        """Return the valid statuses, by ID."""
        return self.session.statuses

    def catalog_errors(self) -> list[ContentFileError]:
        """Return the problems of the status files left out of the catalog."""
        return self.session.status_errors

    def to_data(self, item_id: str) -> dict[str, Any]:
        """Return a catalog status as content of its file."""
        return status_to_data(self.session.statuses[item_id])

    def save_draft(self, data: dict[str, Any], *, is_new: bool) -> ContentItem:
        """Save a status draft through the session."""
        return self.session.save_status_draft(data, is_new=is_new)

    def delete_item(self, item_id: str) -> None:
        """Delete a user status through the session."""
        self.session.delete_status(item_id)

    def start_battle(self) -> None:
        """Restart the scenario being played, reading the content files again."""
        self.session.reset()

    def saved_message(self, item_id: str) -> str:
        """Confirmation shown after saving, with how to use the status."""
        return (
            f"Saved to user/statuses/{item_id}.json. "
            "Apply it from a skill in the Skills tab."
        )

    def form(self) -> None:
        """Draw the duration, the modifiers and the periodic effects of the draft."""
        draft = self.state.draft
        ui.label("Duration").classes("form-heading")
        with ui.element("div").classes("form-row"):
            self.number("Turns (empty: no limit)", ("turns",), min=1)
            self.mark(
                ui.select(
                    TRIGGER_LABELS,
                    label="Consumed by",
                    value=draft.get("consumed_by") or "",
                    on_change=lambda e: self.set_field(
                        ("consumed_by",), e.value or None
                    ),
                ),
                "consumed_by",
            )
        ui.label("Stat modifiers, while the status lasts").classes("form-heading")
        for index, modifier in enumerate(draft["modifiers"]):
            self.modifier_row(index, modifier)
        self.field_error("modifiers")
        if not self.read_only:
            button("+ Modifier", self.add_modifier, css="small")
        ui.label("Effects at the start of each of the bearer's turns").classes(
            "form-heading"
        )
        self.effect_list("periodic", min_count=0)

    def add_modifier(self) -> None:
        """Append a modifier to the draft."""
        self.state.draft["modifiers"].append(dict(NEW_MODIFIER))
        self.render.refresh()

    def remove_modifier(self, index: int) -> None:
        """Remove a modifier from the draft.

        Args:
            index: Position of the modifier.
        """
        del self.state.draft["modifiers"][index]
        self.render.refresh()

    def modifier_row(self, index: int, modifier: dict[str, Any]) -> None:
        """Draw one modifier of the draft: statistic, operation and value.

        Args:
            index: Position of the modifier.
            modifier: The modifier, as content of a status file.
        """
        prefix = f"modifiers[{index}]"
        with ui.element("div").classes("effect-row"):
            ui.label(f"{index + 1}.").classes("mono")
            self.mark(
                ui.select(
                    {stat.value: stat.value.replace("_", " ") for stat in Stat},
                    label="Stat",
                    value=modifier.get("stat"),
                    on_change=lambda e: self.set_field(
                        ("modifiers", index, "stat"), e.value
                    ),
                ),
                f"{prefix}.stat",
            )
            self.mark(
                ui.select(
                    MODIFIER_OPS,
                    label="Operation",
                    value=modifier.get("op"),
                    on_change=lambda e: self.set_field(
                        ("modifiers", index, "op"), e.value
                    ),
                ),
                f"{prefix}.op",
            )
            self.number("Value", ("modifiers", index, "value"))
            if not self.read_only:
                with ui.element("div").classes("effect-controls"):
                    button(
                        "✕", partial(self.remove_modifier, index), css="small"
                    ).props(f'aria-label="Remove modifier {index + 1}"')
        self.field_error(prefix)
