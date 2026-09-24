from src.sim.actions import (
    Action,
    AttackAction,
    EndTurnAction,
    MoveAction,
    legal_targets,
)
from src.sim.board import BoardPosition
from src.sim.state import BattleState

_INPUT_MESSAGE = "Comando (move X Y | attack ID | end): "


def read_human_action(state: BattleState, actor_id: str) -> Action:
    print(f"Turno di {actor_id}")
    print(f"Bersagli in portata: {', '.join(legal_targets(state, actor_id)) or '-'}")
    parts = input(_INPUT_MESSAGE).split()
    if parts:
        parts[0] = parts[0].lower()  # only the command: unit IDs are case-sensitive
    match parts:
        case ["move", x, y]:
            try:
                position = BoardPosition(int(x), int(y))
            except ValueError as error:
                raise ValueError(
                    "Le coordinate devono essere numeri interi."
                ) from error
            return MoveAction(actor_id=actor_id, target_position=position)
        case ["attack", target_id]:
            return AttackAction(actor_id=actor_id, target_id=target_id)
        case ["end"]:
            return EndTurnAction(actor_id=actor_id)
        case _:
            raise ValueError("Usa 'move X Y', 'attack ID' oppure 'end'.")
