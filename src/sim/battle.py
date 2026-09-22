from src.sim.actions import Action
from src.sim.board import Board
from src.sim.controller import Controller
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


class Battle:
    state: BattleState
    controllers: dict[str, Controller]

    def __init__(
        self, board: Board, units: list[BattleUnit], controllers: dict[str, Controller]
    ):
        self.state = new_battle_state(board, units)
        self.controllers = controllers

    def step(self) -> None:
        current_unit_id = self.state.current_unit_id
        controller = self.controllers.get(current_unit_id)
        if controller is None:
            raise ValueError(f"No controller for unit {current_unit_id}")
        action = controller.decide(self.state, current_unit_id)
        execute_action(self.state, action)


if __name__ == "__main__":
    ...
