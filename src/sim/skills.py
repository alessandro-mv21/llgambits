"""Skill definitions: immutable data describing where a skill is aimed and what it does.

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


class TargetSide(Flag):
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


class TargetingShape(StrEnum):
    """Shape of the cells a skill affects around the aimed cell."""

    POINT = "point"
    """Only the aimed cell."""
    BALL = "ball"
    """Every cell within a Manhattan distance of the aimed cell: a diamond."""
    CROSS = "cross"
    """The cells in the same row or column as the aimed cell, up to a distance."""


@dataclass(frozen=True, kw_only=True)
class TargetingArea:
    """The cells a skill affects around the aimed cell.

    Attributes:
        shape: The shape of the area.
        radius: How far the area reaches from the aimed cell; 0 for POINT,
            at least 1 for the other shapes.

    Raises:
        ValueError: If radius does not suit the shape.
    """

    shape: TargetingShape = TargetingShape.POINT
    radius: int = 0

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        match self.shape:
            case TargetingShape.POINT:
                if self.radius != 0:
                    raise ValueError(f"a point area has radius 0, got {self.radius}")
            case TargetingShape.BALL | TargetingShape.CROSS:
                if self.radius < 1:
                    raise ValueError(
                        f"a {self.shape} area needs radius >= 1, got {self.radius}"
                    )
            case _:
                assert_never(self.shape)


POINT_AREA = TargetingArea()
"""The area of a skill that affects only the aimed cell."""


@dataclass(frozen=True, kw_only=True)
class TargetingRule:
    """Rule deciding which cells a skill can be aimed at and whom it affects.

    A skill is always aimed at a cell within max_distance of its user; the
    units in the area around that cell that match side are the ones the skill
    affects. A cell is a valid aim only if the skill affects someone there.

    Attributes:
        side: Which units are affected, relative to the user; the user is
            affected by its own area only if side includes SELF.
        max_distance: Maximum Manhattan distance between the user and the
            aimed cell; 0 allows only the user's own cell.
        requires_alive: Whether knocked out units are left out.
        targeting_area: The cells affected around the aimed cell; by default
            only the aimed cell.

    Raises:
        ValueError: If side is empty or max_distance is negative.
    """

    side: TargetSide
    max_distance: int
    requires_alive: bool = True
    targeting_area: TargetingArea = POINT_AREA

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.side:
            raise ValueError("side must include at least one relation")
        if self.max_distance < 0:
            raise ValueError(f"max_distance must be >= 0, got {self.max_distance}")


class EffectRecipient(StrEnum):
    """Which units an effect of a skill goes to."""

    TARGETS = "targets"
    """The units the skill's targeting selects: its recipients."""
    SELF = "self"
    """The unit using the skill, once, wherever the skill is aimed."""


@dataclass(frozen=True, kw_only=True)
class EffectDef(ABC):
    """Base class for the description of one effect of a skill.

    A definition holds only parameters, such as an amount; the units involved are
    known only when the skill is used, and the engine then builds the
    matching effects.

    Attributes:
        recipient: Which units the effect goes to when a skill uses it. Only
            skills read it: a status's periodic effects always go to the
            bearer, a zone's to the unit on the cell, and their files accept
            only the default.
    """

    recipient: EffectRecipient = EffectRecipient.TARGETS


@dataclass(frozen=True, kw_only=True)
class DamageDef(EffectDef):
    """Deal damage to the chosen target.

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
    """Deal damage to the chosen target as a share of its maximum HP.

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
    """Restore hit points to the chosen target, as a share of its maximum HP.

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
    """Remove hit points from the chosen target, as a share of its maximum HP.

    It is not damage: no step of the damage formula applies, it does not
    count as a hit, and it can knock the target out. With recipient SELF it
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
    """Put a status on the chosen target for some turns.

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
    """Remove a status from the chosen target, if it has one of that kind.

    Attributes:
        status_id: ID of a status in the battle's status catalog.
    """

    status_id: str


@dataclass(frozen=True, kw_only=True)
class GainAPDef(EffectDef):
    """Give action points to the chosen target.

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
    """Base class of the effects that act on cells rather than on units.

    A skill applies them to every cell of its area that is not an obstacle,
    whoever stands there; the other effects go to the units of their
    recipient.

    Raises:
        ValueError: If recipient is not TARGETS.
    """

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if self.recipient != EffectRecipient.TARGETS:
            raise ValueError("an effect on cells always acts on the skill's area")


@dataclass(frozen=True, kw_only=True)
class CreateZoneDef(CellEffectDef):
    """Put a zone on the cell for some turns, replacing the one there, if any.

    A unit standing on the cell is affected as if it had entered it.

    Attributes:
        zone_id: ID of a zone in the battle's zone catalog.
        turns: How many turn starts, of any unit, the zone lasts; None for no
            limit. With 1 it ends at the start of the next turn.

    Raises:
        ValueError: If recipient is not TARGETS or turns is less than 1.
    """

    zone_id: str
    turns: int | None

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        super().__post_init__()
        check_turns(self.turns)


@dataclass(frozen=True, kw_only=True)
class SkillDef:
    """Definition of a skill.

    Using a skill spends the user's action for the turn.

    Attributes:
        id: Unique identifier, used to reference the skill from units.
        name: Display name.
        description: Free text for whoever reads or edits the skill; the
            rules ignore it.
        targeting: Rule selecting the cells the skill can be aimed at and the
            units it affects.
        effects: Effects applied in order on each use. An effect whose
            recipient is SELF goes to the user once; it does not make an aim
            valid, which still needs recipients or cells.
        cost_ap: Action points spent on each use; the user must have at least
            this many to use the skill.

    Raises:
        ValueError: If effects is empty or cost_ap is negative.
    """

    id: str
    name: str
    description: str = ""
    targeting: TargetingRule
    effects: tuple[EffectDef, ...]
    cost_ap: int = 0

    def __post_init__(self) -> None:
        """Validate the fields, as listed under Raises."""
        if not self.effects:
            raise ValueError(f"skill {self.id} has no effects")
        if self.cost_ap < 0:
            raise ValueError(f"skill {self.id} has negative cost_ap {self.cost_ap}")

    @property
    def has_cell_effects(self) -> bool:
        """Whether any of the skill's effects acts on cells; see CellEffectDef."""
        return any(isinstance(effect, CellEffectDef) for effect in self.effects)
