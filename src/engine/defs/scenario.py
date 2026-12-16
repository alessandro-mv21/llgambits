"""Scenarios: everything a battle starts from.

A scenario says who fights and where, what ends the battle and what happens
along the way:

    {"format": 2, "id": "tower", "name": "Tower",
     "board": {"width": 5, "height": 3},
     "units": [{"id": "goblin_2", "unit": "goblin", "team": "opponent",
                "position": [3, 1], "stats": {"max_hp": 80}}],
     "objectives": [{"id": "hunt", "result": "victory",
                     "text": "Defeat the goblin",
                     "condition": {"unit_state": "ko", "of": "goblin_2"}}],
     "turn_limit": 300}

A scenario without a board is a battle without a grid, where nobody moves.
"""

from typing import Annotated, Literal

from pydantic import Field, ValidationInfo, field_validator

from src.engine.constants import DEFAULT_TURN_LIMIT
from src.engine.defs.base import RESERVED_WHO, Cell, Def, Facing, Id, Result, Team
from src.engine.defs.conditions import Condition
from src.engine.defs.content import ContentDef, ResourcePatch
from src.engine.defs.reactions import ReactionDef
from src.engine.defs.stats import StatsPatch


class BoardZone(Def):
    """Zone that is already on the board when the battle starts.

    Attributes:
        zone: Id of the zone.
        cell: Cell it lies on.
        turns: How many turns it lasts; null for a zone that stays. It has to
            be written.
    """

    zone: Id
    cell: Cell
    turns: Annotated[int, Field(ge=1)] | None


def _check_on_the_board(cell: Cell, info: ValidationInfo) -> None:
    """Rejects a cell that is not part of the board being validated.

    Nothing is checked if the size of the board is itself invalid.

    Args:
        cell: Cell to check.
        info: Validation of a field of the board, which holds its size.

    Raises:
        ValueError: If the cell is outside the board.
    """
    width, height = info.data.get("width"), info.data.get("height")
    if width is None or height is None:
        return
    x, y = cell
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError(f"cell ({x}, {y}) is outside the {width}x{height} board")


class BoardDef(Def):
    """Grid a battle is fought on.

    A cell is `(x, y)`, with x growing to the right from 0 to `width` - 1 and y
    growing downwards from 0 to `height` - 1.

    Attributes:
        width: Number of columns.
        height: Number of rows.
        obstacles: Cells nobody can enter.
        elevation: Elevation of every cell, one row for each y, so that the
            elevation of `(x, y)` is `elevation[y][x]`; None if every cell is
            at 0.
        zones: Zones present when the battle starts, at most one on each
            cell.
    """

    width: int = Field(ge=1)
    height: int = Field(ge=1)
    obstacles: list[Cell] = Field(default_factory=list)
    elevation: list[list[Annotated[int, Field(ge=0)]]] | None = None
    zones: list[BoardZone] = Field(default_factory=list)

    @field_validator("obstacles")
    @classmethod
    def _obstacles_on_the_board(
        cls, value: list[Cell], info: ValidationInfo
    ) -> list[Cell]:
        for cell in value:
            _check_on_the_board(cell, info)
        return value

    @field_validator("zones")
    @classmethod
    def _one_zone_for_each_cell_of_the_board(
        cls, value: list[BoardZone], info: ValidationInfo
    ) -> list[BoardZone]:
        taken: set[Cell] = set()
        for zone in value:
            _check_on_the_board(zone.cell, info)
            if zone.cell in taken:
                x, y = zone.cell
                raise ValueError(f"cell ({x}, {y}) already has a zone")
            taken.add(zone.cell)
        return value

    @field_validator("elevation")
    @classmethod
    def _one_elevation_for_each_cell(
        cls, value: list[list[int]] | None, info: ValidationInfo
    ) -> list[list[int]] | None:
        width, height = info.data.get("width"), info.data.get("height")
        if value is None or width is None or height is None:
            return value
        if len(value) != height:
            raise ValueError(
                f"elevation needs {height} rows, one for each y, got {len(value)}"
            )
        for y, row in enumerate(value):
            if len(row) != width:
                raise ValueError(
                    f"row {y} of elevation needs {width} values, one for each x, "
                    f"got {len(row)}"
                )
        return value


class ScenarioUnit(Def):
    """One unit of a scenario.

    It is either an instance of a unit model, where every field it gives
    replaces that of the model, or a unit written in full.

    Attributes:
        id: Name of this unit in the scenario. It cannot be one of the words
            that stand for a unit chosen by the context.
        unit: Id of the unit model; None for a unit written in full.
        name: Name shown to people; None for that of the model.
        team: Side it fights for.
        position: Cell it starts on; none in a battle without a grid, nor for
            a unit of the reserve.
        facing: Way it is turned at the start; None to face the nearest enemy.
        boss: Whether it is a boss.
        hp: Hit points it starts with; None to start unhurt.
        readiness: Readiness it starts with on the timeline.
        stats: Statistics that replace those of the model, one by one.
        skills: Ids of its skills; None for those of the model.
        passives: Ids of its passives; None for those of the model.
        resources: Resources it has, by id; what each gives replaces what the
            model gives, field by field.
    """

    id: Id
    unit: Id | None = None
    name: str | None = None
    team: Team
    position: Cell | None = None
    facing: Facing | None = None
    boss: bool = False
    hp: int | None = Field(default=None, ge=1)
    readiness: int = 0
    stats: StatsPatch | None = None
    skills: list[Id] | None = None
    passives: list[Id] | None = None
    resources: dict[Id, ResourcePatch] = Field(default_factory=dict)

    @field_validator("id")
    @classmethod
    def _not_a_reserved_word(cls, value: str) -> str:
        if value in RESERVED_WHO:
            raise ValueError(f'"{value}" is reserved: no unit can have it as its id')
        return value


_OBJECTIVE_RESULTS = (Result.VICTORY, Result.DEFEAT, Result.DRAW)
"""The results an objective can give: a battle is only interrupted by a cap."""


class ObjectiveDef(Def):
    """Condition that ends the battle when it holds.

    Results are seen from the side of the player.

    Attributes:
        id: Name by which the direction of the battle can turn it on or off.
        result: How the battle ends when the condition holds.
        text: What the player is told, such as "Ramza must not fall".
        condition: When the battle ends.
        active: Whether the objective counts from the start of the battle.
    """

    id: Id
    result: Literal[Result.VICTORY, Result.DEFEAT, Result.DRAW]
    text: str
    condition: Condition
    active: bool = True

    @field_validator("result", mode="before")
    @classmethod
    def _a_result_an_objective_can_give(cls, value: object) -> object:
        if value not in _OBJECTIVE_RESULTS:
            expected = [f'"{result}"' for result in _OBJECTIVE_RESULTS]
            raise ValueError(f"expected {', '.join(expected[:-1])} or {expected[-1]}")
        return value


class ScenarioDef(ContentDef):
    """Starting point of a battle.

    Attributes:
        board: Grid of the battle; None for a battle without one.
        units: Units that start on the field. Their order is the order of the
            units wherever the rules need one.
        reserve: Units that the direction of the battle can bring in later.
        variables: Numbers of the battle, by name, with their starting values.
        objectives: What ends the battle, each with a different id. With none,
            the default ones apply: the side that still has units on the field,
            or bosses if the scenario has any, wins.
        direction: Reactions of the battle itself, which no unit carries.
        turn_limit: Number of turns after which the battle ends in a draw.
    """

    board: BoardDef | None = None
    units: list[ScenarioUnit] = Field(min_length=1)
    reserve: list[ScenarioUnit] = Field(default_factory=list)
    variables: dict[Id, int] = Field(default_factory=dict)
    objectives: list[ObjectiveDef] = Field(default_factory=list)
    direction: list[ReactionDef] = Field(default_factory=list)
    turn_limit: int = Field(default=DEFAULT_TURN_LIMIT, ge=1)

    @field_validator("objectives")
    @classmethod
    def _distinct_ids(cls, value: list[ObjectiveDef]) -> list[ObjectiveDef]:
        seen: set[str] = set()
        for objective in value:
            if objective.id in seen:
                raise ValueError(f'duplicate objective "{objective.id}"')
            seen.add(objective.id)
        return value
