"""Routes that read what is inside a scenario."""

import json
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, TypeAdapter, ValidationError

from src.engine.catalog import Catalog
from src.engine.content.errors import validation_problems
from src.engine.content.units import ResolvedUnit, Source, explain_unit
from src.engine.defs.base import Cell, Facing, Team
from src.engine.defs.scenario import ScenarioUnit
from src.engine.defs.stats import BASE_STATS
from src.studio.errors import StudioError
from src.studio.routes.content import find_entry
from src.studio.routes.deps import CurrentProject
from src.studio.writes import read_content_file

router = APIRouter(tags=["scenarios"])

UnitValue = str | int | bool | list[str] | None
"""A value of a unit once merged: a name, a number, a flag or a list of ids."""


class UnitView(BaseModel):
    """A unit of a scenario, as written and as it is once merged.

    Attributes:
        index: Position of the unit in its list (`units` or `reserve`).
        id: Id of the unit in the scenario; empty when the entry has none.
        name: Name shown to people: the resolved one, else what the entry
            gives, else its id.
        team: Side it fights for; None when the entry does not give a valid one.
        model: Id of its unit model, None for a unit written in full.
        position: Cell it starts on, None when it has none or it is not valid.
        facing: Way it is turned at the start, None for the nearest enemy.
        values: The value of every field of the merged unit, by path: `name`,
            `stats.<stat>`, `stats.resistances.<element>`, `skills`,
            `passives`, `resources.<id>.max|start|per_turn`, `hp` (the
            starting hit points), `readiness`, `facing` and `boss`. Empty when
            the unit cannot be merged.
        sources: The layer each of the paths of `values` comes from.
        problems: What is wrong with the entry, as `field: reason` (just the
            reason when it is about the whole entry), the field relative to
            the unit; empty when it is right.
    """

    index: int
    id: str
    name: str
    team: Team | None
    model: str | None
    position: Cell | None
    facing: Facing | None
    values: dict[str, UnitValue]
    sources: dict[str, Source]
    problems: list[str]


class ScenarioUnits(BaseModel):
    """The units of a scenario, as the file has them now.

    Attributes:
        units: The units on the field, in the order of the file.
        reserve: The units of the reserve, in the order of the file.
        revision: The revision of the project they were read from.
    """

    units: list[UnitView]
    reserve: list[UnitView]
    revision: int


def _lenient[T](kind: type[T], value: object) -> T | None:
    """Reads a value of an entry that does not validate, as the loader would."""
    try:
        return TypeAdapter(kind).validate_json(json.dumps(value), strict=True)
    except ValidationError:
        return None


def _problem(field: str, reason: str) -> str:
    """Writes a problem of a unit as `field: reason`, or the reason alone."""
    return f"{field}: {reason}" if field else reason


def _values(resolved: ResolvedUnit, unit: ScenarioUnit) -> dict[str, UnitValue]:
    """Gives the value of every path that `explain_unit` gives a source for."""
    values: dict[str, UnitValue] = {"name": resolved.name}
    for stat in BASE_STATS:
        values[f"stats.{stat}"] = getattr(resolved.stats, stat)
    for element, resistance in resolved.stats.resistances.items():
        values[f"stats.resistances.{element}"] = resistance
    values["skills"] = list(resolved.skills)
    values["passives"] = list(resolved.passives)
    for resource_id, spec in resolved.resources.items():
        values[f"resources.{resource_id}.max"] = spec.max
        values[f"resources.{resource_id}.start"] = spec.start
        values[f"resources.{resource_id}.per_turn"] = spec.per_turn
    values["hp"] = unit.hp if unit.hp is not None else resolved.stats.max_hp
    values["readiness"] = unit.readiness
    values["facing"] = unit.facing.value if unit.facing else None
    values["boss"] = unit.boss
    return values


def _view_of_valid(catalog: Catalog, index: int, unit: ScenarioUnit) -> UnitView:
    """Describes an entry that validates, merged with its unit model."""
    explanation = explain_unit(catalog, unit)
    resolved = explanation.resolved
    return UnitView(
        index=index,
        id=unit.id,
        name=resolved.name if resolved else unit.name or unit.id,
        team=unit.team,
        model=unit.unit,
        position=unit.position,
        facing=unit.facing,
        values=_values(resolved, unit) if resolved else {},
        sources=explanation.sources,
        problems=[_problem(p.field, str(p)) for p in explanation.problems],
    )


def _view_of_invalid(index: int, entry: object, error: ValidationError) -> UnitView:
    """Describes an entry that does not validate, with what can be read of it."""
    fields: dict[str, Any] = entry if isinstance(entry, dict) else {}
    unit_id = _lenient(str, fields.get("id")) or ""
    return UnitView(
        index=index,
        id=unit_id,
        name=_lenient(str, fields.get("name")) or unit_id,
        team=_lenient(Team, fields.get("team")),
        model=_lenient(str, fields.get("unit")),
        position=_lenient(Cell, fields.get("position")),
        facing=_lenient(Facing, fields.get("facing")),
        values={},
        sources={},
        problems=[
            _problem(field, reason) for field, reason in validation_problems(error)
        ],
    )


def _views(catalog: Catalog, entries: object) -> list[UnitView]:
    """Describes each entry of a list of units on its own, as the loader reads it.

    Args:
        catalog: Where the unit models and the resources are defined.
        entries: What the file has for the list; anything that is not a list
            has no entries.

    Returns:
        A view for every entry, in order. One that does not validate has
        no values, so that it never hides the others.
    """
    if not isinstance(entries, list):
        return []
    views = []
    for index, entry in enumerate(entries):
        try:
            unit = ScenarioUnit.model_validate_json(json.dumps(entry), strict=True)
        except ValidationError as error:
            views.append(_view_of_invalid(index, entry, error))
        else:
            views.append(_view_of_valid(catalog, index, unit))
    return views


@router.get("/content/scenarios/{scenario_id}/units")
def get_scenario_units(scenario_id: str, project: CurrentProject) -> ScenarioUnits:
    """Lists the units of a scenario, each with where its values come from.

    Every unit, in `units` and in `reserve`, is read on its own from the file
    as it is on disk and merged with its unit model; an entry that does not
    validate comes with its problems and no values, and the others are not
    affected. A file that is not an object has no units.
    """
    state = project.state()
    entry = find_entry(state, "scenarios", scenario_id)
    try:
        _, data = read_content_file(project.root / entry.path)
    except OSError as error:
        raise StudioError(
            f"{entry.path} cannot be read: {error.strerror or error}",
            status=404,
            path=entry.path,
        ) from error
    fields = data if isinstance(data, dict) else {}
    return ScenarioUnits(
        units=_views(state.catalog, fields.get("units")),
        reserve=_views(state.catalog, fields.get("reserve")),
        revision=state.revision,
    )
