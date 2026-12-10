"""Building blocks shared by all definitions."""

from collections.abc import Callable
from enum import StrEnum
from functools import reduce
from operator import or_
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Discriminator, StringConstraints, Tag


class Def(BaseModel):
    """Base class of every definition.

    A definition rejects the fields it does not know, cannot be reassigned
    once built, and accepts its fields both by the name used in files and by
    their Python name, where the two differ (`not` and `not_`).

    Nothing changes a definition during a battle, so a deep copy of the state
    of a battle shares its definitions instead of duplicating them: copying a
    definition returns the definition itself. For the same reason
    `model_copy` must not be called with both `deep=True` and `update`, which
    would write the update into the original.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    def __deepcopy__(self, memo: dict[int, Any] | None = None) -> Self:
        """Returns the definition itself, which is safe to share.

        Args:
            memo: Objects already copied, unused.

        Returns:
            This same object.
        """
        return self


ID_PATTERN = r"^[a-z0-9_]+$"
"""Pattern of every identifier: lowercase letters, digits and underscores."""

Id = Annotated[str, StringConstraints(pattern=ID_PATTERN)]
"""Identifier of a content, a unit, a variable or anything else with a name."""

Cell = tuple[int, int]
"""Coordinates `(x, y)` of a cell of the grid."""

RESERVED_WHO = frozenset({"bearer", "other", "cause", "subject"})
"""Words that stand for a unit chosen by the context.

Wherever a definition names a unit it can use one of these or the id of a unit
of the scenario, so no unit of a scenario can have one of them as its id.
"""


class Facing(StrEnum):
    """Way a unit is turned on the grid."""

    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class Relation(StrEnum):
    """What a unit is to another one."""

    SELF = "self"
    ALLY = "ally"
    ENEMY = "enemy"


class Team(StrEnum):
    """Side a unit fights for."""

    PLAYER = "player"
    OPPONENT = "opponent"


class UnitStatus(StrEnum):
    """Whether a unit takes part in the battle, and if not why."""

    ON_FIELD = "on_field"
    KO = "ko"
    EXITED = "exited"
    RESERVE = "reserve"


class Direction(StrEnum):
    """Where a hit comes from, relative to the way its target is facing."""

    FRONT = "front"
    SIDE = "side"
    BACK = "back"


class Result(StrEnum):
    """How a battle ends, from the point of view of the player."""

    VICTORY = "victory"
    DEFEAT = "defeat"
    DRAW = "draw"
    INTERRUPTED = "interrupted"


class Op(StrEnum):
    """Comparison between a quantity and a number."""

    LT = "<"
    LE = "<="
    EQ = "="
    GE = ">="
    GT = ">"


def tagged(
    pick: Callable[[object], str | None],
    *members: tuple[str, type],
    error: str,
) -> Any:
    """Builds a union of definitions where one function chooses the member.

    Only the chosen member is validated, so the errors are about what the
    author of the file meant to write rather than about every alternative.
    Inside the location of an error, pydantic names the chosen member with a
    tag: tags start with `@`, which no field name does, so that whoever
    reports the error can leave them out of the path.

    Type checkers cannot follow a type built by a function call: declare the
    plain union of the members for them, under `TYPE_CHECKING`.

    Args:
        pick: Returns the name of the member a value belongs to, or None if it
            belongs to none. It receives both raw data being validated and
            instances of the members being serialized.
        *members: Name and type of each member of the union.
        error: Message of the error for a value whose name is None or is not
            among the members.

    Returns:
        The annotated union, usable as the type of a field or of a
        `TypeAdapter`.
    """

    def tag_of(value: object) -> str | None:
        name = pick(value)
        return None if name is None else f"@{name}"

    choices = [Annotated[member, Tag(f"@{name}")] for name, member in members]
    return Annotated[
        reduce(or_, choices),
        Discriminator(
            tag_of, custom_error_type="unknown_kind", custom_error_message=error
        ),
    ]
