"""Skills tab of the lab: skill catalog and skill form."""

from collections.abc import Mapping
from functools import partial
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.skill_files import skill_to_data
from src.gui.draft_editor import ContentItem, DraftEditor
from src.gui.presentation import EFFECT_FORMS, SIDE_LABELS
from src.gui.widgets import button


class SkillEditor(DraftEditor):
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
            "effects": [{"type": "damage", "power": 100}],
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
        for index, effect in enumerate(draft["effects"]):
            self.effect_row(index, effect)
        self.field_error("effects")
        if not self.read_only:
            button("+ Effect", self.add_effect, css="small")

    def set_effect_type(self, index: int, effect_type: str) -> None:
        """Replace an effect with a new one of another type, with default values.

        Args:
            index: Position of the effect in the draft.
            effect_type: The new "type".
        """
        _, params = EFFECT_FORMS[effect_type]
        defaults = {name: default for name, (_, default) in params.items()}
        self.state.draft["effects"][index] = {"type": effect_type, **defaults}
        self.render.refresh()

    def add_effect(self) -> None:
        """Append a damage effect to the draft."""
        self.state.draft["effects"].append({"type": "damage", "power": 100})
        self.render.refresh()

    def remove_effect(self, index: int) -> None:
        """Remove an effect from the draft.

        Args:
            index: Position of the effect.
        """
        del self.state.draft["effects"][index]
        self.render.refresh()

    def move_effect(self, index: int, offset: int) -> None:
        """Swap an effect with the one before (-1) or after (+1) it.

        Args:
            index: Position of the effect.
            offset: -1 to move it up, +1 to move it down.
        """
        effects = self.state.draft["effects"]
        other = index + offset
        effects[index], effects[other] = effects[other], effects[index]
        self.render.refresh()

    def effect_row(self, index: int, effect: dict[str, Any]) -> None:
        """Draw one effect of the draft: type, parameters and order controls.

        Args:
            index: Position of the effect.
            effect: The effect, as content of a skill file.
        """
        effect_type = effect.get("type", "")
        _, params = EFFECT_FORMS.get(effect_type, ("", {}))
        count = len(self.state.draft["effects"])
        with ui.element("div").classes("effect-row"):
            ui.label(f"{index + 1}.").classes("mono")
            self.mark(
                ui.select(
                    {kind: name for kind, (name, _) in EFFECT_FORMS.items()},
                    label="Type",
                    value=effect_type,
                    on_change=lambda e: self.set_effect_type(index, e.value),
                ),
                f"effects[{index}].type",
            )
            for name, (label, _) in params.items():
                self.number(label, ("effects", index, name))
            if not self.read_only:
                with ui.element("div").classes("effect-controls"):
                    button(
                        "↑",
                        partial(self.move_effect, index, -1),
                        enabled=index > 0,
                        css="small",
                    ).props(f'aria-label="Move effect {index + 1} up"')
                    button(
                        "↓",
                        partial(self.move_effect, index, 1),
                        enabled=index < count - 1,
                        css="small",
                    ).props(f'aria-label="Move effect {index + 1} down"')
                    button(
                        "✕",
                        partial(self.remove_effect, index),
                        enabled=count > 1,
                        css="small",
                    ).props(f'aria-label="Remove effect {index + 1}"')
        self.field_error(f"effects[{index}]")
