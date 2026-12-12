"""Units of a scenario, with their unit model merged in.

A scenario unit either stands alone or names a unit model and replaces any of
its fields. `merge_unit` and `resolve_unit` apply those replacements:

- statistics one by one, and the resistances element by element, so a patch
  that lists `fire` keeps the other elements of the model;
- `skills` and `passives` as a whole: a list given by the scenario replaces the
  list of the model;
- resources one by one and, for each, field by field (`max`, `start`,
  `per_turn`).

Example: the model `goblin` has `max_hp` 60 and `attack` 12, and the scenario
unit gives `max_hp` 80: the unit has `max_hp` 80 and `attack` 12.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from pydantic import ValidationError

from src.engine.catalog import Catalog
from src.engine.content.errors import field_path
from src.engine.defs.content import ResourceDef, ResourcePatch, UnitDef
from src.engine.defs.scenario import ScenarioUnit
from src.engine.defs.stats import BASE_STATS, Stats

_REQUIRED_STATS = ("max_hp", "attack", "defence", "speed")
"""Statistics a unit written in full has to give: they have no default."""


@dataclass(frozen=True)
class ResourceSpec:
    """Amounts of one resource of one unit, once everything is merged.

    Attributes:
        max: Most of the resource the unit can have.
        start: How much it has when the battle starts.
        per_turn: How much it gets back at the start of each of its turns.
    """

    max: int
    start: int
    per_turn: int


@dataclass(frozen=True)
class ResolvedUnit:
    """A scenario unit with the fields of its unit model filled in.

    Attributes:
        name: Name shown to people: the one the scenario gives, else the one
            of the model, else the id of the unit.
        stats: Base statistics.
        skills: Ids of its skills.
        passives: Ids of its passives.
        resources: Resources it has, by id. First those that every unit has,
            in the order of the catalog; then those of its model; then those
            of the scenario; none twice.
    """

    name: str
    stats: Stats
    skills: tuple[str, ...]
    passives: tuple[str, ...]
    resources: dict[str, ResourceSpec]


class UnitProblem(ValueError):
    """Something that makes a scenario unit impossible to resolve.

    Attributes:
        field: Where the problem is, relative to the unit, written like the
            path of a field of a file (`stats.attack`, `resources.ap.start`).
    """

    def __init__(self, field: str, reason: str) -> None:
        """Keeps the field and the reason.

        Args:
            field: Where the problem is, relative to the unit.
            reason: What is wrong, in a sentence.
        """
        super().__init__(reason)
        self.field = field


def _merged_stats(
    unit: ScenarioUnit, model: UnitDef | None, problems: list[UnitProblem]
) -> Stats | None:
    """Merges the statistics of a unit onto those of its model.

    Every patch is applied before the result is checked against the limits of
    the statistics.

    Args:
        unit: The scenario unit.
        model: Its unit model, if it has one.
        problems: Where to add the statistics that are missing.

    Returns:
        The statistics, or None if some are missing or out of their limits.
    """
    values: dict[str, object] = {}
    resistances: dict[str, int] = {}
    if model is not None:
        values = {name: getattr(model.stats, name) for name in BASE_STATS}
        resistances = dict(model.stats.resistances)
    patch = unit.stats
    if patch is not None:
        for name in BASE_STATS:
            value = getattr(patch, name)
            if value is not None:
                values[name] = value
        resistances |= patch.resistances or {}
    if model is None:
        missing = [name for name in _REQUIRED_STATS if name not in values]
        for name in missing:
            problems.append(
                UnitProblem(f"stats.{name}", f"{name} is required without a unit model")
            )
        if missing:
            return None
    try:
        return Stats.model_validate(values | {"resistances": resistances})
    except ValidationError as error:
        for item in error.errors():
            reason = item["msg"].removeprefix("Value error, ")
            problems.append(UnitProblem(f"stats.{field_path(item['loc'])}", reason))
        return None


def _merged_resources(
    catalog: Catalog,
    unit: ScenarioUnit,
    model: UnitDef | None,
    problems: list[UnitProblem],
) -> dict[str, ResourceSpec]:
    """Merges the resources of a unit with those of its model and of everyone.

    A resource that the catalog does not have is left out: it is reported as
    an unknown id wherever it is named.

    Args:
        catalog: Where the resources are defined.
        unit: The scenario unit.
        model: Its unit model, if it has one.
        problems: Where to add the resources whose `start` is above `max`.

    Returns:
        The resources by id, in the order described by `ResolvedUnit`.
    """
    amounts: dict[str, dict[str, int]] = {}
    for resource in catalog.resources.values():
        if resource.all_units:
            amounts[resource.id] = _amounts(resource)
    layers: list[Mapping[str, ResourcePatch]] = []
    if model is not None:
        layers.append(model.resources)
    layers.append(unit.resources)
    for layer in layers:
        for resource_id, patch in layer.items():
            resource = catalog.resources.get(resource_id)
            if resource is None:
                continue
            current = amounts.setdefault(resource_id, _amounts(resource))
            for name, value in patch.model_dump(exclude_none=True).items():
                current[name] = value
    specs: dict[str, ResourceSpec] = {}
    for resource_id, current in amounts.items():
        if current["start"] > current["max"]:
            written = unit.resources.get(resource_id)
            if written is not None and written.start is not None:
                where = "start"
            elif written is not None and written.max is not None:
                where = "max"
            else:
                where = ""
            field = f"resources.{resource_id}" + (f".{where}" if where else "")
            reason = f"start {current['start']} is above max {current['max']}"
            problems.append(UnitProblem(field, reason))
        specs[resource_id] = ResourceSpec(**current)
    return specs


def _amounts(resource: ResourceDef) -> dict[str, int]:
    """Gives the default amounts of a resource.

    Args:
        resource: The resource.

    Returns:
        Its `max`, `start` and `per_turn`.
    """
    return {"max": resource.max, "start": resource.start, "per_turn": resource.per_turn}


def merge_unit(
    catalog: Catalog, unit: ScenarioUnit
) -> tuple[ResolvedUnit | None, list[UnitProblem]]:
    """Merges a scenario unit with its unit model and finds what is wrong.

    Args:
        catalog: Where the unit model and the resources are defined.
        unit: The scenario unit.

    Returns:
        The resolved unit, None when the unit model does not exist or the
        statistics cannot be built, and every problem found, in the order of
        the fields: the model, the statistics, `hp`, the resources.
    """
    problems: list[UnitProblem] = []
    model = None
    if unit.unit is not None:
        model = catalog.units.get(unit.unit)
        if model is None:
            problems.append(UnitProblem("unit", f'unknown unit model "{unit.unit}"'))
            return None, problems
    stats = _merged_stats(unit, model, problems)
    if stats is not None and unit.hp is not None and unit.hp > stats.max_hp:
        problems.append(
            UnitProblem("hp", f"hp {unit.hp} is above max_hp {stats.max_hp}")
        )
    resources = _merged_resources(catalog, unit, model, problems)
    if stats is None:
        return None, problems
    skills = unit.skills if unit.skills is not None else (model.skills if model else [])
    passives = (
        unit.passives
        if unit.passives is not None
        else (model.passives if model else [])
    )
    name = unit.name or (model.name if model else None) or unit.id
    resolved = ResolvedUnit(name, stats, tuple(skills), tuple(passives), resources)
    return resolved, problems


def resolve_unit(catalog: Catalog, unit: ScenarioUnit) -> ResolvedUnit:
    """Fills the fields of a scenario unit that its unit model provides.

    Args:
        catalog: Where the unit model and the resources are defined.
        unit: The scenario unit.

    Returns:
        The unit with every field merged.

    Raises:
        UnitProblem: If the unit cannot be resolved or breaks a rule that
            depends on the merge (the first problem found, as in
            `merge_unit`): unknown unit model, a statistic missing from a unit
            without a model, `hp` above `max_hp`, a resource whose `start` is
            above its `max`.
    """
    resolved, problems = merge_unit(catalog, unit)
    if problems:
        raise problems[0]
    assert resolved is not None
    return resolved
