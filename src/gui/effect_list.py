"""Base of the editors whose drafts hold lists of effects: skills, statuses, zones.

An effect list is a list of effect objects of the skill format, such as a
skill's "effects" or a status's "periodic". Each row lets the author change
the type, the parameters and the order of one effect.
"""

from abc import ABC
from functools import partial
from typing import Any

from nicegui import ui

from src.gui.draft_editor import DraftEditor
from src.gui.presentation import (
    CELL_EFFECT_TYPES,
    EFFECT_FORMS,
    ELEMENT_LABELS,
    RECIPIENT_LABELS,
)
from src.gui.widgets import button

NEW_EFFECT = {"type": "damage", "power": 100, "element": "physical"}
"""Effect added by the "+ Effect" button."""


class EffectListEditor(DraftEditor, ABC):
    """A draft editor with one or more lists of effects in its form.

    Attributes:
        SKILL_EFFECTS: Whether the rows offer what only skills have: the
            effects that act on cells (CELL_EFFECT_TYPES) and the choice of
            the recipient of the other effects.
    """

    SKILL_EFFECTS = False

    def _catalog_choices(self, name: str) -> dict[str, str] | None:
        """Names of the catalog items a parameter chooses among, by ID.

        Args:
            name: Name of the parameter.

        Returns:
            The statuses for "status_id", the zones for "zone_id"; None for a
            parameter that is not a catalog reference.
        """
        if name == "status_id":
            return {key: item.name for key, item in self.session.statuses.items()}
        if name == "zone_id":
            return {key: item.name for key, item in self.session.zones.items()}
        return None

    def _choices(self, name: str) -> dict[str, str] | None:
        """Display names of the values a parameter chooses among, by value.

        Args:
            name: Name of the parameter.

        Returns:
            The catalog items of _catalog_choices, the elements for "element";
            None for a number parameter.
        """
        if name == "element":
            return ELEMENT_LABELS
        return self._catalog_choices(name)

    def new_effect(self, effect_type: str) -> dict[str, Any]:
        """Build an effect of a type with the default values of its form.

        A status or zone parameter defaults to the first item of its catalog.

        Args:
            effect_type: The "type" of the effect.

        Returns:
            The effect, as content of a file.
        """
        _, params = EFFECT_FORMS[effect_type]
        effect: dict[str, Any] = {"type": effect_type}
        for name, (_, default) in params.items():
            if (choices := self._catalog_choices(name)) is not None:
                default = next(iter(choices), "")
            effect[name] = default
        return effect

    def set_effect_type(self, key: str, index: int, effect_type: str) -> None:
        """Replace an effect with a new one of another type, with default values.

        The recipient is kept, unless the new type acts on cells.

        Args:
            key: Name of the effect list in the draft.
            index: Position of the effect in the list.
            effect_type: The new "type".
        """
        effect = self.new_effect(effect_type)
        recipient = self.state.draft[key][index].get("recipient")
        if recipient is not None and effect_type not in CELL_EFFECT_TYPES:
            effect["recipient"] = recipient
        self.state.draft[key][index] = effect
        self.render.refresh()

    def add_effect(self, key: str) -> None:
        """Append a damage effect to an effect list.

        Args:
            key: Name of the effect list in the draft.
        """
        self.state.draft[key].append(dict(NEW_EFFECT))
        self.render.refresh()

    def remove_effect(self, key: str, index: int) -> None:
        """Remove an effect from an effect list.

        Args:
            key: Name of the effect list in the draft.
            index: Position of the effect.
        """
        del self.state.draft[key][index]
        self.render.refresh()

    def move_effect(self, key: str, index: int, offset: int) -> None:
        """Swap an effect with the one before (-1) or after (+1) it.

        Args:
            key: Name of the effect list in the draft.
            index: Position of the effect.
            offset: -1 to move it up, +1 to move it down.
        """
        effects = self.state.draft[key]
        other = index + offset
        effects[index], effects[other] = effects[other], effects[index]
        self.render.refresh()

    def effect_list(self, key: str, *, min_count: int) -> None:
        """Draw every effect of a list, its errors and the add button.

        Args:
            key: Name of the effect list in the draft.
            min_count: Fewest effects the list may keep; rows cannot be
                removed below it.
        """
        for index, effect in enumerate(self.state.draft[key]):
            self.effect_row(key, index, effect, min_count=min_count)
        self.field_error(key)
        if not self.read_only:
            button("+ Effect", partial(self.add_effect, key), css="small")

    def effect_row(
        self, key: str, index: int, effect: dict[str, Any], *, min_count: int
    ) -> None:
        """Draw one effect of a list: type, parameters and order controls.

        Args:
            key: Name of the effect list in the draft.
            index: Position of the effect.
            effect: The effect, as content of a file.
            min_count: Fewest effects the list may keep.
        """
        effect_type = effect.get("type", "")
        _, params = EFFECT_FORMS.get(effect_type, ("", {}))
        count = len(self.state.draft[key])
        with ui.element("div").classes("effect-row"):
            ui.label(f"{index + 1}.").classes("mono")
            self.mark(
                ui.select(
                    {
                        kind: name
                        for kind, (name, _) in EFFECT_FORMS.items()
                        if self.SKILL_EFFECTS or kind not in CELL_EFFECT_TYPES
                    },
                    label="Type",
                    value=effect_type,
                    on_change=lambda e: self.set_effect_type(key, index, e.value),
                ),
                f"{key}[{index}].type",
            )
            if self.SKILL_EFFECTS and effect_type not in CELL_EFFECT_TYPES:
                self.mark(
                    ui.select(
                        RECIPIENT_LABELS,
                        label="To",
                        value=effect.get("recipient", "targets"),
                        on_change=lambda e: self.set_field(
                            (key, index, "recipient"), e.value
                        ),
                    ),
                    f"{key}[{index}].recipient",
                )
            for name, (label, _) in params.items():
                if (choices := self._choices(name)) is not None:
                    self.mark(
                        ui.select(
                            choices,
                            label=label,
                            value=effect.get(name) or None,
                            on_change=lambda e, name=name: self.set_field(
                                (key, index, name), e.value
                            ),
                        ),
                        f"{key}[{index}].{name}",
                    )
                else:
                    self.number(label, (key, index, name))
            if not self.read_only:
                with ui.element("div").classes("effect-controls"):
                    button(
                        "↑",
                        partial(self.move_effect, key, index, -1),
                        enabled=index > 0,
                        css="small",
                    ).props(f'aria-label="Move effect {index + 1} up"')
                    button(
                        "↓",
                        partial(self.move_effect, key, index, 1),
                        enabled=index < count - 1,
                        css="small",
                    ).props(f'aria-label="Move effect {index + 1} down"')
                    button(
                        "✕",
                        partial(self.remove_effect, key, index),
                        enabled=count > min_count,
                        css="small",
                    ).props(f'aria-label="Remove effect {index + 1}"')
        self.field_error(f"{key}[{index}]")
