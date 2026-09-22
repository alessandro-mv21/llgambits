from src.sim.actions import Action
from src.sim.board import Board
from src.sim.state import BattleState
from src.sim.timeline import next_unit_id, turn_delay
from src.sim.unit import BattleUnit


def new_battle_state(board: Board, units: list[BattleUnit]) -> BattleState:
    """Build the initial state: everyone starts as if they just ended a turn."""
    state = BattleState(
        board=board,
        units={unit.id: unit for unit in units},
        next_action_time={unit.id: turn_delay(unit) for unit in units},
        current_unit_id="",  # placeholder, the timeline needs a state to pick
        has_moved=False,
    )
    state.current_unit_id = next_unit_id(state)
    return state


def execute_action(state: BattleState, action: Action) -> None:
    # verify legality of the action
    action.validate(state)
    # resolve the action into effects
    effects = action.resolve(state)
    # apply the effects to the state
    for effect in effects:
        effect.apply(state)


if __name__ == "__main__":
    from src.sim.actions import EndTurnAction, MoveAction
    from src.sim.board import Board, BoardPosition
    from src.sim.unit import BattleUnit, UnitStats

    board = Board(width=5, height=5)
    units = [
        BattleUnit(
            id="pippo",
            position=BoardPosition(0, 0),
            team="A",
            stats=UnitStats(max_hp=10, movement_range=3, attack=5, speed=2),
            current_hp=10,
        ),
        BattleUnit(
            id="paperino",
            position=BoardPosition(4, 4),
            team="B",
            stats=UnitStats(max_hp=12, movement_range=2, attack=6, speed=1),
            current_hp=12,
        ),
    ]

    state = new_battle_state(board, units)
    print(state)

    execute_action(
        state=state,
        action=MoveAction(actor_id="pippo", target_position=BoardPosition(0, 1)),
    )

    execute_action(state=state, action=EndTurnAction(actor_id="pippo"))

    print(state)

    execute_action(
        state=state,
        action=MoveAction(actor_id="paperino", target_position=BoardPosition(2, 1)),
    )
