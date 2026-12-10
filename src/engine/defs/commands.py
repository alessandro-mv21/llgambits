"""Commands: what a unit can be told to do on its turn.

A unit moves, uses a skill or ends its turn. Whoever decides for it, a person
or a program, writes the same commands, and a replay stores them:

    {"type": "move", "unit": "ramza", "path": [[1, 1], [2, 1]]}
    {"type": "skill", "unit": "ramza", "skill": "attack", "aim": [3, 1]}
    {"type": "skill", "unit": "frisk", "skill": "spare", "target": "froggit"}
    {"type": "end_turn", "unit": "ramza", "facing": "right"}

A command only says what is wanted: whether the rules allow it depends on the
state of the battle. `COMMAND` reads a command of any type from data.
"""

from typing import TYPE_CHECKING, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from src.engine.defs.base import Cell, Def, Facing, Id, tagged


class MoveCommand(Def):
    """Moves a unit along a path.

    Attributes:
        type: Always `move`.
        unit: Id of the unit that moves.
        path: Cells it steps on, in order, without the one it starts from.
    """

    type: Literal["move"] = "move"
    unit: Id
    path: list[Cell] = Field(min_length=1)


class SkillCommand(Def):
    """Makes a unit use a skill.

    The skill is aimed at a cell on a grid and at a unit without one, so at
    most one of `aim` and `target` is given. A skill that covers the whole
    battle needs neither.

    Attributes:
        type: Always `skill`.
        unit: Id of the unit that uses the skill.
        skill: Id of the skill.
        aim: Cell it is aimed at.
        target: Id of the unit it is aimed at.
    """

    type: Literal["skill"] = "skill"
    unit: Id
    skill: Id
    aim: Cell | None = None
    target: Id | None = None

    @model_validator(mode="after")
    def _one_kind_of_aim(self) -> Self:
        if self.aim is not None and self.target is not None:
            raise ValueError("a skill takes aim (a cell) or target (a unit), not both")
        return self


class EndTurnCommand(Def):
    """Ends the turn of a unit.

    Attributes:
        type: Always `end_turn`.
        unit: Id of the unit whose turn ends.
        facing: Way the unit turns to before ending; None to stay as it is.
    """

    type: Literal["end_turn"] = "end_turn"
    unit: Id
    facing: Facing | None = None


_COMMANDS: tuple[tuple[str, type[Def]], ...] = (
    ("move", MoveCommand),
    ("skill", SkillCommand),
    ("end_turn", EndTurnCommand),
)


def _command_kind(value: object) -> str | None:
    """Reads which command a value is meant to be.

    Args:
        value: Data to validate or a command model.

    Returns:
        The content of its `type` field, or None if there is no string there.
    """
    if isinstance(value, dict):
        kind = value.get("type")
    else:
        kind = getattr(value, "type", None)
    return kind if isinstance(kind, str) else None


if TYPE_CHECKING:
    Command = MoveCommand | SkillCommand | EndTurnCommand
else:
    Command = tagged(
        _command_kind,
        *_COMMANDS,
        error=f"unknown command: expected a type among {', '.join(name for name, _ in _COMMANDS)}",
    )

COMMAND: TypeAdapter[Command] = TypeAdapter(Command)
"""Validates and serializes a command of any type.

Data to validate needs its `type`: only a command built in code can leave it
out.
"""
