"""What a unit could choose: cells to move to and units to target.

These queries apply geometry and targeting rules only. They ignore whose turn
it is and which turn resources are already spent; commands check those.
"""

from typing import assert_never

from src.sim.board import BoardPosition, distance, reachable_positions
from src.sim.modifiers import Stat
from src.sim.skills import TargetSide, UnitTargeting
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


def _matches_side(side: TargetSide, actor: BattleUnit, other: BattleUnit) -> bool:
    """Tell whether other is on the side selected relative to actor."""
    match side:
        case TargetSide.ENEMY:
            return other.team != actor.team
        case TargetSide.ALLY_OR_SELF:
            return other.team == actor.team
        case TargetSide.SELF:
            return other.id == actor.id
        case TargetSide.ANY:
            return True
        case _:
            assert_never(side)


def unit_targets(
    state: BattleState, unit_id: str, targeting: UnitTargeting
) -> list[str]:
    """List the units a unit could target with a targeting rule.

    Args:
        state: The battle state.
        unit_id: ID of the unit that would use the rule.
        targeting: The rule: side, Manhattan range and whether the target
            must be alive.

    Returns:
        IDs of the matching units, in the order of state.units.
    """
    unit = state.unit(unit_id)
    return [
        other.id
        for other in state.units.values()
        if _matches_side(targeting.side, unit, other)
        and (other.is_alive or not targeting.requires_alive)
        and distance(unit.position, other.position) <= targeting.max_distance
    ]
