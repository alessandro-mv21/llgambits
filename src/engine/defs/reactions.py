"""Modifiers and reactions: what passives, statuses and zones do on their own.

A modifier changes a statistic of a unit for as long as its condition holds:

    {"stat": "outgoing_damage", "op": "add", "value": 10,
     "per": {"quantity": "resource", "resource": "grade", "of": "bearer"}}

A reaction waits for an event and answers it with effects. Passives, statuses,
zones and the direction of a battle have them:

    {"trigger": {"event": "hit_incoming", "role": "subject"},
     "condition": {"compare": {"quantity": "resource", "resource": "ap",
                               "of": "bearer"}, "op": ">=", "value": 1},
     "effects": [
       {"to": "bearer",
        "effect": {"type": "lose_resource", "resource": "ap", "amount": 1}},
       {"effect": {"type": "reduce_hit", "percent": 30}}
     ]}
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from src.engine.defs.base import Def, Id, Relation, Team
from src.engine.defs.conditions import Condition, Quantity
from src.engine.defs.effects import ReactionEffectEntry
from src.engine.defs.stats import is_stat_name

TRIGGER_EVENTS = frozenset(
    {
        "battle_started",
        "turn_started",
        "turn_skipped",
        "turn_closing",
        "turn_ended",
        "skill_used",
        "charge_started",
        "charge_canceled",
        "unit_turned",
        "step",
        "hit_evaded",
        "hit_incoming",
        "hit_absorbed",
        "hit_concluded",
        "damage",
        "heal",
        "hp_lost",
        "hp_capped",
        "knocked_out",
        "revived",
        "status_applied",
        "status_removed",
        "charges_changed",
        "zone_created",
        "zone_removed",
        "resource_changed",
        "readiness_changed",
        "extra_turn",
        "dialogue",
        "variable_changed",
        "unit_entered",
        "unit_exited",
        "objective_changed",
        "battle_ended",
        "any",
        "hit_dealt",
        "hit_taken",
    }
)
"""What a trigger can listen to.

These are the kinds of event of a battle, without those that only go in its
log, plus three names of their own: `any` for every one of those events,
`hit_dealt` for the damage of a hit made by the bearer and `hit_taken` for the
damage of a hit it receives.
"""

_EVENTS_WITH_A_ROLE = frozenset({"hit_dealt", "hit_taken"})

_CAUSED = ("role", "cause")
_ABOUT_A_UNIT = ("role", "subject")
_BOTH = ("role", "cause", "subject")
_ABOUT_A_HIT = (*_BOTH, "skill")

EVENT_FILTERS: Mapping[str, frozenset[str]] = MappingProxyType(
    {
        event: frozenset(filters)
        for event, filters in {
            "battle_started": (),
            "turn_started": _ABOUT_A_UNIT,
            "turn_skipped": (*_ABOUT_A_UNIT, "status"),
            "turn_closing": _ABOUT_A_UNIT,
            "turn_ended": _ABOUT_A_UNIT,
            "skill_used": (*_CAUSED, "skill", "recipient"),
            "charge_started": (*_CAUSED, "skill"),
            "charge_canceled": (*_CAUSED, "skill", "reason"),
            "unit_turned": (*_ABOUT_A_UNIT, "reason"),
            "step": _ABOUT_A_UNIT,
            "hit_evaded": _ABOUT_A_HIT,
            "hit_incoming": _ABOUT_A_HIT,
            "hit_absorbed": _ABOUT_A_HIT,
            "hit_concluded": (*_ABOUT_A_HIT, "outcome"),
            "damage": _ABOUT_A_HIT,
            "heal": _BOTH,
            "hp_lost": _BOTH,
            "hp_capped": _ABOUT_A_UNIT,
            "knocked_out": _BOTH,
            "revived": _BOTH,
            "status_applied": (*_BOTH, "status"),
            "status_removed": (*_ABOUT_A_UNIT, "status", "reason"),
            "charges_changed": (*_ABOUT_A_UNIT, "status"),
            "zone_created": _CAUSED,
            "zone_removed": ("reason",),
            "resource_changed": (*_BOTH, "resource", "reason"),
            "readiness_changed": _BOTH,
            "extra_turn": _BOTH,
            "dialogue": (),
            "variable_changed": (),
            "unit_entered": _ABOUT_A_UNIT,
            "unit_exited": (*_BOTH, "reason"),
            "objective_changed": (),
            "battle_ended": ("reason",),
            "any": (*_BOTH, "skill", "status", "resource", "reason"),
            "hit_dealt": ("cause", "subject", "skill"),
            "hit_taken": ("cause", "subject", "skill"),
        }.items()
    }
)
"""The optional fields of a trigger that can match each event it can listen to.

A field is listed when the event carries what it filters: `role`, `cause` and
`subject` when the event has a cause or a subject; `skill` for the events of a
hit (`damage` among them, when it comes from one) and those that name a skill;
`status`, `resource` and `reason` for the events whose data has them;
`recipient` only for `skill_used` and `outcome` only for `hit_concluded`.
`hit_dealt` and `hit_taken` have no `role`, since the name says it. `any` lists
every field that some event can match, except `recipient` and `outcome`, which
only their own event accepts.

The validators of `TriggerDef` check the rules that are errors (`role` with
`hit_dealt`, `recipient` and `outcome` with another event); this table is for
whoever builds a form, or a port, and does not reject anything: a filter that
the table does not list for an event never matches it.
"""


class ModifierDef(Def):
    """Change to a statistic of whoever has the passive or the status.

    A modifier of `max_hp` has neither `if` nor `per`: conditions can read the
    maximum hit points, so these cannot depend on a condition in turn.

    Attributes:
        stat: Name of the statistic, `resistance.<element id>` included.
        op: `add` adds the value to the statistic; `mul` multiplies it by the
            value read as a percentage.
        value: Number to add, or percentage to multiply by, which cannot be
            negative.
        per: Quantity the value is multiplied by every time it is read. Only
            for `add`, and not a quantity read as a percentage.
        if_: Condition under which the modifier counts, written `if` in files.
    """

    stat: str
    op: Literal["add", "mul"]
    value: int
    per: Quantity | None = None
    if_: Condition | None = Field(default=None, alias="if")

    @field_validator("stat")
    @classmethod
    def _names_a_statistic(cls, value: str) -> str:
        if not is_stat_name(value):
            raise ValueError(f'unknown stat "{value}"')
        return value

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.op == "mul" and self.value < 0:
            raise ValueError(f"value must be at least 0 with op=mul, got {self.value}")
        if self.per is not None and self.op == "mul":
            raise ValueError("per is only for op=add, not op=mul")
        if getattr(self.per, "percent", False):
            raise ValueError("per cannot read a quantity with percent=true")
        if self.stat == "max_hp" and (self.per is not None or self.if_ is not None):
            raise ValueError("a max_hp modifier cannot have if or per")
        return self


class ActorFilter(Def):
    """What the cause, the subject or a recipient of an event has to be like.

    Every field that is given has to match. Asked of a recipient, it matches
    when at least one of the recipients of the skill does; a `relation` of
    `self` then means that the bearer is among them.

    Attributes:
        unit: It is the unit with this id.
        team: It fights for this team.
        relation: It is one of these things to the bearer; at least one.
    """

    unit: Id | None = None
    team: Team | None = None
    relation: list[Relation] | None = Field(default=None, min_length=1)


class TriggerDef(Def):
    """Which events a reaction answers. Every field that is given has to match.

    Attributes:
        event: One of `TRIGGER_EVENTS`.
        role: What the bearer has to be in the event: its cause, its subject,
            or anything, even a bystander. `hit_dealt` and `hit_taken` say it
            by themselves, so they do not take this field.
        cause: What the cause of the event has to be like.
        subject: What the subject of the event has to be like.
        recipient: What at least one of the recipients of the skill has to be
            like. Only for `skill_used`.
        skill: Id of the skill the event is about.
        status: Id of the status the event is about.
        resource: Id of the resource the event is about.
        reason: Reason the event gives for what happened.
        outcome: How the hit ended. Only for `hit_concluded`.
    """

    event: str = Field(json_schema_extra={"enum": [*sorted(TRIGGER_EVENTS)]})
    role: Literal["cause", "subject", "any"] = "any"
    cause: ActorFilter | None = None
    subject: ActorFilter | None = None
    recipient: ActorFilter | None = None
    skill: Id | None = None
    status: Id | None = None
    resource: Id | None = None
    reason: Id | None = None
    outcome: Literal["evaded", "absorbed", "landed", "missed"] | None = None

    @field_validator("event")
    @classmethod
    def _names_an_event(cls, value: str) -> str:
        if value not in TRIGGER_EVENTS:
            raise ValueError(f'unknown event "{value}"')
        return value

    @model_validator(mode="after")
    def _fields_that_fit_the_event(self) -> Self:
        if self.event in _EVENTS_WITH_A_ROLE and "role" in self.model_fields_set:
            raise ValueError(f"role cannot be given with event={self.event}")
        if self.recipient is not None and self.event != "skill_used":
            raise ValueError(
                f"recipient is only for event=skill_used, not {self.event}"
            )
        if self.outcome is not None and self.event != "hit_concluded":
            raise ValueError(
                f"outcome is only for event=hit_concluded, not {self.event}"
            )
        return self


class ReactionDef(Def):
    """Rule that answers an event with effects.

    Attributes:
        trigger: Which events it answers.
        condition: What also has to hold when the event happens.
        effects: What it does, in order.
        limit: How often it can fire; None for every time.
    """

    trigger: TriggerDef
    condition: Condition | None = None
    effects: list[ReactionEffectEntry] = Field(min_length=1)
    limit: Literal["once_per_turn", "once_per_battle"] | None = None
