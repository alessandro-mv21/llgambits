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


def reachable_destinations(
    state: BattleState, unit_id: str
) -> dict[BoardPosition, int]:
    """List the cells a unit can move to.

    Obstacles and every other unit, knocked out ones included, block their
    cell: paths cannot cross or end on it.

    Args:
        state: The battle state.
        unit_id: ID of the unit that would move.

    Returns:
        Each reachable cell within the unit's movement_range, with the number
        of steps needed. The unit's own cell is not included.
    """
    unit = state.unit(unit_id)
    blocked_positions = {u.position for u in state.units.values() if u.id != unit_id}
    destinations = reachable_positions(
        state.board, unit.position, unit.stat(Stat.MOVEMENT_RANGE), blocked_positions
    )
    del destinations[unit.position]
    return destinations


def shortest_path(
    state: BattleState, unit_id: str, destination: BoardPosition
) -> tuple[BoardPosition, ...] | None:
    """Find a shortest path a unit could take to a cell, ignoring its range.

    Obstacles and every other unit, knocked out ones included, block their
    cell, as in reachable_destinations; ties are broken as in
    Board.shortest_path.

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
    blocked_positions = {u.position for u in state.units.values() if u.id != unit_id}
    return state.board.shortest_path(unit.position, destination, blocked_positions)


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


def valid_aims(
    state: BattleState, unit_id: str, rule: TargetingRule
) -> list[BoardPosition]:
    """List the cells a unit can aim a skill at: candidates with recipients.

    Args:
        state: The battle state.
        unit_id: ID of the unit using the skill.
        rule: The skill's targeting rule.

    Returns:
        The cells of candidate_aims where the skill would affect at least one
        unit, in the same order.
    """
    cells = []
    for cell in candidate_aims(state, unit_id, rule):
        if len(recipients(state, unit_id, rule, cell)) > 0:
            cells.append(cell)
    return cells
