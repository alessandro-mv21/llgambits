"""Conditions and the quantities they compare.

A condition is a yes or no question about the state of a battle, asked from
someone's point of view; a quantity is a number read from that state. The same
conditions serve modifiers, reactions, effects, the direction of a battle and
its objectives.

A condition that is about a unit says which one in its `of` field: `bearer`
(whose point of view it is), `other` (the other unit involved), `cause` or
`subject` (of the event a reaction answers), or the id of a unit of the
scenario.

In a file, a condition is recognised by its characteristic key and a quantity
by the value of its `quantity` field:

    {"all": [
      {"has_status": "mark", "of": "other"},
      {"compare": {"quantity": "hp", "of": "bearer", "percent": true},
       "op": "<", "value": 10}
    ]}
"""

from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, Field, model_validator

from src.engine.defs.base import (
    Cell,
    Def,
    Direction,
    Id,
    Op,
    Relation,
    Team,
    UnitStatus,
    tagged,
)


class HpQ(Def):
    """Hit points of a unit.

    Attributes:
        quantity: Always `hp`.
        of: Unit whose hit points are read.
        percent: Reads them as a percentage of the unit's maximum.
    """

    quantity: Literal["hp"]
    of: Id
    percent: bool = False


class ResourceQ(Def):
    """Amount of a resource a unit has; 0 if it does not have the resource.

    Attributes:
        quantity: Always `resource`.
        resource: Id of the resource.
        of: Unit whose resource is read.
        percent: Reads it as a percentage of the unit's maximum.
    """

    quantity: Literal["resource"]
    resource: Id
    of: Id
    percent: bool = False


class ChargesQ(Def):
    """Charges left on a status of a unit; 0 if it does not have the status.

    Attributes:
        quantity: Always `charges`.
        status: Id of the status.
        of: Unit that has the status.
    """

    quantity: Literal["charges"]
    status: Id
    of: Id


class ChargingQ(Def):
    """Number of charged actions a unit has started and not yet resolved.

    Attributes:
        quantity: Always `charging`.
        of: Unit that started the actions.
    """

    quantity: Literal["charging"]
    of: Id


class VariableQ(Def):
    """Value of a variable of the battle.

    Attributes:
        quantity: Always `variable`.
        variable: Name of the variable.
    """

    quantity: Literal["variable"]
    variable: Id


class TurnsQ(Def):
    """Number of turns started, extra and skipped ones included.

    Attributes:
        quantity: Always `turns`.
        of: Unit whose turns are counted; None counts those of the whole
            battle.
    """

    quantity: Literal["turns"]
    of: Id | None = None


class CountQ(Def):
    """Number of units in a group.

    The group is chosen by exactly one of `team` and `sides`, then narrowed by
    the other fields.

    Attributes:
        quantity: Always `count`.
        team: Counts the units of this team.
        sides: Counts the units that are one of these to the bearer.
        state: Counts only the units in this state.
        cells: Counts only the units standing on one of these cells; None
            counts them wherever they are.
    """

    quantity: Literal["count"]
    team: Team | None = None
    sides: list[Relation] | None = None
    state: UnitStatus = UnitStatus.ON_FIELD
    cells: list[Cell] | None = None

    @model_validator(mode="after")
    def _one_way_of_choosing(self) -> Self:
        if (self.team is None) == (self.sides is None):
            raise ValueError("a count needs exactly one of team and sides")
        return self


class ElevationDiffQ(Def):
    """Elevation of the bearer's cell minus that of the other unit's.

    Attributes:
        quantity: Always `elevation_diff`.
    """

    quantity: Literal["elevation_diff"]


_QUANTITIES: tuple[tuple[str, type[Def]], ...] = (
    ("hp", HpQ),
    ("resource", ResourceQ),
    ("charges", ChargesQ),
    ("charging", ChargingQ),
    ("variable", VariableQ),
    ("turns", TurnsQ),
    ("count", CountQ),
    ("elevation_diff", ElevationDiffQ),
)


def _quantity_kind(value: object) -> str | None:
    """Reads which quantity a value is meant to be.

    Args:
        value: Data from a file or a quantity model.

    Returns:
        The content of its `quantity` field, or None if there is no string
        there.
    """
    if isinstance(value, dict):
        kind = value.get("quantity")
    else:
        kind = getattr(value, "quantity", None)
    return kind if isinstance(kind, str) else None


if TYPE_CHECKING:
    Quantity = (
        HpQ
        | ResourceQ
        | ChargesQ
        | ChargingQ
        | VariableQ
        | TurnsQ
        | CountQ
        | ElevationDiffQ
    )
else:
    Quantity = tagged(
        _quantity_kind,
        *_QUANTITIES,
        error=f"unknown quantity: expected one of {', '.join(name for name, _ in _QUANTITIES)}",
    )


class AllCond(Def):
    """Holds if all of its conditions hold, so an empty list always does.

    Attributes:
        all: Conditions to check.
    """

    all: list[Condition]


class AnyCond(Def):
    """Holds if at least one of its conditions holds, so never if empty.

    Attributes:
        any: Conditions to check.
    """

    any: list[Condition]


class NotCond(Def):
    """Holds if its condition does not.

    Attributes:
        not_: Condition to negate, written `not` in files.
    """

    not_: Condition = Field(alias="not")


class CompareCond(Def):
    """Compares a quantity with a number.

    Attributes:
        compare: Quantity on the left of the comparison.
        op: Comparison to make.
        value: Number on the right of the comparison.
    """

    compare: Quantity
    op: Op
    value: int


class HasStatusCond(Def):
    """Holds if a unit has a status.

    Attributes:
        has_status: Id of the status.
        of: Unit to look at.
    """

    has_status: Id
    of: Id


class UnitStateCond(Def):
    """Holds if a unit is in a state: on the field, KO, exited or in reserve.

    Attributes:
        unit_state: State asked about.
        of: Unit to look at.
    """

    unit_state: UnitStatus
    of: Id


class RelationCond(Def):
    """Holds if the other unit is one of the given things to the bearer.

    Attributes:
        relation: Accepted relations.
    """

    relation: list[Relation]


class HitFilter(Def):
    """What a hit has to be like. Every field that is given has to match.

    Attributes:
        skill: Skill the hit comes from.
        tag: Label the hit carries; `reaction` marks the hits made by a
            reaction.
        from_: Directions the hit may come from, written `from` in files.
        critical: Whether the hit is critical.
        element: Element of its damage.
    """

    skill: Id | None = None
    tag: Literal["reaction"] | None = None
    from_: list[Direction] | None = Field(default=None, alias="from")
    critical: bool | None = None
    element: Id | None = None


class HitCond(Def):
    """Holds if there is a hit and it matches the filter.

    Attributes:
        hit: What the hit has to be like.
    """

    hit: HitFilter


_CONDITIONS: tuple[tuple[str, type[Def]], ...] = (
    ("all", AllCond),
    ("any", AnyCond),
    ("not", NotCond),
    ("compare", CompareCond),
    ("has_status", HasStatusCond),
    ("unit_state", UnitStateCond),
    ("relation", RelationCond),
    ("hit", HitCond),
)


def _condition_kind(value: object) -> str | None:
    """Reads which condition a value is meant to be.

    Args:
        value: Data from a file or a condition model.

    Returns:
        The first characteristic key of a condition found among its keys or,
        for a model, among the file names of its fields. None if there is
        none.
    """
    if isinstance(value, dict):
        keys = set(value)
    elif isinstance(value, BaseModel):
        keys = {field.alias or name for name, field in type(value).model_fields.items()}
    else:
        return None
    return next((name for name, _ in _CONDITIONS if name in keys), None)


if TYPE_CHECKING:
    Condition = (
        AllCond
        | AnyCond
        | NotCond
        | CompareCond
        | HasStatusCond
        | UnitStateCond
        | RelationCond
        | HitCond
    )
else:
    Condition = tagged(
        _condition_kind,
        *_CONDITIONS,
        error=f"unknown condition: expected one of {', '.join(name for name, _ in _CONDITIONS)}",
    )

AllCond.model_rebuild()
AnyCond.model_rebuild()
NotCond.model_rebuild()
