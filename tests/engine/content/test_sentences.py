from pathlib import Path

import pytest
from pydantic import TypeAdapter

from src.engine.catalog import KINDS
from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.content.sentences import (
    ENTRY_LISTS,
    catalog_namer,
    describe_condition,
    describe_cost,
    describe_effect_entry,
    describe_entries,
    describe_modifier,
    describe_objective,
    describe_reaction,
    describe_unit,
    summarize,
    with_units,
)
from src.engine.defs.base import RESERVED_WHO
from src.engine.defs.conditions import Condition
from src.engine.defs.content import Cost
from src.engine.defs.effects import ReactionEffectEntry, SkillEffectEntry
from src.engine.defs.reactions import TRIGGER_EVENTS, ModifierDef, ReactionDef
from src.engine.defs.scenario import ObjectiveDef
from tests.engine.helpers import (
    enemies,
    make_catalog,
    reaction,
    scenario,
    skill,
    stats,
    to,
    unit,
)

FIXTURES = Path(__file__).parents[1] / "fixtures" / "content"
EXAMPLES = load_catalog(DEFAULT_ROOTS)
catalog = EXAMPLES
name = catalog_namer(catalog)

CONDITION = TypeAdapter(Condition)


def say(effect, who="bearer", **fields):
    """The sentence of a reaction entry that does `effect` to `who`."""
    entry = to(who, effect, **fields)
    return describe_effect_entry(ReactionEffectEntry.model_validate(entry), name)


def when(trigger, who="bearer", effect=None):
    """The sentence of a reaction that gives `who` an extra turn, or `effect`."""
    effect = effect or {"type": "extra_turn"}
    return describe_reaction(
        ReactionDef.model_validate(reaction(trigger, to(who, effect))), name
    )


def rich_catalog():
    """A catalog with what the examples lack: a zone, unit models, a reserve."""
    return make_catalog(
        scenario(
            unit("hero", stats={"resistances": {"fire": 25}}, skills=["slash"]),
            {
                "id": "grunt_1",
                "unit": "grunt",
                "team": "opponent",
                "position": [1, 0],
                "facing": "left",
                "hp": 20,
                "readiness": 30,
                "boss": True,
                "skills": ["slash"],
                "passives": ["thorns"],
                "resources": {"focus": {"start": 2, "per_turn": 0}},
            },
            reserve=[unit("ghost", "opponent", at=None, name="Ghost")],
            variables={"gates": 2},
            objectives=[
                {
                    "id": "hunt",
                    "result": "victory",
                    "text": "Win",
                    "condition": {"unit_state": "ko", "of": "grunt_1"},
                }
            ],
            direction=[
                reaction(
                    "battle_started",
                    to(None, {"type": "enter", "unit": "ghost", "cell": [4, 4]}),
                )
            ],
        ),
        elements=[{"id": "fire", "name": "Fire"}],
        resources=[
            {"id": "focus", "name": "Focus", "max": 5, "start": 0, "per_turn": 1}
        ],
        statuses=[
            {
                "id": "chilled",
                "name": "Chilled",
                "charges": 3,
                "group": "cold",
                "skips_turn": True,
                "modifiers": [{"stat": "speed", "op": "add", "value": -10}],
            }
        ],
        passives=[
            {
                "id": "thorns",
                "name": "Thorns",
                "reactions": [
                    reaction(
                        {"event": "hit_taken", "cause": {"relation": ["enemy"]}},
                        to("cause", {"type": "damage", "power": 20}),
                    )
                ],
            }
        ],
        skills=[
            skill(
                "slash",
                enemies({"type": "damage", "power": 100}),
                max_distance=3,
                costs=[{"resource": "focus", "amount": 1}],
                free=True,
                charge_speed=50,
                vertical_range=2,
                area={"shape": "cross", "radius": 2, "vertical": 1},
            ),
            skill(
                "storm",
                {
                    "to": "cells",
                    "effect": {"type": "create_zone", "zone": "mud", "turns": 2},
                },
                max_distance=5,
                area={"shape": "all"},
            ),
        ],
        zones=[
            {
                "id": "mud",
                "name": "Mud",
                "move_cost": 2,
                "reactions": [
                    reaction("step", to("subject", {"type": "lose_hp", "amount": 1}))
                ],
            }
        ],
        units=[
            {
                "id": "grunt",
                "name": "Grunt",
                "stats": stats(dodge_chance=10, resistances={"fire": -50}),
                "skills": ["slash"],
                "passives": ["thorns"],
                "resources": {"focus": {"max": 3}},
            }
        ],
    )


def test_a_reaction_reads_as_a_sentence():
    poison = catalog.statuses["poison"]
    assert describe_reaction(poison.reactions[0], name) == (
        "When its turn starts, the bearer loses 5% of its maximum HP."
    )


def test_a_modifier_with_a_condition():
    door = catalog.passives["at_deaths_door"]
    assert describe_modifier(door.modifiers[0], name) == (
        "Outgoing damage ×150% while the bearer's HP is below 10%."
    )


def test_a_resource_summary():
    assert summarize(catalog.resources["ap"], name) == (
        "Up to 10, starts at 3, +1 each turn. Every unit has it."
    )


def test_a_skill_summary_names_the_element_and_the_reach():
    assert summarize(catalog.skills["fireball"], name) == (
        "Deals Fire damage at 250% of attack to an enemy within 10 cells."
    )


def test_every_example_definition_and_entry_has_a_sentence():
    seen = 0
    for each in (EXAMPLES, load_catalog([FIXTURES]), rich_catalog()):
        for kind in KINDS:
            for id, definition in getattr(each, kind).items():
                namer = catalog_namer(each)
                if kind == "scenarios":
                    namer = with_units(namer, definition)
                data = definition.model_dump(
                    mode="json", by_alias=True, exclude_unset=True
                )
                entries = describe_entries(kind, data, namer)
                assert None not in entries.values(), (kind, id)
                for sentence in [summarize(definition, namer), *entries.values()]:
                    assert sentence and sentence.endswith("."), (kind, id, sentence)
                    assert "_" not in sentence, f"an id is written raw: {sentence}"
                    seen += 1
    assert seen > 100


def test_an_entry_that_does_not_validate_has_no_sentence():
    data = {
        "effects": [
            {"effect": {"type": "damage"}},
            {"sides": ["enemy"], "effect": {"type": "heal", "amount": 5}},
        ]
    }
    entries = describe_entries("skills", data, name)
    assert entries["effects[0]"] is None
    assert entries["effects[1]"] == "Heals an enemy by 5 HP."
    assert describe_entries("skills", {"effects": 3}, name) == {}


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"effects": None, "costs": "ap"},
        {"effects": [3, None, "x", [], {"effect": 1}], "costs": [{"amount": "2"}]},
        {"effects": [{"sides": ["enemy"], "effect": {"type": "heal", "amount": 5.0}}]},
    ],
)
def test_bad_data_never_raises_and_never_gets_a_sentence(data):
    entries = describe_entries("skills", data, name)
    assert all(sentence is None for sentence in entries.values())


def test_every_list_of_every_kind_is_described_entry_by_entry():
    assert set(ENTRY_LISTS) == set(KINDS)
    data = {
        "units": [{"id": "a", "team": "player"}],
        "reserve": [{"id": "b", "team": "opponent"}],
        "objectives": [
            {
                "id": "o",
                "result": "draw",
                "text": "t",
                "condition": {"all": []},
            }
        ],
        "direction": [reaction("any", to("bearer", {"type": "extra_turn"}))],
        "modifiers": [{"stat": "attack", "op": "add", "value": 1}],
        "reactions": [reaction("any", to("bearer", {"type": "extra_turn"}))],
        "effects": [{"sides": ["self"], "effect": {"type": "extra_turn"}}],
        "costs": [{"resource": "ap", "amount": 1}],
    }
    for kind, fields in ENTRY_LISTS.items():
        entries = describe_entries(kind, data, name)
        assert set(entries) == {f"{field}[0]" for field in fields}, kind
        assert all(entries.values()), kind


def test_reserved_words_and_ids_of_units():
    assert [name("who", word) for word in sorted(RESERVED_WHO)] == [
        "the bearer",
        "the cause",
        "the other",
        "the subject",
    ]
    assert name("who", "ramza") == "ramza"
    assert name("skills", "fireball") == "Fireball"
    assert name("skills", "unknown") == "unknown"
    named = with_units(name, catalog.scenarios["wiegraf"])
    assert named("who", "ramza") == "Ramza"
    assert named("unit", "wiegraf") == "Wiegraf"
    assert named("who", "bearer") == "the bearer"
    assert named("skills", "attack") == "Attack"


def test_units_without_a_name_take_that_of_their_model_or_their_id():
    each = rich_catalog()
    named = with_units(catalog_namer(each), each.scenarios["test"])
    assert named("who", "grunt_1") == "Grunt"
    assert named("who", "hero") == "Hero"
    assert named("unit", "ghost") == "Ghost"


EFFECTS = [
    (
        {"type": "damage", "power": 80, "element": "fire"},
        "Deals Fire damage at 80% of attack to the cause.",
    ),
    (
        {"type": "damage", "max_hp_percent": 10},
        "Deals physical damage to the cause equal to 10% of its maximum HP.",
    ),
    ({"type": "lose_hp", "amount": 7}, "The cause loses 7 HP."),
    (
        {"type": "heal", "max_hp_percent": 25},
        "Heals the cause by 25% of its maximum HP.",
    ),
    ({"type": "revive", "amount": 7}, "Revives the cause with 7 HP."),
    (
        {"type": "apply_status", "status": "poison", "turns": 3},
        "Applies Poison to the cause for 3 turns.",
    ),
    (
        {"type": "apply_status", "status": "poison", "turns": None, "charges": 2},
        "Applies Poison to the cause permanently with 2 charges.",
    ),
    (
        {"type": "remove_status", "status": "poison"},
        "Removes Poison from the cause.",
    ),
    (
        {"type": "remove_charges", "status": "poison", "amount": 1},
        "Removes 1 charge of Poison from the cause.",
    ),
    (
        {"type": "create_zone", "zone": "mud", "turns": 1},
        "Creates mud on the cell of the cause for 1 turn.",
    ),
    (
        {"type": "gain_resource", "resource": "ap", "amount": 2},
        "Gives the cause 2 AP.",
    ),
    (
        {"type": "lose_resource", "resource": "ap", "amount": 2},
        "Takes 2 AP from the cause.",
    ),
    (
        {"type": "set_resource", "resource": "break", "value": 0},
        "Sets the cause's Break to 0.",
    ),
    (
        {"type": "delay_turn", "percent": 30},
        "Delays the next turn of the cause by 30% of a turn.",
    ),
    (
        {"type": "advance_turn", "percent": 30},
        "Brings forward the next turn of the cause by 30% of a turn.",
    ),
    ({"type": "extra_turn"}, "Gives the cause an extra turn."),
    ({"type": "cancel_charging"}, "Cancels the actions the cause is charging."),
    ({"type": "exit", "reason": "fled"}, "Makes the cause leave the battle (fled)."),
    ({"type": "use_skill", "skill": "fireball"}, "Uses Fireball on the cause."),
    ({"type": "give_skill", "skill": "fireball"}, "Teaches the cause Fireball."),
    (
        {"type": "take_skill", "skill": "fireball"},
        "Takes Fireball away from the cause.",
    ),
]
NO_RECIPIENT = [
    ({"type": "reduce_hit", "percent": 30}, "Reduces the hit by 30%."),
    ({"type": "cancel_hit"}, "Cancels the hit."),
    (
        {
            "type": "dialogue",
            "lines": [
                {"speaker": "bearer", "text": "Ouch"},
                {"speaker": "Narrator", "text": "..."},
            ],
        },
        'The bearer says "Ouch" and Narrator says "...".',
    ),
    (
        {"type": "enter", "unit": "ghost", "cell": [1, 2], "readiness": 50},
        "Brings ghost into the battle at (1, 2) with readiness 50.",
    ),
    ({"type": "enter", "unit": "ghost"}, "Brings ghost into the battle."),
    (
        {"type": "set_objective", "objective": "hunt", "active": False},
        "Turns the objective hunt off.",
    ),
    (
        {"type": "set_variable", "variable": "gates", "value": 3},
        "Sets the variable gates to 3.",
    ),
    (
        {"type": "add_variable", "variable": "gates", "amount": 2},
        "Adds 2 to the variable gates.",
    ),
    (
        {"type": "add_variable", "variable": "gates", "amount": -2},
        "Subtracts 2 from the variable gates.",
    ),
]


@pytest.mark.parametrize(("effect", "sentence"), EFFECTS)
def test_every_effect_that_acts_on_a_unit_has_its_sentence(effect, sentence):
    assert say(effect, "cause") == sentence


@pytest.mark.parametrize(("effect", "sentence"), NO_RECIPIENT)
def test_every_effect_that_acts_on_nobody_has_its_sentence(effect, sentence):
    assert say(effect, None) == sentence


def test_a_chance_and_a_condition_follow_the_effect():
    sentence = say(
        {"type": "heal", "amount": 5},
        chance=40,
        **{"if": {"has_status": "burn", "of": "other"}},
    )
    assert (
        sentence == "Heals the bearer by 5 HP with a 40% chance if the other has Burn."
    )


@pytest.mark.parametrize(
    ("entry", "sentence"),
    [
        (
            {"sides": ["self", "ally"], "effect": {"type": "heal", "amount": 5}},
            "Heals the user or an ally by 5 HP.",
        ),
        (
            {
                "sides": ["ally"],
                "alive": False,
                "effect": {"type": "revive", "amount": 5},
            },
            "Revives an ally that is knocked out with 5 HP.",
        ),
        (
            {
                "to": "cells",
                "effect": {"type": "create_zone", "zone": "mud", "turns": None},
            },
            "Creates mud on the cells it covers permanently.",
        ),
        (
            {"to": "user", "effect": {"type": "extra_turn"}},
            "Gives the user an extra turn.",
        ),
    ],
)
def test_a_skill_entry_says_who_it_reaches(entry, sentence):
    assert (
        describe_effect_entry(SkillEffectEntry.model_validate(entry), name) == sentence
    )


@pytest.mark.parametrize(
    ("condition", "clause"),
    [
        ({"all": []}, "always"),
        ({"any": []}, "never"),
        (
            {
                "all": [
                    {
                        "any": [
                            {"has_status": "burn", "of": "bearer"},
                            {"has_status": "mark", "of": "bearer"},
                        ]
                    },
                    {"not": {"unit_state": "ko", "of": "other"}},
                    {"all": [{"unit_state": "on_field", "of": "boss"}]},
                ]
            },
            (
                "(the bearer has Burn or the bearer has Mark), "
                "(it is not true that the other is knocked out) and boss is on the field"
            ),
        ),
        (
            {
                "not": {
                    "all": [
                        {"has_status": "burn", "of": "bearer"},
                        {"has_status": "mark", "of": "bearer"},
                    ]
                }
            },
            "it is not true that (the bearer has Burn and the bearer has Mark)",
        ),
        (
            {"not": {"all": [{"has_status": "burn", "of": "bearer"}]}},
            "it is not true that the bearer has Burn",
        ),
        (
            {
                "compare": {"quantity": "resource", "resource": "ap", "of": "bearer"},
                "op": ">=",
                "value": 2,
            },
            "the bearer's AP is at least 2",
        ),
        (
            {
                "compare": {
                    "quantity": "resource",
                    "resource": "break",
                    "of": "bearer",
                    "percent": True,
                },
                "op": "=",
                "value": 100,
            },
            "the bearer's Break is 100%",
        ),
        (
            {
                "compare": {"quantity": "charges", "status": "poison", "of": "cause"},
                "op": ">",
                "value": 0,
            },
            "the number of charges of Poison on the cause is above 0",
        ),
        (
            {
                "compare": {"quantity": "charging", "of": "bearer"},
                "op": ">",
                "value": 0,
            },
            "the number of actions the bearer is charging is above 0",
        ),
        (
            {
                "compare": {"quantity": "variable", "variable": "gates"},
                "op": "<=",
                "value": 2,
            },
            "the variable gates is at most 2",
        ),
        (
            {"compare": {"quantity": "turns"}, "op": ">", "value": 5},
            "the number of turns started in the battle is above 5",
        ),
        (
            {"compare": {"quantity": "turns", "of": "bearer"}, "op": "<", "value": 5},
            "the number of turns the bearer has started is below 5",
        ),
        (
            {
                "compare": {"quantity": "count", "team": "opponent"},
                "op": "=",
                "value": 0,
            },
            "the number of opponent units on the field is 0",
        ),
        (
            {
                "compare": {
                    "quantity": "count",
                    "sides": ["ally", "enemy"],
                    "state": "ko",
                    "cells": [[1, 1], [2, 2]],
                },
                "op": ">=",
                "value": 1,
            },
            "the number of allies or enemies knocked out standing on (1, 1) or (2, 2) is at least 1",
        ),
        (
            {"compare": {"quantity": "elevation_diff"}, "op": ">", "value": 1},
            "the elevation of the bearer above the other is above 1",
        ),
        ({"unit_state": "reserve", "of": "boss"}, "boss is in the reserve"),
        ({"unit_state": "exited", "of": "other"}, "the other has left the battle"),
        (
            {"relation": ["self", "enemy"]},
            "the other is the bearer itself or an enemy of the bearer",
        ),
        ({"hit": {}}, "there is a hit"),
        (
            {
                "hit": {
                    "skill": "fireball",
                    "tag": "reaction",
                    "critical": False,
                    "element": "fire",
                    "from": ["front", "back"],
                }
            },
            (
                "the hit is from Fireball, is made by a reaction, comes from the front "
                "or back, is not critical and deals Fire damage"
            ),
        ),
        (
            {"hit": {"critical": True, "element": "physical"}},
            "the hit is critical and deals physical damage",
        ),
    ],
)
def test_conditions_read_as_clauses(condition, clause):
    assert describe_condition(CONDITION.validate_python(condition), name) == clause


@pytest.mark.parametrize(
    ("modifier", "sentence"),
    [
        (
            {"stat": "resistance.fire", "op": "add", "value": -25},
            "Fire resistance -25%.",
        ),
        ({"stat": "dodge_chance", "op": "add", "value": 10}, "Dodge chance +10%."),
        (
            {"stat": "movement_range", "op": "add", "value": 1},
            "Movement range +1 cell.",
        ),
        ({"stat": "jump", "op": "add", "value": -2}, "Jump -2 cells."),
        ({"stat": "max_hp", "op": "add", "value": 20}, "Max HP +20."),
        ({"stat": "attack", "op": "mul", "value": 130}, "Attack ×130%."),
        (
            {
                "stat": "attack",
                "op": "add",
                "value": 10,
                "per": {"quantity": "resource", "resource": "ap", "of": "bearer"},
                "if": {"has_status": "burn", "of": "bearer"},
            },
            "Attack +10 × the bearer's AP while the bearer has Burn.",
        ),
    ],
)
def test_modifiers_say_the_change_with_its_unit(modifier, sentence):
    assert describe_modifier(ModifierDef.model_validate(modifier), name) == sentence


def test_every_event_a_trigger_can_listen_to_has_a_line():
    for event in sorted(TRIGGER_EVENTS):
        sentence = when({"event": event})
        assert sentence.startswith("When ")
        assert sentence.endswith(", gives the bearer an extra turn.")


@pytest.mark.parametrize(
    ("trigger", "line"),
    [
        ({"event": "turn_started"}, "When someone's turn starts"),
        ({"event": "turn_started", "role": "subject"}, "When its turn starts"),
        ({"event": "battle_started"}, "When the battle starts"),
        (
            {
                "event": "hit_taken",
                "cause": {"relation": ["enemy"]},
                "skill": "fireball",
            },
            "When it takes a hit from a unit that is an enemy of the bearer with Fireball",
        ),
        (
            {"event": "hit_dealt", "subject": {"unit": "boss"}},
            "When it deals a hit to boss",
        ),
        (
            {
                "event": "skill_used",
                "role": "cause",
                "skill": "fireball",
                "recipient": {"unit": "boss"},
            },
            "When it uses Fireball on boss",
        ),
        (
            {
                "event": "skill_used",
                "skill": "fireball",
                "recipient": {"relation": ["self"]},
            },
            "When someone uses Fireball on the bearer itself",
        ),
        (
            {
                "event": "skill_used",
                "recipient": {"relation": ["ally", "enemy"]},
            },
            "When someone uses a skill on an ally of the bearer or an enemy of the bearer",
        ),
        (
            {
                "event": "skill_used",
                "recipient": {"unit": "boss", "team": "opponent"},
            },
            "When someone uses a skill on boss of the opponent team",
        ),
        (
            {"event": "skill_used", "recipient": {"team": "player"}},
            "When someone uses a skill on a unit of the player team",
        ),
        (
            {"event": "knocked_out", "role": "subject", "cause": {"team": "opponent"}},
            "When it is knocked out by a unit of the opponent team",
        ),
        (
            {"event": "hit_concluded", "role": "cause", "outcome": "evaded"},
            "When a hit by it on someone concludes as evaded",
        ),
        (
            {"event": "unit_exited", "reason": "fled"},
            'When someone leaves the battle for the reason "fled"',
        ),
        (
            {"event": "status_applied", "role": "subject", "status": "burn"},
            "When it gets Burn",
        ),
        (
            {"event": "resource_changed", "role": "subject", "resource": "break"},
            "When its amount of Break changes",
        ),
        ({"event": "any", "role": "cause"}, "When something happens because of it"),
    ],
)
def test_a_trigger_names_the_event_and_who_takes_part(trigger, line):
    assert when(trigger) == f"{line}, gives the bearer an extra turn."


def test_a_reaction_with_a_condition_a_limit_and_several_effects():
    data = reaction(
        "turn_started",
        to("bearer", {"type": "heal", "amount": 3}),
        to("other", {"type": "lose_hp", "amount": 3}),
        condition={"has_status": "burn", "of": "bearer"},
        limit="once_per_battle",
    )
    assert describe_reaction(ReactionDef.model_validate(data), name) == (
        "When someone's turn starts, if the bearer has Burn, heals the bearer by 3 HP "
        "and the other loses 3 HP, at most once per battle."
    )


def test_cost_objective_and_unit():
    assert describe_cost(Cost(resource="ap", amount=2), name) == "Spends 2 AP."
    objective = {
        "id": "hunt",
        "result": "defeat",
        "text": "Ramza must not fall",
        "condition": {"unit_state": "ko", "of": "ramza"},
        "active": False,
    }
    named = with_units(name, catalog.scenarios["wiegraf"])
    assert describe_objective(ObjectiveDef.model_validate(objective), named) == (
        "Defeat when Ramza is knocked out, once it is turned on."
    )
    ramza = catalog.scenarios["wiegraf"].units[0]
    assert describe_unit(ramza, name) == (
        "Ramza is a unit of the player team, at (3, 4), facing up, with max HP 100, "
        "attack 10, defence 0, speed 100 and movement range 4 cells, "
        "with the skill Attack."
    )


def test_a_unit_from_a_model_says_what_it_changes():
    each = rich_catalog()
    grunt = each.scenarios["test"].units[1]
    assert describe_unit(grunt, catalog_namer(each)) == (
        "Grunt is a boss of the opponent team, at (1, 0), facing left, starting with "
        "20 HP, starting with readiness 30, with the skill Slash, the passive "
        "Thorns and the resource Focus (starts at 2, +0 each turn)."
    )
    ghost = each.scenarios["test"].reserve[0]
    assert describe_unit(ghost, catalog_namer(each)) == (
        "Ghost is a unit of the opponent team, with max HP 100, attack 10, defence 0, "
        "speed 100 and movement range 3 cells."
    )


def test_summaries_of_the_kinds_the_examples_lack():
    each = rich_catalog()
    name = catalog_namer(each)
    assert summarize(each.zones["mud"], name) == (
        "Stepping into it costs 2 movement points. It has 1 reaction."
    )
    assert summarize(each.statuses["chilled"], name) == (
        "A temporary condition with 1 modifier. Skips the turns of whoever has it, "
        'piles up to 3 charges and takes away the other statuses of the group "cold".'
    )
    assert summarize(each.units["grunt"], name) == (
        "A unit with max HP 100, attack 10, defence 0, speed 100, movement range 3 "
        "cells, dodge chance 10% and Fire resistance -50%. It has the skill Slash, "
        "the passive Thorns and the resource Focus (up to 3)."
    )
    assert summarize(each.skills["slash"], name) == (
        "Deals physical damage at 100% of attack to an enemy within 3 cells. "
        "It costs 1 Focus, does not use up the action of the turn, charges at speed "
        "50 before it resolves, covers a cross reaching 2 cells from the aimed one, "
        "covers only cells within 1 level of elevation of the aimed one and aims only "
        "at cells within 2 levels of elevation of the user."
    )
    assert summarize(each.skills["storm"], name) == (
        "Creates Mud on the cells it covers for 2 turns within 5 cells. "
        "It covers the whole battle."
    )
    assert summarize(each.scenarios["test"], name) == (
        "A battle on a 5 by 5 board with 2 units that ends in a draw after 1000 "
        "turns. It also has 1 unit in reserve, 1 objective, 1 variable and 1 "
        "direction reaction."
    )
    assert summarize(each.elements["fire"], name) == (
        "A kind of damage that units can resist or be weak to."
    )


def test_a_gridless_scenario_and_a_bare_status_and_passive():
    each = make_catalog(
        scenario(unit("a", at=None), gridless=True, turn_limit=1),
        statuses=[{"id": "plain", "name": "Plain"}],
        passives=[{"id": "idle", "name": "Idle"}],
    )
    name = catalog_namer(each)
    assert summarize(each.scenarios["test"], name) == (
        "A battle without a grid with 1 unit that ends in a draw after 1 turn."
    )
    assert summarize(each.statuses["plain"], name) == (
        "A temporary condition that does nothing by itself."
    )
    assert summarize(each.passives["idle"], name) == (
        "A permanent trait that does nothing by itself."
    )


def test_the_definitions_of_any_other_type_are_refused():
    with pytest.raises(TypeError):
        summarize(Cost(resource="ap", amount=1), name)  # type: ignore[arg-type]
