"""NiceGUI widgets and callbacks. All battle mutations go through DebugSession."""

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from functools import partial
from typing import Any, Literal

from nicegui import ui

from src.gui.presentation import (
    describe_action,
    describe_event,
    record_data,
    team_name,
    unit_color,
)
from src.gui.session import DebugSession, StaleInputError
from src.sim.actions import (
    Action,
    AttackAction,
    EndTurnAction,
    IllegalActionError,
    MoveAction,
)
from src.sim.board import BoardPosition
from src.sim.timeline import get_delta_time, preview_turns
from src.sim.unit import BattleUnit

Mode = Literal["inspect", "move", "attack"]
MODE_HINTS = {
    "inspect": "Seleziona un’unità da ispezionare. I comandi agiscono sempre sull’unità di turno.",
    "move": "Scegli una casella evidenziata: il numero indica i passi necessari.",
    "attack": "Scegli un nemico evidenziato per attaccare.",
}


@dataclass
class ViewState:
    selected_id: str = ""
    mode: Mode = "inspect"
    error: str = ""
    open_sections: set[str] = field(default_factory=set)
    combat_only: bool = False


def button(
    text: str, callback: Callable[[], None], *, enabled: bool = True, css: str = ""
) -> ui.element:
    element = ui.element("button").classes(f"lab-button {css}").props("type=button")
    element.on("click", callback)
    if not enabled:
        element.props("disabled")
    if text:
        with element:
            ui.label(text)
    return element


def stat(label: str, value: object) -> None:
    with ui.element("div").classes("stat-row"):
        ui.label(label).classes("stat-label")
        ui.label(str(value)).classes("stat-value")


class BattleView:
    def __init__(self) -> None:
        self.session = DebugSession()
        self.view = ViewState(selected_id=self.session.state.turn_state.unit_id)
        self.mode_buttons: dict[Mode, ui.element] = {}
        self.cells: dict[BoardPosition, ui.element] = {}
        self.empty_labels: dict[BoardPosition, ui.label] = {}
        self.render = ui.refreshable(self._render)

    def select(self, unit_id: str) -> None:
        self.view.selected_id = unit_id
        self.view.mode = "inspect"
        self.render.refresh()

    def set_mode(self, mode: Mode) -> None:
        self.view.mode = mode
        self.view.error = ""
        # Keep the cells alive: a fast second click can arrive before the browser
        # receives the mode update. Recreating the grid would lose that event.
        self.error_label.set_visibility(False)
        self.hint.set_text(MODE_HINTS[mode])
        for choice, control in self.mode_buttons.items():
            control.classes(remove="active")
            if choice == mode:
                control.classes(add="active")
        destinations = self.session.destinations()
        targets = self.session.targets()
        for position, cell in self.cells.items():
            cell.classes(remove="reachable targetable")
            unit = self.session.state.get_unit_at_position(position)
            if mode == "move" and position in destinations:
                cell.classes(add="reachable")
            if mode == "attack" and unit and unit.id in targets:
                cell.classes(add="targetable")
            if position in self.empty_labels:
                label = self.empty_labels[position]
                label.classes(remove="move-hint empty-cell")
                if mode == "move" and position in destinations:
                    label.set_text(f"＋ {destinations[position]} passi")
                    label.classes(add="move-hint")
                else:
                    label.set_text("·")
                    label.classes(add="empty-cell")

    def act(self, action: Action, revision: int) -> None:
        try:
            self.session.execute(action, revision=revision)
        except (IllegalActionError, StaleInputError) as error:
            self.view.error = str(error)
        else:
            self.view.mode = "inspect"
            self.view.error = ""
            if isinstance(action, EndTurnAction):
                self.view.selected_id = self.session.state.turn_state.unit_id
        self.render.refresh()

    def cell_clicked(self, position: BoardPosition, revision: int) -> None:
        try:
            self.session.check_revision(revision)
        except StaleInputError as error:
            self.view.error = str(error)
            self.render.refresh()
            return
        state = self.session.state
        unit = state.get_unit_at_position(position)
        mode = self.view.mode
        if mode == "move" and position in self.session.destinations():
            self.act(
                MoveAction(actor_id=state.turn_state.unit_id, target_position=position),
                revision,
            )
        elif mode == "attack" and unit and unit.id in self.session.targets():
            self.act(
                AttackAction(actor_id=state.turn_state.unit_id, target_id=unit.id),
                revision,
            )
        elif unit:
            self.select(unit.id)
        elif mode != "inspect":
            self.view.error = "Scegli una casella o un bersaglio evidenziato."
            self.render.refresh()

    def confirm_reset(self) -> None:
        with ui.dialog() as dialog, ui.card().classes("reset-dialog"):
            ui.label("Riavviare lo scenario?").classes("dialog-title")
            ui.label("La battaglia e il registro di questa pagina saranno azzerati.")
            with ui.row().classes("dialog-actions"):
                ui.button("Annulla", on_click=dialog.close).props("flat")

                def reset() -> None:
                    dialog.close()
                    self.session.reset()
                    self.view = ViewState(
                        selected_id=self.session.state.turn_state.unit_id
                    )
                    self.render.refresh()

                ui.button("Conferma riavvio", on_click=reset)
        dialog.on("hide", dialog.delete)
        dialog.open()

    def remember_section(self, key: str, is_open: bool) -> None:
        if is_open:
            self.view.open_sections.add(key)
        else:
            self.view.open_sections.discard(key)

    def debug_json(self, key: str, title: str, data: Any) -> None:
        with ui.expansion(
            title,
            value=key in self.view.open_sections,
            on_value_change=lambda e: self.remember_section(key, e.value),
        ).classes("debug-expansion"):
            ui.label(json.dumps(data, indent=2, ensure_ascii=False)).classes(
                "json-data"
            )

    def _render(self) -> None:
        self.mode_buttons.clear()
        self.cells.clear()
        self.empty_labels.clear()
        state = self.session.state
        defeated = state.defeated_team()
        current = state.get_unit_from_id(state.turn_state.unit_id)
        selected = state.get_unit_from_id(self.view.selected_id)
        with ui.element("div").classes("lab-shell"):
            with ui.element("header").classes("lab-header"):
                ui.label("▦  llgambits / Battle lab").classes("brand")
                ui.label("PYTHON · NICEGUI").classes("eyebrow")
            with ui.element("main").classes("lab-main"):
                with ui.element("div").classes("page-heading"):
                    with ui.element("div"):
                        ui.label("COMBATTIMENTO MANUALE / DEBUG").classes("eyebrow")
                        ui.label("Il campo di prova.").classes("page-title")
                        ui.label(
                            "Scontro ravvicinato · 2 contro 2 · griglia 5 × 4"
                        ).classes("muted")
                    button("Riavvia scenario", self.confirm_reset)
                self.error_label = (
                    ui.label(self.view.error)
                    .classes("notice error")
                    .props("role=alert")
                )
                self.error_label.set_visibility(bool(self.view.error))
                if defeated:
                    ui.label(
                        f"Battaglia conclusa · squadra sconfitta: {team_name(defeated)}"
                    ).classes("notice victory").props("role=status")
                self.turn_bar(current, finished=defeated is not None)
                with ui.element("div").classes("workspace"):
                    self.roster()
                    self.arena(finished=defeated is not None)
                    self.inspector(selected)
                self.timeline(finished=defeated is not None)
                with ui.element("div").classes("debug-grid"):
                    self.event_log()
                    self.state_panel()
                ui.label(
                    "Sessione indipendente per pagina · ricaricare la pagina ricomincia la battaglia · Ctrl+C nel terminale per uscire"
                ).classes("footer-note")

    def turn_bar(self, unit: BattleUnit, *, finished: bool) -> None:
        turn = self.session.state.turn_state
        with (
            ui.element("section")
            .classes("turn-bar")
            .style(f"--unit-color: {unit_color(unit)}")
        ):
            with ui.element("div").classes("turn-identity"):
                ui.label("ULTIMA AZIONE" if finished else "UNITÀ DI TURNO").classes(
                    "eyebrow"
                )
                ui.label(unit.id).classes("current-name").props(
                    "data-testid=current-unit"
                )
                ui.label(team_name(unit.team)).classes("muted")
            for label, spent in [
                ("Movimento", turn.has_moved),
                ("Azione", turn.has_acted),
            ]:
                ui.label(
                    f"{label} · {'consumato' if spent else 'disponibile'}"
                ).classes("resource spent" if spent else "resource")
            time = self.session.state.next_action_time.get(unit.id, "—")
            ui.label(f"t {time}").classes("turn-time")

    def roster(self) -> None:
        state = self.session.state
        with ui.element("aside").classes("panel roster"):
            ui.label("Unità in campo").classes("panel-title")
            for team in dict.fromkeys(unit.team for unit in state.units.values()):
                members = [unit for unit in state.units.values() if unit.team == team]
                ui.label(
                    f"{team_name(team)} · {sum(unit.is_alive for unit in members)}/{len(members)}"
                ).classes("team-heading")
                for unit in members:
                    css = (
                        "unit-card selected"
                        if unit.id == self.view.selected_id
                        else "unit-card"
                    )
                    with (
                        button("", partial(self.select, unit.id), css=css)
                        .style(f"--unit-color: {unit_color(unit)}")
                        .props(f'aria-label="Ispeziona {unit.id}"')
                    ):
                        with ui.element("div").classes("unit-card-line"):
                            ui.label(unit.id).classes("unit-name")
                            ui.label(
                                "KO"
                                if not unit.is_alive
                                else f"{unit.current_hp}/{unit.stats.max_hp} HP"
                            ).classes("mono")
                        self.hp_bar(unit)
                        ui.label(
                            f"({unit.position.x}, {unit.position.y}) · speed {unit.stats.speed}"
                        ).classes("muted small")
            ui.label("4 HP · danno fisso 2\nI corpi KO restano ostacoli.").classes(
                "scenario-note"
            )

    @staticmethod
    def hp_bar(unit: BattleUnit) -> None:
        with ui.element("div").classes("hp-track"):
            ui.element("div").style(
                f"width: {100 * unit.current_hp / unit.stats.max_hp}%; background: {unit_color(unit)}; height: 100%"
            )

    def arena(self, *, finished: bool) -> None:
        state = self.session.state
        revision = self.session.revision
        mode = self.view.mode
        destinations = self.session.destinations()
        targets = self.session.targets()
        with ui.element("section").classes("panel arena"):
            with ui.element("div").classes("panel-top"):
                ui.label("Campo di battaglia").classes("panel-title")
                ui.label("Bordo pieno: turno · tratteggio: selezione").classes(
                    "muted small"
                )
            modes: list[tuple[str, Mode, bool]] = [
                ("Ispeziona", "inspect", True),
                (f"Muovi · {len(destinations)}", "move", bool(destinations)),
                (f"Attacca · {len(targets)}", "attack", bool(targets)),
            ]
            with ui.element("div").classes("command-bar"):
                for label, choice, enabled in modes:
                    self.mode_buttons[choice] = button(
                        label,
                        partial(self.set_mode, choice),
                        enabled=enabled,
                        css="active" if mode == choice else "",
                    )
                button(
                    "Fine turno →",
                    partial(
                        self.act,
                        EndTurnAction(actor_id=state.turn_state.unit_id),
                        revision,
                    ),
                    enabled=not finished,
                    css="primary end-turn",
                )
            self.hint = ui.label(
                "Scenario concluso. Puoi ispezionare lo stato o riavviare."
                if finished
                else MODE_HINTS[mode]
            ).classes("command-hint")
            with (
                ui.element("div").classes("board-scroll"),
                ui.element("div")
                .classes("board")
                .style(
                    f"grid-template-columns: 22px repeat({state.board.width}, minmax(64px, 1fr))"
                ),
            ):
                ui.label("y/x").classes("axis")
                for x in range(state.board.width):
                    ui.label(str(x)).classes("axis")
                for y in range(state.board.height):
                    ui.label(str(y)).classes("axis")
                    for x in range(state.board.width):
                        position = BoardPosition(x, y)
                        unit = state.get_unit_at_position(position)
                        classes = ["cell"]
                        if mode == "move" and position in destinations:
                            classes.append("reachable")
                        if mode == "attack" and unit and unit.id in targets:
                            classes.append("targetable")
                        if (
                            unit
                            and unit.id == state.turn_state.unit_id
                            and not finished
                        ):
                            classes.append("current-cell")
                        if unit and unit.id == self.view.selected_id:
                            classes.append("selected-cell")
                        if unit and not unit.is_alive:
                            classes.append("ko-cell")
                        label = f"Casella {x}, {y}" + (f": {unit.id}" if unit else "")
                        with (
                            button(
                                "",
                                partial(self.cell_clicked, position, revision),
                                css=" ".join(classes),
                            )
                            .props(f'aria-label="{label}" data-testid=cell-{x}-{y}')
                            .style(
                                f"--unit-color: {unit_color(unit) if unit else '#91cdb0'}"
                            )
                        ) as cell:
                            self.cells[position] = cell
                            ui.label(f"{x},{y}").classes("coordinate")
                            if unit:
                                ui.label(
                                    unit.id[:2].upper() if unit.is_alive else "× KO"
                                ).classes("unit-token")
                                ui.label(unit.id).classes("piece-name")
                                self.hp_bar(unit)
                                ui.label(
                                    f"{unit.current_hp}/{unit.stats.max_hp} HP"
                                ).classes("piece-hp")
                            elif mode == "move" and position in destinations:
                                self.empty_labels[position] = ui.label(
                                    f"＋ {destinations[position]} passi"
                                ).classes("move-hint")
                            else:
                                self.empty_labels[position] = ui.label("·").classes(
                                    "empty-cell"
                                )

    def inspector(self, unit: BattleUnit) -> None:
        state = self.session.state
        with ui.element("aside").classes("panel inspector"):
            ui.label("Ispettore · unità selezionata").classes("panel-title")
            ui.label(unit.id).classes("inspector-name").style(
                f"color: {unit_color(unit)}"
            ).props("data-testid=selected-unit")
            ui.label(team_name(unit.team)).classes("muted")
            ui.label("IN CAMPO" if unit.is_alive else "KO · OSTACOLO").classes("badge")
            stat("HP attuali / massimi", f"{unit.current_hp} / {unit.stats.max_hp}")
            stat("Posizione", f"({unit.position.x}, {unit.position.y})")
            for name, value in asdict(unit.stats).items():
                stat(name, value)
            stat("Ritardo per turno", get_delta_time(unit))
            stat(
                "Prossima azione",
                state.next_action_time.get(unit.id, "— fuori timeline"),
            )
            ui.label(
                "Il danno attuale è fisso a 2: la statistica attack non è ancora usata."
            ).classes("small-note")
            if unit.id == state.turn_state.unit_id:
                stat("has_moved", state.turn_state.has_moved)
                stat("has_acted", state.turn_state.has_acted)
            self.debug_json(
                "unit", "JSON dell’unità", {**asdict(unit), "is_alive": unit.is_alive}
            )

    def timeline(self, *, finished: bool) -> None:
        state = self.session.state
        with ui.element("section").classes("panel timeline"):
            ui.label("Ordine dei turni · anteprima di 10 attivazioni").classes(
                "panel-title"
            )
            if finished:
                ui.label("Battaglia terminata: nessun altro turno.").classes("muted")
            else:
                with ui.element("div").classes("timeline-strip"):
                    for index, unit_id in enumerate(preview_turns(state, 10)):
                        unit = state.get_unit_from_id(unit_id)
                        button(
                            f"{'ORA' if index == 0 else index + 1} · {unit_id}",
                            partial(self.select, unit_id),
                            css="timeline-chip",
                        ).style(f"color: {unit_color(unit)}")

    def event_log(self) -> None:
        with ui.element("section").classes("panel event-log"):
            with ui.element("div").classes("panel-top"):
                ui.label(f"Registro azioni · {len(self.session.history)}").classes(
                    "panel-title"
                )

                def toggle_filter() -> None:
                    self.view.combat_only = not self.view.combat_only
                    self.render.refresh()

                button(
                    "Mostra tutte" if self.view.combat_only else "Solo combattimento",
                    toggle_filter,
                    css="small",
                )
            records = [
                record
                for record in reversed(self.session.history)
                if not self.view.combat_only or isinstance(record.action, AttackAction)
            ]
            with ui.element("div").classes("log-entries"):
                if not records:
                    ui.label(
                        "Nessun attacco registrato."
                        if self.view.combat_only
                        else "In attesa della prima azione."
                    ).classes("empty-log")
                for record in records:
                    with ui.element("div").classes("log-record"):
                        ui.label(describe_action(record)).classes("log-heading")
                        for event in record.events:
                            ui.label(describe_event(event)).classes("log-message")
                        self.debug_json(
                            f"action-{record.number}",
                            "Dettagli azione ed eventi",
                            record_data(record),
                        )

    def state_panel(self) -> None:
        state = self.session.state
        with ui.element("section").classes("panel state-panel"):
            ui.label("Stato del motore").classes("panel-title")
            stat("Azioni eseguite", len(self.session.history))
            stat(
                "Unità vive / KO",
                f"{sum(u.is_alive for u in state.units.values())} / {sum(not u.is_alive for u in state.units.values())}",
            )
            stat("Squadra sconfitta", state.defeated_team())
            stat("has_moved", state.turn_state.has_moved)
            stat("has_acted", state.turn_state.has_acted)
            self.debug_json("state", "Stato completo · JSON", asdict(state))
            self.debug_json(
                "available",
                "Azioni disponibili · JSON",
                {
                    "destinations": [
                        {**asdict(p), "steps": steps}
                        for p, steps in self.session.destinations().items()
                    ],
                    "targets": self.session.targets(),
                    "can_end_turn": state.defeated_team() is None,
                },
            )
