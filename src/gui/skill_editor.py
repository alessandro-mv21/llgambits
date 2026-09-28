"""Skills tab of the lab: skill catalog and skill form."""

from collections.abc import Mapping
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.skill_files import skill_to_data
from src.gui.draft_editor import ContentItem
from src.gui.effect_list import NEW_EFFECT, EffectListEditor
from src.gui.presentation import SIDE_LABELS


class SkillEditor(EffectListEditor):
    """The skills tab: create, change and delete skills in user/skills/.

    "Try in battle" restarts the scenario being played, with the saved skills.
    """

    KIND = "skills"
    NOUN = "skill"
    EYEBROW = "LAB / SKILLS"
    TITLE = "Composing skills."
    SUBTITLE = (
        "Changes are saved to user/skills/; units get skills in the Scenarios tab."
    )

    def new_draft(self) -> dict[str, Any]:
        """Return the draft of a basic single-target damage skill."""
        return {
            "schema": 1,
            "id": "",
            "name": "",
            "targeting": {
                "type": "unit",
                "side": "enemy",
                "max_distance": 1,
                "requires_alive": True,
            },
            "effects": [dict(NEW_EFFECT)],
        }

    def catalog(self) -> Mapping[str, ContentItem]:
        """Return the valid skills, by ID."""
        return self.session.skills

    def catalog_errors(self) -> list[ContentFileError]:
        """Return the problems of the skill files left out of the catalog."""
        return self.session.skill_errors

    def to_data(self, item_id: str) -> dict[str, Any]:
        """Return a catalog skill as content of its file."""
        return skill_to_data(self.session.skills[item_id])

    def save_draft(self, data: dict[str, Any], *, is_new: bool) -> ContentItem:
        """Save a skill draft through the session."""
        return self.session.save_skill_draft(data, is_new=is_new)

    def delete_item(self, item_id: str) -> None:
        """Delete a user skill through the session."""
        self.session.delete_skill(item_id)

    def start_battle(self) -> None:
        """Restart the scenario being played, reading the skill files again."""
        self.session.reset()

    def saved_message(self, item_id: str) -> str:
        """Confirmation shown after saving, with where to use the skill."""
        return (
            f"Saved to user/skills/{item_id}.json. "
            "Give it to units in the Scenarios tab to use it."
        )

    def form(self) -> None:
        """Draw the target and the effects of the draft."""
        draft = self.state.draft
        targeting = draft["targeting"]
        ui.label("Target").classes("form-heading")
        with ui.element("div").classes("form-row"):
            self.mark(
                ui.select(
                    SIDE_LABELS,
                    label="Who",
                    value=targeting["side"],
                    on_change=lambda e: self.set_field(("targeting", "side"), e.value),
                ),
                "targeting.side",
            )
            self.number("Max distance", ("targeting", "max_distance"), min=0)
            self.mark(
                ui.switch(
                    "Living targets only",
                    value=targeting["requires_alive"],
                    on_change=lambda e: self.set_field(
                        ("targeting", "requires_alive"), e.value
                    ),
                ),
                "targeting.requires_alive",
            )
        self.field_error("targeting")
        ui.label("Effects, applied in order").classes("form-heading")
        self.effect_list("effects", min_count=1)
