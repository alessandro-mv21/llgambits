"""Skills tab of the lab: skill catalog and skill form."""

from collections.abc import Mapping
from typing import Any

from nicegui import ui

from src.content.files import ContentFileError
from src.content.skill_files import skill_to_data
from src.gui.draft_editor import ContentItem
from src.gui.effect_list import NEW_EFFECT, EffectListEditor
from src.gui.presentation import AREA_SHAPE_LABELS, SIDE_LABELS


class SkillEditor(EffectListEditor):
    """The skills tab: create, change and delete skills in user/skills/.

    "Try in battle" restarts the scenario being played, with the saved skills.
    """

    SKILL_EFFECTS = True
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
            "description": "",
            "targeting": {
                "type": "cell",
                "side": ["enemy"],
                "max_distance": 1,
                "requires_alive": True,
                "area": {"shape": "point", "radius": 0},
            },
            "effects": [dict(NEW_EFFECT)],
            "cost_ap": 0,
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

    def toggle_side(self, name: str, included: bool) -> None:
        """Add or remove a relation from the draft's targeting side.

        The side keeps the order of SIDE_LABELS, the order of the format.

        Args:
            name: Format name of the relation, such as "ally".
            included: Whether the side should include it.
        """
        targeting = self.state.draft["targeting"]
        chosen = set(targeting.get("side", []))
        if included:
            chosen.add(name)
        else:
            chosen.discard(name)
        targeting["side"] = [n for n in SIDE_LABELS if n in chosen]

    def set_area_shape(self, shape: str) -> None:
        """Change the area shape of the draft and redraw the form.

        A point has radius 0; switching to another shape from a point sets
        the radius to 1, the smallest it allows.

        Args:
            shape: Format name of the shape, such as "ball".
        """
        area = self.state.draft["targeting"].setdefault("area", {})
        area["shape"] = shape
        if shape == "point":
            area["radius"] = 0
        elif not area.get("radius"):
            area["radius"] = 1
        self.render.refresh()

    def form(self) -> None:
        """Draw the target, the cost and the effects of the draft."""
        draft = self.state.draft
        targeting = draft["targeting"]
        ui.label("Target").classes("form-heading")
        with ui.element("div").classes("side-choice"):
            ui.label("Affects").classes("muted small")
            for name, label in SIDE_LABELS.items():
                self.mark(
                    ui.checkbox(
                        label,
                        value=name in targeting["side"],
                        on_change=lambda e, n=name: self.toggle_side(n, bool(e.value)),
                    ),
                    "targeting.side",
                )
        self.field_error("targeting.side")
        with ui.element("div").classes("form-row"):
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
        area = targeting.setdefault("area", {"shape": "point", "radius": 0})
        with ui.element("div").classes("form-row"):
            self.mark(
                ui.select(
                    AREA_SHAPE_LABELS,
                    label="Area",
                    value=area.get("shape"),
                    on_change=lambda e: self.set_area_shape(e.value),
                ),
                "targeting.area.shape",
            )
            if area.get("shape") != "point":
                self.number("Area radius", ("targeting", "area", "radius"), min=1)
        self.field_error("targeting")
        ui.label("Cost").classes("form-heading")
        with ui.element("div").classes("form-row"):
            self.number("AP per use", ("cost_ap",), min=0)
        ui.label("Effects, applied in order").classes("form-heading")
        self.effect_list("effects", min_count=1)
