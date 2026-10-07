"""Base of the lab's content editors: catalog, draft form and file operations.

A draft is the content of a file being edited, in the file format. Subclasses
provide the kind of content and its form; saving and validation go through
DebugSession, which applies the same checks as reading a file from disk.
"""

import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Protocol

from nicegui import ui

from src.content.files import ContentFileError
from src.content.scenarios import ScenarioError
from src.gui.session import DebugSession
from src.gui.widgets import button


class ContentItem(Protocol):
    """A catalog item as the editors see it: a skill or a scenario definition."""

    @property
    def id(self) -> str:
        """Unique identifier, also the name of the item's file."""
        ...

    @property
    def name(self) -> str:
        """Display name."""
        ...


@dataclass
class DraftState:
    """Presentation state of an editor tab.

    Attributes:
        selected_id: ID of the catalog item shown in the form; empty for a
            new item.
        draft: The item being edited, as content of its file.
        is_new: Whether saving creates an item rather than changing one.
        error: The problem found at the last save or try, if any.
        message: Confirmation of the last successful operation, if any.
        battle_error: Why the last "Try in battle" could not start, if it failed.
    """

    selected_id: str = ""
    draft: dict[str, Any] = field(default_factory=dict)
    is_new: bool = True
    error: ContentFileError | None = None
    message: str = ""
    battle_error: str = ""


def as_int(value: Any) -> Any:
    """Turn a whole float from a number input into an int; keep anything else.

    Values that are not whole numbers are kept, so validation reports them.
    """
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


class DraftEditor(ABC):
    """An editor tab for one kind of content, sharing the lab's DebugSession.

    Class attributes:
        KIND: Directory name of the content, such as "skills".
        NOUN: Name of one item, such as "skill".
        EYEBROW: Small heading above the page title.
        TITLE: Page title.
        SUBTITLE: Explanation under the page title.

    Attributes:
        session: The lab session, owner of the content catalogs.
        on_try: Called by "Try in battle" after a battle has started.
        state: Presentation state of the tab.
        render: Refreshable that draws the tab; call render.refresh() to redraw.
    """

    KIND: str
    NOUN: str
    EYEBROW: str
    TITLE: str
    SUBTITLE: str

    def __init__(self, session: DebugSession, on_try: Callable[[], None]) -> None:
        """Start with the form of a new item.

        Args:
            session: The lab session.
            on_try: Called after "Try in battle" has started a battle.
        """
        self.session = session
        self.on_try = on_try
        self.state = DraftState(draft=self.new_draft())
        self.render = ui.refreshable(self._render)

    @abstractmethod
    def new_draft(self) -> dict[str, Any]:
        """Return the draft of a new item, in the file format."""

    @abstractmethod
    def catalog(self) -> Mapping[str, ContentItem]:
        """Return the valid items of the catalog, by ID."""

    @abstractmethod
    def catalog_errors(self) -> list[ContentFileError]:
        """Return the problems of the files left out of the catalog."""

    @abstractmethod
    def to_data(self, item_id: str) -> dict[str, Any]:
        """Return a catalog item as content of its file."""

    @abstractmethod
    def save_draft(self, data: dict[str, Any], *, is_new: bool) -> ContentItem:
        """Save a draft through the session and return the saved item.

        Raises:
            ContentFileError: If the draft is invalid or cannot be saved.
        """

    @abstractmethod
    def delete_item(self, item_id: str) -> None:
        """Delete a user item through the session."""

    @abstractmethod
    def start_battle(self) -> None:
        """Start the battle that "Try in battle" asks for.

        Raises:
            ContentFileError: If the draft to play is invalid.
            ScenarioError: If the scenario does not fit the skill catalog.
        """

    @abstractmethod
    def form(self) -> None:
        """Draw the fields of the draft other than id, name and description."""

    def saved_message(self, item_id: str) -> str:
        """Confirmation shown after saving an item."""
        return f"Saved to user/{self.KIND}/{item_id}.json."

    @property
    def read_only(self) -> bool:
        """Whether the form shows a project item, which cannot be changed."""
        return not self.state.is_new and not self.session.is_user_file(
            self.KIND, self.state.selected_id
        )

    def select(self, item_id: str) -> None:
        """Show a catalog item in the form.

        Args:
            item_id: ID of an item in the catalog.
        """
        self.state = DraftState(
            selected_id=item_id, draft=self.to_data(item_id), is_new=False
        )
        self.render.refresh()

    def new_item(self) -> None:
        """Show the form of a new item."""
        self.state = DraftState(draft=self.new_draft())
        self.render.refresh()

    def duplicate(self) -> None:
        """Turn the shown item into the draft of a new one, with a new id."""
        draft = deepcopy(self.state.draft)
        draft["id"] = f"{draft['id']}_copy"
        draft["name"] = f"{draft['name']} (copy)"
        self.state = DraftState(draft=draft)
        self.render.refresh()

    def save(self) -> None:
        """Save the draft in the user directory, or show why it is invalid."""
        try:
            item = self.save_draft(self.state.draft, is_new=self.state.is_new)
        except ContentFileError as error:
            self.state.error = error
            self.state.message = ""
        else:
            self.state = DraftState(
                selected_id=item.id,
                draft=self.to_data(item.id),
                is_new=False,
                message=self.saved_message(item.id),
            )
        self.render.refresh()

    def confirm_delete(self) -> None:
        """Open a dialog asking to confirm the deletion of the shown user item."""
        item_id = self.state.selected_id
        with ui.dialog() as dialog, ui.card().classes("reset-dialog"):
            ui.label(f"Delete {item_id}?").classes("dialog-title")
            ui.label(f"The file user/{self.KIND}/{item_id}.json will be deleted.")
            with ui.row().classes("dialog-actions"):
                ui.button("Cancel", on_click=dialog.close).props("flat")
                ui.button(
                    "Delete", on_click=lambda: self.delete(dialog, item_id)
                ).props("color=negative")
        dialog.on("hide", dialog.delete)
        dialog.open()

    def delete(self, dialog: ui.dialog, item_id: str) -> None:
        """Delete a user item and show the form of a new one.

        Args:
            dialog: The confirmation dialog to close.
            item_id: ID of the user item to delete.
        """
        dialog.close()
        self.delete_item(item_id)
        self.state = DraftState(draft=self.new_draft(), message=f"{item_id} deleted.")
        self.render.refresh()

    def try_in_battle(self) -> None:
        """Start the battle of start_battle, or show why it cannot start.

        On failure the running battle is kept.
        """
        self.state.message = ""
        self.state.battle_error = ""
        try:
            self.start_battle()
        except ContentFileError as error:
            self.state.error = error
            self.render.refresh()
            return
        except ScenarioError as error:
            self.state.battle_error = (
                f"Cannot start {self.session.scenario.name}: {error}"
            )
            self.render.refresh()
            return
        self.state.error = None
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
        target[path[-1]] = as_int(value)

    def error_for(self, field_path: str) -> str:
        """Reason of the last error when it concerns this field, else empty."""
        error = self.state.error
        return error.reason if error and error.field == field_path else ""

    def field_error(self, field_path: str) -> None:
        """Draw the last error under a group of inputs, when it concerns it."""
        if reason := self.error_for(field_path):
            ui.label(reason).classes("field-error")

    def mark(self, element: ui.element, field_path: str) -> ui.element:
        """Show the last error under an input when it concerns its field.

        Inputs are also disabled when the form is read only.
        """
        if reason := self.error_for(field_path):
            element.props(f'error error-message="{reason.replace(chr(34), chr(39))}"')
        if self.read_only:
            element.props("disable")
        return element

    def number(self, label: str, path: tuple[str | int, ...], **options: Any) -> None:
        """Draw a whole-number input bound to a draft field.

        Args:
            label: Label of the input.
            path: Keys from the draft root to the field.
            **options: Extra arguments of ui.number, such as min.
        """
        target: Any = self.state.draft
        for key in path:
            target = target.get(key) if isinstance(target, dict) else target[key]
        field_path = "".join(
            f"[{key}]" if isinstance(key, int) else f".{key}" for key in path
        ).lstrip(".")
        self.mark(
            ui.number(
                label,
                value=target,
                precision=0,
                on_change=lambda e: self.set_field(path, e.value),
                **options,
            ),
            field_path,
        )

    def _render(self) -> None:
        """Draw the whole tab from the session and the editor state."""
        with ui.element("main").classes("lab-main"):
            with ui.element("div").classes("page-heading"):
                with ui.element("div"):
                    ui.label(self.EYEBROW).classes("eyebrow")
                    ui.label(self.TITLE).classes("page-title")
                    ui.label(self.SUBTITLE).classes("muted")
                button("Try in battle →", self.try_in_battle, css="primary")
            if self.state.battle_error:
                ui.label(self.state.battle_error).classes("notice error")
            for error in self.catalog_errors():
                ui.label(f"File left out of the catalog · {error}").classes(
                    "notice error"
                )
            with ui.element("div").classes("editor-grid"):
                self.catalog_panel()
                self.form_panel()

    def catalog_panel(self) -> None:
        """Draw the list of catalog items and the button for a new one."""
        catalog = self.catalog()
        with ui.element("aside").classes("panel catalog"):
            ui.label(f"Catalog · {len(catalog)}").classes("panel-title")
            for item_id, item in catalog.items():
                origin = (
                    "mine"
                    if self.session.is_user_file(self.KIND, item_id)
                    else "project"
                )
                selected = item_id == self.state.selected_id
                with button(
                    "",
                    partial(self.select, item_id),
                    css="catalog-item selected" if selected else "catalog-item",
                ).props(f'aria-label="Open {item_id}"'):
                    ui.label(item.name).classes("skill-name")
                    ui.label(f"{item_id} · {origin}").classes("muted small")
            button(f"+ New {self.NOUN}", self.new_item, css="catalog-new")

    def form_panel(self) -> None:
        """Draw the form: title, messages, common fields, other fields, save controls.

        The common fields are id, name and description.
        """
        draft = self.state.draft
        if self.state.is_new:
            title = f"New {self.NOUN}"
        elif self.read_only:
            title = f"{draft['name']} · project {self.NOUN}, read only"
        else:
            title = f"Edit {draft['name']}"
        with ui.element("section").classes(f"panel {self.NOUN}-form"):
            with ui.element("div").classes("panel-top"):
                ui.label(title).classes("panel-title")
                if self.read_only:
                    button("Duplicate and edit", self.duplicate, css="small")
                elif not self.state.is_new:
                    button("Delete", self.confirm_delete, css="small")
            with ui.element("div").classes("form-body"):
                if self.state.message:
                    ui.label(self.state.message).classes("notice victory")
                if self.state.error:
                    ui.label(str(self.state.error)).classes("notice error").props(
                        "role=alert"
                    )
                with ui.element("div").classes("form-row"):
                    id_input = ui.input(
                        "ID (file name)",
                        value=draft["id"],
                        on_change=lambda e: self.set_field(("id",), e.value),
                    )
                    self.mark(id_input, "id")
                    if not self.state.is_new:
                        id_input.props("readonly")
                    self.mark(
                        ui.input(
                            "Name",
                            value=draft["name"],
                            on_change=lambda e: self.set_field(("name",), e.value),
                        ),
                        "name",
                    )
                self.mark(
                    ui.textarea(
                        "Description",
                        value=draft["description"],
                        on_change=lambda e: self.set_field(("description",), e.value),
                    ).props("autogrow"),
                    "description",
                )
                self.form()
                with ui.element("div").classes("form-actions"):
                    button(
                        f"Save to user/{self.KIND}",
                        self.save,
                        enabled=not self.read_only,
                        css="primary",
                    )
                with ui.expansion("File content · JSON").classes("debug-expansion"):
                    ui.label(json.dumps(draft, indent=2, ensure_ascii=False)).classes(
                        "json-data"
                    )
