"""Effects: what skills, reactions and the direction of a battle do.

An effect is one change to the state of a battle, written as its `type` and its
parameters:

    {"type": "apply_status", "status": "burn", "turns": 3}

An effect does not say whom it acts on: the entry that holds it does, together
with the condition and the chance under which it acts. A skill and a reaction
choose their recipients in different ways, so each has its own entry:
`SkillEffectEntry` and `ReactionEffectEntry`.

    {"sides": ["enemy"], "chance": 40,
     "effect": {"type": "apply_status", "status": "poison", "turns": 3}}

    {"to": "bearer", "if": {"has_status": "burn", "of": "other"},
     "effect": {"type": "heal", "max_hp_percent": 25}}

Not every effect can be written everywhere. Those in `REACTION_ONLY` and in
`DIRECTION_ONLY` cannot be part of a skill, and those in `NO_RECIPIENT` act on
no unit and no cell.
"""

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, model_validator

from src.engine.defs.base import Cell, Def, Id, Relation, tagged
from src.engine.defs.conditions import Condition

NO_RECIPIENT = frozenset(
    {
        "dialogue",
        "reduce_hit",
        "cancel_hit",
        "enter",
        "set_objective",
        "set_variable",
        "add_variable",
    }
)
"""Types of the effects that act on no unit and no cell."""

REACTION_ONLY = frozenset({"use_skill", "reduce_hit", "cancel_hit"})
"""Types of the effects that only mean something as an answer to an event."""

DIRECTION_ONLY = frozenset(
    {
        "enter",
        "set_objective",
        "set_variable",
        "add_variable",
        "give_skill",
        "take_skill",
    }
)
"""Types of the effects that only the direction of a battle can use."""

_Positive = Annotated[int, Field(ge=1)]
_NotNegative = Annotated[int, Field(ge=0)]


class DamageEffect(Def):
    """Damages a unit. In a skill it is a hit, anywhere else indirect damage.

    The amount comes from exactly one of `power` and `max_hp_percent`.

    Attributes:
        type: Always `damage`.
        power: Percentage of the attack of the source.
        max_hp_percent: Percentage of the maximum hit points of the target.
        element: Id of the element of the damage. `physical` is the one
            reduced by defence; every other one by the resistance to it.
    """

    type: Literal["damage"]
    power: _NotNegative | None = None
    max_hp_percent: _NotNegative | None = None
    element: Id = "physical"

    @model_validator(mode="after")
    def _one_way_of_measuring(self) -> Self:
        if (self.power is None) == (self.max_hp_percent is None):
            raise ValueError("damage needs exactly one of power and max_hp_percent")
        return self


class _HpEffect(Def):
    """Changes the hit points of a unit by a fixed or a proportional amount.

    The amount comes from exactly one of `amount` and `max_hp_percent`.

    Attributes:
        amount: Hit points.
        max_hp_percent: Percentage of the maximum hit points of the unit.
    """

    amount: _Positive | None = None
    max_hp_percent: _Positive | None = None

    @model_validator(mode="after")
    def _one_way_of_measuring(self) -> Self:
        if (self.amount is None) == (self.max_hp_percent is None):
            raise ValueError("needs exactly one of amount and max_hp_percent")
        return self


class LoseHpEffect(_HpEffect):
    """Takes hit points from a unit, ignoring all of its defences.

    Attributes:
        type: Always `lose_hp`.
    """

    type: Literal["lose_hp"]


class HealEffect(_HpEffect):
    """Gives hit points back to a unit.

    Attributes:
        type: Always `heal`.
    """

    type: Literal["heal"]


class ReviveEffect(_HpEffect):
    """Brings a knocked out unit back on the field.

    Only a unit that is KO is revived. It comes back on its cell, with no
    statuses and readiness 0, and with the hit points given, at least 1 and at
    most its maximum.

    Attributes:
        type: Always `revive`.
    """

    type: Literal["revive"]


class ApplyStatusEffect(Def):
    """Gives a status to a unit.

    Attributes:
        type: Always `apply_status`.
        status: Id of the status.
        turns: How many turns of the unit it lasts; null for a status that
            stays until something removes it. It has to be written.
        charges: Charges to give, for a status that has them.
    """

    type: Literal["apply_status"]
    status: Id
    turns: _Positive | None
    charges: _Positive | None = None


class RemoveStatusEffect(Def):
    """Takes a status away from a unit.

    Attributes:
        type: Always `remove_status`.
        status: Id of the status.
    """

    type: Literal["remove_status"]
    status: Id


class RemoveChargesEffect(Def):
    """Takes charges from a status of a unit, which goes when it has none.

    Attributes:
        type: Always `remove_charges`.
        status: Id of the status.
        amount: Charges to take.
    """

    type: Literal["remove_charges"]
    status: Id
    amount: _Positive


class CreateZoneEffect(Def):
    """Creates a zone on a cell.

    Attributes:
        type: Always `create_zone`.
        zone: Id of the zone.
        turns: How many turns it lasts; null for a zone that stays. It has to
            be written.
    """

    type: Literal["create_zone"]
    zone: Id
    turns: _Positive | None


class _ResourceStepEffect(Def):
    """Moves a resource of a unit up or down.

    Attributes:
        resource: Id of the resource.
        amount: How far to move it.
    """

    resource: Id
    amount: _Positive


class GainResourceEffect(_ResourceStepEffect):
    """Gives a unit some of a resource, up to its maximum.

    Attributes:
        type: Always `gain_resource`.
    """

    type: Literal["gain_resource"]


class LoseResourceEffect(_ResourceStepEffect):
    """Takes some of a resource from a unit, down to 0.

    Unlike a cost, it does not need the unit to have that much.

    Attributes:
        type: Always `lose_resource`.
    """

    type: Literal["lose_resource"]


class SetResourceEffect(Def):
    """Sets a resource of a unit, kept between 0 and its maximum.

    Attributes:
        type: Always `set_resource`.
        resource: Id of the resource.
        value: New value of the resource.
    """

    type: Literal["set_resource"]
    resource: Id
    value: _NotNegative


class _TurnShiftEffect(Def):
    """Moves the next turn of a unit along the timeline.

    Attributes:
        percent: How far, as a percentage of the readiness a turn takes.
    """

    percent: _Positive


class DelayTurnEffect(_TurnShiftEffect):
    """Makes the next turn of a unit come later.

    Attributes:
        type: Always `delay_turn`.
    """

    type: Literal["delay_turn"]


class AdvanceTurnEffect(_TurnShiftEffect):
    """Makes the next turn of a unit come sooner.

    Attributes:
        type: Always `advance_turn`.
    """

    type: Literal["advance_turn"]


class ExtraTurnEffect(Def):
    """Gives a unit a turn right after the current one.

    Attributes:
        type: Always `extra_turn`.
    """

    type: Literal["extra_turn"]


class CancelChargingEffect(Def):
    """Cancels the charged actions a unit has started and not yet resolved.

    Attributes:
        type: Always `cancel_charging`.
    """

    type: Literal["cancel_charging"]


class ExitEffect(Def):
    """Takes a unit out of the battle without knocking it out.

    Attributes:
        type: Always `exit`.
        reason: Why it leaves, such as `spared` or `fled`; triggers can filter
            on it.
    """

    type: Literal["exit"]
    reason: Id


class DialogueLine(Def):
    """One line of a dialogue.

    Attributes:
        speaker: Who says it: the id of a unit, a word that stands for one
            (`bearer`, `other`, `cause`, `subject`) or any other name.
        text: What is said.
    """

    speaker: str
    text: str


class DialogueEffect(Def):
    """Says something. It changes nothing in the battle.

    Attributes:
        type: Always `dialogue`.
        id: Name under which a game can find this dialogue in its own tools.
        lines: Lines in the order they are said.
    """

    type: Literal["dialogue"]
    id: Id | None = None
    lines: list[DialogueLine] = Field(min_length=1)


class UseSkillEffect(Def):
    """Makes the bearer of a reaction use a skill, aimed at the recipient.

    The skill costs nothing and does not spend the action of the bearer.

    Attributes:
        type: Always `use_skill`.
        skill: Id of the skill.
    """

    type: Literal["use_skill"]
    skill: Id


class ReduceHitEffect(Def):
    """Reduces the damage of the hit being announced.

    Attributes:
        type: Always `reduce_hit`.
        percent: Share of the damage that is removed; 100 removes all of it.
    """

    type: Literal["reduce_hit"]
    percent: int = Field(ge=1, le=100)


class CancelHitEffect(Def):
    """Cancels the hit being announced, which then does no damage.

    Attributes:
        type: Always `cancel_hit`.
    """

    type: Literal["cancel_hit"]


class EnterEffect(Def):
    """Brings a unit of the reserve into the battle.

    Attributes:
        type: Always `enter`.
        unit: Id of the unit.
        cell: Cell it enters on; none in a battle without a grid.
        readiness: Readiness it starts with on the timeline.
    """

    type: Literal["enter"]
    unit: Id
    cell: Cell | None = None
    readiness: int = 0


class SetObjectiveEffect(Def):
    """Turns an objective of the scenario on or off.

    Attributes:
        type: Always `set_objective`.
        objective: Id of the objective.
        active: Whether the objective counts from now on.
    """

    type: Literal["set_objective"]
    objective: Id
    active: bool


class SetVariableEffect(Def):
    """Sets a variable of the battle.

    Attributes:
        type: Always `set_variable`.
        variable: Name of the variable.
        value: New value of the variable.
    """

    type: Literal["set_variable"]
    variable: Id
    value: int


class AddVariableEffect(Def):
    """Adds a number to a variable of the battle.

    Attributes:
        type: Always `add_variable`.
        variable: Name of the variable.
        amount: Number to add; negative to subtract.
    """

    type: Literal["add_variable"]
    variable: Id
    amount: int


class _SkillListEffect(Def):
    """Changes which skills a unit has.

    Attributes:
        skill: Id of the skill.
    """

    skill: Id


class GiveSkillEffect(_SkillListEffect):
    """Teaches a unit a skill.

    Attributes:
        type: Always `give_skill`.
    """

    type: Literal["give_skill"]


class TakeSkillEffect(_SkillListEffect):
    """Takes a skill away from a unit.

    Attributes:
        type: Always `take_skill`.
    """

    type: Literal["take_skill"]


_EFFECTS: tuple[tuple[str, type[Def]], ...] = (
    ("damage", DamageEffect),
    ("lose_hp", LoseHpEffect),
    ("heal", HealEffect),
    ("revive", ReviveEffect),
    ("apply_status", ApplyStatusEffect),
    ("remove_status", RemoveStatusEffect),
    ("remove_charges", RemoveChargesEffect),
    ("create_zone", CreateZoneEffect),
    ("gain_resource", GainResourceEffect),
    ("lose_resource", LoseResourceEffect),
    ("set_resource", SetResourceEffect),
    ("delay_turn", DelayTurnEffect),
    ("advance_turn", AdvanceTurnEffect),
    ("extra_turn", ExtraTurnEffect),
    ("cancel_charging", CancelChargingEffect),
    ("exit", ExitEffect),
    ("dialogue", DialogueEffect),
    ("use_skill", UseSkillEffect),
    ("reduce_hit", ReduceHitEffect),
    ("cancel_hit", CancelHitEffect),
    ("enter", EnterEffect),
    ("set_objective", SetObjectiveEffect),
    ("set_variable", SetVariableEffect),
    ("add_variable", AddVariableEffect),
    ("give_skill", GiveSkillEffect),
    ("take_skill", TakeSkillEffect),
)


def _effect_kind(value: object) -> str | None:
    """Reads which effect a value is meant to be.

    Args:
        value: Data from a file or an effect model.

    Returns:
        The content of its `type` field, or None if there is no string there.
    """
    if isinstance(value, dict):
        kind = value.get("type")
    else:
        kind = getattr(value, "type", None)
    return kind if isinstance(kind, str) else None


if TYPE_CHECKING:
    EffectDef = (
        DamageEffect
        | LoseHpEffect
        | HealEffect
        | ReviveEffect
        | ApplyStatusEffect
        | RemoveStatusEffect
        | RemoveChargesEffect
        | CreateZoneEffect
        | GainResourceEffect
        | LoseResourceEffect
        | SetResourceEffect
        | DelayTurnEffect
        | AdvanceTurnEffect
        | ExtraTurnEffect
        | CancelChargingEffect
        | ExitEffect
        | DialogueEffect
        | UseSkillEffect
        | ReduceHitEffect
        | CancelHitEffect
        | EnterEffect
        | SetObjectiveEffect
        | SetVariableEffect
        | AddVariableEffect
        | GiveSkillEffect
        | TakeSkillEffect
    )
else:
    EffectDef = tagged(
        _effect_kind,
        *_EFFECTS,
        error=f"unknown effect: expected a type among {', '.join(name for name, _ in _EFFECTS)}",
    )


class _EffectEntry(Def):
    """An effect together with what decides whether it acts.

    Both are checked when the effect applies, once for each recipient.

    Attributes:
        effect: What to do.
        if_: Condition that has to hold for the effect to act, written `if`
            in files.
        chance: Percent chance of the effect acting; None for an effect that
            needs no roll.
    """

    effect: EffectDef
    if_: Condition | None = Field(default=None, alias="if")
    chance: Annotated[int, Field(ge=0, le=100)] | None = None


class SkillEffectEntry(_EffectEntry):
    """One effect of a skill, with its recipients among what the skill covers.

    A zone is created on cells, so `create_zone` goes with `to` set to
    `cells` and nothing else does. A dialogue is said once, so it goes with
    `to` set to `user`. Only a knocked out unit can be revived, so `revive`
    goes with `to` set to `units` and `alive` false. A skill cannot hold the
    effects in `REACTION_ONLY` or in `DIRECTION_ONLY`. `sides` and `alive` are
    only for `to` set to `units`: writing them with `cells` or `user` is an
    error, even with their default values.

    Attributes:
        to: What the effect acts on: the units in the area of the skill, the
            cells of the area, or whoever uses the skill.
        sides: Which units of the area are recipients, by what they are to the
            user. Needed when `to` is `units`.
        alive: Whether the units of the area have to be alive to be
            recipients.
    """

    to: Literal["units", "cells", "user"] = "units"
    sides: list[Relation] = Field(default_factory=list)
    alive: bool = True

    @model_validator(mode="after")
    def _fits_in_a_skill(self) -> Self:
        kind = self.effect.type
        if kind in REACTION_ONLY:
            raise ValueError(f"{kind} is only for reactions")
        if kind in DIRECTION_ONLY:
            raise ValueError(f"{kind} is only for the scenario direction")
        if kind == "create_zone" and self.to != "cells":
            raise ValueError("create_zone needs to=cells")
        if self.to == "cells" and kind != "create_zone":
            raise ValueError(f"to=cells only takes create_zone, not {kind}")
        if kind == "dialogue" and self.to != "user":
            raise ValueError("dialogue needs to=user")
        if kind == "revive" and (self.to != "units" or self.alive):
            raise ValueError(
                "revive needs to=units with alive=false: "
                "it only acts on knocked out units"
            )
        if self.to == "units" and not self.sides:
            raise ValueError("to=units needs at least one of sides")
        if self.to != "units":
            for name in ("sides", "alive"):
                if name in self.model_fields_set:
                    raise ValueError(f"{name} is only for to=units")
        return self


class ReactionEffectEntry(_EffectEntry):
    """One effect of a reaction, with the unit it acts on.

    Attributes:
        to: Recipient: `bearer`, `other`, `cause`, `subject` or the id of a
            unit of the scenario. Required for every effect except those in
            `NO_RECIPIENT`, which cannot have it.
    """

    to: Id | None = None

    @model_validator(mode="after")
    def _recipient_where_there_is_one(self) -> Self:
        kind = self.effect.type
        if kind in NO_RECIPIENT:
            if self.to is not None:
                raise ValueError(f"{kind} has no recipient: remove to={self.to}")
        elif self.to is None:
            raise ValueError(f"{kind} needs to: the unit it acts on")
        return self
