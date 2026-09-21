from src.sim.state import BattleState
from src.sim.unit import BattleUnit


def turn_delay(unit: BattleUnit) -> int:
    return 1  # for now then we will include speed


def _turn_priority(
    state: BattleState, next_action_time: dict[str, int], unit_id: str
) -> tuple[int, int, str]:
    # Lowest wins: earliest time, then highest speed, then id
    unit = state.get_unit_from_id(unit_id)
    return (next_action_time[unit_id], -unit.stats.speed, unit_id)


def _earliest_unit_id(state: BattleState, next_action_time: dict[str, int]) -> str:
    return min(
        next_action_time,
        key=lambda unit_id: _turn_priority(state, next_action_time, unit_id),
    )


def next_unit_id(state: BattleState) -> str:
    return _earliest_unit_id(state, state.next_action_time)


def preview_turns(state: BattleState, n: int) -> list[str]:
    """Return the next n unit ids that will act, without modifying the state."""
    next_action_time = state.next_action_time.copy()
    result = []
    for _ in range(n):
        unit_id = _earliest_unit_id(state, next_action_time)
        result.append(unit_id)
        next_action_time[unit_id] += turn_delay(state.get_unit_from_id(unit_id))
    return result
