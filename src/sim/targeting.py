"""What a unit could choose: where to move, where to aim a skill and whom it hits.

These queries apply geometry and targeting rules only. They ignore whose turn
it is and which turn resources are already spent; commands check those.
"""

from src.sim.board import BoardPosition, reachable_positions
from src.sim.modifiers import Stat
from src.sim.skills import TargetingRule, TargetSide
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
        IDs of the affected units: the unit on the cell, if it matches
        rule.side and, when rule.requires_alive, is alive; otherwise empty.
    """
    actor = state.unit(unit_id)
    other = state.unit_at(cell)
    if other is None or relation(actor, other) not in rule.side:
        return []
    if rule.requires_alive and not other.is_alive:
        return []
    return [other.id]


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
