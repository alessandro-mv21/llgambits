import pytest
from pydantic import TypeAdapter, ValidationError

from src.engine.defs.effects import (
    DamageEffect,
    EffectDef,
    ReactionEffectEntry,
    SkillEffectEntry,
)
from src.engine.defs.reactions import ModifierDef, ReactionDef, TriggerDef

EFFECT = TypeAdapter(EffectDef)

SAY = {"type": "dialogue", "lines": [{"speaker": "Narrator", "text": "Hi"}]}
HEAL = {"type": "heal", "amount": 5}

WITH_RECIPIENT = [
    {"type": "damage", "power": 0, "element": "fire"},
    {"type": "damage", "max_hp_percent": 0},
    {"type": "lose_hp", "amount": 1},
    {"type": "heal", "max_hp_percent": 25},
    {"type": "revive", "amount": 10},
    {"type": "revive", "max_hp_percent": 25},
    {"type": "apply_status", "status": "burn", "turns": 3},
    {"type": "apply_status", "status": "shield", "turns": None, "charges": 2},
    {"type": "remove_status", "status": "mark"},
    {"type": "remove_charges", "status": "shield", "amount": 1},
    {"type": "create_zone", "zone": "fire", "turns": None},
    {"type": "gain_resource", "resource": "ap", "amount": 1},
    {"type": "lose_resource", "resource": "ap", "amount": 1},
    {"type": "set_resource", "resource": "break", "value": 0},
    {"type": "delay_turn", "percent": 50},
    {"type": "advance_turn", "percent": 150},
    {"type": "extra_turn"},
    {"type": "cancel_charging"},
    {"type": "exit", "reason": "spared"},
    {"type": "use_skill", "skill": "riposte"},
    {"type": "give_skill", "skill": "holy_sword"},
    {"type": "take_skill", "skill": "attack"},
]
WITHOUT_RECIPIENT = [
    SAY,
    {"type": "dialogue", "id": "intro", "lines": SAY["lines"]},
    {"type": "reduce_hit", "percent": 100},
    {"type": "cancel_hit"},
    {"type": "enter", "unit": "knight"},
    {"type": "enter", "unit": "knight", "cell": [4, 0], "readiness": 500},
    {"type": "set_objective", "objective": "survive", "active": False},
    {"type": "set_variable", "variable": "phase", "value": 2},
    {"type": "add_variable", "variable": "phase", "amount": -1},
]


def test_defensive_mode_parses():
    reaction = ReactionDef.model_validate(
        {
            "trigger": {"event": "hit_incoming", "role": "subject"},
            "condition": {
                "compare": {"quantity": "resource", "resource": "ap", "of": "bearer"},
                "op": ">=",
                "value": 1,
            },
            "effects": [
                {
                    "to": "bearer",
                    "effect": {"type": "lose_resource", "resource": "ap", "amount": 1},
                },
                {"effect": {"type": "reduce_hit", "percent": 30}},
            ],
        }
    )
    assert reaction.trigger.role == "subject" and reaction.limit is None
    assert [e.effect.type for e in reaction.effects] == [
        "lose_resource",
        "reduce_hit",
    ]


def test_skill_entry_defaults():
    entry = SkillEffectEntry.model_validate(
        {"sides": ["enemy"], "effect": {"type": "damage", "power": 100}}
    )
    assert (entry.to, entry.alive, entry.chance, entry.if_) == (
        "units",
        True,
        None,
        None,
    )
    assert isinstance(entry.effect, DamageEffect) and entry.effect.element == "physical"


@pytest.mark.parametrize("data", WITH_RECIPIENT + WITHOUT_RECIPIENT)
def test_every_effect_survives_a_round_trip_through_the_file_format(data):
    effect = EFFECT.validate_python(data)
    assert EFFECT.dump_python(effect, mode="json", exclude_unset=True) == data
    short = EFFECT.dump_python(effect, mode="json", exclude_defaults=True)
    assert EFFECT.validate_python(short) == effect


def test_a_reaction_with_every_field_survives_a_round_trip():
    data = {
        "trigger": {
            "event": "skill_used",
            "role": "cause",
            "cause": {"unit": "frisk", "team": "player"},
            "subject": {"relation": ["ally", "enemy"]},
            "recipient": {"unit": "froggit", "team": "opponent", "relation": ["self"]},
            "skill": "compliment",
            "status": "mark",
            "resource": "ap",
            "reason": "spared",
        },
        "condition": {"unit_state": "ko", "of": "froggit"},
        "effects": [{"to": "cause", "if": {"all": []}, "chance": 40, "effect": HEAL}],
        "limit": "once_per_battle",
    }
    reaction = ReactionDef.model_validate(data)
    dumped = reaction.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    assert dumped == data
    assert ReactionDef.model_validate(dumped) == reaction


@pytest.mark.parametrize("event", ["hit_dealt", "hit_taken", "any"])
def test_triggers_that_are_not_events_of_their_own_parse(event):
    trigger = TriggerDef.model_validate({"event": event})
    dumped = trigger.model_dump(exclude_defaults=True)
    assert TriggerDef.model_validate(dumped) == trigger


@pytest.mark.parametrize(
    "data",
    [
        {"stat": "outgoing_damage", "op": "add", "value": -10},
        {"stat": "resistance.fire", "op": "mul", "value": 0, "if": {"all": []}},
        {"stat": "max_hp", "op": "mul", "value": 150},
        {
            "stat": "attack",
            "op": "add",
            "value": 10,
            "per": {"quantity": "resource", "resource": "grade", "of": "bearer"},
        },
    ],
)
def test_modifiers_survive_a_round_trip_through_the_file_format(data):
    modifier = ModifierDef.model_validate(data)
    dumped = modifier.model_dump(mode="json", by_alias=True, exclude_unset=True)
    assert dumped == data


@pytest.mark.parametrize("data", WITH_RECIPIENT)
def test_a_reaction_has_to_say_whom_an_effect_acts_on(data):
    assert ReactionEffectEntry.model_validate({"to": "other", "effect": data})
    with pytest.raises(ValidationError, match="needs to"):
        ReactionEffectEntry.model_validate({"effect": data})


@pytest.mark.parametrize("data", WITHOUT_RECIPIENT)
def test_a_reaction_cannot_give_a_recipient_to_an_effect_without_one(data):
    assert ReactionEffectEntry.model_validate({"effect": data})
    with pytest.raises(ValidationError, match="has no recipient"):
        ReactionEffectEntry.model_validate({"to": "other", "effect": data})


@pytest.mark.parametrize(
    ("kind", "fragment"),
    [
        ("use_skill", "use_skill is only for reactions"),
        ("reduce_hit", "reduce_hit is only for reactions"),
        ("cancel_hit", "cancel_hit is only for reactions"),
        ("enter", "enter is only for the scenario direction"),
        ("set_objective", "set_objective is only for the scenario direction"),
        ("set_variable", "set_variable is only for the scenario direction"),
        ("add_variable", "add_variable is only for the scenario direction"),
        ("give_skill", "give_skill is only for the scenario direction"),
        ("take_skill", "take_skill is only for the scenario direction"),
    ],
)
def test_a_skill_refuses_the_effects_of_reactions_and_direction(kind, fragment):
    data = next(e for e in WITH_RECIPIENT + WITHOUT_RECIPIENT if e["type"] == kind)
    with pytest.raises(ValidationError, match=fragment):
        SkillEffectEntry.model_validate({"sides": ["enemy"], "effect": data})


@pytest.mark.parametrize(
    "data",
    [
        {"to": "cells", "effect": {"type": "create_zone", "zone": "fire", "turns": 2}},
        {"to": "user", "effect": SAY},
        {"to": "user", "effect": HEAL},
        {"sides": ["self", "ally"], "alive": False, "chance": 0, "effect": HEAL},
    ],
)
def test_valid_skill_entries(data):
    entry = SkillEffectEntry.model_validate(data)
    assert entry.model_dump(mode="json", by_alias=True, exclude_unset=True) == data


@pytest.mark.parametrize(
    ("model", "data", "fragment"),
    [
        (
            SkillEffectEntry,
            {
                "sides": ["enemy"],
                "effect": {"type": "damage", "power": 1, "max_hp_percent": 5},
            },
            "power",
        ),
        (
            SkillEffectEntry,
            {"sides": ["enemy"], "chance": 101, "effect": HEAL},
            "chance",
        ),
        (
            SkillEffectEntry,
            {"to": "cells", "effect": {"type": "damage", "power": 100}},
            "cells",
        ),
        (
            SkillEffectEntry,
            {
                "sides": ["enemy"],
                "effect": {"type": "create_zone", "zone": "fire", "turns": 2},
            },
            "cells",
        ),
        (
            SkillEffectEntry,
            {
                "sides": ["enemy"],
                "effect": {"type": "apply_status", "status": "burn", "turns": 0},
            },
            "turns",
        ),
        (
            SkillEffectEntry,
            {"sides": ["enemy"], "effect": {"type": "use_skill", "skill": "attack"}},
            "use_skill",
        ),
        (SkillEffectEntry, {"sides": ["enemy"], "effect": SAY}, "user"),
        (SkillEffectEntry, {"effect": HEAL}, "sides"),
        (ReactionEffectEntry, {"to": "bearer", "effect": SAY}, "to"),
        (ReactionEffectEntry, {"effect": HEAL}, "to"),
        (
            ModifierDef,
            {"stat": "attack", "op": "mul", "value": 150, "per": {"quantity": "turns"}},
            "per",
        ),
        (
            ModifierDef,
            {
                "stat": "attack",
                "op": "add",
                "value": 1,
                "per": {"quantity": "hp", "of": "bearer", "percent": True},
            },
            "percent",
        ),
        (
            ModifierDef,
            {"stat": "max_hp", "op": "add", "value": 10, "if": {"all": []}},
            "max_hp",
        ),
        (ModifierDef, {"stat": "ap_per_turn", "op": "add", "value": 1}, "stat"),
        (
            ReactionDef,
            {
                "trigger": {"event": "damage", "target": "a"},
                "effects": [{"to": "bearer", "effect": HEAL}],
            },
            "target",
        ),
        (
            ReactionDef,
            {
                "trigger": {"event": "hit_taken", "role": "cause"},
                "effects": [{"to": "bearer", "effect": HEAL}],
            },
            "role",
        ),
        (
            ReactionDef,
            {
                "trigger": {"event": "reaction_fired"},
                "effects": [{"to": "bearer", "effect": HEAL}],
            },
            "event",
        ),
        (ReactionDef, {"trigger": {"event": "damage"}, "effects": []}, "effects"),
    ],
)
def test_invalid_definitions_are_rejected(model, data, fragment):
    with pytest.raises(ValidationError) as error:
        model.model_validate(data)
    assert fragment in str(error.value)


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        ({"type": "damage"}, "exactly one of power and max_hp_percent"),
        ({"type": "damage", "power": -1}, "power"),
        ({"type": "damage", "max_hp_percent": -1}, "max_hp_percent"),
        ({"type": "heal"}, "exactly one of amount and max_hp_percent"),
        (
            {"type": "lose_hp", "amount": 1, "max_hp_percent": 1},
            "exactly one of amount and max_hp_percent",
        ),
        ({"type": "heal", "amount": 0}, "amount"),
        ({"type": "revive"}, "exactly one of amount and max_hp_percent"),
        ({"type": "revive", "amount": 0}, "amount"),
        ({"type": "lose_hp", "max_hp_percent": 0}, "max_hp_percent"),
        ({"type": "apply_status", "status": "burn"}, "turns"),
        (
            {"type": "apply_status", "status": "burn", "turns": 1, "charges": 0},
            "charges",
        ),
        ({"type": "remove_charges", "status": "shield", "amount": 0}, "amount"),
        ({"type": "create_zone", "zone": "fire"}, "turns"),
        ({"type": "create_zone", "zone": "fire", "turns": 0}, "turns"),
        ({"type": "gain_resource", "resource": "ap", "amount": 0}, "amount"),
        ({"type": "set_resource", "resource": "ap", "value": -1}, "value"),
        ({"type": "delay_turn", "percent": 0}, "percent"),
        ({"type": "reduce_hit", "percent": 0}, "percent"),
        ({"type": "reduce_hit", "percent": 101}, "percent"),
        ({"type": "dialogue", "lines": []}, "lines"),
        ({"type": "extra_turn", "percent": 10}, "percent"),
        ({"type": "teleport"}, "unknown effect"),
        ({"amount": 5}, "unknown effect"),
    ],
)
def test_invalid_effects_are_rejected(data, fragment):
    with pytest.raises(ValidationError) as error:
        EFFECT.validate_python(data)
    assert fragment in str(error.value)


@pytest.mark.parametrize(
    ("model", "data", "fragment"),
    [
        (ModifierDef, {"stat": "attack", "op": "mul", "value": -1}, "at least 0"),
        (
            ModifierDef,
            {"stat": "max_hp", "op": "add", "value": 1, "per": {"quantity": "turns"}},
            "max_hp",
        ),
        (TriggerDef, {"event": "hit_dealt", "role": "any"}, "role"),
        (TriggerDef, {"event": "damage", "outcome": "landed"}, "outcome"),
        (TriggerDef, {"event": "damage", "recipient": {"unit": "a"}}, "recipient"),
        (
            TriggerDef,
            {"event": "skill_used", "recipient": {"relation": []}},
            "at least 1",
        ),
        (TriggerDef, {"event": "hit_concluded", "outcome": "dodged"}, "outcome"),
    ],
)
def test_invalid_modifiers_and_triggers_are_rejected(model, data, fragment):
    with pytest.raises(ValidationError) as error:
        model.model_validate(data)
    assert fragment in str(error.value)


REVIVE = {"type": "revive", "max_hp_percent": 50}
ONLY_KO = "revive needs to=units with alive=false: it only acts on knocked out units"


@pytest.mark.parametrize(
    "data",
    [
        {"sides": ["ally"], "effect": REVIVE},
        {"sides": ["ally"], "alive": True, "effect": REVIVE},
        {"to": "user", "alive": False, "effect": REVIVE},
        {"to": "user", "effect": REVIVE},
    ],
)
def test_revive_in_a_skill_needs_alive_false(data):
    with pytest.raises(ValidationError) as error:
        SkillEffectEntry.model_validate(data)
    assert ONLY_KO in str(error.value)


def test_revive_in_a_skill_with_alive_false_loads():
    entry = SkillEffectEntry.model_validate(
        {"sides": ["ally"], "alive": False, "effect": REVIVE}
    )
    assert entry.effect.type == "revive"


@pytest.mark.parametrize(
    "entry",
    [
        {"to": "cells", "effect": {"type": "create_zone", "zone": "fire", "turns": 1}},
        {"to": "user", "effect": SAY},
    ],
    ids=["cells", "user"],
)
@pytest.mark.parametrize(
    "written, reason",
    [
        ({"sides": ["enemy"]}, "sides is only for to=units"),
        ({"alive": True}, "alive is only for to=units"),
        ({"alive": False}, "alive is only for to=units"),
    ],
)
def test_sides_and_alive_are_only_for_units(entry, written, reason):
    with pytest.raises(ValidationError) as error:
        SkillEffectEntry.model_validate(entry | written)
    assert reason in str(error.value)
    assert SkillEffectEntry.model_validate(entry).to == entry["to"]
