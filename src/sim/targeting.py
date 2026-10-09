"""What a unit could choose: where to move, where to aim a skill and whom it reaches.

Vocabulary: the aim is the cell a skill is pointed at, within the skill's
max_distance; the area is the cells covered around the aim; the recipients of
an effect are the units or cells of the area it goes to.

These queries apply geometry and the skills' rules only. They ignore whose turn
it is and which turn resources are already spent; commands check those.
"""

from typing import assert_never

from src.sim.board import BoardPosition, reachable_positions
from src.sim.modifiers import Stat
from src.sim.skills import (
    Area,
    AreaShape,
    CellsInArea,
    Relation,
    SkillDef,
    SkillUser,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.unit import BattleUnit


def move_costs(state: BattleState) -> dict[BoardPosition, int]:
    """Cost of entering each cell whose zone does not cost the usual 1.

    Args:
        state: The battle state.

    Returns:
        The move_cost of the zone of each cell, for the zones whose cost is
        not 1; other cells cost 1.
    """
    return {
        cell: zone.definition.move_cost
        for cell, zone in state.zones.items()
        if zone.definition.move_cost != 1
    }


def path_cost(state: BattleState, path: tuple[BoardPosition, ...]) -> int:
    """Total movement a path costs: the cost of every cell it enters.

    Args:
        state: The battle state.
        path: The cells entered, in order.

    Returns:
        The sum of their costs; see move_costs.
    """
    costs = move_costs(state)
    return sum(costs.get(cell, 1) for cell in path)


def _blocked_for(state: BattleState, unit_id: str) -> set[BoardPosition]:
    """The cells of every unit but one, knocked out ones included."""
    return {u.position for u in state.units.values() if u.id != unit_id}


def reachable_destinations(
    state: BattleState, unit_id: str
) -> dict[BoardPosition, int]:
    """List the cells a unit can move to.

    Obstacles and every other unit, knocked out ones included, block their
    cell: paths cannot cross or end on it. Entering a cell costs the
    move_cost of its zone, 1 without a zone.

    Args:
        state: The battle state.
        unit_id: ID of the unit that would move.

    Returns:
        Each cell reachable with paths costing at most the unit's
        movement_range, with the cost of the cheapest one. The unit's own cell
        is not included.
    """
    unit = state.unit(unit_id)
    destinations = reachable_positions(
        state.board,
        unit.position,
        unit.stat(Stat.MOVEMENT_RANGE),
        _blocked_for(state, unit_id),
        move_costs(state),
    )
    del destinations[unit.position]
    return destinations


def shortest_path(
    state: BattleState, unit_id: str, destination: BoardPosition
) -> tuple[BoardPosition, ...] | None:
    """Find the cheapest path a unit could take to a cell, ignoring its range.

    Cells are blocked and cost as in reachable_destinations, so the path to a
    reachable destination costs what reachable_destinations reports; ties are
    broken as in Board.shortest_path.

    Args:
        state: The battle state.
        unit_id: ID of the unit that would move.
        destination: The cell to reach.

    Returns:
        The cells entered in order, the unit's cell excluded and destination
        included; empty if destination is the unit's cell. None if there is
        no path.
    """
    unit = state.unit(unit_id)
    return state.board.shortest_path(
        unit.position, destination, _blocked_for(state, unit_id), move_costs(state)
    )


def relation(actor: BattleUnit, other: BattleUnit) -> Relation:
    """Tell how a unit relates to another.

    Args:
        actor: The unit the relation is measured from, such as a skill's user.
        other: The unit being classified; it may be actor itself.

    Returns:
        SELF if other is actor, ALLY if it is another unit of the same team,
        ENEMY otherwise.
    """
    if other.id == actor.id:
        return Relation.SELF
    if other.team == actor.team:
        return Relation.ALLY
    return Relation.ENEMY


def candidate_aims(
    state: BattleState, unit_id: str, skill: SkillDef
) -> list[BoardPosition]:
    """List the cells a unit could aim a skill at, by distance alone.

    Pure geometry: whether the skill would reach anything there is checked by
    aim_reaches_something.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        skill: The skill.

    Returns:
        The cells of the board within skill.max_distance of the unit, in the
        order of Board.ball.
    """
    unit = state.unit(unit_id)
    return state.board.ball(unit.position, skill.max_distance)


def area_cells(
    state: BattleState, area: Area, aim: BoardPosition
) -> list[BoardPosition]:
    """List the cells an area covers around an aim.

    Pure geometry: units are not considered, obstacles are included.

    Args:
        state: The battle state.
        area: The skill's area.
        aim: The aimed cell.

    Returns:
        The cells of the area around aim that lie on the board, ordered by
        distance from aim, then by row (y), then by column (x).
    """
    match area.shape:
        case AreaShape.POINT:
            return [aim] if state.board.in_bounds(aim) else []
        case AreaShape.BALL:
            return state.board.ball(aim, area.radius)
        case AreaShape.CROSS:
            return state.board.cross(aim, area.radius)
        case _:
            assert_never(area.shape)


def is_selected(
    state: BattleState, actor_id: str, selector: UnitsInArea, unit: BattleUnit
) -> bool:
    """Tell whether a unit matches the filter of an effect.

    Where the unit stands is not checked here; see units_in_area.

    Args:
        state: The battle state.
        actor_id: ID of the unit using the skill.
        selector: The filter of the effect.
        unit: The unit to check.

    Returns:
        True if its relation to the actor is in selector.side and, when
        selector.requires_alive, it is alive.
    """
    if relation(state.unit(actor_id), unit) not in selector.side:
        return False
    return unit.is_alive or not selector.requires_alive


def units_in_area(
    state: BattleState,
    actor_id: str,
    selector: UnitsInArea,
    cells: list[BoardPosition],
) -> list[str]:
    """List the units on some cells that match the filter of an effect.

    Args:
        state: The battle state.
        actor_id: ID of the unit using the skill.
        selector: The filter of the effect.
        cells: The cells of the area, in order.

    Returns:
        IDs of the selected units, in the order of cells, so the closest to
        the aim come first. Empty if there are none.
    """
    return [
        unit.id
        for cell in cells
        if (unit := state.unit_at(cell)) is not None
        and is_selected(state, actor_id, selector, unit)
    ]


def free_cells(state: BattleState, cells: list[BoardPosition]) -> list[BoardPosition]:
    """List the cells that cell effects act on: those that are not obstacles.

    Args:
        state: The battle state.
        cells: The cells of the area, in order.

    Returns:
        The cells that are not obstacles, in the same order.
    """
    return [cell for cell in cells if not state.board.is_blocked(cell)]


def aim_reaches_something(
    state: BattleState, actor_id: str, skill: SkillDef, aim: BoardPosition
) -> bool:
    """Tell whether a skill aimed at a cell has a recipient for some effect.

    Distance is not checked here; see candidate_aims. SkillUser effects do
    not count.

    Args:
        state: The battle state.
        actor_id: ID of the unit using the skill.
        skill: The skill.
        aim: The aimed cell.

    Returns:
        True if an effect for UnitsInArea selects a unit of the area, or an
        effect for CellsInArea has a cell of the area that is not an obstacle.
    """
    cells = area_cells(state, skill.area, aim)
    for skill_effect in skill.effects:
        match skill_effect.on:
            case UnitsInArea() as selector:
                if units_in_area(state, actor_id, selector, cells):
                    return True
            case CellsInArea():
                if free_cells(state, cells):
                    return True
            case SkillUser():
                pass
            case _:
                assert_never(skill_effect.on)
    return False


def valid_aims(
    state: BattleState, actor_id: str, skill: SkillDef
) -> list[BoardPosition]:
    """List the cells a unit can aim a skill at: candidates that reach something.

    Args:
        state: The battle state.
        actor_id: ID of the unit using the skill.
        skill: The skill.

    Returns:
        The cells of candidate_aims where aim_reaches_something is true, in
        the same order.
    """
    return [
        aim
        for aim in candidate_aims(state, actor_id, skill)
        if aim_reaches_something(state, actor_id, skill, aim)
    ]
