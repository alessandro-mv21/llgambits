"""What a unit could choose: where to move, where to aim a skill and whom it hits.

These queries apply geometry and targeting rules only. They ignore whose turn
it is and which turn resources are already spent; commands check those.
"""

from typing import assert_never

from src.sim.board import BoardPosition, reachable_positions
from src.sim.modifiers import Stat
from src.sim.skills import TargetingRule, TargetingShape, TargetSide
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


def relation(actor: BattleUnit, other: BattleUnit) -> TargetSide:
    """Tell how a unit relates to another.

    Args:
        actor: The unit the relation is measured from, such as a skill's user.
        other: The unit being classified; it may be actor itself.

    Returns:
        SELF if other is actor, ALLY if it is another unit of the same team,
        ENEMY otherwise.
    """
    if other.id == actor.id:
        return TargetSide.SELF
    if other.team == actor.team:
        return TargetSide.ALLY
    return TargetSide.ENEMY


def candidate_aims(
    state: BattleState, unit_id: str, rule: TargetingRule
) -> list[BoardPosition]:
    """List the cells a unit could aim a skill at, by distance alone.

    Pure geometry: whether the skill would affect anyone there is checked by
    recipients.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.

    Returns:
        The cells of the board within rule.max_distance of the unit, in the
        order of Board.ball.
    """
    unit = state.unit(unit_id)
    return state.board.ball(unit.position, rule.max_distance)


def area_cells(
    state: BattleState, rule: TargetingRule, cell: BoardPosition
) -> list[BoardPosition]:
    """List the cells a skill aimed at a cell would affect.

    Pure geometry: units are not considered, obstacles are included.

    Args:
        state: The battle state.
        rule: The skill's targeting rule.
        cell: The aimed cell.

    Returns:
        The cells of rule.targeting_area around cell that lie on the board,
        ordered by distance from cell, then by row (y), then by column (x).
    """
    area = rule.targeting_area
    match area.shape:
        case TargetingShape.POINT:
            return [cell] if state.board.in_bounds(cell) else []
        case TargetingShape.BALL:
            return state.board.ball(cell, area.radius)
        case TargetingShape.CROSS:
            return state.board.cross(cell, area.radius)
        case _:
            assert_never(area.shape)


def _affected_unit_id(
    state: BattleState, unit_id: str, rule: TargetingRule, cell: BoardPosition
) -> str | None:
    """Return the unit on a cell if the skill affects it, else None.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.
        cell: A cell of the area.

    Returns:
        The ID of the unit on the cell when it matches rule.side and, if
        rule.requires_alive, is alive; otherwise None.
    """
    actor = state.unit(unit_id)
    other = state.unit_at(cell)
    if other is None or relation(actor, other) not in rule.side:
        return None
    if rule.requires_alive and not other.is_alive:
        return None
    return other.id


def recipients(
    state: BattleState, unit_id: str, rule: TargetingRule, cell: BoardPosition
) -> list[str]:
    """List the units a skill aimed at a cell would affect.

    Distance is not checked here; see candidate_aims.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.
        cell: The aimed cell.

    Returns:
        IDs of the units in the area (see area_cells) that match rule.side
        and, when rule.requires_alive, are alive; in the order of the area,
        so the closest to the aimed cell come first. Empty if there are none.
    """
    return [
        affected
        for area_cell in area_cells(state, rule, cell)
        if (affected := _affected_unit_id(state, unit_id, rule, area_cell)) is not None
    ]


def free_area_cells(
    state: BattleState, rule: TargetingRule, cell: BoardPosition
) -> list[BoardPosition]:
    """List the cells of an area that cell effects act on: those not obstacles.

    Args:
        state: The battle state.
        rule: The skill's targeting rule.
        cell: The aimed cell.

    Returns:
        The cells of area_cells that are not obstacles, in the same order.
    """
    return [c for c in area_cells(state, rule, cell) if not state.board.is_blocked(c)]


def aim_affects_something(
    state: BattleState,
    unit_id: str,
    rule: TargetingRule,
    cell: BoardPosition,
    *,
    has_cell_effects: bool = False,
) -> bool:
    """Tell whether a skill aimed at a cell would affect anything.

    Distance is not checked here; see candidate_aims.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.
        cell: The aimed cell.
        has_cell_effects: Whether the skill has effects that act on cells
            (see SkillDef.has_cell_effects).

    Returns:
        True if the skill has recipients there, or has cell effects and its
        area holds at least one cell that is not an obstacle.
    """
    if has_cell_effects and free_area_cells(state, rule, cell):
        return True
    return bool(recipients(state, unit_id, rule, cell))


def valid_aims(
    state: BattleState,
    unit_id: str,
    rule: TargetingRule,
    *,
    has_cell_effects: bool = False,
) -> list[BoardPosition]:
    """List the cells a unit can aim a skill at: candidates that affect something.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.
        has_cell_effects: Whether the skill has effects that act on cells,
            which make any cell with a free cell in its area a valid aim.

    Returns:
        The cells of candidate_aims where aim_affects_something is true, in
        the same order.
    """
    return [
        cell
        for cell in candidate_aims(state, unit_id, rule)
        if aim_affects_something(
            state, unit_id, rule, cell, has_cell_effects=has_cell_effects
        )
    ]
