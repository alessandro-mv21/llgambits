"""Start of a battle: the state a scenario describes.

Everything that is only written down in the scenario (units, zones, variables,
objectives) becomes an instance in the state, copied so that the battle never
touches the definitions. Starting a battle changes nothing: it emits no events,
and the units and zones of the scenario are born before any effect (`born` 0).
"""

from src.engine.catalog import Catalog
from src.engine.content.units import resolve_unit
from src.engine.defs.base import Facing, UnitStatus
from src.engine.defs.scenario import ScenarioDef, ScenarioUnit
from src.engine.dice import BattleDice
from src.engine.space import Grid, facing_toward_nearest
from src.engine.state import (
    BattleState,
    ResourceValue,
    UnitState,
    ZoneInstance,
)
from src.engine.stats import stat


def _initial_facing(
    entry: ScenarioUnit, scenario: ScenarioDef, grid: Grid | None
) -> Facing | None:
    """Gives the way a unit is turned when the battle starts.

    Args:
        entry: The unit as the scenario writes it.
        scenario: The scenario.
        grid: Grid of the battle, if any.

    Returns:
        None without a grid; else the facing the scenario gives; else, for a
        unit with a cell, the one toward the nearest enemy among the units on
        the field (the first of them in the order of the scenario if several
        are as near); else None, for a unit of the reserve.
    """
    if grid is None:
        return None
    if entry.facing is not None:
        return entry.facing
    if entry.position is None:
        return None
    enemies = [
        other.position
        for other in scenario.units
        if other.team is not entry.team and other.position is not None
    ]
    return facing_toward_nearest(entry.position, enemies, None)


def _new_unit(
    catalog: Catalog,
    scenario: ScenarioDef,
    grid: Grid | None,
    entry: ScenarioUnit,
    order: int,
    unit_state: UnitStatus,
) -> UnitState:
    """Creates the unit a scenario describes, with its unit model merged in.

    Args:
        catalog: Where the unit model and the resources are defined.
        scenario: The scenario.
        grid: Grid of the battle, if any.
        entry: The unit as the scenario writes it.
        order: Its place among the units of the battle.
        unit_state: Whether it starts on the field or in the reserve.

    Returns:
        The unit, with the hit points the scenario gives or else its base
        `max_hp`, which `new_state` replaces with the effective one.
    """
    resolved = resolve_unit(catalog, entry)
    return UnitState(
        id=entry.id,
        name=resolved.name,
        team=entry.team,
        boss=entry.boss,
        order=order,
        stats=resolved.stats,
        skills=list(resolved.skills),
        passives=resolved.passives,
        unit_state=unit_state,
        position=entry.position,
        facing=_initial_facing(entry, scenario, grid),
        hp=entry.hp if entry.hp is not None else resolved.stats.max_hp,
        resources={
            resource_id: ResourceValue(spec.start, spec.max, spec.per_turn)
            for resource_id, spec in resolved.resources.items()
        },
    )


def new_state(catalog: Catalog, scenario_id: str, seed: int) -> BattleState:
    """Creates the state a battle starts from.

    The units are those of the scenario in its order, then those of the
    reserve, which are off the field and not on the timeline. A unit that the
    scenario gives no hit points starts with its effective `max_hp`, so a
    passive that raises it counts from the start. The timeline
    holds the readiness the scenario gives to each unit on the field. Zones of
    the board have no source. Objectives are active as the scenario says.

    Args:
        catalog: Definitions the battle uses.
        scenario_id: Id of the scenario in the catalog.
        seed: Seed of the dice of the battle.

    Returns:
        The state, with no turn begun, no outcome and an empty log.

    Raises:
        KeyError: If the catalog has no such scenario.
        UnitProblem: If a unit of the scenario cannot be resolved, which
            validated content never causes.
    """
    scenario = catalog.scenarios[scenario_id]
    grid = Grid.from_board(scenario.board) if scenario.board is not None else None
    state = BattleState(catalog, scenario, grid, BattleDice(seed))
    entries = [
        *((entry, UnitStatus.ON_FIELD) for entry in scenario.units),
        *((entry, UnitStatus.RESERVE) for entry in scenario.reserve),
    ]
    for order, (entry, unit_state) in enumerate(entries):
        unit = _new_unit(catalog, scenario, grid, entry, order, unit_state)
        state.units[entry.id] = unit
        if entry.hp is None:
            unit.hp = stat(state, entry.id, "max_hp")
    state.timeline.readiness = {entry.id: entry.readiness for entry in scenario.units}
    if scenario.board is not None:
        for placed in scenario.board.zones:
            state.zones[placed.cell] = ZoneInstance(
                placed.zone, placed.cell, None, placed.turns, state.new_number(), 0
            )
    state.variables = dict(scenario.variables)
    state.objectives = {
        objective.id: objective.active for objective in scenario.objectives
    }
    return state
