"""Presentation adapter over the existing content/session APIs, without UI rules."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from src.content.files import CONTENT_ROOT, USER_ROOT
from src.content.passive_files import passive_to_data
from src.content.scenario_files import scenario_to_data
from src.content.scenarios import ScenarioDef, start_battle
from src.content.skill_files import skill_to_data
from src.content.status_files import status_to_data
from src.content.zone_files import zone_to_data
from src.describe import describe_event, describe_skill, describe_status, describe_zone
from src.sim.battle import begin_battle
from src.sim.board import BoardPosition
from src.sim.commands import EndTurnCommand, MoveCommand, UseSkillCommand
from src.sim.config import BASE_DAMAGE_MULTIPLIER
from src.sim.events import Event
from src.sim.modifiers import DAMAGE_MULTIPLIERS, Stat
from src.sim.timeline import preview_turns
from src.web.lab_session import LabSession

SERIALIZERS = {
    "passives": passive_to_data,
    "skills": skill_to_data,
    "statuses": status_to_data,
    "zones": zone_to_data,
    "scenarios": scenario_to_data,
}
SINGULAR = {
    "passives": "passive",
    "skills": "skill",
    "statuses": "status",
    "zones": "zone",
    "scenarios": "scenario",
}


def event_data(event: Event) -> dict[str, Any]:
    return {
        "type": type(event).__name__,
        "text": describe_event(event),
        **asdict(event),
    }


class ArenaSession(LabSession):
    """Reuse the tested adapter, but start from any catalog, including an empty one.

    Content is shared on disk; battle state belongs only to this browser session.
    No scenario ID or example content is required by this frontend.
    """

    def __init__(self, content_root: Path = CONTENT_ROOT, user_root: Path = USER_ROOT):
        self.content_root = content_root
        self.user_root = user_root
        self.revision = 0
        self.history = []
        self.start_events = ()
        self.has_battle = False
        self._read_content()
        if self.scenarios:
            self.start_scenario(next(iter(self.scenarios.values())))

    def start_scenario(self, scenario: ScenarioDef) -> None:
        self._read_content()
        state = start_battle(
            scenario, self.skills, self.statuses, self.zones, self.passives
        )
        events = tuple(begin_battle(state))
        self.scenario = scenario
        self.state = state
        self.start_events = events
        self.history.clear()
        self.revision += 1
        self.has_battle = True

    def catalog_data(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for kind, serialize in SERIALIZERS.items():
            result[kind] = [
                {"data": serialize(item), "editable": self.is_user_file(kind, item.id)}
                for item in getattr(self, kind).values()
            ]
        result["stats"] = [stat.value for stat in Stat]
        result["errors"] = [
            str(error)
            for kind in SINGULAR.values()
            for error in getattr(self, f"{kind}_errors")
        ]
        return result

    def snapshot(self) -> dict[str, Any]:
        if not self.has_battle:
            return {"revision": self.revision, "battle": None}
        state = self.state
        units = []
        for unit in state.units.values():
            units.append(
                {
                    "id": unit.id,
                    "team": unit.team,
                    "position": asdict(unit.position),
                    "hp": unit.current_hp,
                    "ap": unit.current_ap,
                    "max_hp": unit.stat(Stat.MAX_HP),
                    "max_ap": unit.base_stats.max_ap,
                    "alive": unit.is_alive,
                    "boss": unit.boss,
                    "stats": {stat.value: unit.stat(stat) for stat in Stat},
                    # the values stat() starts from, before any modifier
                    "base_stats": {
                        stat.value: BASE_DAMAGE_MULTIPLIER
                        if stat in DAMAGE_MULTIPLIERS
                        else getattr(unit.base_stats, stat.value)
                        for stat in Stat
                    },
                    "skills": list(unit.skill_ids),
                    "passives": [
                        {
                            "id": passive.id,
                            "name": passive.name,
                            "text": passive.description,
                        }
                        for passive in unit.passives
                    ],
                    "statuses": [
                        {
                            "id": status.definition.id,
                            "name": status.definition.name,
                            "text": describe_status(status),
                            "turns": status.remaining_turns,
                        }
                        for status in unit.statuses.values()
                    ],
                }
            )
        return {
            "revision": self.revision,
            "battle": {
                "scenario": scenario_to_data(self.scenario),
                "board": {
                    "width": state.board.width,
                    "height": state.board.height,
                    "obstacles": [asdict(p) for p in state.board.obstacles],
                },
                "units": units,
                "current": self.current_unit_id,
                "turn": state.turns_passed,
                "turn_state": asdict(state.turn_state),
                "over": state.is_over,
                "winner": state.outcome.winner if state.outcome else None,
                "timeline": preview_turns(state, 9) if not state.is_over else [],
                "moves": [
                    {**asdict(p), "cost": cost}
                    for p, cost in self.destinations().items()
                ],
                "aims": {
                    key: [asdict(p) for p in cells]
                    for key, cells in self.skill_aims().items()
                },
                "skills": {
                    key: {**skill_to_data(s), "summary": describe_skill(s)}
                    for key, s in state.skills.items()
                },
                "zones": [
                    {
                        "position": asdict(p),
                        "id": z.definition.id,
                        "name": z.definition.name,
                        "text": describe_zone(z),
                        "turns": z.remaining_turns,
                    }
                    for p, z in state.zones.items()
                ],
                "log": [event_data(e) for e in self.start_events]
                + [event_data(e) for record in self.history for e in record.events],
            },
        }

    def command(self, data: dict[str, Any]) -> dict[str, Any]:
        if not self.has_battle:
            raise ValueError("Choose or create a scenario first.")
        self.check_revision(data["revision"])
        actor = self.current_unit_id
        match data["action"]:
            case "move":
                command = MoveCommand.to(
                    self.state, actor, BoardPosition(**data["cell"])
                )
            case "skill":
                command = UseSkillCommand(
                    actor_id=actor,
                    skill_id=data["skill"],
                    aim=BoardPosition(**data["cell"]),
                )
            case "end":
                command = EndTurnCommand(actor_id=actor)
            case _:
                raise ValueError("Unknown command.")
        events = self.execute(command, revision=data["revision"])
        return {**self.snapshot(), "events": [event_data(e) for e in events]}

    def preview(self, data: dict[str, Any]) -> dict[str, Any]:
        self.check_revision(data["revision"])
        if not self.has_battle:
            raise ValueError("No battle is running.")
        cell = BoardPosition(**data["cell"])
        if data.get("skill"):
            skill = data["skill"]
            if skill not in self.state.unit(self.current_unit_id).skill_ids:
                raise ValueError("This unit does not have that skill.")
            cells, recipients = self.area_preview(skill, cell)
            damage = {}
            for unit_id in recipients:
                if prediction := self.damage_preview(skill, unit_id):
                    damage[unit_id] = asdict(prediction)
            return {
                "cells": [asdict(p) for p in cells],
                "recipients": recipients,
                "damage": damage,
            }
        return {
            "cells": [asdict(p) for p in self.path_to(cell)],
            "recipients": [],
            "damage": {},
        }
