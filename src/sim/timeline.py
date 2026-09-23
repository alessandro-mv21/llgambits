from src.sim.config import BASE_DELAY
from src.sim.state import BattleState
from src.sim.unit import BattleUnit


def get_delta_time(unit: BattleUnit) -> int:
    return BASE_DELAY // unit.stats.speed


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
        next_action_time[unit_id] += get_delta_time(state.get_unit_from_id(unit_id))
    return result


if __name__ == "__main__":
    from src.sim.battle import new_battle_state
    from src.sim.board import Board, BoardPosition
    from src.sim.state import TurnState
    from src.sim.utils.debug_tools import create_test_unit

    u1 = create_test_unit(BoardPosition(0, 0), unit_id="A", speed=100)
    u2 = create_test_unit(BoardPosition(1, 0), unit_id="B", speed=120)

    timeline = []
    state = new_battle_state(Board(5, 5), [u1, u2])

    for _ in range(4):
        print(
            f"{state.turn_state.unit_id} t: {state.next_action_time[state.turn_state.unit_id]}"
        )
        unit = state.get_unit_from_id(state.turn_state.unit_id)
        state.next_action_time[unit.id] += get_delta_time(unit)
        state.turn_state = TurnState(unit_id=next_unit_id(state))

    print("Changing A's speed to 400")
    # u1.stats.speed = 400
    for _ in range(2):
        print(
            f"{state.turn_state.unit_id} t: {state.next_action_time[state.turn_state.unit_id]}"
        )
        unit = state.get_unit_from_id(state.turn_state.unit_id)
        state.next_action_time[unit.id] += get_delta_time(unit)
        state.turn_state = TurnState(unit_id=next_unit_id(state))

    print("Changing A's speed back to 100")

    # u1.stats.speed = 100
    for _ in range(10):
        print(
            f"{state.turn_state.unit_id} t: {state.next_action_time[state.turn_state.unit_id]}"
        )
        unit = state.get_unit_from_id(state.turn_state.unit_id)
        state.next_action_time[unit.id] += get_delta_time(unit)
        state.turn_state = TurnState(unit_id=next_unit_id(state))
