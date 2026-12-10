"""Contents: the things a designer writes once and scenarios put to use.

Each content is a file of its own, which starts with the version of the format,
the id other contents name it by (also the name of the file) and a name for
people:

    {"format": 2, "id": "goblin", "name": "Goblin",
     "stats": {"max_hp": 60, "attack": 12, "defence": 3, "speed": 90,
               "movement_range": 4},
     "skills": ["attack"]}

The kinds of content are elements, resources, statuses, passives, skills,
zones and unit models. The remaining one, the scenario, has its own module.
"""

from typing import Literal

from pydantic import Field, ValidationInfo, field_validator

from src.engine.defs.base import Def, Id
from src.engine.defs.effects import SkillEffectEntry
from src.engine.defs.reactions import ModifierDef, ReactionDef
from src.engine.defs.stats import Stats


class ContentDef(Def):
    """What every content file starts with.

    None of these fields has a default, so a file always says which version of
    the format it is written in.

    Attributes:
        format: Version of the file format.
        id: Identifier by which other contents name this one.
        name: Name shown to people.
    """

    format: Literal[2]
    id: Id
    name: str


class ElementDef(ContentDef):
    """Kind of damage that units can resist or be weak to, such as fire.

    Every element gives each unit a resistance to it, 0 unless its statistics
    say otherwise. `physical` damage is the one reduced by defence instead: it
    is part of the rules, so no element can take that id.
    """

    @field_validator("id")
    @classmethod
    def _not_physical(cls, value: str) -> str:
        if value == "physical":
            raise ValueError(
                '"physical" is reserved for the damage that defence reduces'
            )
        return value


class ResourceDef(ContentDef):
    """Counter of a unit that skills spend and effects change, such as AP.

    The amounts are defaults: a unit model or a scenario can change them for
    one of its units.

    Attributes:
        description: What the resource is, for people.
        max: Most of it a unit can have.
        start: How much a unit has when the battle starts, at most `max`.
        per_turn: How much a unit gets back at the start of each of its turns.
        all_units: Whether every unit of every scenario has the resource
            without listing it.
    """

    description: str = ""
    max: int = Field(ge=0)
    start: int = Field(ge=0)
    per_turn: int = Field(ge=0)
    all_units: bool = False

    @field_validator("start")
    @classmethod
    def _not_above_max(cls, value: int, info: ValidationInfo) -> int:
        maximum = info.data.get("max")
        if maximum is not None and value > maximum:
            raise ValueError(f"start must be at most max ({maximum}), got {value}")
        return value


class ResourcePatch(Def):
    """Amounts of a resource for one unit, each one optional.

    A unit that lists a resource has it, even with an empty patch. A field
    left out, or null, keeps the value that the unit would have without this
    patch.

    Attributes:
        max: Most of it the unit can have.
        start: How much it has when the battle starts.
        per_turn: How much it gets back at the start of each of its turns.
    """

    max: int | None = Field(default=None, ge=0)
    start: int | None = Field(default=None, ge=0)
    per_turn: int | None = Field(default=None, ge=0)


class StatusDef(ContentDef):
    """Temporary condition of a unit, such as poison or a shield.

    A unit has at most one status of each kind. How long it lasts is not part
    of the definition: the effect that applies it says so.

    Attributes:
        description: What the status does, for people.
        modifiers: Changes to the statistics of whoever has it.
        reactions: What it does when something happens.
        charges: Most charges it can pile up; None for a status without
            charges.
        group: Name of a set of statuses that exclude each other: receiving one
            takes away the others of the same group.
        skips_turn: Whether whoever has it loses its turns.
    """

    description: str = ""
    modifiers: list[ModifierDef] = Field(default_factory=list)
    reactions: list[ReactionDef] = Field(default_factory=list)
    charges: int | None = Field(default=None, ge=1)
    group: Id | None = None
    skips_turn: bool = False


class PassiveDef(ContentDef):
    """Permanent trait of a unit: it does not expire and cannot be removed.

    Attributes:
        description: What the passive does, for people.
        modifiers: Changes to the statistics of whoever has it.
        reactions: What it does when something happens.
    """

    description: str = ""
    modifiers: list[ModifierDef] = Field(default_factory=list)
    reactions: list[ReactionDef] = Field(default_factory=list)


class Cost(Def):
    """Amount of a resource that using a skill spends.

    Attributes:
        resource: Id of the resource.
        amount: How much of it is spent.
    """

    resource: Id
    amount: int = Field(ge=1)


class AreaDef(Def):
    """Cells a skill covers around the point it is aimed at.

    Attributes:
        shape: `point` is the aimed cell alone; `ball` is every cell within
            `radius` steps of it, itself included; `cross` is the four straight
            lines of `radius` cells that leave it, itself excluded; `all` is
            the whole battle, whatever is aimed at.
        radius: How far a ball or a cross reaches, at least 1. It is 0 for
            the other shapes.
        vertical: Largest difference in elevation from the aimed cell that a
            cell of the area can have; None for any.
    """

    shape: Literal["point", "ball", "cross", "all"] = "point"
    radius: int = Field(default=0, validate_default=True)
    vertical: int | None = Field(default=None, ge=0)

    @field_validator("radius")
    @classmethod
    def _fits_the_shape(cls, value: int, info: ValidationInfo) -> int:
        shape = info.data.get("shape")
        if shape in ("ball", "cross") and value < 1:
            raise ValueError(f"a {shape} area needs radius >= 1")
        if shape in ("point", "all") and value != 0:
            raise ValueError(f'radius must be 0 for shape "{shape}", got {value}')
        return value


class SkillDef(ContentDef):
    """Action a unit can take on its turn, such as an attack or a spell.

    Attributes:
        description: What the skill does, for people.
        costs: Resources it spends; the unit needs all of them to use it.
        free: Whether using it leaves the unit its action for the turn. A free
            skill has at least one cost.
        max_distance: Farthest cell it can be aimed at, in steps from its user.
        vertical_range: Largest difference in elevation between the user and
            the aimed cell; None for any.
        area: Cells it covers around the aimed one.
        effects: What it does, in order.
        charge_speed: Speed at which the skill charges before it resolves; None
            for a skill that resolves as soon as it is used.
    """

    description: str = ""
    costs: list[Cost] = Field(default_factory=list)
    free: bool = False
    max_distance: int = Field(ge=0)
    vertical_range: int | None = Field(default=None, ge=0)
    area: AreaDef = Field(default_factory=AreaDef)
    effects: list[SkillEffectEntry] = Field(min_length=1)
    charge_speed: int | None = Field(default=None, ge=1)

    @field_validator("free")
    @classmethod
    def _free_skills_have_a_cost(cls, value: bool, info: ValidationInfo) -> bool:
        if value and info.data.get("costs") == []:
            raise ValueError("a free skill needs at least one cost")
        return value


class ZoneDef(ContentDef):
    """Something that lies on a cell, such as fire or mud.

    Attributes:
        move_cost: Movement points it takes to step into the cell.
        reactions: What it does when something happens.
    """

    move_cost: int = Field(default=1, ge=1)
    reactions: list[ReactionDef] = Field(default_factory=list)


class UnitDef(ContentDef):
    """Unit model: a kind of unit that scenarios can place any number of times.

    A scenario can replace any of these for one of its units.

    Attributes:
        stats: Base statistics.
        skills: Ids of its skills, the preferred ones first.
        passives: Ids of its passives.
        resources: Resources it has, by id, besides those that every unit has.
    """

    stats: Stats
    skills: list[Id] = Field(default_factory=list)
    passives: list[Id] = Field(default_factory=list)
    resources: dict[Id, ResourcePatch] = Field(default_factory=dict)
