"""Skills tab of the lab: catalog, skill form and assignment to the units.

The form edits a draft in the skill file format; saving goes through
DebugSession, which applies the same checks as reading a file from disk.
"""

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field
from functools import partial
from typing import Any

from nicegui import ui

from src.content.skill_files import SkillFileError, skill_to_data
from src.gui.presentation import EFFECT_FORMS, SIDE_LABELS, unit_color
from src.gui.session import DebugSession
from src.gui.widgets import button

NEW_SKILL: dict[str, Any] = {
    "schema": 1,
    "id": "",
    "name": "",
    "targeting": {
        "type": "unit",
        "side": "enemy",
        "max_distance": 1,
        "requires_alive": True,
    },
    "effects": [{"type": "damage", "amount": 1}],
}
"""Draft of a new skill: a basic single-target damage."""


@dataclass
class EditorState:
    """Presentation state of the skills tab.

    Attributes:
        selected_id: ID of the catalog skill shown in the form; empty for a
            new skill.
        draft: The skill being edited, as content of a skill file.
        is_new: Whether saving creates a skill rather than changing one.
        error: The problem found at the last save, if any.
        message: Confirmation of the last successful operation, if any.
    """

    selected_id: str = ""
    draft: dict[str, Any] = field(default_factory=lambda: deepcopy(NEW_SKILL))
    is_new: bool = True
    error: SkillFileError | None = None
    message: str = ""


def _as_int(value: Any) -> Any:
    """Turn a whole float from a number input into an int; keep anything else.

    Values that are not whole numbers are kept, so validation reports them.
    """
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


class SkillEditor:
    """The skills tab, sharing its DebugSession with the battle tab.

    Attributes:
        session: The lab session, owner of the catalog and the assignment.
        on_try: Called by "Prova in battaglia" after the new battle has started.
        state: Presentation state of the tab.
        render: Refreshable that draws the tab; call render.refresh() to redraw.
    """

    def __init__(self, session: DebugSession, on_try: Callable[[], None]) -> None:
        """Start with the form of a new skill.

        Args:
            session: The lab session.
            on_try: Called after "Prova in battaglia" has restarted the battle.
        """
        self.session = session
        self.on_try = on_try
        self.state = EditorState()
        self.render = ui.refreshable(self._render)

    @property
    def read_only(self) -> bool:
        """Whether the form shows a project skill, which cannot be changed."""
        return not self.state.is_new and not self.session.is_user_skill(
            self.state.selected_id
        )

    def select(self, skill_id: str) -> None:
        """Show a catalog skill in the form.

        Args:
            skill_id: ID of a skill in the catalog.
        """
        skill = self.session.catalog[skill_id]
        self.state = EditorState(
            selected_id=skill_id, draft=skill_to_data(skill), is_new=False
        )
        self.render.refresh()

    def new_skill(self) -> None:
        """Show the form of a new skill."""
        self.state = EditorState()
        self.render.refresh()

    def duplicate(self) -> None:
        """Turn the shown skill into the draft of a new one, with a new id."""
        draft = deepcopy(self.state.draft)
        draft["id"] = f"{draft['id']}_copy"
        draft["name"] = f"{draft['name']} (copia)"
        self.state = EditorState(draft=draft)
        self.render.refresh()

    def save(self) -> None:
        """Save the draft in the user directory, or show why it is invalid."""
        try:
            skill = self.session.save_skill_draft(
                self.state.draft, is_new=self.state.is_new
            )
        except SkillFileError as error:
            self.state.error = error
            self.state.message = ""
        else:
            self.state = EditorState(
                selected_id=skill.id,
                draft=skill_to_data(skill),
                is_new=False,
                message=f"Salvata in user/skills/{skill.id}.json. "
                "Assegnala e premi «Prova in battaglia» per usarla.",
            )
        self.render.refresh()

    def confirm_delete(self) -> None:
        """Open a dialog asking to confirm the deletion of the shown user skill."""
        skill_id = self.state.selected_id
        with ui.dialog() as dialog, ui.card().classes("reset-dialog"):
            ui.label(f"Eliminare {skill_id}?").classes("dialog-title")
            ui.label(f"Il file user/skills/{skill_id}.json sarà cancellato.")
            with ui.row().classes("dialog-actions"):
                ui.button("Annulla", on_click=dialog.close).props("flat")
                ui.button(
                    "Elimina", on_click=lambda: self.delete(dialog, skill_id)
                ).props("color=negative")
        dialog.on("hide", dialog.delete)
        dialog.open()

    def delete(self, dialog: ui.dialog, skill_id: str) -> None:
        """Delete a user skill and show the form of a new skill.

        Args:
            dialog: The confirmation dialog to close.
            skill_id: ID of the user skill to delete.
        """
        dialog.close()
        self.session.delete_skill(skill_id)
        self.state = EditorState(message=f"{skill_id} eliminata.")
        self.render.refresh()

    def try_in_battle(self) -> None:
        """Start a new battle with the current catalog and assignment."""
        self.session.reset()
        self.render.refresh()
        self.on_try()

    def set_field(self, path: tuple[str | int, ...], value: Any) -> None:
        """Store an input value in the draft, without redrawing the form.

        Args:
            path: Keys from the draft root to the field, such as
                ("targeting", "max_distance").
            value: The new value.
        """
        target: Any = self.state.draft
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = _as_int(value)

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
        self.state.draft["effects"].append({"type": "damage", "amount": 1})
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

    def toggle_assignment(self, unit_id: str, skill_id: str, assigned: bool) -> None:
        """Give or take a skill from a unit, for the next battle.

        Args:
            unit_id: ID of the unit.
            skill_id: ID of the skill.
            assigned: Whether the unit should have the skill.
        """
        current = set(self.session.assignment.get(unit_id, ()))
        if assigned:
            current.add(skill_id)
        else:
            current.discard(skill_id)
        ordered = tuple(s for s in self.session.catalog if s in current)
        self.session.set_assignment(unit_id, ordered)

    def _error_for(self, field_path: str) -> str:
        """Reason of the last save error when it concerns this field, else empty."""
        error = self.state.error
        return error.reason if error and error.field == field_path else ""

    def _mark(self, element: ui.element, field_path: str) -> ui.element:
        """Show the last save error under an input when it concerns its field."""
        if reason := self._error_for(field_path):
            element.props(f'error error-message="{reason.replace(chr(34), chr(39))}"')
        if self.read_only:
            element.props("disable")
        return element

    def _render(self) -> None:
        """Draw the whole tab from the session and the editor state."""
        with ui.element("main").classes("lab-main"):
            with ui.element("div").classes("page-heading"):
                with ui.element("div"):
                    ui.label("LABORATORIO / ABILITÀ").classes("eyebrow")
                    ui.label("Comporre abilità.").classes("page-title")
                    ui.label(
                        "Le modifiche si salvano in user/skills/ e valgono dalla "
                        "prossima battaglia."
                    ).classes("muted")
                button("Prova in battaglia →", self.try_in_battle, css="primary")
            for error in self.session.catalog_errors:
                ui.label(f"File escluso dal catalogo · {error}").classes("notice error")
            with ui.element("div").classes("editor-grid"):
                self.catalog_panel()
                self.form_panel()
                self.assignment_panel()

    def catalog_panel(self) -> None:
        """Draw the list of catalog skills and the button for a new one."""
        with ui.element("aside").classes("panel catalog"):
            ui.label(f"Catalogo · {len(self.session.catalog)}").classes("panel-title")
            for skill_id, skill in self.session.catalog.items():
                origin = "mia" if self.session.is_user_skill(skill_id) else "progetto"
                selected = skill_id == self.state.selected_id
                with button(
                    "",
                    partial(self.select, skill_id),
                    css="catalog-item selected" if selected else "catalog-item",
                ).props(f'aria-label="Apri {skill_id}"'):
                    ui.label(skill.name).classes("skill-name")
                    ui.label(f"{skill_id} · {origin}").classes("muted small")
            button("+ Nuova abilità", self.new_skill, css="catalog-new")

    def form_panel(self) -> None:
        """Draw the form of the draft, its effects and the save controls."""
        draft = self.state.draft
        targeting = draft["targeting"]
        if self.state.is_new:
            title = "Nuova abilità"
        elif self.read_only:
            title = f"{draft['name']} · del progetto, sola lettura"
        else:
            title = f"Modifica {draft['name']}"
        with ui.element("section").classes("panel skill-form"):
            with ui.element("div").classes("panel-top"):
                ui.label(title).classes("panel-title")
                if self.read_only:
                    button("Duplica e modifica", self.duplicate, css="small")
                elif not self.state.is_new:
                    button("Elimina", self.confirm_delete, css="small")
            with ui.element("div").classes("form-body"):
                if self.state.message:
                    ui.label(self.state.message).classes("notice victory")
                if self.state.error:
                    ui.label(str(self.state.error)).classes("notice error").props(
                        "role=alert"
                    )
                with ui.element("div").classes("form-row"):
                    id_input = ui.input(
                        "ID (nome del file)",
                        value=draft["id"],
                        on_change=lambda e: self.set_field(("id",), e.value),
                    ).props("data-testid=skill-id")
                    self._mark(id_input, "id")
                    if not self.state.is_new:
                        id_input.props("readonly")
                    self._mark(
                        ui.input(
                            "Nome",
                            value=draft["name"],
                            on_change=lambda e: self.set_field(("name",), e.value),
                        ).props("data-testid=skill-name"),
                        "name",
                    )
                ui.label("Bersaglio").classes("form-heading")
                with ui.element("div").classes("form-row"):
                    self._mark(
                        ui.select(
                            SIDE_LABELS,
                            label="Chi",
                            value=targeting["side"],
                            on_change=lambda e: self.set_field(
                                ("targeting", "side"), e.value
                            ),
                        ),
                        "targeting.side",
                    )
                    self._mark(
                        ui.number(
                            "Distanza massima",
                            value=targeting["max_distance"],
                            min=0,
                            precision=0,
                            on_change=lambda e: self.set_field(
                                ("targeting", "max_distance"), e.value
                            ),
                        ),
                        "targeting.max_distance",
                    )
                    self._mark(
                        ui.switch(
                            "Solo bersagli vivi",
                            value=targeting["requires_alive"],
                            on_change=lambda e: self.set_field(
                                ("targeting", "requires_alive"), e.value
                            ),
                        ),
                        "targeting.requires_alive",
                    )
                if reason := self._error_for("targeting"):
                    ui.label(reason).classes("field-error")
                ui.label("Effetti, applicati in ordine").classes("form-heading")
                for index, effect in enumerate(draft["effects"]):
                    self.effect_row(index, effect)
                if reason := self._error_for("effects"):
                    ui.label(reason).classes("field-error")
                if not self.read_only:
                    button("+ Effetto", self.add_effect, css="small")
                with ui.element("div").classes("form-actions"):
                    button(
                        "Salva in user/skills",
                        self.save,
                        enabled=not self.read_only,
                        css="primary",
                    )
                with ui.expansion("Contenuto del file · JSON").classes(
                    "debug-expansion"
                ):
                    ui.label(json.dumps(draft, indent=2, ensure_ascii=False)).classes(
                        "json-data"
                    )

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
            self._mark(
                ui.select(
                    {kind: name for kind, (name, _) in EFFECT_FORMS.items()},
                    label="Tipo",
                    value=effect_type,
                    on_change=lambda e: self.set_effect_type(index, e.value),
                ),
                f"effects[{index}].type",
            )
            for name, (label, _) in params.items():
                self._mark(
                    ui.number(
                        label,
                        value=effect.get(name),
                        precision=0,
                        on_change=lambda e, name=name: self.set_field(
                            ("effects", index, name), e.value
                        ),
                    ),
                    f"effects[{index}].{name}",
                )
            if not self.read_only:
                with ui.element("div").classes("effect-controls"):
                    button(
                        "↑",
                        partial(self.move_effect, index, -1),
                        enabled=index > 0,
                        css="small",
                    ).props(f'aria-label="Sposta su effetto {index + 1}"')
                    button(
                        "↓",
                        partial(self.move_effect, index, 1),
                        enabled=index < count - 1,
                        css="small",
                    ).props(f'aria-label="Sposta giù effetto {index + 1}"')
                    button(
                        "✕",
                        partial(self.remove_effect, index),
                        enabled=count > 1,
                        css="small",
                    ).props(f'aria-label="Rimuovi effetto {index + 1}"')
        if reason := self._error_for(f"effects[{index}]"):
            ui.label(reason).classes("field-error")

    def assignment_panel(self) -> None:
        """Draw, for each unit of the scenario, a checkbox per catalog skill."""
        with ui.element("aside").classes("panel assignment"):
            ui.label("Assegnazione · prossima battaglia").classes("panel-title")
            for unit in self.session.state.units.values():
                assigned = self.session.assignment.get(unit.id, ())
                with ui.element("div").classes("assignment-unit"):
                    ui.label(unit.id).classes("unit-name").style(
                        f"--unit-color: {unit_color(unit)}"
                    )
                    for skill_id, skill in self.session.catalog.items():
                        ui.checkbox(
                            skill.name,
                            value=skill_id in assigned,
                            on_change=lambda e, u=unit.id, s=skill_id: (
                                self.toggle_assignment(u, s, bool(e.value))
                            ),
                        ).props(f'data-testid="assign-{unit.id}-{skill_id}"')
            ui.label(
                "Non viene salvata: vale per questa pagina finché non la ricarichi."
            ).classes("small-note")
