"""Turn order: each unit acts again a fixed delay after its previous turn."""

from collections.abc import Mapping

from src.sim.config import BASE_DELAY
from src.sim.state import BattleState
from src.sim.unit import BattleUnit


def get_delta_time(unit: BattleUnit) -> int:
    """Compute how many ticks a unit waits between two of its turns.

    Args:
        unit: The unit.

    Returns:
        BASE_DELAY // speed, always at least 1.
    """
    return BASE_DELAY // unit.stats.speed


def next_unit_id(
    units: Mapping[str, BattleUnit], next_action_time: Mapping[str, int]
) -> str:
    """Choose the unit that acts next.

    The earliest scheduled time wins; ties go to the higher speed, then to
    the smaller ID.

    Args:
        units: Units by ID; must contain every ID in next_action_time.
        next_action_time: Scheduled tick of each unit's next turn.

    Returns:
        The ID of the unit that acts next.

    Raises:
        ValueError: If next_action_time is empty.
    """
    return min(
        next_action_time,
        key=lambda unit_id: (
            next_action_time[unit_id],
            -units[unit_id].stats.speed,
            unit_id,
        ),
    )


def preview_turns(state: BattleState, n: int) -> list[str]:
    """Predict the next units to act, without modifying the state.

    The current turn is the first entry. The prediction assumes every unit
    simply ends its turns: it does not account for knockouts or other
    changes that future actions may cause.

    Args:
        state: The battle state to start from.
        n: How many turns to predict.

    Returns:
        The IDs of the next n units to act, in order; a unit can appear
        more than once.
    """
    next_action_time = state.next_action_time.copy()
    result = []
    for _ in range(n):
        unit_id = next_unit_id(state.units, next_action_time)
        result.append(unit_id)
        next_action_time[unit_id] += get_delta_time(state.get_unit_from_id(unit_id))
    return result
