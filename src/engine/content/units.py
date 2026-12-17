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

`explain_unit` also says which layer each value comes from. Values and sources
are produced by one walk over the layers, which `merge_unit` and `resolve_unit`
share, so they cannot disagree.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError

from src.engine.catalog import Catalog
from src.engine.content.errors import validation_problems
from src.engine.defs.content import ResourceDef, ResourcePatch, UnitDef
from src.engine.defs.scenario import ScenarioUnit
from src.engine.defs.stats import BASE_STATS, Stats

Source = Literal["scenario", "model", "every_unit", "default"]
"""Layer a value of a unit comes from.

`scenario`: the unit as the scenario writes it. `model`: its unit model.
`every_unit`: a resource that every unit has, whose amount nobody replaces.
`default`: nobody gives it, so it is what the rules say (a statistic's default,
the amount a resource is defined with, a unit that starts unhurt...).
"""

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


@dataclass(frozen=True)
class UnitExplanation:
    """A resolved scenario unit and the layer each of its values comes from.

    Attributes:
        resolved: The unit, as `merge_unit` gives it: None when its unit model
            does not exist or its statistics cannot be built.
        sources: The layer of every value, empty when `resolved` is None. Keys:
            `name`; `stats.<stat>` for each of the statistics;
            `stats.resistances.<element>` for each resistance the unit has;
            `skills`; `passives`; `resources.<id>.max`, `.start` and
            `.per_turn` for each resource; `hp`; `readiness`; `facing`;
            `boss`.
        problems: Everything wrong with the unit, in the order of
            `merge_unit`.
    """

    resolved: ResolvedUnit | None
    sources: dict[str, Source]
    problems: tuple[UnitProblem, ...]


def _merged_stats(
    unit: ScenarioUnit,
    model: UnitDef | None,
    problems: list[UnitProblem],
    sources: dict[str, Source],
) -> Stats | None:
    """Merges the statistics of a unit onto those of its model.

    Every patch is applied before the result is checked against the limits of
    the statistics. A statistic the model leaves out counts as not given by it,
    even though `Stats` fills in its default.

    Args:
        unit: The scenario unit.
        model: Its unit model, if it has one.
        problems: Where to add the statistics that are missing.
        sources: Where to record the layer of every statistic and resistance.

    Returns:
        The statistics, or None if some are missing or out of their limits.
    """
    values: dict[str, object] = {}
    resistances: dict[str, int] = {}
    patch = unit.stats
    for name in BASE_STATS:
        source: Source = "default"
        if model is not None and name in model.stats.model_fields_set:
            values[name] = getattr(model.stats, name)
            source = "model"
        if patch is not None and getattr(patch, name) is not None:
            values[name] = getattr(patch, name)
            source = "scenario"
        sources[f"stats.{name}"] = source
    layers: list[tuple[Source, Mapping[str, int]]] = []
    if model is not None:
        layers.append(("model", model.stats.resistances))
    if patch is not None:
        layers.append(("scenario", patch.resistances or {}))
    for source, layer in layers:
        for element, value in layer.items():
            resistances[element] = value
            sources[f"stats.resistances.{element}"] = source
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
        for field, reason in validation_problems(error):
            problems.append(UnitProblem(f"stats.{field}", reason))
        return None


def _merged_resources(
    catalog: Catalog,
    unit: ScenarioUnit,
    model: UnitDef | None,
    problems: list[UnitProblem],
    sources: dict[str, Source],
) -> dict[str, ResourceSpec]:
    """Merges the resources of a unit with those of its model and of everyone.

    A resource that the catalog does not have is left out: it is reported as
    an unknown id wherever it is named.

    Args:
        catalog: Where the resources are defined.
        unit: The scenario unit.
        model: Its unit model, if it has one.
        problems: Where to add the resources whose `start` is above `max`.
        sources: Where to record the layer of every amount.

    Returns:
        The resources by id, in the order described by `ResolvedUnit`.
    """
    amounts: dict[str, dict[str, int]] = {}
    origins: dict[str, dict[str, Source]] = {}
    for resource in catalog.resources.values():
        if resource.all_units:
            amounts[resource.id] = _amounts(resource)
            origins[resource.id] = dict.fromkeys(amounts[resource.id], "every_unit")
    layers: list[tuple[Source, Mapping[str, ResourcePatch]]] = []
    if model is not None:
        layers.append(("model", model.resources))
    layers.append(("scenario", unit.resources))
    for source, layer in layers:
        for resource_id, patch in layer.items():
            resource = catalog.resources.get(resource_id)
            if resource is None:
                continue
            if resource_id not in amounts:
                amounts[resource_id] = _amounts(resource)
                origins[resource_id] = dict.fromkeys(amounts[resource_id], "default")
            for name, value in patch.model_dump(exclude_none=True).items():
                amounts[resource_id][name] = value
                origins[resource_id][name] = source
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
        for name, source in origins[resource_id].items():
            sources[f"resources.{resource_id}.{name}"] = source
    return specs


def _amounts(resource: ResourceDef) -> dict[str, int]:
    """Gives the default amounts of a resource.

    Args:
        resource: The resource.

    Returns:
        Its `max`, `start` and `per_turn`.
    """
    return {"max": resource.max, "start": resource.start, "per_turn": resource.per_turn}


def _pick[T](
    sources: dict[str, Source],
    key: str,
    own: T | None,
    inherited: T | None,
    default: T,
) -> T:
    """Takes a value from the scenario, else from the model, else the default.

    Args:
        sources: Where to record the layer the value comes from, under `key`.
        key: Key of the value in `sources`.
        own: What the scenario unit gives, if anything.
        inherited: What the unit model gives, if anything.
        default: What the unit has when neither gives anything.

    Returns:
        The value of the topmost layer that gives one.
    """
    if own is not None:
        sources[key] = "scenario"
        return own
    if inherited is not None:
        sources[key] = "model"
        return inherited
    sources[key] = "default"
    return default


def explain_unit(catalog: Catalog, unit: ScenarioUnit) -> UnitExplanation:
    """Merges a scenario unit with its unit model and says where each value is from.

    The layers are, from the bottom: the resources every unit has, the unit
    model, the scenario unit. A value comes from the topmost layer that gives
    it; `default` stands for a value no layer gives. `readiness` and `boss` are
    given by the scenario only when they differ from their default, 0 and false.

    Args:
        catalog: Where the unit model and the resources are defined.
        unit: The scenario unit.

    Returns:
        The resolved unit, the layer of each of its values and every problem
        found, in the order of the fields: the model, the statistics, `hp`,
        the resources. The unit is None, and the sources are empty, when the
        unit model does not exist or the statistics cannot be built.
    """
    problems: list[UnitProblem] = []
    model = None
    if unit.unit is not None:
        model = catalog.units.get(unit.unit)
        if model is None:
            problems.append(UnitProblem("unit", f'unknown unit model "{unit.unit}"'))
            return UnitExplanation(None, {}, tuple(problems))
    sources: dict[str, Source] = {}
    stats = _merged_stats(unit, model, problems, sources)
    if stats is not None and unit.hp is not None and unit.hp > stats.max_hp:
        problems.append(
            UnitProblem("hp", f"hp {unit.hp} is above max_hp {stats.max_hp}")
        )
    resources = _merged_resources(catalog, unit, model, problems, sources)
    if stats is None:
        return UnitExplanation(None, {}, tuple(problems))
    name = _pick(
        sources,
        "name",
        unit.name or None,
        (model.name if model else None) or None,
        unit.id,
    )
    skills = _pick(
        sources, "skills", unit.skills, (model.skills if model else None) or None, []
    )
    passives = _pick(
        sources,
        "passives",
        unit.passives,
        (model.passives if model else None) or None,
        [],
    )
    sources["hp"] = "default" if unit.hp is None else "scenario"
    sources["readiness"] = "default" if unit.readiness == 0 else "scenario"
    sources["facing"] = "default" if unit.facing is None else "scenario"
    sources["boss"] = "scenario" if unit.boss else "default"
    resolved = ResolvedUnit(name, stats, tuple(skills), tuple(passives), resources)
    return UnitExplanation(resolved, sources, tuple(problems))


def merge_unit(
    catalog: Catalog, unit: ScenarioUnit
) -> tuple[ResolvedUnit | None, list[UnitProblem]]:
    """Merges a scenario unit with its unit model and finds what is wrong.

    Args:
        catalog: Where the unit model and the resources are defined.
        unit: The scenario unit.

    Returns:
        What `explain_unit` finds, without the sources: the resolved unit,
        None when the unit model does not exist or the statistics cannot be
        built, and every problem found.
    """
    explanation = explain_unit(catalog, unit)
    return explanation.resolved, list(explanation.problems)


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
