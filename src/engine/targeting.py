"""Targeting: where a skill can be aimed, what it covers and whom it reaches.

Using a skill takes an *aim*, which is of three kinds:

- a cell, in a battle with a grid;
- a unit (its id), in a battle without one;
- nothing (`None`), for a skill whose area is `all` in a battle without a grid.

A skill with the `all` area is not aimed at all: with a grid its aim is the cell
of whoever uses it, so that the area (the whole grid) is ordered from the
nearest cell to that unit.

The *area* of an aim is the set of cells the skill covers around it, and the
*recipients* of each effect entry are picked among what stands on those cells.
Everything here reads the state and changes nothing; every list it returns has
a defined order, given in each function.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from src.engine.conditions import relation
from src.engine.defs.base import Cell, UnitStatus
from src.engine.defs.content import SkillDef
from src.engine.defs.effects import SkillEffectEntry
from src.engine.space import Grid, ball, by_distance, cross, distance
from src.engine.state import BattleState, UnitState

Aim = Cell | str | None
"""What a skill is aimed at: a cell, a unit id, or nothing."""


def on_the_board(unit: UnitState) -> bool:
    """Tells whether a unit is still in the battle: on the field or KO.

    A KO unit stays where it fell, so it can be aimed at (to revive it, or to
    rob it); one that has exited or is in the reserve cannot.

    Args:
        unit: The unit.

    Returns:
        True if the unit is on the field, with hit points or not, or is KO.
    """
    return unit.unit_state in (UnitStatus.ON_FIELD, UnitStatus.KO)


def split_aim(aim: Aim) -> tuple[Cell | None, str | None]:
    """Splits an aim into the two fields that commands, events and charges keep.

    Args:
        aim: What a skill is aimed at.

    Returns:
        The cell and the unit id: the aim in the one of its kind and None in the
        other; both None for an aim at nothing.
    """
    cell = aim if isinstance(aim, tuple) else None
    unit_id = aim if isinstance(aim, str) else None
    return cell, unit_id


@dataclass(frozen=True)
class Targets:
    """The recipients of one effect entry of a skill.

    Attributes:
        units: Ids of the units the effect acts on.
        cells: Cells the effect acts on.
    """

    units: tuple[str, ...] = ()
    cells: tuple[Cell, ...] = ()


def _grid(state: BattleState) -> Grid:
    """Gives the grid of a battle.

    Raises:
        ValueError: If the battle has no grid.
    """
    if state.grid is None:
        raise ValueError("a battle without a grid has no cells")
    return state.grid


def _origin(state: BattleState, user: str, at: Cell | None) -> Cell:
    """Gives the cell a unit is taken to stand on: `at`, else its own.

    Raises:
        ValueError: If `at` is None and the unit has no cell.
    """
    cell = at if at is not None else state.units[user].position
    if cell is None:
        raise ValueError(f"{user} has no cell")
    return cell


def in_reach(
    state: BattleState, user: str, skill: str, aim: Aim, *, at: Cell | None = None
) -> bool:
    """Tells whether a unit can aim a skill at something.

    With a grid the aim has to be a cell of the grid, an obstacle or the cell
    of the unit itself included, at most `max_distance` steps from the unit
    and, if the skill has a `vertical_range`, at most that much higher or
    lower than the unit's cell. A skill with the `all` area can only be aimed
    at the cell of its user. Without a grid, the aim has to be a unit on the
    field or KO, or `None` for a skill with the `all` area; reach and heights do
    not count. Who is aimed at has no say in whether the aim reaches anyone:
    that is `valid_aims`.

    Whether the aim covers any recipient is a different question, answered by
    `valid_aims`.

    Args:
        state: The battle.
        user: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: What the skill is aimed at.
        at: Cell to take the unit as standing on, to ask what could be aimed
            at from somewhere else; None for its own cell.

    Returns:
        True if the aim is in reach.

    Raises:
        ValueError: With a grid, if `at` is None and the unit has no cell.
    """
    definition = state.catalog.skills[skill]
    grid = state.grid
    if grid is None:
        if definition.area.shape == "all":
            return aim is None
        target = state.units.get(aim) if isinstance(aim, str) else None
        return target is not None and on_the_board(target)
    origin = _origin(state, user, at)
    if not isinstance(aim, tuple) or not grid.inside(aim):
        return False
    if definition.area.shape == "all":
        return aim == origin
    if distance(origin, aim) > definition.max_distance:
        return False
    limit = definition.vertical_range
    return limit is None or abs(grid.height_at(aim) - grid.height_at(origin)) <= limit


def candidate_aims(
    state: BattleState, user: str, skill: str, *, at: Cell | None = None
) -> list[Aim]:
    """Lists the aims a unit can aim a skill at, whatever they cover.

    Args:
        state: The battle.
        user: Id of the unit that uses the skill.
        skill: Id of the skill.
        at: Cell to take the unit as standing on; None for its own cell.

    Returns:
        The aims for which `in_reach` holds. With a grid they are cells, from
        the nearest to the unit, then by y, then by x, so that the unit's own
        cell comes first and obstacles are included; a skill with the `all`
        area has only the cell of its user. Without a grid they are the units
        in the order of the scenario, or `[None]` for the `all` area.

    Raises:
        ValueError: With a grid, if `at` is None and the unit has no cell.
    """
    definition = state.catalog.skills[skill]
    possible: list[Aim]
    if state.grid is None:
        possible = [None] if definition.area.shape == "all" else list(state.units)
    else:
        origin = _origin(state, user, at)
        possible = list(ball(state.grid, origin, definition.max_distance))
    return [aim for aim in possible if in_reach(state, user, skill, aim, at=at)]


def area_cells(state: BattleState, skill: str, aim: Cell) -> list[Cell]:
    """Lists the cells a skill covers when aimed at a cell.

    The shape of the area gives the cells: the aimed cell alone for `point`,
    the cells within `radius` steps of it (itself included) for `ball`, those
    on its row and column within `radius` steps (itself excluded) for `cross`,
    every cell of the grid for `all`. Obstacles are cells like any other. Then
    the `vertical` limit of the area, if any, drops the cells whose height
    differs from that of the aimed cell by more than the limit.

    Args:
        state: The battle, which has a grid.
        skill: Id of the skill.
        aim: Cell the skill is aimed at, on the grid.

    Returns:
        The cells from the nearest to the aim, then by y, then by x.

    Raises:
        ValueError: If the battle has no grid.
    """
    grid = _grid(state)
    area = state.catalog.skills[skill].area
    match area.shape:
        case "point":
            cells = [aim]
        case "ball":
            cells = ball(grid, aim, area.radius)
        case "cross":
            cells = cross(grid, aim, area.radius)
        case "all":
            whole = ((x, y) for y in range(grid.height) for x in range(grid.width))
            cells = by_distance(aim, whole)
    if area.vertical is None:
        return cells
    height = grid.height_at(aim)
    return [
        cell for cell in cells if abs(grid.height_at(cell) - height) <= area.vertical
    ]


def _cell_of(unit: UnitState, user: str, at: Cell | None) -> Cell | None:
    """Gives the cell a unit stands on, taking `user` to stand on `at` if given."""
    return at if unit.id == user and at is not None else unit.position


def _recipients(
    state: BattleState, user: str, entry: SkillEffectEntry, covered: list[UnitState]
) -> tuple[str, ...]:
    """Picks the units an entry acts on among those the area covers.

    A unit is a recipient if what it is to `user` is one of the entry's `sides`
    and it is alive (on the field with hit points left) or, for an entry that
    says `alive: false`, also KO: a KO unit stays on its cell.
    """
    return tuple(
        unit.id
        for unit in covered
        if (unit.fighting if entry.alive else on_the_board(unit))
        and relation(state, user, unit.id) in entry.sides
    )


def skill_targets(
    state: BattleState,
    user: str,
    skill: str,
    aim: Aim,
    *,
    at: Cell | None = None,
) -> list[Targets]:
    """Computes the recipients of every effect of a skill, as things stand now.

    With a grid the aim is a cell (the user's own for the `all` area), the
    covered units are those standing on the cells of `area_cells`, and the
    user counts as standing on `at` if given, whatever its real cell. Without
    one the aim is a unit, or `None`: a `point` area covers the aimed unit, the
    `all` area every unit in the order of the scenario.

    The recipients of an entry depend on its `to`:

    - `units`: the covered units that are on its `sides` relative to the user
      and, unless the entry says `alive: false`, alive; the order is that of
      the cells of the area, and of the scenario for units on the same cell;
    - `cells`: the cells of the area that are not obstacles;
    - `user`: the unit that uses the skill.

    Args:
        state: The battle.
        user: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: What the skill is aimed at, one of the `candidate_aims` or, for a
            charge resolving later, the aim chosen then.
        at: Cell to take the unit as standing on; None for its own cell.

    Returns:
        One `Targets` for each effect entry of the skill, in its order.

    Raises:
        ValueError: If `aim` is a cell and the battle has no grid.
    """
    definition = state.catalog.skills[skill]
    free_cells: tuple[Cell, ...] = ()
    if isinstance(aim, tuple):
        cells = area_cells(state, skill, aim)
        obstacles = _grid(state).obstacles
        free_cells = tuple(cell for cell in cells if cell not in obstacles)
        covered = [
            unit
            for cell in cells
            for unit in state.units.values()
            if _cell_of(unit, user, at) == cell
        ]
    elif definition.area.shape == "all":
        covered = list(state.units.values())
    else:
        covered = [] if aim is None else [state.units[aim]]
    targets = []
    for entry in definition.effects:
        if entry.to == "user":
            targets.append(Targets(units=(user,)))
        elif entry.to == "cells":
            targets.append(Targets(cells=free_cells))
        else:
            targets.append(Targets(units=_recipients(state, user, entry, covered)))
    return targets


def reaches_something(skill: SkillDef, targets: Sequence[Targets]) -> bool:
    """Tells whether an aim, with the recipients it gives, is worth using.

    An aim is worth using if some entry on units or cells has recipients. The
    entries on the user always have one, so they count only for a skill that
    has nothing else.

    Args:
        skill: The skill.
        targets: Its recipients, one `Targets` for each effect entry, as given
            by `skill_targets`.

    Returns:
        True if the skill has only entries on its user, or if any other entry
        has a recipient.
    """
    others = [
        found
        for entry, found in zip(skill.effects, targets, strict=True)
        if entry.to != "user"
    ]
    return not others or any(found.units or found.cells for found in others)


def recipients_of(targets: Sequence[Targets]) -> list[str]:
    """Lists the units a skill acts on, whatever the effect.

    Args:
        targets: The recipients of the entries of a skill.

    Returns:
        The ids of the units of every entry, each one once, in the order they
        first appear.
    """
    return list(dict.fromkeys(unit for found in targets for unit in found.units))


def valid_aims(
    state: BattleState, user: str, skill: str, *, at: Cell | None = None
) -> list[Aim]:
    """Lists the aims at which a skill reaches something.

    Args:
        state: The battle.
        user: Id of the unit that uses the skill.
        skill: Id of the skill.
        at: Cell to take the unit as standing on; None for its own cell.

    Returns:
        The `candidate_aims` for which `reaches_something` holds, in their
        order.

    Raises:
        ValueError: With a grid, if `at` is None and the unit has no cell.
    """
    definition = state.catalog.skills[skill]
    return [
        aim
        for aim in candidate_aims(state, user, skill, at=at)
        if reaches_something(definition, skill_targets(state, user, skill, aim, at=at))
    ]
