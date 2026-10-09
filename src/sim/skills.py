"""Skill definitions: immutable data describing where a skill is aimed and what it does.

A skill has a range (max_distance) for the aimed cell, an area around it and a
list of effects; each effect pairs what it does (an EffectDef, shared with
statuses and zones) with who receives it (UnitsInArea, SkillUser or
CellsInArea).

A definition holds no battle state and no concrete effects; commands turn it into
effects each time a unit uses it.
"""

from abc import ABC
from dataclasses import dataclass
from enum import Flag, StrEnum, auto
from typing import assert_never

from src.sim.elements import Element


def check_turns(turns: int | None) -> None:
    """Check a duration in turns, as given to a status or a zone.

    Args:
        turns: How many turns something lasts; None for no limit.

    Raises:
        ValueError: If turns is less than 1.
    """
    if turns is not None and turns < 1:
        raise ValueError(f"turns must be >= 1 or None, got {turns}")


class Relation(Flag):
    """How a unit relates to the unit using a skill; members combine with |.

    For example ALLY | SELF selects the user's whole team, and
    SELF | ALLY | ENEMY every unit.
    """

    SELF = auto()
    """The unit using the skill."""
    ALLY = auto()
    """Units of the same team, the user excluded."""
    ENEMY = auto()
    """Units of the other team."""


class AreaShape(StrEnum):
    """Shape of the cells a skill covers around the aimed cell."""

    POINT = "point"
    """Only the aimed cell."""
    BALL = "ball"
    """Every cell within a Manhattan distance of the aimed cell: a diamond."""
    CROSS = "cross"
    """The cells in the same row or column as the aimed cell, up to a distance."""


@dataclass(frozen=True, kw_only=True)
class Area:
    """The cells a skill covers around the aimed cell.

    Attributes:
        shape: The shape of the area.
        radius: How far the area reaches from the aimed cell; 0 for POINT,
            at least 1 for the other shapes.

    Raises:
        ValueError: If radius does not suit the shape.
    """

    shape: AreaShape = AreaShape.POINT
    radius: int = 0

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        match self.shape:
            case AreaShape.POINT:
                if self.radius != 0:
                    raise ValueError(f"a point area has radius 0, got {self.radius}")
            case AreaShape.BALL | AreaShape.CROSS:
                if self.radius < 1:
                    raise ValueError(
                        f"a {self.shape} area needs radius >= 1, got {self.radius}"
                    )
            case _:
                assert_never(self.shape)


POINT_AREA = Area()
"""The area of a skill that covers only the aimed cell."""


@dataclass(frozen=True, kw_only=True)
class EffectDef(ABC):
    """Base class for the description of one effect.

    A definition says only what the effect does, with its parameters, such as
    an amount. Who receives it is decided where it is used: by the SkillEffect
    that holds it in a skill, by the bearer for a status's periodic effects,
    by the unit on the cell for a zone's effects.
    """


@dataclass(frozen=True, kw_only=True)
class DamageDef(EffectDef):
    """Deal damage to the receiving unit.

    Attributes:
        power: Percentage of the user's effective ATTACK dealt as base damage:
            100 deals ATTACK, 250 deals two and a half times it.
        element: The kind of damage, which decides how it is reduced.

    Raises:
        ValueError: If power is negative.
    """

    power: int
    element: Element = Element.PHYSICAL

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.power < 0:
            raise ValueError(f"power must be >= 0, got {self.power}")


@dataclass(frozen=True, kw_only=True)
class MaxHpDamageDef(EffectDef):
    """Deal damage to the receiving unit as a share of its maximum HP.

    Attributes:
        max_hp_percent: Percentage of the target's max_hp dealt as base
            damage, rounded down.
        element: The kind of damage, which decides how it is reduced.

    Raises:
        ValueError: If max_hp_percent is not between 0 and 100.
    """

    max_hp_percent: int
    element: Element = Element.PHYSICAL

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.max_hp_percent < 0 or self.max_hp_percent > 100:
            raise ValueError(
                f"max_hp_percent must be between 0 and 100, got {self.max_hp_percent}"
            )


@dataclass(frozen=True, kw_only=True)
class HealDef(EffectDef):
    """Restore hit points to the receiving unit, as a share of its maximum HP.

    Attributes:
        max_hp_percent: Percentage of the target's max_hp restored, rounded
            down; the target never exceeds its max_hp.

    Raises:
        ValueError: If max_hp_percent is not between 0 and 100.
    """

    max_hp_percent: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 <= self.max_hp_percent <= 100:
            raise ValueError(
                f"max_hp_percent must be in [0, 100], got {self.max_hp_percent}"
            )


@dataclass(frozen=True, kw_only=True)
class LoseHpDef(EffectDef):
    """Remove hit points from the receiving unit, as a share of its maximum HP.

    It is not damage: no step of the damage formula applies, it does not
    count as a hit, and it can knock the target out. Sent to SkillUser it
    is the price in HP of a skill.

    Attributes:
        max_hp_percent: Percentage of the target's max_hp removed, rounded
            down.

    Raises:
        ValueError: If max_hp_percent is not between 0 and 100.
    """

    max_hp_percent: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not 0 <= self.max_hp_percent <= 100:
            raise ValueError(
                f"max_hp_percent must be in [0, 100], got {self.max_hp_percent}"
            )


@dataclass(frozen=True, kw_only=True)
class ApplyStatusDef(EffectDef):
    """Put a status on the receiving unit for some turns.

    If the target already has a status of the same kind, it is replaced and
    keeps the longer of the two durations.

    Attributes:
        status_id: ID of a status in the battle's status catalog.
        turns: How many starts of the bearer's turns the status lasts; None
            for no limit. With 1 it ends at the start of the bearer's next turn.

    Raises:
        ValueError: If turns is less than 1.
    """

    status_id: str
    turns: int | None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        check_turns(self.turns)


@dataclass(frozen=True, kw_only=True)
class RemoveStatusDef(EffectDef):
    """Remove a status from the receiving unit, if it has one of that kind.

    Attributes:
        status_id: ID of a status in the battle's status catalog.
    """

    status_id: str


@dataclass(frozen=True, kw_only=True)
class GainAPDef(EffectDef):
    """Give action points to the receiving unit.

    Attributes:
        amount: How many action points to give; the target never exceeds its
            max_ap.

    Raises:
        ValueError: If amount is negative.
    """

    amount: int

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.amount < 0:
            raise ValueError(f"amount must be at least 0, got {self.amount}")


@dataclass(frozen=True, kw_only=True)
class CellEffectDef(EffectDef):
    """Base class of the effects that act on a cell rather than on a unit.

    Only skills have them, always with CellsInArea as recipients.
    """


@dataclass(frozen=True, kw_only=True)
class CreateZoneDef(CellEffectDef):
    """Put a zone on the cell for some turns, replacing the one there, if any.

    A unit standing on the cell is affected as if it had entered it.

    Attributes:
        zone_id: ID of a zone in the battle's zone catalog.
        turns: How many turn starts, of any unit, the zone lasts; None for no
            limit. With 1 it ends at the start of the next turn.

    Raises:
        ValueError: If turns is less than 1.
    """

    zone_id: str
    turns: int | None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        check_turns(self.turns)


@dataclass(frozen=True, kw_only=True)
class UnitsInArea:
    """Recipients of a skill effect: the units in the area that match a filter.

    Attributes:
        side: Which units are selected, relative to the user; the user is
            selected by its own area only if side includes SELF.
        requires_alive: Whether knocked out units are left out.

    Raises:
        ValueError: If side is empty.
    """

    side: Relation
    requires_alive: bool = True

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.side:
            raise ValueError("side must include at least one relation")


@dataclass(frozen=True)
class SkillUser:
    """Recipient of a skill effect: the unit using the skill, once.

    It goes to the user wherever the skill is aimed, even outside the area,
    and does not make an aim valid; see SkillDef.
    """


@dataclass(frozen=True)
class CellsInArea:
    """Recipients of a skill effect: the cells of the area that are not obstacles.

    Whoever stands on them does not matter; only cell effects (see
    CellEffectDef) go to cells.
    """


Recipients = UnitsInArea | SkillUser | CellsInArea
"""Who receives one effect of a skill."""


@dataclass(frozen=True, kw_only=True)
class SkillEffect:
    """One effect of a skill and who receives it.

    Attributes:
        on: The recipients of the effect each time the skill is used.
        effect: What the effect does to each recipient.

    Raises:
        ValueError: If a cell effect does not go to CellsInArea, or another
            effect does.
    """

    on: Recipients
    effect: EffectDef

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        on_cells = isinstance(self.on, CellsInArea)
        if isinstance(self.effect, CellEffectDef) and not on_cells:
            raise ValueError("an effect on cells must go to the cells of the area")
        if on_cells and not isinstance(self.effect, CellEffectDef):
            raise ValueError("only effects on cells can go to the cells of the area")


@dataclass(frozen=True, kw_only=True)
class SkillDef:
    """Definition of a skill.

    A skill is aimed at a cell within max_distance of its user; the area
    around that cell holds the units and cells its effects can reach, and
    each effect says which of them it goes to. A cell is a valid aim only if
    at least one effect has a recipient there: a unit for UnitsInArea, a cell
    that is not an obstacle for CellsInArea. SkillUser effects go along but
    never make an aim valid. Using a skill spends the user's action for the
    turn.

    Attributes:
        id: Unique identifier, used to reference the skill from units.
        name: Display name.
        description: Free text for whoever reads or edits the skill; the
            rules ignore it.
        max_distance: Maximum Manhattan distance between the user and the
            aimed cell; 0 allows only the user's own cell.
        area: The cells covered around the aimed cell; by default only the
            aimed cell.
        effects: Effects applied in order on each use, each to all its
            recipients before the next one starts.
        cost_ap: Action points spent on each use; the user must have at least
            this many to use the skill.

    Raises:
        ValueError: If effects is empty or all go to SkillUser, so that no
            aim would be valid, or max_distance or cost_ap is negative.
    """

    id: str
    name: str
    description: str = ""
    max_distance: int
    area: Area = POINT_AREA
    effects: tuple[SkillEffect, ...]
    cost_ap: int = 0

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")
        if all(isinstance(effect.on, SkillUser) for effect in self.effects):
            raise ValueError(f"skill {self.id} has no effect on its area")
        if self.max_distance < 0:
            raise ValueError(f"max_distance must be >= 0, got {self.max_distance}")
        if self.cost_ap < 0:
            raise ValueError(f"skill {self.id} has negative cost_ap {self.cost_ap}")

    @property
    def effect_defs(self) -> tuple[EffectDef, ...]:
        """What the skill's effects do, in order, whoever receives them."""
        return tuple(effect.effect for effect in self.effects)
