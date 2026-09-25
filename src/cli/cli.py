"""Terminal interface: reading commands and printing the battle."""

import string

from src.sim.board import BoardPosition
from src.sim.commands import (
    AttackCommand,
    Command,
    EndTurnCommand,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.events import (
    DamagedEvent,
    Event,
    HealedEvent,
    KOEvent,
    MovedEvent,
    TurnEndedEvent,
)
from src.sim.state import BattleState

_INPUT_MESSAGE = "Comando (move X Y | attack ID | skill ABILITÀ ID | end): "


def render_state(state: BattleState) -> str:
    """Draw the battle state as text.

    The board is a grid with one letter per unit and a dot per empty cell,
    with column and row numbers; below it come the current turn and one line
    per unit with team, HP, position and next turn time (or KO).

    Args:
        state: The battle state.

    Returns:
        The text, over several lines.
    """
    symbols = {
        unit_id: string.ascii_letters[i] if i < len(string.ascii_letters) else "?"
        for i, unit_id in enumerate(state.units)
    }
    board = state.board
    cell = len(str(max(board.width, board.height) - 1))

    header = " " * (cell + 1) + " ".join(f"{x:>{cell}}" for x in range(board.width))
    rows = [header]
    for y in range(board.height):
        cells = []
        for x in range(board.width):
            unit = state.unit_at(BoardPosition(x, y))
            symbol = symbols[unit.id] if unit is not None else "."
            cells.append(f"{symbol:>{cell}}")
        rows.append(f"{y:>{cell}} " + " ".join(cells))

    turn = state.turn_state
    moved = "yes" if turn.has_moved else "no"
    rows.append("")
    rows.append(f"Turn: {turn.unit_id} (moved: {moved})")
    for unit_id, unit in state.units.items():
        marker = "  <" if unit_id == turn.unit_id else ""
        next_turn = f"next {state.next_turn_time[unit_id]}" if unit.is_alive else "KO"
        rows.append(
            f"  {symbols[unit_id]} {unit_id}  team {unit.team}"
            f"  hp {unit.current_hp}/{unit.stats.max_hp}"
            f"  pos ({unit.position.x},{unit.position.y})"
            f"  {next_turn}{marker}"
        )
    return "\n".join(rows)


def print_event(event: Event) -> None:
    """Print an event as one Italian sentence; other events print nothing.

    Args:
        event: The event to print.
    """
    match event:
        case MovedEvent(unit_id=unit_id, origin=origin, destination=destination):
            print(
                f"{unit_id} si sposta da ({origin.x}, {origin.y}) "
                f"a ({destination.x}, {destination.y})."
            )
        case DamagedEvent(
            source_id=source_id,
            target_id=target_id,
            damage=damage,
            remaining_hp=remaining_hp,
        ):
            print(
                f"{source_id} infligge {damage} danni a {target_id} "
                f"(HP rimasti: {remaining_hp})."
            )
        case HealedEvent(
            source_id=source_id,
            target_id=target_id,
            amount_healed=amount_healed,
            remaining_hp=remaining_hp,
        ):
            print(
                f"{source_id} cura {target_id} di {amount_healed} HP "
                f"(HP attuali: {remaining_hp})."
            )
        case KOEvent(unit_id=unit_id):
            print(f"{unit_id} va KO.")
        case TurnEndedEvent(unit_id=unit_id):
            print(f"{unit_id} termina il turno.")


def read_human_command(state: BattleState, actor_id: str) -> Command:
    """Ask the player for the command of a unit on the terminal.

    Shows the units in attack range and the unit's skills, then reads one of:
    move X Y, attack ID, skill SKILL_ID ID, end. The command word is
    case-insensitive; skill and unit IDs are not.

    Args:
        state: The battle state.
        actor_id: ID of the unit whose turn it is.

    Returns:
        The command read; its legality is not checked.

    Raises:
        ValueError: If the command is not recognized or the coordinates are
            not integers.
        EOFError: If the input ends.
    """
    print(f"Turno di {actor_id}")
    targets = AttackCommand.targets_in_range(state, actor_id)
    print(f"Bersagli in portata: {', '.join(targets) or '-'}")
    print(f"Abilità: {', '.join(state.unit(actor_id).skill_ids) or '-'}")
    parts = input(_INPUT_MESSAGE).split()
    if parts:
        parts[0] = parts[0].lower()
    match parts:
        case ["move", x, y]:
            try:
                position = BoardPosition(int(x), int(y))
            except ValueError as error:
                raise ValueError(
                    "Le coordinate devono essere numeri interi."
                ) from error
            return MoveCommand(actor_id=actor_id, target_position=position)
        case ["attack", target_id]:
            return AttackCommand(actor_id=actor_id, target_id=target_id)
        case ["end"]:
            return EndTurnCommand(actor_id=actor_id)
        case ["skill", skill_id, target_id]:
            return UseSkillCommand(
                actor_id=actor_id, skill_id=skill_id, target_id=target_id
            )
        case _:
            raise ValueError(
                "Usa 'move X Y', 'attack ID', 'skill ABILITÀ ID' oppure 'end'."
            )
