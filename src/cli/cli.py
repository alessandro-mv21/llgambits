"""Terminal interface: reading commands and printing the battle."""

import string

from src.describe import describe_skill, describe_zone
from src.sim.board import BoardPosition
from src.sim.commands import (
    Command,
    EndTurnCommand,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.modifiers import Stat
from src.sim.state import BattleState
from src.sim.timeline import preview_turns

_INPUT_MESSAGE = (
    "Command (move X Y | attack ID | skill SKILL_ID ID | skill SKILL_ID X Y | end): "
)

_RULES = (
    "Rules:",
    "  Each turn a unit may move once and use one skill, in any order.",
    "  Skills may cost AP; at the start of its turn a unit regains its AP per",
    "  turn, up to its max AP.",
    "  'end' passes the turn, also after acting.",
    "  A knocked out unit stays on the grid and keeps blocking its cell.",
    "  'move X Y' walks a shortest path, one cell at a time.",
    "  Obstacles (#) block movement but not skills.",
    "  Zones (~) act on the units that enter them or start their turn on them.",
    "  A team loses when all its bosses are knocked out, or all its units if it",
    "  has no boss; if both teams lose with the same command, it is a draw.",
    "  A unit knocked out during its own turn loses the rest of the turn.",
)
"""Fixed rules of the engine, printed at the end of the intro."""


def render_state(state: BattleState) -> str:
    """Draw the battle state as text.

    The board is a grid with one letter per unit, a # per obstacle, a ~ per
    empty cell with a zone and a dot per other empty cell, with column and row
    numbers; below it come the zones, the current turn and one line per unit
    with team, HP, position and next turn time (or KO).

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
            position = BoardPosition(x, y)
            unit = state.unit_at(position)
            if unit is not None:
                symbol = symbols[unit.id]
            elif board.is_blocked(position):
                symbol = "#"
            elif position in state.zones:
                symbol = "~"
            else:
                symbol = "."
            cells.append(f"{symbol:>{cell}}")
        rows.append(f"{y:>{cell}} " + " ".join(cells))

    turn = state.turn_state
    moved = "yes" if turn.has_moved else "no"
    if state.zones:
        rows.append("")
        rows.append("Zones:")
        rows.extend(
            f"  ({position.x},{position.y}) {describe_zone(zone)}"
            for position, zone in state.zones.items()
        )
    rows.append("")
    rows.append(f"Turn: {turn.unit_id} (moved: {moved})")
    for unit_id, unit in state.units.items():
        marker = "  <" if unit_id == turn.unit_id else ""
        next_turn = f"next {state.next_turn_time[unit_id]}" if unit.is_alive else "KO"
        rows.append(
            f"  {symbols[unit_id]} {unit_id}  team {unit.team}"
            f"  hp {unit.current_hp}/{unit.stat(Stat.MAX_HP)}"
            f"  ap {unit.current_ap}/{unit.base_stats.max_ap}"
            f"  pos ({unit.position.x},{unit.position.y})"
            f"  {next_turn}{marker}"
        )
    return "\n".join(rows)


def render_intro(state: BattleState, title: str) -> str:
    """Describe a battle before its first turn, from its data.

    Lists the units with team, HP, AP and skills, the predicted turn order, the
    skills the units have and the fixed rules of the engine.

    Args:
        state: The battle state at the start.
        title: Name of the battle, such as the scenario name.

    Returns:
        The text, over several lines.
    """
    rows = [title, "", "Units:"]
    for unit in state.units.values():
        skills = ", ".join(unit.skill_ids) or "-"
        boss = ", boss" if unit.boss else ""
        rows.append(
            f"  {unit.id} (team {unit.team}{boss}): "
            f"{unit.current_hp}/{unit.stat(Stat.MAX_HP)} HP, "
            f"{unit.current_ap}/{unit.base_stats.max_ap} AP "
            f"(+{unit.stat(Stat.AP_PER_TURN)} per turn), skills {skills}"
        )
    alive = sum(unit.is_alive for unit in state.units.values())
    rows.append(f"Turn order: {', '.join(preview_turns(state, alive))}")
    owned = {skill_id for unit in state.units.values() for skill_id in unit.skill_ids}
    rows.append("Skills:")
    rows.extend(
        f"  {describe_skill(skill)}"
        for skill in state.skills.values()
        if skill.id in owned
    )
    rows.extend(_RULES)
    return "\n".join(rows)


def read_human_command(state: BattleState, actor_id: str) -> Command:
    """Ask the player for the command of a unit on the terminal.

    Shows the unit's skills, then reads one of: move X Y, attack ID (short for
    skill attack ID), skill SKILL_ID ID, skill SKILL_ID X Y, end. A skill is
    always aimed at a cell: a unit ID stands for the unit's cell. The command
    word is case-insensitive; skill and unit IDs are not.

    Args:
        state: The battle state.
        actor_id: ID of the unit whose turn it is.

    Returns:
        The command read; its legality is not checked.

    Raises:
        ValueError: If the command is not recognized, the coordinates are not
            integers or the unit ID is unknown.
        EOFError: If the input ends.
    """
    print(f"Turn of {actor_id}")
    print(f"Skills: {', '.join(state.unit(actor_id).skill_ids) or '-'}")
    parts = input(_INPUT_MESSAGE).split()
    if parts:
        parts[0] = parts[0].lower()
    match parts:
        case ["move", x, y]:
            return MoveCommand.to(state, actor_id, _cell(x, y))
        case ["attack", unit_id]:
            return UseSkillCommand(
                actor_id=actor_id,
                skill_id="attack",
                target_position=_unit_cell(state, unit_id),
            )
        case ["end"]:
            return EndTurnCommand(actor_id=actor_id)
        case ["skill", skill_id, unit_id]:
            return UseSkillCommand(
                actor_id=actor_id,
                skill_id=skill_id,
                target_position=_unit_cell(state, unit_id),
            )
        case ["skill", skill_id, x, y]:
            return UseSkillCommand(
                actor_id=actor_id, skill_id=skill_id, target_position=_cell(x, y)
            )
        case _:
            raise ValueError(
                "Use 'move X Y', 'attack ID', 'skill SKILL_ID ID', "
                "'skill SKILL_ID X Y' or 'end'."
            )


def _cell(x: str, y: str) -> BoardPosition:
    """Read a cell from its typed coordinates.

    Raises:
        ValueError: If a coordinate is not an integer.
    """
    try:
        return BoardPosition(int(x), int(y))
    except ValueError as error:
        raise ValueError("Coordinates must be integers.") from error


def _unit_cell(state: BattleState, unit_id: str) -> BoardPosition:
    """Return the cell of a unit named in a command.

    Raises:
        ValueError: If no unit has that ID.
    """
    if unit_id not in state.units:
        raise ValueError(f"Unknown unit: {unit_id}.")
    return state.unit(unit_id).position
