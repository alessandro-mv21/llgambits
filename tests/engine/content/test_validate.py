import pytest

from src.engine.content.errors import ContentError, ContentErrors
from src.engine.content.refs import referenced_content
from src.engine.content.units import ResourceSpec, UnitProblem, resolve_unit
from src.engine.defs.content import ResourcePatch
from tests.engine.helpers import (
    enemies,
    grid,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)
from tests.engine.helpers import (
    stats as stats_of,
)

HEAL = {"type": "heal", "amount": 5}
MARK = {"id": "mark", "name": "Mark"}
AP = {"id": "ap", "name": "AP", "max": 10, "start": 3, "per_turn": 1, "all_units": True}
GOAL = {
    "id": "win",
    "result": "victory",
    "text": "Win",
    "condition": {"unit_state": "ko", "of": "a"},
}
BALL = {"shape": "ball", "radius": 1}
S = "scenarios/test.json"


def given(**content: list[dict] | dict) -> dict:
    """The contents of a case, by kind: arguments of `make_catalog`."""
    return content


def say_when(condition: dict) -> list[dict]:
    return [reaction("battle_started", to(None, say("x")), condition=condition)]


CASES = [
    (
        given(scenario=scenario(unit("a", skills=["nope"]))),
        S,
        "units[0].skills[0]",
        'unknown skill "nope"',
    ),
    (
        given(
            skills=[
                skill(
                    "s", enemies({"type": "apply_status", "status": "nope", "turns": 1})
                )
            ]
        ),
        "skills/s.json",
        "effects[0].effect.status",
        'unknown status "nope"',
    ),
    (
        given(
            skills=[
                skill("s", enemies(HEAL), costs=[{"resource": "mana", "amount": 1}])
            ]
        ),
        "skills/s.json",
        "costs[0].resource",
        'unknown resource "mana"',
    ),
    (
        given(
            skills=[
                skill("s", enemies({"type": "damage", "power": 100, "element": "ice"}))
            ]
        ),
        "skills/s.json",
        "effects[0].effect.element",
        'unknown element "ice"',
    ),
    (
        given(scenario=scenario(unit("a", stats={"resistances": {"ice": 10}}))),
        S,
        "units[0].stats.resistances.ice",
        'unknown element "ice"',
    ),
    (
        given(
            passives=[
                {
                    "id": "p",
                    "name": "P",
                    "modifiers": [{"stat": "resistance.ice", "op": "add", "value": 5}],
                }
            ]
        ),
        "passives/p.json",
        "modifiers[0].stat",
        'unknown element "ice"',
    ),
    (
        given(
            statuses=[MARK],
            scenario=scenario(
                unit("a"), direction=say_when({"has_status": "mark", "of": "bearer"})
            ),
        ),
        S,
        "direction[0].condition.of",
        "needs a bearer",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                objectives=[
                    GOAL
                    | {
                        "condition": {
                            "compare": {"quantity": "count", "sides": ["enemy"]},
                            "op": "=",
                            "value": 0,
                        }
                    }
                ],
            )
        ),
        S,
        "objectives[0].condition.compare.sides",
        "needs a bearer",
    ),
    (
        given(
            statuses=[MARK],
            skills=[
                skill(
                    "s", enemies(HEAL, **{"if": {"has_status": "mark", "of": "cause"}})
                )
            ],
        ),
        "skills/s.json",
        "effects[0].if.of",
        "only in reactions",
    ),
    (
        given(
            passives=[
                {
                    "id": "p",
                    "name": "P",
                    "reactions": [
                        reaction(
                            "turn_started",
                            to(
                                None,
                                {"type": "set_variable", "variable": "v", "value": 1},
                            ),
                        )
                    ],
                }
            ]
        ),
        "passives/p.json",
        "reactions[0].effects[0].effect",
        "only in the scenario direction",
    ),
    (
        given(
            passives=[
                {
                    "id": "p",
                    "name": "P",
                    "reactions": [
                        reaction(
                            "damage", to(None, {"type": "reduce_hit", "percent": 30})
                        )
                    ],
                }
            ]
        ),
        "passives/p.json",
        "reactions[0].effects[0].effect",
        "hit_incoming",
    ),
    (
        given(
            skills=[skill("s", enemies(HEAL))],
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction(
                        "battle_started", to("a", {"type": "use_skill", "skill": "s"})
                    )
                ],
            ),
        ),
        S,
        "direction[0].effects[0].effect",
        "needs a bearer",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction({"event": "damage", "role": "subject"}, to(None, say("x")))
                ],
            )
        ),
        S,
        "direction[0].trigger.role",
        "needs a bearer",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction(
                        {"event": "damage", "subject": {"relation": ["enemy"]}},
                        to(None, say("x")),
                    )
                ],
            )
        ),
        S,
        "direction[0].trigger.subject.relation",
        "needs a bearer",
    ),
    (
        given(
            statuses=[MARK],
            skills=[
                skill(
                    "s",
                    enemies(
                        {
                            "type": "apply_status",
                            "status": "mark",
                            "turns": 1,
                            "charges": 2,
                        }
                    ),
                )
            ],
        ),
        "skills/s.json",
        "effects[0].effect.charges",
        'status "mark" has no charges',
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction(
                        "battle_started", to("a", {"type": "damage", "power": 100})
                    )
                ],
            )
        ),
        S,
        "direction[0].effects[0].effect.power",
        "needs a source",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=say_when(
                    {
                        "compare": {"quantity": "variable", "variable": "phase"},
                        "op": "=",
                        "value": 1,
                    }
                ),
            )
        ),
        S,
        "direction[0].condition.compare.variable",
        'unknown variable "phase"',
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction(
                        "battle_started",
                        to(
                            None,
                            {
                                "type": "set_objective",
                                "objective": "nope",
                                "active": False,
                            },
                        ),
                    )
                ],
            )
        ),
        S,
        "direction[0].effects[0].effect.objective",
        'unknown objective "nope"',
    ),
    (
        given(
            statuses=[MARK],
            passives=[
                {
                    "id": "p",
                    "name": "P",
                    "reactions": [
                        reaction(
                            "damage",
                            to("bearer", HEAL),
                            condition={"has_status": "mark", "of": "froggit"},
                        )
                    ],
                }
            ],
            scenario=scenario(unit("a", passives=["p"])),
        ),
        "passives/p.json",
        "reactions[0].condition.of",
        'unknown unit "froggit" in scenario "test"',
    ),
    (
        given(
            scenario=scenario(unit("a"), reserve=[unit("r", team="opponent", at=None)])
        ),
        S,
        "objectives",
        "reserve needs objectives",
    ),
    (
        given(scenario=scenario(unit("a"), unit("a", at=(1, 0)))),
        S,
        "units[1].id",
        'duplicate unit "a"',
    ),
    (
        given(scenario=scenario(unit("a"), unit("b"))),
        S,
        "units[1].position",
        "occupied",
    ),
    (
        given(scenario=scenario(unit("a", at=(9, 9)))),
        S,
        "units[0].position",
        "outside the board",
    ),
    (
        given(scenario=scenario(unit("a"), board=grid(obstacles=[[0, 0]]))),
        S,
        "units[0].position",
        "obstacle",
    ),
    (
        given(scenario=scenario(unit("a", at=None))),
        S,
        "units[0].position",
        "needs a position",
    ),
    (
        given(scenario=scenario(unit("a", stats={"movement_range": None}))),
        S,
        "units[0].stats.movement_range",
        "needed on a grid",
    ),
    (
        given(
            scenario=scenario(
                {
                    "id": "a",
                    "team": "player",
                    "position": [0, 0],
                    "stats": {"max_hp": 10},
                }
            )
        ),
        S,
        "units[0].stats.attack",
        "required without a unit model",
    ),
    (given(scenario=scenario(unit("a", hp=200))), S, "units[0].hp", "above max_hp"),
    (
        given(
            resources=[AP],
            scenario=scenario(unit("a", resources={"ap": {"start": 11}})),
        ),
        S,
        "units[0].resources.ap.start",
        "above max",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                reserve=[unit("r", team="opponent", at=None)],
                objectives=[GOAL],
                direction=[
                    reaction("battle_started", to(None, {"type": "enter", "unit": "r"}))
                ],
            )
        ),
        S,
        "direction[0].effects[0].effect.cell",
        "needed on a grid",
    ),
    # Review Focus 5: contenuti da griglia in uno scenario senza griglia
    (
        given(
            skills=[skill("blast", enemies(HEAL), area=BALL)],
            scenario=scenario(unit("a", at=None, skills=["blast"]), gridless=True),
        ),
        S,
        "units[0].skills[0]",
        "needs a grid",
    ),
    (
        given(
            skills=[skill("blast", enemies(HEAL), area=BALL)],
            scenario=scenario(
                unit("a", at=None),
                gridless=True,
                direction=[
                    reaction(
                        "battle_started",
                        to("a", {"type": "give_skill", "skill": "blast"}),
                    )
                ],
            ),
        ),
        S,
        "direction[0].effects[0].effect.skill",
        "needs a grid",
    ),
    (
        given(
            scenario=scenario(
                unit("a", at=None),
                gridless=True,
                objectives=[
                    GOAL
                    | {
                        "condition": {
                            "compare": {
                                "quantity": "count",
                                "team": "player",
                                "cells": [[0, 0]],
                            },
                            "op": "=",
                            "value": 0,
                        }
                    }
                ],
            )
        ),
        S,
        "objectives[0].condition.compare.cells",
        "needs a grid",
    ),
    (
        given(scenario=scenario(unit("a"), gridless=True)),
        S,
        "units[0].position",
        "no grid",
    ),
]


CREATE_FIRE = {
    "to": "cells",
    "effect": {"type": "create_zone", "zone": "fire", "turns": 2},
}
ON_THE_GRID = grid(zones=[{"zone": "fire", "cell": [1, 1], "turns": None}])


MORE_CASES = [
    (
        given(
            scenario=scenario(
                unit("a"),
                objectives=[
                    GOAL
                    | {
                        "condition": {
                            "compare": {"quantity": "elevation_diff"},
                            "op": ">",
                            "value": 0,
                        }
                    }
                ],
            )
        ),
        S,
        "objectives[0].condition.compare.quantity",
        "needs a bearer",
    ),
    (
        given(
            scenario=scenario(unit("a"), direction=say_when({"relation": ["enemy"]}))
        ),
        S,
        "direction[0].condition.relation",
        "needs a bearer",
    ),
    (
        given(
            scenario=scenario(
                unit("a"), direction=[reaction("hit_dealt", to(None, say("x")))]
            )
        ),
        S,
        "direction[0].trigger.event",
        "needs a bearer",
    ),
    (
        given(
            statuses=[MARK],
            scenario=scenario(
                unit("a"),
                objectives=[
                    GOAL | {"condition": {"has_status": "mark", "of": "subject"}}
                ],
            ),
        ),
        S,
        "objectives[0].condition.of",
        "only in reactions",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                objectives=[GOAL | {"condition": {"unit_state": "ko", "of": "other"}}],
            )
        ),
        S,
        "objectives[0].condition.of",
        '"other" needs an event',
    ),
    (
        given(
            statuses=[MARK],
            skills=[
                skill(
                    "s",
                    enemies({"type": "remove_charges", "status": "mark", "amount": 1}),
                )
            ],
        ),
        "skills/s.json",
        "effects[0].effect.status",
        'status "mark" has no charges',
    ),
    (
        given(
            zones=[
                {
                    "id": "fire",
                    "name": "Fire",
                    "reactions": [
                        reaction(
                            "turn_closing",
                            to("subject", {"type": "use_skill", "skill": "s"}),
                        )
                    ],
                }
            ],
            skills=[skill("s", enemies(HEAL))],
            scenario=scenario(unit("a"), board=ON_THE_GRID),
        ),
        "zones/fire.json",
        "reactions[0].effects[0].effect",
        "use_skill needs a bearer",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                reserve=[unit("r", team="opponent", at=(2, 2))],
                objectives=[GOAL],
            )
        ),
        S,
        "reserve[0].position",
        "a reserve unit has no position",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                reserve=[unit("r", team="opponent", at=None)],
                objectives=[GOAL],
                direction=[
                    reaction(
                        "battle_started",
                        to(None, {"type": "enter", "unit": "r", "cell": [9, 9]}),
                    )
                ],
            )
        ),
        S,
        "direction[0].effects[0].effect.cell",
        "outside the board",
    ),
    (
        given(
            scenario=scenario(
                unit("a", at=None),
                gridless=True,
                direction=[
                    reaction(
                        "battle_started",
                        to(None, {"type": "enter", "unit": "a", "cell": [1, 1]}),
                    )
                ],
            )
        ),
        S,
        "direction[0].effects[0].effect.cell",
        "needs a grid",
    ),
    (
        given(
            skills=[skill("s", {"to": "cells", "effect": CREATE_FIRE["effect"]})],
            zones=[{"id": "fire", "name": "Fire"}],
            scenario=scenario(unit("a", at=None, skills=["s"]), gridless=True),
        ),
        S,
        "units[0].skills[0]",
        "needs a grid",
    ),
    (
        given(
            scenario=scenario(
                unit("a"),
                direction=[
                    reaction(
                        {
                            "event": "skill_used",
                            "recipient": {"unit": "zz"},
                            "cause": {"unit": "yy"},
                        },
                        to(None, say("x")),
                    )
                ],
            )
        ),
        S,
        "direction[0].trigger.recipient.unit",
        'unknown unit "zz" in scenario "test"',
    ),
    (
        given(scenario=scenario(unit("a"), unit("b", unit="ghost", at=(1, 0)))),
        S,
        "units[1].unit",
        'unknown unit model "ghost"',
    ),
]


@pytest.mark.parametrize(("content", "path", "field", "fragment"), CASES + MORE_CASES)
def test_reference_and_context_errors(content, path, field, fragment):
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**content)
    found = [e for e in raised.value.errors if (e.path, e.field) == (path, field)]
    assert found and fragment in found[0].reason, [str(e) for e in raised.value.errors]


def test_unit_models_are_overridden_field_by_field():
    goblin = {
        "id": "goblin",
        "name": "Goblin",
        "skills": ["attack"],
        "resources": {"ap": {"max": 6}},
        "stats": {
            "max_hp": 60,
            "attack": 12,
            "defence": 3,
            "speed": 90,
            "movement_range": 4,
        },
    }
    brk = {"id": "break", "name": "Break", "max": 10, "start": 0, "per_turn": 0}
    catalog = make_catalog(
        resources=[AP, brk],
        units=[goblin],
        skills=[skill("attack", enemies(HEAL))],
        scenario=scenario(
            unit("a"),
            {
                "id": "goblin_2",
                "unit": "goblin",
                "team": "opponent",
                "position": [3, 1],
                "stats": {"max_hp": 80},
                "resources": {"ap": {"start": 2}, "break": {}},
            },
        ),
    )
    resolved = resolve_unit(catalog, catalog.scenarios["test"].units[1])
    assert (
        resolved.name,
        resolved.stats.max_hp,
        resolved.stats.attack,
        resolved.skills,
    ) == (
        "Goblin",
        80,
        12,
        ("attack",),
    )
    assert resolved.resources == {
        "ap": ResourceSpec(max=6, start=2, per_turn=1),
        "break": ResourceSpec(max=10, start=0, per_turn=0),
    }


def test_referenced_content_follows_references():
    burn = {"id": "burn", "name": "Burn"}
    catalog = make_catalog(
        statuses=[burn, MARK],
        skills=[
            skill(
                "attack",
                enemies({"type": "apply_status", "status": "burn", "turns": 3}),
            ),
            skill("unused", enemies(HEAL)),
        ],
        passives=[
            {
                "id": "p",
                "name": "P",
                "modifiers": [
                    {
                        "stat": "attack",
                        "op": "add",
                        "value": 1,
                        "if": {"has_status": "mark", "of": "other"},
                    }
                ],
            }
        ],
        scenario=scenario(unit("a", skills=["attack"], passives=["p"])),
    )
    found = referenced_content(catalog, "test")
    assert (found["statuses"], found["skills"], found["passives"]) == (
        ["burn", "mark"],
        ["attack"],
        ["p"],
    )


def errors_of(**content) -> list[str]:
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**content)
    return [str(e) for e in raised.value.errors]


def zone_heal(who: str) -> dict:
    return {
        "id": "fire",
        "name": "Fire",
        "reactions": [reaction("turn_closing", to(who, HEAL))],
    }


def test_a_zone_can_name_its_creator_only_if_a_unit_creates_it():
    created = make_catalog(
        zones=[zone_heal("bearer")],
        skills=[skill("s", CREATE_FIRE)],
        scenario=scenario(unit("a", skills=["s"])),
    )
    assert "fire" in created.zones
    placed = errors_of(
        zones=[zone_heal("bearer")], scenario=scenario(unit("a"), board=ON_THE_GRID)
    )
    assert placed == [
        (
            'zones/fire.json: reactions[0].effects[0].to: "bearer" needs a bearer, '
            "and a zone placed without a source has none"
        )
    ]


def test_a_zone_placed_without_a_source_still_has_roles_because_they_look_at_the_cell():
    def board_zone(trigger, who="subject"):
        return {
            "id": "fire",
            "name": "Fire",
            "reactions": [reaction(trigger, to(who, HEAL))],
        }

    for role in ("subject", "cause"):
        zone = board_zone({"event": "damage", "role": role}, who=role)
        catalog = make_catalog(
            zones=[zone], scenario=scenario(unit("a"), board=ON_THE_GRID)
        )
        assert "fire" in catalog.zones
    # What really needs a bearer stays an error: a relation to it, a hit it deals
    # or takes.
    rejected = [
        (
            {"event": "damage", "cause": {"relation": ["enemy"]}},
            "reactions[0].trigger.cause.relation: relation",
        ),
        ({"event": "hit_dealt"}, "reactions[0].trigger.event: hit_dealt"),
    ]
    for trigger, where in rejected:
        errors = errors_of(
            zones=[board_zone(trigger)],
            scenario=scenario(unit("a"), board=ON_THE_GRID),
        )
        why = "needs a bearer, and a zone placed without a source has none"
        assert errors == [f"zones/fire.json: {where} {why}"]


def test_a_zone_created_by_the_direction_has_no_source_either():
    power = {"type": "damage", "power": 50}
    fire = {
        "id": "fire",
        "name": "Fire",
        "reactions": [reaction("turn_closing", to("subject", power))],
    }
    make_catalog(zones=[fire], scenario=scenario(unit("a")))
    direction = [
        reaction(
            "battle_started",
            to("a", {"type": "create_zone", "zone": "fire", "turns": None}),
        )
    ]
    errors = errors_of(zones=[fire], scenario=scenario(unit("a"), direction=direction))
    assert [e.split(": ")[1] for e in errors] == [
        "reactions[0].effects[0].effect.power"
    ]


def applies(status: str, who: str) -> dict:
    """An effect entry of a reaction that gives `status` to `who`."""
    return to(who, {"type": "apply_status", "status": status, "turns": 2})


def creates(zone: str, who: str) -> dict:
    """An effect entry of a reaction that creates `zone` under `who`."""
    return to(who, {"type": "create_zone", "zone": zone, "turns": 2})


def holder(id: str, *entries: dict) -> dict:
    """A status or a zone that does `entries` when its subject starts a turn."""
    trigger = {"event": "turn_started", "role": "subject"}
    return {"id": id, "name": id, "reactions": [reaction(trigger, *entries)]}


BURN = holder("burn", to("bearer", {"type": "damage", "power": 50}))
TRAP = holder("trap", to("subject", {"type": "use_skill", "skill": "s"}))
NO_POWER = ContentError(
    "statuses/burn.json",
    "reactions[0].effects[0].effect.power",
    "power needs a source, and a status applied without a source has none",
)
NO_BEARER = ContentError(
    "zones/trap.json",
    "reactions[0].effects[0].effect",
    "use_skill needs a bearer, and a zone placed without a source has none",
)


def starts(*entries: dict) -> list[dict]:
    """A direction that does `entries` when the battle starts."""
    return [reaction("battle_started", *entries)]


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        # The direction gives the status.
        (
            given(
                statuses=[BURN],
                scenario=scenario(unit("a"), direction=starts(applies("burn", "a"))),
            ),
            NO_POWER,
        ),
        # A zone of the board gives it.
        (
            given(
                statuses=[BURN],
                zones=[holder("swamp", applies("burn", "subject"))],
                scenario=scenario(
                    unit("a"),
                    board=grid(
                        zones=[{"zone": "swamp", "cell": [2, 0], "turns": None}]
                    ),
                ),
            ),
            NO_POWER,
        ),
        # A zone the direction creates gives it.
        (
            given(
                statuses=[BURN],
                zones=[holder("pit", applies("burn", "subject"))],
                scenario=scenario(unit("a"), direction=starts(creates("pit", "a"))),
            ),
            NO_POWER,
        ),
        # A status without a source gives another one.
        (
            given(
                statuses=[BURN, holder("lit", applies("burn", "bearer"))],
                scenario=scenario(unit("a"), direction=starts(applies("lit", "a"))),
            ),
            NO_POWER,
        ),
        # A status without a source creates a zone, which has none either.
        (
            given(
                statuses=[holder("trapper", creates("trap", "bearer"))],
                zones=[TRAP],
                skills=[skill("s", enemies(HEAL))],
                scenario=scenario(unit("a"), direction=starts(applies("trapper", "a"))),
            ),
            NO_BEARER,
        ),
        # A skill gives the status with a source, the direction without.
        (
            given(
                statuses=[BURN],
                skills=[
                    skill(
                        "s",
                        enemies({"type": "apply_status", "status": "burn", "turns": 1}),
                    )
                ],
                scenario=scenario(
                    unit("a", skills=["s"]), direction=starts(applies("burn", "a"))
                ),
            ),
            NO_POWER,
        ),
    ],
    ids=[
        "direction",
        "board zone",
        "direction zone",
        "status status",
        "status zone",
        "both ways",
    ],
)
def test_a_status_applied_without_a_source_has_none_for_what_it_does(content, expected):
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**content)
    assert raised.value.errors == (expected,)


def test_a_status_only_applied_with_a_source_can_deal_damage_by_power():
    inflict = skill(
        "s", enemies({"type": "apply_status", "status": "burn", "turns": 1})
    )
    named = reaction(
        "turn_started",
        to("a", {"type": "remove_status", "status": "burn"}),
        condition={"has_status": "burn", "of": "a"},
    )
    catalog = make_catalog(
        statuses=[BURN],
        skills=[inflict],
        scenario=scenario(unit("a", skills=["s"]), direction=[named]),
    )
    assert "burn" in catalog.statuses


def test_a_status_without_a_source_still_has_a_bearer_that_uses_skills():
    catalog = make_catalog(
        statuses=[holder("rage", to("bearer", {"type": "use_skill", "skill": "s"}))],
        skills=[skill("s", enemies({"type": "damage", "power": 50}))],
        scenario=scenario(unit("a"), direction=starts(applies("rage", "a"))),
    )
    assert "rage" in catalog.statuses


@pytest.mark.parametrize("result", ["interrupted", "win", 3])
def test_a_wrong_result_says_the_results_there_are(result):
    bad = scenario(unit("a"), objectives=[GOAL | {"result": result}])
    with pytest.raises(ContentErrors) as raised:
        make_catalog(scenario=bad)
    assert raised.value.errors == (
        ContentError(
            S, "objectives[0].result", 'expected "victory", "defeat" or "draw"'
        ),
    )


def test_a_consistent_catalog_has_no_errors():
    status = {"id": "shield", "name": "Shield", "charges": 3}
    unit_model = {
        "id": "goblin",
        "name": "Goblin",
        "stats": stats_of(max_hp=60),
        "skills": ["attack"],
    }
    attack = skill(
        "attack",
        enemies({"type": "apply_status", "status": "shield", "turns": 1, "charges": 2}),
    )
    counter = {
        "id": "guard",
        "name": "Guard",
        "reactions": [
            reaction(
                {
                    "event": "hit_incoming",
                    "role": "subject",
                    "cause": {"relation": ["enemy"]},
                },
                to(None, {"type": "reduce_hit", "percent": 50}),
                to(
                    "other", {"type": "remove_charges", "status": "shield", "amount": 1}
                ),
            ),
            reaction(
                {"event": "hit_taken"},
                to("cause", {"type": "use_skill", "skill": "attack"}),
            ),
        ],
    }
    reserve = [unit("r", team="opponent", at=None)]
    direction = [
        reaction(
            "battle_started", to(None, {"type": "enter", "unit": "r", "cell": [4, 4]})
        ),
        reaction(
            "battle_started",
            to("r", {"type": "damage", "max_hp_percent": 10}),
            condition={"has_status": "shield", "of": "r"},
        ),
    ]
    catalog = make_catalog(
        resources=[AP],
        statuses=[status],
        passives=[counter],
        skills=[attack],
        units=[unit_model],
        scenario=scenario(
            unit("a", passives=["guard"], skills=["attack"]),
            {"id": "g", "unit": "goblin", "team": "opponent", "position": [2, 2]},
            reserve=reserve,
            objectives=[GOAL],
            direction=direction,
            variables={"phase": 0},
        ),
    )
    assert set(catalog.scenarios) == {"test"}


def test_errors_of_every_level_come_together():
    broken = skill("broken", enemies(HEAL), max_distance=-1)
    needs_broken = scenario(unit("a", skills=["broken"]))
    with pytest.raises(ContentErrors) as raised:
        make_catalog(skills=[broken], scenario=needs_broken)
    assert [(e.path, e.field) for e in raised.value.errors] == [
        ("skills/broken.json", "max_distance"),
        (S, "units[0].skills[0]"),
    ]
    assert 'unknown skill "broken"' in raised.value.errors[1].reason


def test_resistances_merge_element_by_element_and_lists_are_replaced():
    elements = [{"id": "fire", "name": "Fire"}, {"id": "ice", "name": "Ice"}]
    model = {
        "id": "golem",
        "name": "Golem",
        "stats": stats_of(resistances={"fire": 50, "ice": -20}),
        "skills": ["a", "b"],
        "passives": ["p"],
    }
    catalog = make_catalog(
        elements=elements,
        units=[model],
        skills=[skill("a", enemies(HEAL)), skill("b", enemies(HEAL))],
        passives=[{"id": "p", "name": "P"}],
        scenario=scenario(
            {
                "id": "g",
                "unit": "golem",
                "team": "opponent",
                "position": [1, 1],
                "stats": {"resistances": {"fire": 10}},
                "skills": ["b"],
            },
            unit("a"),
        ),
    )
    resolved = resolve_unit(catalog, catalog.scenarios["test"].units[0])
    assert resolved.stats.resistances == {"fire": 10, "ice": -20}
    assert (resolved.skills, resolved.passives) == (("b",), ("p",))


def test_resolve_unit_raises_the_first_problem_with_its_field():
    catalog = make_catalog(resources=[AP], scenario=scenario(unit("a")))
    broken = (
        catalog.scenarios["test"]
        .units[0]
        .model_copy(update={"hp": 500, "resources": {"ap": ResourcePatch(start=11)}})
    )
    with pytest.raises(UnitProblem) as raised:
        resolve_unit(catalog, broken)
    assert raised.value.field == "hp"


def test_a_unit_model_with_a_grid_skill_is_reported_on_the_unit_that_takes_it():
    model = {"id": "mage", "name": "Mage", "stats": stats_of(), "skills": ["blast"]}
    errors = errors_of(
        skills=[skill("blast", enemies(HEAL), area=BALL)],
        units=[model],
        scenario=scenario({"id": "m", "unit": "mage", "team": "player"}, gridless=True),
    )
    assert errors == [
        'scenarios/test.json: units[0].unit: skill "blast" needs a grid, and scenario "test" has none'
    ]


def test_referenced_content_includes_everything_a_scenario_reaches():
    burn = {"id": "burn", "name": "Burn"}
    model = {
        "id": "goblin",
        "name": "Goblin",
        "stats": stats_of(),
        "skills": ["old"],
        "passives": ["old_p"],
    }
    fire = {"id": "fire", "name": "Fire"}
    catalog = make_catalog(
        elements=[fire, {"id": "ice", "name": "Ice"}],
        resources=[
            AP,
            {"id": "mana", "name": "Mana", "max": 5, "start": 5, "per_turn": 0},
        ],
        statuses=[burn, MARK],
        passives=[{"id": "p", "name": "P"}, {"id": "old_p", "name": "Old"}],
        skills=[
            skill("old", enemies(HEAL)),
            skill(
                "fresh",
                enemies({"type": "damage", "power": 10, "element": "fire"}),
                costs=[{"resource": "mana", "amount": 1}],
            ),
            skill("counter", enemies(HEAL)),
        ],
        zones=[zone_heal("bearer"), {"id": "mud", "name": "Mud"}],
        units=[model],
        scenario=scenario(
            {
                "id": "g",
                "unit": "goblin",
                "team": "opponent",
                "position": [2, 2],
                "skills": ["counter"],
                "passives": ["p"],
            },
            unit("a"),
            board=grid(zones=[{"zone": "mud", "cell": [3, 3], "turns": None}]),
            direction=[
                reaction(
                    "battle_started", to("a", {"type": "give_skill", "skill": "fresh"})
                )
            ],
        ),
    )
    assert referenced_content(catalog, "test") == {
        "elements": ["fire"],
        "resources": ["ap", "mana"],
        "statuses": [],
        "passives": ["p", "old_p"],
        "skills": ["old", "fresh", "counter"],
        "zones": ["mud"],
        "units": ["goblin"],
        "scenarios": ["test"],
    }


def named_by_a_filter() -> dict:
    """A gridless scenario whose passive only names `meteor` in a trigger."""
    meteor = skill(
        "meteor",
        {
            "to": "cells",
            "effect": CREATE_FIRE["effect"],
            "if": {"unit_state": "ko", "of": "boss"},
        },
    )
    watcher = {
        "id": "watcher",
        "name": "Watcher",
        "reactions": [
            reaction({"event": "skill_used", "skill": "meteor"}, to("bearer", HEAL))
        ],
    }
    return {
        "zones": [{"id": "fire", "name": "Fire"}],
        "skills": [meteor],
        "passives": [watcher],
        "scenario": scenario(unit("a", at=None, passives=["watcher"]), gridless=True),
    }


def test_a_skill_that_is_only_named_is_not_checked_against_the_battle():
    # `meteor` names a unit that this scenario does not have: it loads all the
    # same, since nothing here can use it.
    catalog = make_catalog(**named_by_a_filter())
    assert referenced_content(catalog, "test")["skills"] == ["meteor"]


def test_a_skill_named_in_a_filter_or_taken_away_must_still_exist():
    for trigger, effect in [
        ({"event": "skill_used", "skill": "nope"}, to("bearer", HEAL)),
        ({"event": "damage"}, to("bearer", {"type": "take_skill", "skill": "nope"})),
    ]:
        direction = [reaction(trigger, effect)]
        errors = errors_of(scenario=scenario(unit("a"), direction=direction))
        assert any('unknown skill "nope"' in e for e in errors), errors
    hit = {"hit": {"skill": "nope"}}
    errors = errors_of(scenario=scenario(unit("a"), direction=say_when(hit)))
    assert any('unknown skill "nope"' in e for e in errors), errors


def test_a_zone_skill_of_a_unit_without_a_grid_is_reported_once():
    errors = errors_of(
        zones=[{"id": "fire", "name": "Fire"}],
        skills=[skill("meteor", {"to": "cells", "effect": CREATE_FIRE["effect"]})],
        scenario=scenario(unit("a", at=None, skills=["meteor"]), gridless=True),
    )
    assert errors == [
        (
            'scenarios/test.json: units[0].skills[0]: skill "meteor" needs a grid, '
            'and scenario "test" has none'
        )
    ]


def charges_applied(charges: int, maximum: int = 3) -> dict:
    return {
        "statuses": [{"id": "shield", "name": "Shield", "charges": maximum}],
        "skills": [
            skill(
                "s",
                enemies(
                    {
                        "type": "apply_status",
                        "status": "shield",
                        "turns": 1,
                        "charges": charges,
                    }
                ),
            )
        ],
    }


def test_charges_above_the_maximum_of_the_status_are_an_error():
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**charges_applied(4))
    assert [(e.path, e.field, e.reason) for e in raised.value.errors] == [
        (
            "skills/s.json",
            "effects[0].effect.charges",
            'status "shield" holds at most 3 charges',
        )
    ]
    assert make_catalog(**charges_applied(3)).skills["s"]


def test_the_error_of_charges_above_a_maximum_of_one_is_singular():
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**charges_applied(2, maximum=1))
    assert [e.reason for e in raised.value.errors] == [
        'status "shield" holds at most 1 charge'
    ]


def entering(who: str) -> dict:
    return {
        "scenario": scenario(
            unit("a"),
            unit("b", at=(1, 0)),
            reserve=[unit("r", team="opponent", at=None)],
            objectives=[GOAL],
            direction=[
                reaction(
                    "battle_started",
                    to(None, {"type": "enter", "unit": who, "cell": [4, 4]}),
                )
            ],
        )
    }


def test_entering_a_unit_that_is_not_in_the_reserve_is_an_error():
    with pytest.raises(ContentErrors) as raised:
        make_catalog(**entering("b"))
    assert [(e.path, e.field, e.reason) for e in raised.value.errors] == [
        (
            S,
            "direction[0].effects[0].effect.unit",
            'unit "b" is not in the reserve of scenario "test"',
        )
    ]
    assert make_catalog(**entering("r")).scenarios["test"]
