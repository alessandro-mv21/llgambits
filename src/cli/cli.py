from src.sim.actions import (
    Action,
    AttackAction,
    EndTurnAction,
    MoveAction,
)
from src.sim.board import BoardPosition
from src.sim.events import DamagedEvent, Event, KOEvent, MovedEvent, TurnEndedEvent
from src.sim.state import BattleState

_INPUT_MESSAGE = "Comando (move X Y | attack ID | end): "


def print_event(event: Event) -> None:
    match event:
        case MovedEvent(unit_id=unit_id, origin=origin, destination=destination):
            print(
                f"{unit_id} si sposta da ({origin.x}, {origin.y}) "
                f"a ({destination.x}, {destination.y})."
            )
        case DamagedEvent(
            unit_id=unit_id,
            target_id=target_id,
            damage=damage,
            remaining_hp=remaining_hp,
        ):
            print(
                f"{unit_id} infligge {damage} danni a {target_id} "
                f"(HP rimasti: {remaining_hp})."
            )
        case KOEvent(unit_id=unit_id):
            print(f"{unit_id} va KO.")
        case TurnEndedEvent(unit_id=unit_id):
            print(f"{unit_id} termina il turno.")


def read_human_action(state: BattleState, actor_id: str) -> Action:
    print(f"Turno di {actor_id}")
    print(
        f"Bersagli in portata: {', '.join(AttackAction.legal_targets(state, actor_id)) or '-'}"
    )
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
