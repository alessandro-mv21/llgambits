from src.sim.actions import Action, EndTurnAction, MoveAction
from src.sim.board import BoardPosition
from src.sim.state import BattleState

_INPUT_MESSAGE = "Comando (move X Y | end): "


def read_human_action(state: BattleState, actor_id: str) -> Action:
    print(f"Turno di {actor_id}")
    parts = input(_INPUT_MESSAGE).lower().split()
    match parts:
        case ["move", x, y]:
            try:
                position = BoardPosition(int(x), int(y))
            except ValueError as error:
                raise ValueError(
                    "Le coordinate devono essere numeri interi."
                ) from error
            return MoveAction(actor_id=actor_id, target_position=position)
        case ["end"]:
            return EndTurnAction(actor_id=actor_id)
        case _:
            raise ValueError("Usa 'move X Y' oppure 'end'.")
