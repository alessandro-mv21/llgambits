import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from src.engine.defs.base import UnitStatus
from src.engine.defs.commands import SkillCommand
from src.engine.defs.effects import EffectDef
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.effects.skills import UseSkill
from src.engine.events import LOG_ONLY, EventKind
from src.engine.state import ZoneInstance
from tests.engine.helpers import (
    ScriptedDice,
    do,
    enemies,
    grid,
    make_battle,
    make_catalog,
    reaction,
    scenario,
    skill,
    to,
    unit,
)

HIT = {"type": "damage", "power": 100}
SKILLS = [
    skill("attack", enemies(HIT)),
    skill("bow", enemies(HIT), max_distance=3),
    skill("riposte", enemies(HIT)),
]
FINISHER = {
    "id": "finisher",
    "name": "Finisher",
    "reactions": [
        reaction(
            {"event": "hit_concluded", "role": "cause"},
            to("other", {"type": "lose_hp", "max_hp_percent": 100}),
        )
    ],
}


def counter(trigger, **fields):
    return {
        "id": "counter",
        "name": "Counter",
        "reactions": [
            reaction(
                trigger, to("other", {"type": "use_skill", "skill": "attack"}), **fields
            )
        ],
    }


FFT = counter(
    {"event": "hit_concluded", "role": "subject"},
    condition={"not": {"hit": {"tag": "reaction"}}},
)


def duel(counter_passive, ramza_passives=(), ramza_at=(2, 1), **wiegraf):
    return make_battle(
        make_catalog(
            skills=SKILLS,
            passives=[counter_passive, FINISHER],
            scenario=scenario(
                unit(
                    "ramza",
                    at=ramza_at,
                    skills=["attack", "bow"],
                    passives=["counter", *ramza_passives],
                ),
                unit(
                    "wiegraf",
                    team="opponent",
                    at=(2, 2),
                    skills=["attack"],
                    passives=["counter"],
                    **wiegraf,
                ),
            ),
        )
    )


def strike(fight, skill_id="attack"):
    fight.state.dice = ScriptedDice([90] * 8, [100] * 4)
    fight.drain([UseSkill("ramza", skill_id, (2, 2), command=False)])


def of_kind(fight, kind):
    return [e for e in fight.state.log if e.kind == kind]


def test_the_fft_counter_does_not_chain():
    fight = duel(FFT)
    strike(fight)
    concluded = [
        (e.cause, e.hit.tags, e.data["outcome"])
        for e in of_kind(fight, EventKind.HIT_CONCLUDED)
    ]
    assert concluded == [("ramza", (), "landed"), ("wiegraf", ("reaction",), "landed")]
    lethal = duel(FFT, hp=1)
    strike(lethal)
    assert [e.cause for e in of_kind(lethal, EventKind.HIT_CONCLUDED)] == ["ramza"]


def test_a_counter_chain_stops_at_rule_3():
    fight = duel(counter("hit_taken"))
    strike(fight)
    assert [(e.cause, e.subject) for e in of_kind(fight, EventKind.DAMAGE)] == [
        ("ramza", "wiegraf"),
        ("wiegraf", "ramza"),
        ("ramza", "wiegraf"),
    ]
    assert [e.data["instance"] for e in of_kind(fight, EventKind.REACTION_BLOCKED)] == [
        "wiegraf/passive/counter/0"
    ]


def test_counters_out_of_reach_or_from_a_fallen_bearer_do_nothing():
    far = duel(FFT, ramza_at=(2, 0))
    strike(far, "bow")
    assert [e.data["why"] for e in of_kind(far, EventKind.EFFECT_SKIPPED)] == [
        "out_of_reach"
    ]
    finished = duel(FFT, ramza_passives=["finisher"])
    strike(finished)
    assert [e.data["why"] for e in of_kind(finished, EventKind.EFFECT_SKIPPED)] == [
        "not_fighting"
    ]


def test_a_riposte_lands_before_the_evaded_hit_concludes():
    riposte = {
        "id": "riposte",
        "name": "Riposte",
        "reactions": [
            reaction(
                {"event": "hit_evaded", "role": "subject"},
                to("other", {"type": "use_skill", "skill": "riposte"}),
            )
        ],
    }
    fight = make_battle(
        make_catalog(
            skills=SKILLS,
            passives=[riposte],
            scenario=scenario(
                unit("boss", team="opponent", at=None, skills=["attack"]),
                unit(
                    "ultima", at=None, passives=["riposte"], stats={"dodge_chance": 20}
                ),
                gridless=True,
            ),
        )
    )
    fight.state.dice = ScriptedDice([12, 83, 90, 83], [100, 100])
    fight.drain([UseSkill("boss", "attack", "ultima", command=False)])
    assert [
        (e.kind.value, e.subject) for e in fight.state.log if e.kind not in LOG_ONLY
    ] == [
        ("skill_used", None),
        ("hit_evaded", "ultima"),
        ("skill_used", None),
        ("hit_incoming", "boss"),
        ("damage", "boss"),
        ("hit_concluded", "boss"),
        ("hit_concluded", "ultima"),
    ]


# A bodyguard (the bearer) answers a hit that a foe (the cause) lands on a mage
# (the subject): all four roles are different units.
LUNGE = skill("lunge", enemies(HIT), max_distance=2)
HOOK = skill("hook", enemies(HIT), max_distance=3, vertical_range=1)
MEND = skill(
    "mend",
    {"to": "units", "sides": ["ally"], "effect": {"type": "heal", "amount": 7}},
    max_distance=2,
)
NOVA = skill("nova", enemies(HIT), max_distance=0, area={"shape": "all"})
SNIPE = skill("snipe", enemies(HIT), max_distance=4)
BLAST = skill(
    "blast", enemies(HIT), max_distance=2, area={"shape": "ball", "radius": 1}
)
LANCE = skill(
    "lance", enemies(HIT), max_distance=2, area={"shape": "cross", "radius": 1}
)
GUARD_SKILLS = [LUNGE, HOOK, MEND, NOVA, SNIPE, BLAST, LANCE]
PROTECT = {"event": "hit_concluded", "subject": {"relation": ["ally"]}}


def bodyguard(use, to_whom="cause", gridless=False, extra=(), **fields):
    """The guard reacts to a hit on an ally by using `use`, aimed at `to_whom`.

    The guard has no skills; the mage (an ally) and the foe stand on a line.
    `extra` are more passives, given to the guard.
    """
    passive = {
        "id": "protect",
        "name": "Protect",
        "reactions": [
            reaction(PROTECT, to(to_whom, {"type": "use_skill", "skill": use}))
        ],
    }
    at = (lambda cell: None) if gridless else (lambda cell: cell)
    units = [
        unit(
            "guard",
            at=at((2, 2)),
            facing="up",
            passives=["protect", *(p["id"] for p in extra)],
        ),
        unit("mage", at=at((1, 2)), skills=["snipe"], stats={"max_hp": 50}),
        unit("foe", team="opponent", at=at((4, 2)), skills=["snipe"]),
    ]
    return make_battle(
        make_catalog(
            skills=GUARD_SKILLS,
            passives=[passive, *extra],
            scenario=scenario(*units, gridless=gridless, **fields),
        )
    )


def foe_hits_the_mage(fight):
    fight.state.dice = ScriptedDice([90] * 4, [100] * 4)
    aim = "mage" if fight.state.grid is None else (1, 2)
    fight.drain([UseSkill("foe", "snipe", aim, command=False)])


def used(fight):
    """(user, skill, recipients, from_reaction) of every `skill_used` event."""
    return [
        (e.cause, e.data["skill"], e.data["recipients"], e.data["from_reaction"])
        for e in of_kind(fight, EventKind.SKILL_USED)
    ]


def test_the_bearer_uses_the_skill_on_the_cause_it_does_not_own_for_free():
    fight = bodyguard("lunge")
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "lunge", ["foe"], True),
    ]
    assert [(e.cause, e.subject) for e in of_kind(fight, EventKind.DAMAGE)] == [
        ("foe", "mage"),
        ("guard", "foe"),
    ]
    assert [(e.cause, e.hit.tags) for e in of_kind(fight, EventKind.HIT_CONCLUDED)] == [
        ("foe", ()),
        ("guard", ("reaction",)),
    ]


def test_the_skill_is_aimed_at_the_recipient_of_the_effect():
    fight = bodyguard("mend", "subject")
    fight.state.units["mage"].hp = 20
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "mend", ["mage"], True),
    ]
    healed = of_kind(fight, EventKind.HEAL)
    assert [(e.cause, e.subject) for e in healed] == [("guard", "mage")]


def test_the_bearer_turns_toward_the_recipient():
    fight = bodyguard("lunge")
    foe_hits_the_mage(fight)
    turns = [
        (e.subject, e.data["after"]) for e in of_kind(fight, EventKind.UNIT_TURNED)
    ]
    assert turns == [("guard", "right")]


_EFFECT = TypeAdapter(EffectDef)


def invoke(fight, skill_id, recipient, me="guard", source="mage"):
    """Applies a `use_skill` effect as a reaction of `me` would, without draining."""
    call = Call(me=me, source=source, recipient=recipient, from_reaction=True)
    effect = _EFFECT.validate_python({"type": "use_skill", "skill": skill_id})
    return Do(effect, call).apply(fight.state)


NOT_FIGHTING = {"effect": "use_skill", "recipient": "foe", "why": "not_fighting"}


def skipped_for(applied):
    assert applied.children == ()
    (event,) = applied.events
    assert event.kind is EventKind.EFFECT_SKIPPED
    return dict(event.data)


def test_the_child_is_a_use_that_costs_nothing_and_comes_from_a_reaction():
    fight = bodyguard("lunge")
    applied = invoke(fight, "lunge", "foe")
    assert applied.events == ()
    assert applied.children == (UseSkill("guard", "lunge", (4, 2), False, True),)


@pytest.mark.parametrize(
    ("foe_at", "reaches"),
    [
        ((4, 2), True),  # two steps: the limit
        ((5, 2), False),  # three steps
        ((2, 0), True),  # two steps, the other way
        ((3, 3), True),  # two steps, around the corner
        ((3, 4), False),  # three steps
        ((0, 3), False),  # three steps
    ],
)
def test_the_aim_must_be_within_the_reach_of_the_skill(foe_at, reaches):
    fight = bodyguard("lunge", board=grid(6, 5))
    fight.state.units["foe"].position = foe_at
    applied = invoke(fight, "lunge", "foe")
    if reaches:
        assert applied.children == (UseSkill("guard", "lunge", foe_at, False, True),)
    else:
        assert skipped_for(applied) == {
            "effect": "use_skill",
            "recipient": "foe",
            "why": "out_of_reach",
        }


@pytest.mark.parametrize(
    ("skill_id", "foe_at", "reaches"),
    [
        ("hook", (3, 2), True),  # height 3 from height 2: the limit of 1
        ("hook", (1, 2), True),  # height 1: one below
        ("hook", (4, 2), False),  # height 4: two above, in distance
        ("hook", (0, 2), False),  # height 0: two below, in distance
        ("lunge", (4, 2), True),  # no vertical range: heights do not count
        ("lunge", (0, 2), True),
    ],
)
def test_the_aim_must_be_within_the_vertical_range_of_the_skill(
    skill_id, foe_at, reaches
):
    fight = bodyguard(skill_id, board=grid(5, 5, elevation=[[0, 1, 2, 3, 4]] * 5))
    fight.state.units["mage"].position = (2, 3)
    fight.state.units["foe"].position = foe_at
    applied = invoke(fight, skill_id, "foe")
    assert bool(applied.children) is reaches
    if not reaches:
        assert skipped_for(applied)["why"] == "out_of_reach"


def test_a_recipient_with_no_cell_cannot_be_aimed_at():
    fight = bodyguard("lunge")
    foe = fight.state.units["foe"]
    foe.unit_state, foe.position = UnitStatus.EXITED, None
    assert skipped_for(invoke(fight, "lunge", "foe")) == {
        "effect": "use_skill",
        "recipient": "foe",
        "why": "no_recipient",
    }


def test_a_knocked_out_recipient_still_has_a_cell_and_the_skill_reaches_no_one():
    fight = bodyguard("lunge")
    foe = fight.state.units["foe"]
    foe.hp, foe.unit_state = 0, UnitStatus.KO
    fight.drain(
        [
            Do(
                _EFFECT.validate_python({"type": "use_skill", "skill": "lunge"}),
                Call(me="guard", source="mage", recipient="foe", from_reaction=True),
            )
        ]
    )
    assert used(fight) == [("guard", "lunge", [], True)]
    assert of_kind(fight, EventKind.SKILL_USED)[0].data["aim"] == (4, 2)
    assert of_kind(fight, EventKind.EFFECT_SKIPPED) == []


@pytest.mark.parametrize("state", [UnitStatus.KO, UnitStatus.EXITED])
def test_a_bearer_that_does_not_fight_uses_nothing_whatever_else_is_wrong(state):
    fight = bodyguard("lunge")
    guard, foe = fight.state.units["guard"], fight.state.units["foe"]
    guard.unit_state = state
    if state is UnitStatus.EXITED:
        guard.position = None
    foe.unit_state, foe.position = UnitStatus.EXITED, None
    assert skipped_for(invoke(fight, "lunge", "foe")) == NOT_FIGHTING
    foe.unit_state, foe.position = UnitStatus.ON_FIELD, (0, 0)
    assert skipped_for(invoke(fight, "lunge", "foe")) == NOT_FIGHTING


def test_a_bearer_with_no_hit_points_does_not_fight_either():
    fight = bodyguard("lunge")
    fight.state.units["guard"].hp = 0
    assert skipped_for(invoke(fight, "lunge", "foe")) == NOT_FIGHTING


def test_a_reaction_may_aim_at_its_own_bearer():
    fight = bodyguard("mend", "bearer")
    assert invoke(fight, "mend", "guard").children == (
        UseSkill("guard", "mend", (2, 2), False, True),
    )


def test_the_unit_that_uses_the_skill_is_me_not_the_source():
    fight = bodyguard("lunge")
    near = invoke(fight, "lunge", "guard", me="mage", source="foe")
    assert near.children == (UseSkill("mage", "lunge", (2, 2), False, True),)
    # The mage is 3 steps from the foe, the guard (the source) 2: the reach is the user's.
    far = invoke(fight, "lunge", "foe", me="mage", source="guard")
    assert skipped_for(far)["why"] == "out_of_reach"


@pytest.mark.parametrize("skill_id", ["blast", "lance"])
@pytest.mark.parametrize(
    ("foe_at", "reaches"),
    [
        ((4, 2), True),  # two steps: the limit; the area is centered on the foe
        ((5, 2), False),  # three steps
    ],
)
def test_a_ball_or_a_cross_is_aimed_at_the_recipient_within_the_reach(
    skill_id, foe_at, reaches
):
    fight = bodyguard(skill_id, board=grid(6, 5))
    fight.state.units["foe"].position = foe_at
    applied = invoke(fight, skill_id, "foe")
    if reaches:
        assert applied.children == (UseSkill("guard", skill_id, foe_at, False, True),)
    else:
        assert skipped_for(applied)["why"] == "out_of_reach"


def test_a_skill_with_the_all_area_is_aimed_at_the_cell_of_its_user():
    fight = bodyguard("nova", board=grid(9, 5))
    far, away = fight.state.units["foe"], fight.state.units["mage"]
    far.position = (8, 4)
    assert invoke(fight, "nova", "foe").children == (
        UseSkill("guard", "nova", (2, 2), False, True),
    )
    away.unit_state, away.position = UnitStatus.EXITED, None
    assert invoke(fight, "nova", "mage").children == (
        UseSkill("guard", "nova", (2, 2), False, True),
    )


def test_a_skill_with_the_all_area_reaches_every_enemy_from_a_reaction():
    fight = bodyguard("nova", board=grid(9, 5))
    fight.state.units["foe"].position = (8, 4)
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "nova", ["foe"], True),
    ]
    assert of_kind(fight, EventKind.SKILL_USED)[1].data["aim"] == (2, 2)


def test_without_a_grid_the_aim_is_the_recipient_or_nothing_for_the_all_area():
    fight = bodyguard("lunge", gridless=True)
    assert invoke(fight, "lunge", "foe").children == (
        UseSkill("guard", "lunge", "foe", False, True),
    )
    assert invoke(fight, "lunge", "guard").children == (
        UseSkill("guard", "lunge", "guard", False, True),
    )
    assert invoke(fight, "nova", "foe").children == (
        UseSkill("guard", "nova", None, False, True),
    )


def test_without_a_grid_a_knocked_out_recipient_is_aimed_at_and_reaches_no_one():
    fight = bodyguard("lunge", gridless=True)
    foe = fight.state.units["foe"]
    foe.hp, foe.unit_state = 0, UnitStatus.KO
    fight.drain(
        [
            Do(
                _EFFECT.validate_python({"type": "use_skill", "skill": "lunge"}),
                Call(me="guard", source="mage", recipient="foe", from_reaction=True),
            )
        ]
    )
    assert used(fight) == [("guard", "lunge", [], True)]
    assert of_kind(fight, EventKind.SKILL_USED)[0].data["target"] == "foe"
    assert of_kind(fight, EventKind.EFFECT_SKIPPED) == []


def test_without_a_grid_a_recipient_that_has_left_gives_no_recipient():
    fight = bodyguard("lunge", gridless=True)
    fight.state.units["foe"].unit_state = UnitStatus.EXITED
    assert skipped_for(invoke(fight, "lunge", "foe")) == {
        "effect": "use_skill",
        "recipient": "foe",
        "why": "no_recipient",
    }
    nova = invoke(fight, "nova", "foe")
    assert nova.children == (UseSkill("guard", "nova", None, False, True),)


def test_without_a_grid_a_bearer_that_does_not_fight_uses_nothing():
    fight = bodyguard("lunge", gridless=True)
    fight.state.units["guard"].unit_state = UnitStatus.KO
    assert skipped_for(invoke(fight, "lunge", "foe")) == NOT_FIGHTING


def test_a_full_gridless_battle_counterattacks_the_attacker():
    fight = bodyguard("lunge", gridless=True)
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "lunge", ["foe"], True),
    ]
    assert of_kind(fight, EventKind.UNIT_TURNED) == []


def test_a_bearer_knocked_out_while_turning_announces_nothing():
    fragile = {
        "id": "fragile",
        "name": "Fragile",
        "reactions": [
            reaction(
                {"event": "unit_turned", "role": "subject"},
                to("bearer", {"type": "lose_hp", "max_hp_percent": 100}),
            )
        ],
    }
    fight = bodyguard("lunge", extra=[fragile])
    foe_hits_the_mage(fight)
    assert used(fight) == [("foe", "snipe", ["mage"], False)]
    assert [e.kind.value for e in fight.state.log if e.subject == "guard"] == [
        "unit_turned",
        "hp_lost",
        "knocked_out",
    ]
    assert fight.state.units["foe"].hp == 100


def test_a_reaction_pays_no_cost_and_does_not_spend_the_action():
    ap = {
        "id": "ap",
        "name": "AP",
        "max": 3,
        "start": 0,
        "per_turn": 0,
        "all_units": True,
    }
    mp = {"id": "mp", "name": "MP", "max": 3, "start": 3, "per_turn": 0}
    poke = skill(
        "poke",
        enemies(HIT),
        free=True,
        costs=[{"resource": "mp", "amount": 1}],
    )
    heavy = skill("heavy", enemies(HIT), costs=[{"resource": "ap", "amount": 2}])
    echo = {
        "id": "echo",
        "name": "Echo",
        "reactions": [
            reaction("hit_dealt", to("other", {"type": "use_skill", "skill": "heavy"}))
        ],
    }
    fight = make_battle(
        make_catalog(
            resources=[ap, mp],
            skills=[poke, heavy],
            passives=[echo],
            scenario=scenario(
                unit(
                    "ramza",
                    at=(2, 1),
                    skills=["poke"],
                    passives=["echo"],
                    resources={"mp": {}},
                    stats={"speed": 200},
                ),
                unit("wiegraf", team="opponent", at=(2, 2)),
            ),
        )
    )
    fight.state.dice = ScriptedDice([90] * 4, [100] * 4)
    fight.start()
    assert fight.state.turn.unit == "ramza"
    fight.execute(SkillCommand(unit="ramza", skill="poke", aim=(2, 2)))
    assert [e.data["skill"] for e in of_kind(fight, EventKind.SKILL_USED)] == [
        "poke",
        "heavy",
    ]
    ramza = fight.state.units["ramza"]
    assert (ramza.resources["mp"].value, ramza.resources["ap"].value) == (2, 0)
    assert [
        e.data["resource"]
        for e in of_kind(fight, EventKind.RESOURCE_CHANGED)
        if e.data["reason"] == "cost"
    ] == ["mp"]
    assert fight.state.turn.acted is False


STANCE = {
    "id": "stance",
    "name": "Stance",
    "reactions": [
        reaction("hit_taken", to("other", {"type": "use_skill", "skill": "attack"}))
    ],
}


def test_a_counter_from_a_status_is_stopped_by_the_instance_of_the_status():
    fight = make_battle(
        make_catalog(
            skills=SKILLS,
            statuses=[STANCE],
            scenario=scenario(
                unit("ramza", at=(2, 1), skills=["attack"]),
                unit("wiegraf", team="opponent", at=(2, 2), skills=["attack"]),
            ),
        )
    )
    effect = {"type": "apply_status", "status": "stance", "turns": None}
    do(fight, effect, recipient="wiegraf", source="wiegraf", me="wiegraf")
    do(fight, effect, recipient="ramza", source="ramza", me="ramza")
    numbers = {
        name: fight.state.units[name].statuses[0].number
        for name in ("ramza", "wiegraf")
    }
    assert numbers["ramza"] != numbers["wiegraf"]
    strike(fight)
    assert [(e.cause, e.subject) for e in of_kind(fight, EventKind.DAMAGE)] == [
        ("ramza", "wiegraf"),
        ("wiegraf", "ramza"),
        ("ramza", "wiegraf"),
    ]
    assert [e.data["instance"] for e in of_kind(fight, EventKind.REACTION_BLOCKED)] == [
        f"wiegraf/status/{numbers['wiegraf']}/0"
    ]


def test_a_zone_makes_its_creator_use_the_skill():
    trap = {
        "id": "trap",
        "name": "Trap",
        "reactions": [
            reaction(
                {"event": "hit_concluded", "role": "subject"},
                to("cause", {"type": "use_skill", "skill": "lunge"}),
            )
        ],
    }
    fight = make_battle(
        make_catalog(
            skills=GUARD_SKILLS,
            zones=[trap],
            scenario=scenario(
                unit("guard", at=(2, 2), facing="up"),
                unit("mage", at=(1, 2), skills=["snipe"]),
                unit("foe", team="opponent", at=(4, 2), skills=["snipe"]),
            ),
        )
    )
    fight.state.zones[(1, 2)] = ZoneInstance("trap", (1, 2), "guard", None, 1, 0)
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "lunge", ["foe"], True),
    ]


def test_without_a_grid_a_reaction_may_use_a_skill_with_the_all_area():
    fight = bodyguard("nova", gridless=True)
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "nova", ["foe"], True),
    ]


def test_a_status_makes_its_bearer_use_the_skill_not_whoever_applied_it():
    watch = {
        "id": "watch",
        "name": "Watch",
        "reactions": [
            reaction(PROTECT, to("cause", {"type": "use_skill", "skill": "lunge"}))
        ],
    }
    fight = make_battle(
        make_catalog(
            skills=GUARD_SKILLS,
            statuses=[watch],
            scenario=scenario(
                unit("guard", at=(2, 2)),
                unit("mage", at=(1, 2), skills=["snipe"]),
                unit("foe", team="opponent", at=(4, 2), skills=["snipe"]),
            ),
        )
    )
    apply = {"type": "apply_status", "status": "watch", "turns": None}
    do(fight, apply, recipient="guard", source="mage", me="mage")
    foe_hits_the_mage(fight)
    assert used(fight) == [
        ("foe", "snipe", ["mage"], False),
        ("guard", "lunge", ["foe"], True),
    ]


def test_importing_the_effects_registers_the_handler_of_use_skill():
    code = "import src.engine.effects.base as b; print('use_skill' in b.HANDLERS)"
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        cwd=Path(__file__).parents[2],
    )
    assert done.stdout.strip() == "True"
