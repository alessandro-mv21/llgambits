"""Reusable GUI building blocks that depend on neither session nor view state."""

from collections.abc import Callable

from nicegui import ui

from src.gui.presentation import unit_color
from src.sim.modifiers import Stat
from src.sim.unit import BattleUnit


def button(
    text: str, callback: Callable[[], None], *, enabled: bool = True, css: str = ""
) -> ui.element:
    """Create a styled HTML button.

    Args:
        text: Label of the button; when empty, the caller fills the button
            with its own content.
        callback: Called on click.
        enabled: Whether the button can be clicked.
        css: Extra CSS classes.

    Returns:
        The button element, usable as a context to add children.
    """
    element = ui.element("button").classes(f"lab-button {css}").props("type=button")
    element.on("click", callback)
    if not enabled:
        element.props("disabled")
    if text:
        with element:
            ui.label(text)
    return element


def stat(label: str, value: object) -> None:
    """Create a row with a label and a value.

    Args:
        label: Name of the value.
        value: The value, shown as text.
    """
    with ui.element("div").classes("stat-row"):
        ui.label(label).classes("stat-label")
        ui.label(str(value)).classes("stat-value")


def hp_bar(unit: BattleUnit) -> None:
    """Create a bar filled in proportion to a unit's remaining HP.

    Args:
        unit: The unit; the bar uses its display color.
    """
    with ui.element("div").classes("hp-track"):
        ui.element("div").style(
            f"width: {100 * unit.current_hp / unit.stat(Stat.MAX_HP)}%; "
            f"background: {unit_color(unit)}; height: 100%"
        )
