"""The minimal controller: three rules that play a unit, and the automatic battle.

The controller is a stand-in that moves the units until gambits exist. It
decides one command at a time, always among the legal ones (`legal_commands`),
so it can never ask for something the rules refuse. It reads the state and
nothing else: it rolls no dice, keeps nothing between calls and iterates over
nothing but lists, so the same state always gives the same command.

An **enemy** is a unit of the other team that is on the field with hit points
left; a KO unit, one that has exited and one still in the reserve are not
enemies, in any of the three rules.

The three rules, tried in this order for the unit in turn:

1. **Act.** The first command of the list that uses a skill reaching at least
   one enemy. The list runs skill by skill in the order the unit has them,
   and aim by aim inside a skill, so a designer steers the controller with the
   order of the skills: the first one is the favourite. Free skills are never
   used (people use them, and later the gambits). A skill reaches an enemy if
   one of its recipients (`recipients_for`) is an enemy: a skill that reaches
   only allies, only its user or only fallen units is passed over, and an aim
   that covers an ally and an enemy together counts.
2. **Approach.** If the unit has not acted, goes to the cell that is nearest
   to the nearest enemy, but only if that cell is strictly nearer to it than
   the unit is now. The nearest enemy is the one nearest to where the unit
   stands, the first in the order of the scenario among equals; among the
   cells the unit can move to, the first in the list (by cost, then y, then x)
   among those equally near. A unit that has moved has no move in its list, so
   it does not move twice; one that has acted stays where it is, so an archer
   who has fired from where it stood does not walk up to the enemy afterwards.
   Without a grid there are no moves.
3. **Finish.** Ends the turn: on a grid facing the nearest enemy
   (`facing_toward_nearest`, down if none is left), without one with no facing.

After a move the controller is asked again, so rule 1 is tried again from the
new cell.

Example, on the 4 x 3 grid of the rules of commands. Ramza stands on (0, 1)
with `movement_range` 2 and the skill Attack (reach 1); a Goblin stands on
(3, 1), 3 away from him.

- Ramza: Attack reaches no one; the cells he can move to include (1, 1) and
  (2, 1), 2 and 1 away from the Goblin; he goes to (2, 1) because 1 < 3.
  Asked again: Attack on (3, 1) reaches the Goblin, so he attacks. Asked a
  third time he has acted: he ends his turn facing right, toward the Goblin.
- The Goblin, 1 away from Ramza at (2, 1), has no skill, and no cell it can
  go to is nearer than 1 (the only nearer one would be Ramza's own): it ends
  its turn facing left. A unit 2 away from its nearest enemy whose best cell is
  also 2 away stays put as well, because rule 2 asks for strictly nearer.

`play_out` asks the controller for the command of every unit in turn, from
whichever side, until the battle is over. Its first duty is to end: the engine
stops a battle at `turn_limit` turns and at `COMMAND_CAP` commands in a turn, so
a battle takes at most `turn_limit * (COMMAND_CAP + 1)` commands (the last one of
a turn that reached the cap is the one that ends the battle), and `play_out`
gives up with an error after that many, whatever the controller does. A command
the rules refuse is not counted by the engine, so the cap cannot stop a
controller that sends only those: `play_out` lets the `IllegalCommand` out
instead of asking again.
"""

from collections.abc import Callable
from typing import Protocol

from src.engine.commands import command_aim, legal_commands, recipients_for
from src.engine.conditions import relation
from src.engine.constants import COMMAND_CAP
from src.engine.defs.base import Cell, Relation
from src.engine.defs.commands import Command, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.space import distance, facing_toward_nearest
from src.engine.state import BattleState, Outcome, UnitState


class Runner(Protocol):
    """Whatever carries commands out on a battle: a `Battle`, a recorder.

    Attributes:
        state: The battle being fought; read after each command.
    """

    @property
    def state(self) -> BattleState:
        """The state of the battle."""
        ...

    def execute(self, command: Command) -> None:
        """Carries out a command of the unit in turn.

        Args:
            command: The command, which the runner passes to the battle.

        Raises:
            IllegalCommand: If the rules refuse it.
        """
        ...


def _skill_reaching_an_enemy(
    state: BattleState, unit: UnitState, commands: list[Command]
) -> Command | None:
    """Rule 1: finds the first command that uses a skill, not free, on an enemy."""
    for command in commands:
        if not isinstance(command, SkillCommand):
            continue
        if state.catalog.skills[command.skill].free:
            continue
        recipients = recipients_for(
            state, unit.id, command.skill, command_aim(state, command)
        )
        if any(
            relation(state, unit.id, r) is Relation.ENEMY and state.units[r].fighting
            for r in recipients
        ):
            return command
    return None


def _enemy_cells(state: BattleState, unit: UnitState) -> list[Cell]:
    """Lists the cells of the enemies of a unit, in the order of the scenario.

    Returns:
        The cells of the units of the other team that are on the field with
        hit points left; empty without a grid.
    """
    return [
        other.position
        for other in state.fighting_units()
        if other.position is not None
        and relation(state, unit.id, other.id) is Relation.ENEMY
    ]


def _approach(
    state: BattleState, unit: UnitState, commands: list[Command]
) -> Command | None:
    """Rule 2: finds the move to the cell nearest to the nearest enemy.

    Returns:
        The move, or None if the unit has acted, has no move or no enemy, or
        no cell is strictly nearer to the nearest enemy than the unit is.
    """
    assert state.turn is not None, "a command is due, so a turn is being played"
    foes = _enemy_cells(state, unit)
    moves = [c for c in commands if isinstance(c, MoveCommand)]
    if state.turn.acted or not moves or not foes:
        return None
    here = unit.position
    assert here is not None, "a unit that can move is on a cell"
    nearest = min(foes, key=lambda foe: distance(here, foe))
    best = min(moves, key=lambda move: distance(move.path[-1], nearest))
    closer = distance(best.path[-1], nearest) < distance(here, nearest)
    return best if closer else None


def _finish(state: BattleState, unit: UnitState, commands: list[Command]) -> Command:
    """Rule 3: finds the end of the turn facing the nearest enemy, if on a grid."""
    if state.grid is None:
        wanted = None
    else:
        assert unit.position is not None, "a unit on a grid has a cell"
        wanted = facing_toward_nearest(
            unit.position, _enemy_cells(state, unit), unit.facing
        )
    return next(
        c for c in commands if isinstance(c, EndTurnCommand) and c.facing == wanted
    )


def choose(state: BattleState) -> Command:
    """Picks the command of the unit in turn by the three rules.

    Args:
        state: The battle, in which a command is due.

    Returns:
        A legal command of the unit in turn: the first skill of the list that
        reaches an enemy, else the move nearer to the nearest enemy, else the
        end of the turn, as the module docstring says.

    Raises:
        ValueError: If no command is due: the battle has not started, is over,
            or the unit in turn is not on the field.
    """
    commands = legal_commands(state)
    if not commands:
        raise ValueError("no unit has a command to give: the battle is not going on")
    assert state.turn is not None, "legal commands exist only during a turn"
    unit = state.units[state.turn.unit]
    return (
        _skill_reaching_an_enemy(state, unit, commands)
        or _approach(state, unit, commands)
        or _finish(state, unit, commands)
    )


CONTROLLERS: dict[str, Callable[[BattleState], Command]] = {"basic": choose}
"""The controllers that can be picked by name, with the name each goes by."""


def controller_named(name: str) -> Callable[[BattleState], Command]:
    """Gives the controller that goes by a name.

    Args:
        name: A key of `CONTROLLERS`.

    Returns:
        The controller: a function that decides the next command from the state.

    Raises:
        KeyError: If no controller goes by that name; the message is
            `unknown controller: <name>`.
    """
    try:
        return CONTROLLERS[name]
    except KeyError:
        raise KeyError(f"unknown controller: {name}") from None


def play_out(
    runner: Runner, controller: Callable[[BattleState], Command] = choose
) -> Outcome:
    """Plays a battle that has started until it is over.

    Every unit, whatever its team, gets its commands from `controller`, one at
    a time, each carried out by the runner before the next is asked for. A
    battle that is already over is not played.

    Args:
        runner: Carries out the commands; its battle has started.
        controller: Decides the command for the unit in turn from the state;
            the minimal controller by default.

    Returns:
        The outcome of the battle.

    Raises:
        IllegalCommand: If the controller gives a command the rules refuse.
        RuntimeError: If the battle is not over after as many commands as a
            battle can take (`turn_limit` turns of `COMMAND_CAP` commands and
            the one that ends the turn at the cap), which no battle of this
            engine does.
    """
    limit = runner.state.scenario.turn_limit * (COMMAND_CAP + 1)
    for _ in range(limit):
        if runner.state.outcome is not None:
            break
        runner.execute(controller(runner.state))
    outcome = runner.state.outcome
    if outcome is None:
        raise RuntimeError(f"the battle did not end after {limit} commands")
    return outcome
