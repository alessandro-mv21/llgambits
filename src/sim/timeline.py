"""Turn order: each unit acts again a fixed delay after its previous turn."""

from collections.abc import Mapping

from src.sim.config import BASE_DELAY
from src.sim.modifiers import Stat
from src.sim.state import BattleState
from src.sim.unit import BattleUnit


def turn_delay(unit: BattleUnit) -> int:
    """Compute how many ticks a unit waits between two of its turns.

    Uses the effective speed at the moment of the call. The delay is computed
    when a turn ends, so a change of speed affects the next turn scheduled,
    not the one already scheduled.

    Args:
        unit: The unit.

    Returns:
        BASE_DELAY // speed, always at least 1.
    """
    return BASE_DELAY // unit.stat(Stat.SPEED)


def next_unit_id(
    units: Mapping[str, BattleUnit], next_turn_time: Mapping[str, int]
) -> str:
    """Choose the unit that acts next.

    The earliest scheduled time wins; ties go to the higher effective speed,
    then to the smaller ID.

    Args:
        units: Units by ID; must contain every ID in next_turn_time.
        next_turn_time: Scheduled tick of each unit's next turn.

    Returns:
        The ID of the unit that acts next.

    Raises:
        ValueError: If next_turn_time is empty.
    """
    return min(
        next_turn_time,
        key=lambda unit_id: (
            next_turn_time[unit_id],
            -units[unit_id].stat(Stat.SPEED),
            unit_id,
        ),
    )


def preview_turns(state: BattleState, n: int) -> list[str]:
    """Predict the next units to act, without modifying the state.

    The current turn is the first entry. The prediction assumes every unit
    simply ends its turns: it does not account for knockouts or other
    changes that future commands may cause.

    Args:
        state: The battle state to start from.
        n: How many turns to predict.

    Returns:
        The IDs of the next n units to act, in order; a unit can appear
        more than once.
    """
    next_turn_time = state.next_turn_time.copy()
    result = []
    for _ in range(n):
        unit_id = next_unit_id(state.units, next_turn_time)
        result.append(unit_id)
        next_turn_time[unit_id] += turn_delay(state.unit(unit_id))
    return result
