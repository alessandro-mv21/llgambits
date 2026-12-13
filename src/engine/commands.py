"""Commands in the engine: checking them, listing the legal ones, carrying them out.

A command (`MoveCommand`, `SkillCommand`, `EndTurnCommand`) only says what a
unit is told to do. This module decides whether the rules allow it
(`validate`), lists everything the unit in turn can do (`legal_commands`) and
turns a command into the effects that carry it out (`command_effects`).
`Battle.execute` runs them in that order.

Validation looks at the state and changes nothing. It returns the first reason
a command is illegal, as a message, so that a person or a program that wrote a
bad command can read what is wrong. The checks, in order:

1. The battle is over: `the battle is over`.
2. The battle has not started, so nobody has the turn: `the battle has not
   started`.
3. The unit of the command is not the unit in turn:
   `"goblin" is not the unit in turn ("ramza")`.
4. The unit in turn is not on the field: `"ramza" is not on the field`.
   (`Battle` closes the turn of a unit that does not fight, so no command is
   ever due from one; this keeps a state built by hand from reaching the
   cell of a unit that has none.)

Then, for a move:

5. The unit has already moved this turn: `"ramza" has already moved`.
6. There is no grid: `there is no grid to move on`.
7. The path is wrong or too expensive, with the messages of `path_problem`
   (`step 2: (0, -1) is outside the board`, `the path costs 3, movement is
   2`), read with the effective `movement_range` and `jump` of the unit. The
   cells of the other units, KO ones included, are occupied; the cell the unit
   stands on is not (stepping back onto it is `visited twice`). Entering a cell
   costs the `move_cost` of its zone, 1 without one.

And for the end of the turn:

5. A facing is given and there is no grid: `there is no grid to face`.

Example: on a 4 x 3 grid, Ramza stands on (0, 1) facing right with
`movement_range` 2, and a Goblin stands on (3, 1). His legal commands are
moves to the three cells at cost 1, (0, 0), (1, 1) and (0, 2); then to the three
at cost 2, (1, 0), (2, 1) and (1, 2), which come after because their cost is
higher; then four ends of turn, facing right (as he does now), up, down and
left. (3, 1) is not reachable: it is occupied.
"""

from functools import partial

from src.engine.defs.base import Facing
from src.engine.defs.commands import Command, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.effects.base import Effect
from src.engine.effects.movement import Move, move_cost, occupied
from src.engine.effects.turn import CloseTurn
from src.engine.space import cheapest_paths, path_problem
from src.engine.state import BattleState
from src.engine.stats import stat

_FACINGS = (Facing.UP, Facing.DOWN, Facing.LEFT, Facing.RIGHT)
"""Facings in the order the legal ends of turn list them, after the current one."""


class IllegalCommand(Exception):
    """A command the rules do not allow.

    Attributes:
        reason: Why it is illegal, as `validate` words it.
    """

    def __init__(self, reason: str) -> None:
        """Wraps a reason.

        Args:
            reason: Why the command is illegal.
        """
        super().__init__(reason)
        self.reason = reason


def _turn_problem(state: BattleState, unit_id: str) -> str | None:
    """Checks what every command needs: a battle going on and the unit in turn.

    Args:
        state: The battle.
        unit_id: Id of the unit the command is for.

    Returns:
        The first reason the command cannot be given, or None.
    """
    if state.outcome is not None:
        return "the battle is over"
    turn = state.turn
    if turn is None:
        return "the battle has not started"
    if unit_id != turn.unit:
        return f'"{unit_id}" is not the unit in turn ("{turn.unit}")'
    if not state.units[unit_id].on_field:
        return f'"{unit_id}" is not on the field'
    return None


def _move_problem(state: BattleState, command: MoveCommand) -> str | None:
    """Checks a move, once the unit is known to be the one in turn."""
    unit = state.units[command.unit]
    assert state.turn is not None, "the unit has the turn"
    if state.turn.moved:
        return f'"{unit.id}" has already moved'
    if state.grid is None:
        return "there is no grid to move on"
    assert unit.position is not None, "a unit on the field is on a cell"
    return path_problem(
        state.grid,
        unit.position,
        command.path,
        movement=stat(state, unit.id, "movement_range"),
        jump=stat(state, unit.id, "jump"),
        blocked=occupied(state) - {unit.position},
        cost=partial(move_cost, state),
    )


def validate(state: BattleState, command: Command) -> str | None:
    """Tells whether the rules allow a command, and why not if they do not.

    The checks are in the module docstring, in order. This changes nothing.

    Args:
        state: The battle.
        command: The command to check.

    Returns:
        The reason the command is illegal, or None if it is legal.

    Raises:
        NotImplementedError: For a skill, which cannot be used yet.
    """
    problem = _turn_problem(state, command.unit)
    if problem is not None:
        return problem
    match command:
        case MoveCommand():
            return _move_problem(state, command)
        case EndTurnCommand():
            if command.facing is not None and state.grid is None:
                return "there is no grid to face"
            return None
        case SkillCommand():
            raise NotImplementedError("a skill cannot be used yet")


def legal_commands(state: BattleState) -> list[Command]:
    """Lists everything the unit in turn can be told to do.

    The order is always the same:

    1. Moves, if the unit has not moved and the battle has a grid: one for
       every cell it can reach, along the cheapest path (`cheapest_paths`,
       with the tie-break of the spatial rules), by cost, then y, then x.
    2. Ends of turn: with a grid, one for each facing, the current one first
       and then the others as up, down, left, right; without one, a single
       end of turn with no facing.

    Args:
        state: The battle.

    Returns:
        The commands, which `validate` accepts; none if the battle is over,
        has not started or its unit in turn is not on the field.
    """
    turn = state.turn
    if turn is None or _turn_problem(state, turn.unit) is not None:
        return []
    unit = state.units[turn.unit]
    if state.grid is None:
        return [EndTurnCommand(unit=unit.id)]
    assert unit.position is not None, "a unit on the field is on a cell"
    commands: list[Command] = []
    if not turn.moved:
        routes = cheapest_paths(
            state.grid,
            unit.position,
            max_cost=stat(state, unit.id, "movement_range"),
            jump=stat(state, unit.id, "jump"),
            blocked=occupied(state),
            cost=partial(move_cost, state),
        )
        ordered = sorted(
            routes.items(), key=lambda item: (item[1].cost, item[0][1], item[0][0])
        )
        commands += [MoveCommand(unit=unit.id, path=list(r.path)) for _, r in ordered]
    assert unit.facing is not None, "a unit on a grid has a facing"
    facings = [unit.facing] + [f for f in _FACINGS if f != unit.facing]
    commands += [EndTurnCommand(unit=unit.id, facing=facing) for facing in facings]
    return commands


def command_effects(state: BattleState, command: Command) -> list[Effect]:
    """Turns a legal command into the effects that carry it out.

    Args:
        state: The battle.
        command: A command `validate` accepts.

    Returns:
        A move gives `Move`, which goes step by step; the end of a turn gives
        `CloseTurn` with the facing chosen.

    Raises:
        NotImplementedError: For a skill, which cannot be used yet.
    """
    match command:
        case MoveCommand():
            return [Move(command.unit, tuple(command.path))]
        case EndTurnCommand():
            return [CloseTurn(command.facing)]
        case SkillCommand():
            raise NotImplementedError("a skill cannot be used yet")
