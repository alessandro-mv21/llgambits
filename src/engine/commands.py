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

For a skill:

5. The unit does not have it: `"ramza" does not have skill "cure"`.
6. The unit has already used its action this turn and the skill is not free:
   `"ramza" has already acted`.
7. The unit cannot pay all the costs, which are looked at in the order of the
   skill; the message names the first one that is missing and what the unit has
   of it at that point (costs of the same resource add up): `cannot pay 2 ap:
   "ramza" has 1`. A resource the unit does not have is worth 0.
8. The aim. With a grid: neither an aim nor a unit is given for a skill
   (`this skill needs an aim`; a skill with the `all` area is aimed at the cell
   of its user, so it needs one too); a unit is given (`aim at a cell, not a
   unit`); the cell is not on the board (`(9, 9) is outside the board`); it is
   not in reach, because of the distance or of the difference in height
   (`(3, 1) is out of reach`; for an `all` skill, any cell but the user's:
   `this skill aims at its user`); the skill reaches no one from it
   (`(0, 0) reaches no one`). Without a grid: a cell is given (`aim at a unit,
   not a cell`); no unit is given, for a skill that is not `all` (`this skill
   needs an aim`); the unit is not on the field or KO, or does not exist
   (`"x" cannot be targeted`); a unit is given to an `all` skill (`this skill
   takes no target`); the skill reaches no one (`"frisk" reaches
   no one`; `this skill reaches no one` for an `all` skill, which has no unit
   to name).

Free skills spend no action, so they are legal after acting; every other
skill is legal once a turn. Moving does not use the action, and neither does
acting use the move: a unit can do either first.

And for the end of the turn:

5. A facing is given and there is no grid: `there is no grid to face`.

Example: on a 4 x 3 grid, Ramza stands on (0, 1) facing right with
`movement_range` 2, and a Goblin stands on (3, 1). His legal commands are
moves to the three cells at cost 1, (0, 0), (1, 1) and (0, 2); then to the three
at cost 2, (1, 0), (2, 1) and (1, 2), which come after because their cost is
higher; then four ends of turn, facing right (as he does now), up, down and
left. (3, 1) is not reachable: it is occupied.

Ramza has 1 AP and two skills: Attack, which reaches adjacent cells and costs
nothing, and Fire, which reaches 3 cells and costs 2 AP. From (0, 1) neither
is listed: no one is next to him, and `skill_problem` says `cannot pay 2 ap:
"ramza" has 1` for Fire and `no valid aim` for Attack. After he moves to
(2, 1) the list is: Attack aimed at (3, 1), then the four ends of turn.
"""

from functools import partial

from src.engine.defs.base import Cell, Facing
from src.engine.defs.commands import Command, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.effects.base import Effect
from src.engine.effects.movement import Move, move_cost, occupied
from src.engine.effects.skills import UseSkill
from src.engine.effects.turn import CloseTurn
from src.engine.space import cheapest_paths, path_problem
from src.engine.state import BattleState, UnitState
from src.engine.stats import stat
from src.engine.targeting import (
    Aim,
    in_reach,
    reaches_something,
    recipients_of,
    skill_targets,
    split_aim,
    valid_aims,
)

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


def command_aim(state: BattleState, command: SkillCommand) -> Aim:
    """Reads what a skill command is aimed at.

    Args:
        state: The battle.
        command: A skill command whose aim `validate` accepts.

    Returns:
        With a grid, the cell (`command.aim`); without one, the id of the unit
        (`command.target`) or `None` for a skill with the `all` area.
    """
    return command.aim if state.grid is not None else command.target


def _use_problem(state: BattleState, unit_id: str, skill_id: str) -> str | None:
    """Checks what a skill needs apart from its aim: owning it, the action, the costs.

    Args:
        state: The battle.
        unit_id: Id of the unit that would use the skill, which is on the field.
        skill_id: Id of the skill.

    Returns:
        The first reason the unit cannot use the skill, or None.
    """
    unit = state.units[unit_id]
    if skill_id not in unit.skills:
        return f'"{unit_id}" does not have skill "{skill_id}"'
    definition = state.catalog.skills[skill_id]
    turn = state.turn
    acted = turn is not None and turn.unit == unit_id and turn.acted
    if acted and not definition.free:
        return f'"{unit_id}" has already acted'
    left = {resource: held.value for resource, held in unit.resources.items()}
    for cost in definition.costs:
        have = left.get(cost.resource, 0)
        if have < cost.amount:
            return f'cannot pay {cost.amount} {cost.resource}: "{unit_id}" has {have}'
        left[cost.resource] = have - cost.amount
    return None


def _aim_problem(state: BattleState, command: SkillCommand) -> str | None:
    """Checks the aim of a skill command, once the unit can use the skill.

    The checks are those of step 8 in the module docstring, in order.
    """
    grid = state.grid
    unit_id, skill_id = command.unit, command.skill
    all_area = state.catalog.skills[skill_id].area.shape == "all"
    if grid is None and command.aim is not None:
        return "aim at a unit, not a cell"
    if grid is not None and command.target is not None:
        return "aim at a cell, not a unit"
    aim = command_aim(state, command)
    if aim is None and (grid is not None or not all_area):
        return "this skill needs an aim"
    if grid is not None and isinstance(aim, tuple) and not grid.inside(aim):
        return f"{aim} is outside the board"
    if not in_reach(state, unit_id, skill_id, aim):
        if all_area:
            return (
                "this skill aims at its user"
                if grid is not None
                else "this skill takes no target"
            )
        return (
            f"{aim} is out of reach"
            if grid is not None
            else f'"{aim}" cannot be targeted'
        )
    targets = skill_targets(state, unit_id, skill_id, aim)
    if not reaches_something(state.catalog.skills[skill_id], targets):
        if isinstance(aim, tuple):
            return f"{aim} reaches no one"
        return f'"{aim}" reaches no one' if aim else "this skill reaches no one"
    return None


def skill_problem(state: BattleState, unit: str, skill: str) -> str | None:
    """Tells why a unit cannot use a skill now, whatever the aim.

    This is the question of the laboratory, which shows such a skill switched
    off with the reason. The reasons are those of steps 5 to 7 of the module
    docstring, and then `no valid aim` if the skill reaches no one from any
    aim. A unit that is not on the field cannot use anything (`"ramza" is not
    on the field`). The action counts as spent only for the unit in turn.

    Args:
        state: The battle.
        unit: Id of the unit that would use the skill.
        skill: Id of the skill.

    Returns:
        The reason, or None if the skill has a legal aim.
    """
    if not state.units[unit].on_field:
        return f'"{unit}" is not on the field'
    problem = _use_problem(state, unit, skill)
    if problem is not None:
        return problem
    return None if aims_for(state, unit, skill) else "no valid aim"


def aims_for(
    state: BattleState, unit: str, skill: str, *, at: Cell | None = None
) -> list[Aim]:
    """Lists the aims at which a unit would reach someone with a skill.

    This is geometry and recipients only: it does not look at whether the unit
    has the skill, the action or the costs (that is `skill_problem`), so it
    answers "from this cell, what could I aim at?" for any skill.

    Args:
        state: The battle.
        unit: Id of the unit.
        skill: Id of the skill.
        at: Cell to take the unit as standing on, to ask about somewhere else;
            None for its own cell.

    Returns:
        With a grid, the cells, from the nearest to the unit, then by y, then
        by x; with the `all` area, the cell of the unit alone. Without one,
        the units in the order of the scenario, or `[None]` for the `all`
        area. Empty if the unit is not on the field.
    """
    if not state.units[unit].on_field:
        return []
    return valid_aims(state, unit, skill, at=at)


def recipients_for(
    state: BattleState, unit: str, skill: str, aim: Aim, *, at: Cell | None = None
) -> list[str]:
    """Lists the units a skill would act on, if aimed somewhere.

    These are the recipients that the announcement of the skill would fix, as
    things stand now.

    Args:
        state: The battle.
        unit: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: What the skill is aimed at: a cell with a grid, a unit id without
            one, `None` for the `all` area without one.
        at: Cell to take the unit as standing on; None for its own cell.

    Returns:
        The ids of the units of every effect of the skill, each one once, in
        the order they first appear. Empty if the unit is not on the field or
        the aim is not in reach (a cell outside the board, an aim of the wrong
        kind and the like).
    """
    if not state.units[unit].on_field or not in_reach(state, unit, skill, aim, at=at):
        return []
    return recipients_of(skill_targets(state, unit, skill, aim, at=at))


def validate(state: BattleState, command: Command) -> str | None:
    """Tells whether the rules allow a command, and why not if they do not.

    The checks are in the module docstring, in order. This changes nothing.

    Args:
        state: The battle.
        command: The command to check.

    Returns:
        The reason the command is illegal, or None if it is legal.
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
            return _use_problem(state, command.unit, command.skill) or _aim_problem(
                state, command
            )


def legal_commands(state: BattleState) -> list[Command]:
    """Lists everything the unit in turn can be told to do.

    The order is always the same:

    1. Moves, if the unit has not moved and the battle has a grid: one for
       every cell it can reach, along the cheapest path (`cheapest_paths`,
       with the tie-break of the spatial rules), by cost, then y, then x.
    2. Skills: for each skill of the unit, in the order it has them, if
       `skill_problem` finds none, one command for every valid aim, in the
       order of `aims_for`: with a grid `aim` is the cell, without one
       `target` is the unit; a skill with the `all` area has the cell of its
       user, or nothing without a grid. Skills come after the moves whether
       or not the unit has moved or acted: those that cannot be used are left
       out.
    3. Ends of turn: with a grid, one for each facing, the current one first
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
    commands: list[Command] = []
    if state.grid is not None and not turn.moved:
        commands += _move_commands(state, unit)
    for skill in unit.skills:
        if _use_problem(state, unit.id, skill) is None:
            commands += [
                SkillCommand(unit=unit.id, skill=skill, aim=cell, target=target)
                for cell, target in map(split_aim, aims_for(state, unit.id, skill))
            ]
    if state.grid is None:
        return [*commands, EndTurnCommand(unit=unit.id)]
    assert unit.facing is not None, "a unit on a grid has a facing"
    facings = [unit.facing] + [f for f in _FACINGS if f != unit.facing]
    return commands + [EndTurnCommand(unit=unit.id, facing=f) for f in facings]


def _move_commands(state: BattleState, unit: UnitState) -> list[Command]:
    """Lists the moves of a unit on a grid, one for each cell it can reach.

    Returns:
        Each along its cheapest path, by cost, then y, then x.
    """
    assert state.grid is not None, "only a battle with a grid has moves"
    assert unit.position is not None, "a unit on the field is on a cell"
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
    return [MoveCommand(unit=unit.id, path=list(r.path)) for _, r in ordered]


def command_effects(state: BattleState, command: Command) -> list[Effect]:
    """Turns a legal command into the effects that carry it out.

    Args:
        state: The battle.
        command: A command `validate` accepts.

    Returns:
        A move gives `Move`, which goes step by step; a skill gives `UseSkill`
        as a command (it pays the costs and spends the action); the end of a
        turn gives `CloseTurn` with the facing chosen.
    """
    match command:
        case MoveCommand():
            return [Move(command.unit, tuple(command.path))]
        case EndTurnCommand():
            return [CloseTurn(command.facing)]
        case SkillCommand():
            aim = command_aim(state, command)
            return [UseSkill(command.unit, command.skill, aim, command=True)]
