"""Effects of movement: counting the command, the move and its steps.

A move is a chain of effects, one per step, so that reactions can answer every
step before the next one is taken:

    Commanded -> Move -> Step 0 -> Step 1 -> ... -> Step n-1

Each `Step` is the child of the previous one and is applied after the
reactions to the events of that step. The unit is turned toward every step it
takes, and is seen turned and on its new cell by whatever reacts to the step.

Example: Ramza faces right on (0, 1) and moves along `[(0, 2), (1, 2)]`. The
first step turns him down (`unit_turned`, reason `step`, before `right`, after
`down`) and takes him to (0, 2) (`step`, from (0, 1), to (0, 2)). The second
step turns him right and takes him to (1, 2). A step in the direction he
already faces emits no `unit_turned`.

This module also holds the two questions about the board that moving needs:
which cells are occupied and what it costs to enter one.
"""

from dataclasses import dataclass

from src.engine.defs.base import Cell, UnitStatus
from src.engine.effects.base import Applied
from src.engine.events import Event, EventKind
from src.engine.space import step_facing
from src.engine.state import BattleState


def occupied(state: BattleState) -> set[Cell]:
    """Lists the cells that no unit can step on.

    A unit that is KO stays on its cell and keeps occupying it; a unit that has
    exited or is in the reserve does not.

    Args:
        state: The battle.

    Returns:
        The cells of the units on the field and of the units that are KO. The
        set has no order: ask it whether a cell is in it, never to list cells.
    """
    return {
        unit.position
        for unit in state.units.values()
        if unit.position is not None
        and unit.unit_state in (UnitStatus.ON_FIELD, UnitStatus.KO)
    }


def move_cost(state: BattleState, cell: Cell) -> int:
    """Gives the movement points it takes to step into a cell.

    Args:
        state: The battle.
        cell: A cell of the grid.

    Returns:
        The `move_cost` of the zone on the cell, 1 if there is none.
    """
    zone = state.zones.get(cell)
    return 1 if zone is None else state.catalog.zones[zone.zone].move_cost


@dataclass(frozen=True)
class Commanded:
    """A command of the unit in turn is being carried out."""

    def apply(self, state: BattleState) -> Applied:
        """Counts the command in the turn being played.

        Args:
            state: The battle, with a turn being played.

        Returns:
            Nothing: no events and no children.
        """
        assert state.turn is not None, "a command needs a turn being played"
        state.turn.commands += 1
        return Applied()


@dataclass(frozen=True)
class Move:
    """The unit in turn uses its move.

    Attributes:
        unit: Id of the unit that moves.
        path: Cells it steps on, in order, without the one it starts from.
    """

    unit: str
    path: tuple[Cell, ...]

    def apply(self, state: BattleState) -> Applied:
        """Marks the move as used and starts the first step.

        The move counts as used even if a step is later refused: the unit does
        not get it back.

        Args:
            state: The battle, with a turn being played.

        Returns:
            No events; as its child, the first step.
        """
        assert state.turn is not None, "a move needs a turn being played"
        state.turn.moved = True
        return Applied(children=(Step(self.unit, self.path, 0),))


@dataclass(frozen=True)
class Step:
    """A unit takes one step of its path.

    Attributes:
        unit: Id of the unit that moves.
        path: The whole path, without the cell the unit started from.
        index: Position of the step in the path: the unit steps onto
            `path[index]`.
    """

    unit: str
    path: tuple[Cell, ...]
    index: int

    def apply(self, state: BattleState) -> Applied:
        """Turns the unit toward the cell and moves it there.

        Nothing happens at all if the unit no longer fights (it was knocked
        out or left the field in the middle of the move): no step, no turn,
        and the movement ends. Otherwise, the cell is looked at as it is now,
        whatever it was when the move was chosen:

        1. If a unit stands on it (or lies KO on it), the step does not
           happen and the movement ends.
        2. Else the unit turns toward the step, and then steps.

        Args:
            state: The battle.

        Returns:
            Nothing if the unit does not fight. Else an `effect_skipped`
            event (effect `step`, recipient the unit, why `occupied`) for an
            occupied cell; else `unit_turned` (reason `step`, with the facing
            before and after; only if the facing changes) and `step` (`from`
            and `to`), with the next step of the path as the child, if there
            is one.
        """
        unit = state.units[self.unit]
        if not unit.fighting:
            return Applied()
        assert unit.position is not None, "a unit that fights is on a cell"
        cell = self.path[self.index]
        if cell in occupied(state):
            data = {"effect": "step", "recipient": unit.id, "why": "occupied"}
            return Applied(events=(Event(EventKind.EFFECT_SKIPPED, data=data),))
        events = []
        facing = step_facing(unit.position, cell)
        if facing != unit.facing:
            events.append(
                Event(
                    EventKind.UNIT_TURNED,
                    subject=unit.id,
                    data={"before": unit.facing, "after": facing, "reason": "step"},
                )
            )
            unit.facing = facing
        events.append(
            Event(
                EventKind.STEP,
                subject=unit.id,
                data={"from": unit.position, "to": cell},
            )
        )
        unit.position = cell
        last = self.index + 1 == len(self.path)
        children = () if last else (Step(self.unit, self.path, self.index + 1),)
        return Applied(events=tuple(events), children=children)
