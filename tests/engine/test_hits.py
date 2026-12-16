import pytest
from pydantic import TypeAdapter

from src.engine.defs.base import Direction, Result, UnitStatus
from src.engine.defs.effects import DamageEffect, EffectDef
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.effects.hits import StartHit
from src.engine.effects.skills import UseSkill
from src.engine.events import LOG_ONLY, Event, EventKind
from src.engine.state import StatusInstance
from tests.engine.helpers import (
    ScriptedDice,
    enemies,
    make_battle,
    make_catalog,
    reaction,
    scenario,
    skill,
    to,
    unit,
)

AP = {"id": "ap", "name": "AP", "max": 9, "start": 2, "per_turn": 0}
DEFENSIVE = {
    "id": "defensive_mode",
    "name": "Defensive Mode",
    "reactions": [
        reaction(
            {"event": "hit_incoming", "role": "subject"},
            to("bearer", {"type": "lose_resource", "resource": "ap", "amount": 1}),
            to(None, {"type": "reduce_hit", "percent": 30}),
            condition={
                "compare": {"quantity": "resource", "resource": "ap", "of": "bearer"},
                "op": ">=",
                "value": 1,
            },
        )
    ],
}
ENERGISING = {
    "id": "energising_pain",
    "name": "Energising Pain",
    "reactions": [
        reaction(
            "hit_taken",
            to("bearer", {"type": "gain_resource", "resource": "ap", "amount": 1}),
        )
    ],
}
SHIELD = {
    "id": "shield",
    "name": "Shield",
    "charges": 3,
    "reactions": [
        reaction(
            {"event": "hit_incoming", "role": "subject"},
            to(None, {"type": "cancel_hit"}),
            to("bearer", {"type": "remove_charges", "status": "shield", "amount": 1}),
        )
    ],
}
SLASH = {"type": "damage", "power": 100}


def last_stand(
    passives=("defensive_mode", "energising_pain"), ultima_stats=None, **fields
):
    return make_battle(
        make_catalog(
            resources=[AP],
            skills=[skill("slash", enemies(SLASH))],
            passives=[DEFENSIVE, ENERGISING],
            statuses=[SHIELD],
            scenario=scenario(
                unit(
                    "boss",
                    team="opponent",
                    at=None,
                    skills=["slash"],
                    stats={"attack": 30},
                ),
                unit(
                    "ultima",
                    at=None,
                    hp=40,
                    passives=list(passives),
                    resources={"ap": {}},
                    stats={"max_hp": 80, "defence": 5, "dodge_chance": 20}
                    | (ultima_stats or {}),
                ),
                gridless=True,
                **fields,
            ),
        )
    )


def strike(fight, dodge, crit=83, roll=100):
    fight.state.dice = ScriptedDice([dodge, crit], [roll])
    fight.drain([UseSkill("boss", "slash", "ultima", command=False)])


def seen(fight):
    return [
        (e.kind.value, e.subject) for e in fight.state.log if e.kind not in LOG_ONLY
    ]


def last(fight, kind):
    return [e for e in fight.state.log if e.kind == kind][-1]


def test_case_a_defensive_mode_reduces_the_hit():
    fight = last_stand()
    strike(fight, dodge=57)
    assert seen(fight) == [
        ("skill_used", None),
        ("hit_incoming", "ultima"),
        ("resource_changed", "ultima"),
        ("damage", "ultima"),
        ("resource_changed", "ultima"),
        ("hit_concluded", "ultima"),
    ]
    damage = last(fight, EventKind.DAMAGE)
    assert [list(s) for s in damage.data["steps"]] == [
        ["base", 30],
        ["defence", 25],
        ["roll", 25],
        ["multiplier", 25],
        ["reduction", 17],
    ]
    assert (damage.data["amount"], damage.data["hp"], damage.hit.critical) == (
        17,
        23,
        False,
    )
    assert last(fight, EventKind.HIT_CONCLUDED).data["outcome"] == "landed"
    assert (
        fight.state.units["ultima"].resources["ap"].value == 2
        and fight.state.hits == {}
    )


def test_case_b_an_evaded_hit_is_never_announced():
    fight = last_stand()
    strike(fight, dodge=12)
    assert seen(fight) == [
        ("skill_used", None),
        ("hit_evaded", "ultima"),
        ("hit_concluded", "ultima"),
    ]
    assert last(fight, EventKind.HIT_CONCLUDED).data["outcome"] == "evaded"
    assert fight.state.units["ultima"].resources[
        "ap"
    ].value == 2 and fight.state.dice.left() == (0, 0)


def test_a_shield_absorbs_two_hits_and_breaks():
    fight = last_stand(passives=())
    fight.state.units["ultima"].statuses.append(
        StatusInstance("shield", None, None, 2, 90, 0)
    )
    for _ in range(3):
        strike(fight, dodge=57)
    assert [
        e.data["outcome"] for e in fight.state.log if e.kind == EventKind.HIT_CONCLUDED
    ] == ["absorbed", "absorbed", "landed"]
    assert [e.kind for e in fight.state.log].count(
        EventKind.HIT_ABSORBED
    ) == 2 and not fight.state.units["ultima"].statuses


@pytest.mark.parametrize(
    ("ultima_stats", "reductions", "amount", "immune"),
    [
        ({"defence": 500}, [], 1, False),
        ({"incoming_damage": 0}, [], 0, True),
        ({}, [100], 0, True),
        ({}, [30, 20], 14, False),
    ],
)
def test_minimum_and_immunity(ultima_stats, reductions, amount, immune):
    fight = last_stand(
        passives=(),
        ultima_stats=ultima_stats,
        direction=[
            reaction("hit_incoming", to(None, {"type": "reduce_hit", "percent": p}))
            for p in reductions
        ],
    )
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert (damage.data["amount"], damage.data["immune"]) == (amount, immune)


def test_critical_hits_and_targets_that_fall_early():
    fight = last_stand(passives=())
    strike(fight, dodge=57, crit=5)
    assert list(last(fight, EventKind.DAMAGE).data["steps"][-1]) == ["crit", 62]
    assert fight.state.units["ultima"].unit_state is UnitStatus.KO
    fight.state.dice = ScriptedDice([], [])
    before = len(fight.state.log)
    fight.drain(
        [
            StartHit(
                "boss",
                "ultima",
                "slash",
                TypeAdapter(DamageEffect).validate_python(SLASH),
                (),
            )
        ]
    )
    assert len(fight.state.log) == before


def test_a_target_down_during_the_announcement_is_missed():
    fight = last_stand(
        passives=(),
        direction=[
            reaction(
                "hit_incoming",
                to("subject", {"type": "lose_hp", "max_hp_percent": 100}),
            )
        ],
    )
    strike(fight, dodge=57)
    assert last(fight, EventKind.HIT_CONCLUDED).data["outcome"] == "missed"
    assert not [e for e in fight.state.log if e.kind == EventKind.DAMAGE]


# --- Beyond the brief: a duel where every number is chosen by the test. ---

FIRE = {"type": "damage", "power": 100, "element": "fire"}
SLASH_EFFECT = TypeAdapter(DamageEffect).validate_python(SLASH)
ENEMY_SLASH = {"all": [{"relation": ["enemy"]}, {"hit": {"skill": "slash"}}]}


class RecordedDice(ScriptedDice):
    """Scripted dice that remember the order in which they were asked."""

    def __init__(self, percents, rolls):
        super().__init__(percents, rolls)
        self.calls = []

    def percent(self):
        self.calls.append("percent")
        return super().percent()

    def damage_roll(self):
        self.calls.append("damage_roll")
        return super().damage_roll()


def side(id, team, base, given):
    fields = dict(given or {})
    return unit(
        id,
        team=team,
        at=fields.pop("at", None),
        stats=base | fields.pop("stats", {}),
        **fields,
    )


def duel(effect=SLASH, boss=None, ultima=None, scene=None, **content):
    """Boss (30 attack) against Ultima (100 HP, 5 defence, 20 dodge), without a grid."""
    content.setdefault("skills", [skill("slash", enemies(effect))])
    content.setdefault("elements", [{"id": "fire", "name": "Fire"}])
    fields = {"gridless": True} | (scene or {})
    return make_battle(
        make_catalog(
            **content,
            scenario=scenario(
                side(
                    "boss",
                    "opponent",
                    {"attack": 30},
                    {"skills": ["slash"]} | (boss or {}),
                ),
                side("ultima", "player", {"defence": 5, "dodge_chance": 20}, ultima),
                **fields,
            ),
        )
    )


def modifier(id, stat, op, value, condition=None):
    entry = {"stat": stat, "op": op, "value": value} | (
        {"if": condition} if condition else {}
    )
    return {"id": id, "name": id, "modifiers": [entry]}


def reducing(*percents):
    return [
        reaction("hit_incoming", to(None, {"type": "reduce_hit", "percent": p}))
        for p in percents
    ]


def steps(fight):
    return [tuple(s) for s in last(fight, EventKind.DAMAGE).data["steps"]]


def outcomes(fight):
    return [
        e.data["outcome"] for e in fight.state.log if e.kind == EventKind.HIT_CONCLUDED
    ]


def kinds(fight):
    return [e.kind.value for e in fight.state.log if e.kind not in LOG_ONLY]


def start(fight, effect=SLASH_EFFECT, tags=(), dodge=57, crit=83, roll=100):
    fight.state.dice = ScriptedDice([dodge, crit], [roll])
    fight.drain([StartHit("boss", "ultima", "slash", effect, tags)])


BASE = [("base", 30), ("defence", 25), ("roll", 25), ("multiplier", 25)]


def chances(fight):
    return [
        (e.kind.value, e.hit.crit_chance, e.hit.dodge_chance)
        for e in fight.state.log
        if e.hit is not None
    ]


def test_every_event_of_a_hit_carries_the_chances_read_when_it_started():
    fight = duel()
    start(fight)  # dodge 57, crit 83: lands, not critical
    assert chances(fight) == [
        ("hit_incoming", 10, 20),
        ("damage", 10, 20),
        ("hit_concluded", 10, 20),
    ]


def test_an_evaded_hit_carries_its_chances_too():
    fight = duel()
    start(fight, dodge=12)
    assert chances(fight) == [("hit_evaded", 10, 20), ("hit_concluded", 10, 20)]


def test_the_dodge_chance_is_read_knowing_whether_the_hit_is_critical():
    shaky = modifier("shaky", "dodge_chance", "add", 30, {"hit": {"critical": True}})
    for crit, dodge_chance in [(5, 50), (83, 20)]:
        fight = duel(passives=[shaky], ultima={"passives": ["shaky"]})
        start(fight, crit=crit)
        assert {c[1:] for c in chances(fight)} == {(10, dodge_chance)}


def test_the_three_numbers_are_drawn_in_order_and_each_decides_its_own_thing():
    fight = duel()
    dice = fight.state.dice = RecordedDice([57, 83], [100])
    fight.drain([UseSkill("boss", "slash", "ultima", command=False)])
    assert dice.calls == ["percent", "damage_roll", "percent"]


@pytest.mark.parametrize(
    ("dodge", "crit", "outcome", "critical"),
    [
        (12, 83, "evaded", False),
        (12, 5, "evaded", True),
        (57, 5, "landed", True),
        (57, 12, "landed", False),
        (83, 12, "landed", False),
    ],
)
def test_the_first_percentage_is_the_dodge_and_the_second_the_critical(
    dodge, crit, outcome, critical
):
    fight = duel()
    strike(fight, dodge=dodge, crit=crit)
    assert outcomes(fight) == [outcome]
    assert fight.state.dice.left() == (0, 0)
    first = last(
        fight, EventKind.HIT_EVADED if outcome == "evaded" else EventKind.HIT_INCOMING
    )
    assert first.hit.critical is critical


@pytest.mark.parametrize(
    ("dodge", "crit", "outcome", "critical"),
    [
        (19, 83, "evaded", False),
        (20, 83, "landed", False),
        (57, 9, "landed", True),
        (57, 10, "landed", False),
    ],
)
def test_a_roll_has_to_be_below_the_chance(dodge, crit, outcome, critical):
    fight = duel()
    strike(fight, dodge=dodge, crit=crit)
    assert outcomes(fight) == [outcome]
    event = last(
        fight, EventKind.HIT_EVADED if outcome == "evaded" else EventKind.DAMAGE
    )
    assert event.hit.critical is critical


@pytest.mark.parametrize(
    ("boss", "ultima", "dodge", "crit", "evaded", "critical"),
    [
        ({"dodge_chance": 3}, {}, 10, 83, True, False),
        ({"dodge_chance": 40}, {}, 30, 83, False, False),
        ({"crit_chance": 40}, {"crit_chance": 3}, 57, 5, False, True),
        ({"crit_chance": 3}, {"crit_chance": 40}, 57, 5, False, False),
    ],
)
def test_the_dodge_is_the_targets_and_the_critical_the_sources(
    boss, ultima, dodge, crit, evaded, critical
):
    fight = duel(boss={"stats": boss}, ultima={"stats": ultima})
    strike(fight, dodge=dodge, crit=crit)
    assert outcomes(fight) == ["evaded" if evaded else "landed"]
    if not evaded:
        assert last(fight, EventKind.DAMAGE).hit.critical is critical


def test_the_critical_is_read_before_it_is_known_and_the_dodge_after():
    sure_crit = modifier(
        "sure_crit", "crit_chance", "add", 90, {"hit": {"critical": False}}
    )
    never_crit = modifier(
        "never_crit", "crit_chance", "add", 90, {"hit": {"critical": True}}
    )
    fight = duel(passives=[sure_crit], boss={"passives": ["sure_crit"]})
    strike(fight, dodge=57, crit=50)
    assert last(fight, EventKind.DAMAGE).hit.critical is True
    fight = duel(passives=[never_crit], boss={"passives": ["never_crit"]})
    strike(fight, dodge=57, crit=50)
    assert last(fight, EventKind.DAMAGE).hit.critical is False
    shaky = modifier("shaky", "dodge_chance", "add", 80, {"hit": {"critical": True}})
    for crit, outcome in [(5, "evaded"), (83, "landed")]:
        fight = duel(passives=[shaky], ultima={"passives": ["shaky"]})
        strike(fight, dodge=57, crit=crit)
        assert outcomes(fight) == [outcome]


def test_each_statistic_is_read_from_its_own_unit():
    fight = duel(
        boss={
            "stats": {
                "defence": 7,
                "outgoing_damage": 150,
                "incoming_damage": 90,
                "crit_chance": 40,
            }
        },
        ultima={
            "stats": {
                "attack": 7,
                "outgoing_damage": 60,
                "incoming_damage": 120,
                "crit_chance": 3,
                "max_hp": 200,
            }
        },
    )
    strike(fight, dodge=57, crit=5, roll=97)
    assert steps(fight) == [
        ("base", 30),
        ("defence", 25),
        ("roll", 24),
        ("multiplier", 43),
        ("crit", 107),
    ]


@pytest.mark.parametrize(
    ("owner", "stat", "effect", "step", "baseline"),
    [
        ("boss", "attack", SLASH, ("base", 40), ("base", 30)),
        ("ultima", "defence", SLASH, ("defence", 15), ("defence", 25)),
        ("boss", "outgoing_damage", SLASH, ("multiplier", 50), ("multiplier", 25)),
        ("ultima", "incoming_damage", SLASH, ("multiplier", 50), ("multiplier", 25)),
        ("ultima", "resistance.fire", FIRE, ("element", 15), ("element", 30)),
    ],
)
def test_statistics_are_read_against_the_other_unit_and_in_the_hit(
    owner, stat, effect, step, baseline
):
    op = "mul" if stat in {"outgoing_damage", "incoming_damage"} else "add"
    value = {"attack": 10, "defence": 10, "resistance.fire": 50}.get(stat, 200)
    fight = duel(
        effect,
        passives=[modifier("edge", stat, op, value, ENEMY_SLASH)],
        **{owner: {"passives": ["edge"]}},
    )
    strike(fight, dodge=57)
    assert step in steps(fight)
    assert baseline not in steps(fight)


def test_the_crit_and_dodge_chances_are_read_against_the_other_unit_and_in_the_hit():
    luck = modifier("luck", "crit_chance", "add", 90, ENEMY_SLASH)
    fight = duel(passives=[luck], boss={"passives": ["luck"]})
    strike(fight, dodge=57, crit=50)
    assert steps(fight)[-1] == ("crit", 62)
    grace = modifier("grace", "dodge_chance", "add", 80, ENEMY_SLASH)
    fight = duel(passives=[grace], ultima={"passives": ["grace"]})
    strike(fight, dodge=57)
    assert outcomes(fight) == ["evaded"]


def test_a_hit_by_percentage_of_the_maximum_takes_it_from_the_target():
    fight = duel(
        {"type": "damage", "max_hp_percent": 10},
        boss={"stats": {"max_hp": 500}},
        ultima={"stats": {"max_hp": 80}},
    )
    strike(fight, dodge=57)
    assert steps(fight) == [("base", 8), ("defence", 3), ("roll", 3), ("multiplier", 3)]


def test_each_multiplication_is_rounded_down_and_the_two_percentages_once():
    fight = duel(
        boss={"stats": {"outgoing_damage": 150}},
        ultima={"stats": {"incoming_damage": 150}},
    )
    strike(fight, dodge=57, roll=95)
    assert steps(fight) == [
        ("base", 30),
        ("defence", 25),
        ("roll", 23),
        ("multiplier", 51),
    ]
    fight = duel(
        boss={"stats": {"outgoing_damage": 150}},
        ultima={"stats": {"incoming_damage": 150}},
    )
    strike(fight, dodge=57, roll=100)
    assert steps(fight)[-1] == ("multiplier", 56)


@pytest.mark.parametrize(("roll", "roll_step"), [(95, 23), (100, 25), (105, 26)])
def test_the_roll_scales_the_damage_and_rounds_down(roll, roll_step):
    fight = duel()
    strike(fight, dodge=57, roll=roll)
    assert steps(fight)[2] == ("roll", roll_step)


@pytest.mark.parametrize(
    ("resistance", "element", "amount", "immune"),
    [
        (0, 30, 30, False),
        (30, 21, 21, False),
        (-50, 45, 45, False),
        (99, 0, 1, False),
        (100, 0, 0, True),
    ],
)
def test_an_element_is_reduced_by_resistance_and_not_by_defence(
    resistance, element, amount, immune
):
    fight = duel(FIRE, ultima={"stats": {"resistances": {"fire": resistance}}})
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    names = [name for name, _ in steps(fight)]
    assert names[:2] == ["base", "element"] and "defence" not in names
    assert steps(fight)[1] == ("element", element)
    assert (damage.data["amount"], damage.data["immune"], "minimum" in names) == (
        amount,
        immune,
        amount == 1,
    )
    assert damage.data["element"] == "fire" and damage.hit.element == "fire"


def test_a_physical_hit_ignores_resistances_and_says_so():
    fight = duel(ultima={"stats": {"resistances": {"fire": 100}}})
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert steps(fight) == BASE
    assert (damage.data["amount"], damage.data["immune"], damage.data["element"]) == (
        25,
        False,
        "physical",
    )


@pytest.mark.parametrize(
    ("boss", "ultima", "roll", "expected"),
    [
        (
            {},
            {"defence": 30},
            100,
            [
                ("base", 30),
                ("defence", 0),
                ("roll", 0),
                ("multiplier", 0),
                ("minimum", 1),
            ],
        ),
        (
            {},
            {"defence": 31},
            100,
            [
                ("base", 30),
                ("defence", 0),
                ("roll", 0),
                ("multiplier", 0),
                ("minimum", 1),
            ],
        ),
        (
            {},
            {"defence": 29},
            100,
            [("base", 30), ("defence", 1), ("roll", 1), ("multiplier", 1)],
        ),
        (
            {},
            {"defence": 29},
            95,
            [
                ("base", 30),
                ("defence", 1),
                ("roll", 0),
                ("multiplier", 0),
                ("minimum", 1),
            ],
        ),
        (
            {"attack": 0},
            {},
            100,
            [
                ("base", 0),
                ("defence", 0),
                ("roll", 0),
                ("multiplier", 0),
                ("minimum", 1),
            ],
        ),
    ],
)
def test_defence_never_goes_below_zero_and_the_minimum_is_one(
    boss, ultima, roll, expected
):
    fight = duel(boss={"stats": boss}, ultima={"stats": ultima})
    strike(fight, dodge=57, roll=roll)
    damage = last(fight, EventKind.DAMAGE)
    assert steps(fight) == expected
    assert (damage.data["amount"], damage.data["immune"]) == (expected[-1][1], False)


@pytest.mark.parametrize(
    ("boss", "ultima"),
    [
        ({"outgoing_damage": 0}, {}),
        ({}, {"incoming_damage": 0}),
    ],
)
def test_a_zero_percentage_makes_the_target_immune(boss, ultima):
    fight = duel(boss={"stats": boss}, ultima={"stats": ultima})
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert steps(fight)[-1] == ("multiplier", 0) and (
        damage.data["amount"],
        damage.data["immune"],
    ) == (0, True)
    assert fight.state.units["ultima"].hp == 100


@pytest.mark.parametrize(
    ("percents", "crit", "expected"),
    [
        ([30], 83, [("reduction", 17)]),
        ([30, 20], 83, [("reduction", 14)]),
        ([10, 20, 30], 83, [("reduction", 12)]),
        ([99], 83, [("reduction", 0), ("minimum", 1)]),
        ([100], 83, [("reduction", 0)]),
        ([50, 100], 83, [("reduction", 0)]),
        ([30], 5, [("crit", 62), ("reduction", 43)]),
        ([], 5, [("crit", 62)]),
    ],
)
def test_reductions_come_after_the_critical_and_are_rounded_once(
    percents, crit, expected
):
    fight = duel(scene={"direction": reducing(*percents)})
    strike(fight, dodge=57, crit=crit)
    assert steps(fight)[4:] == expected
    damage = last(fight, EventKind.DAMAGE)
    assert damage.data["immune"] is (100 in percents)


def test_a_hit_that_leaves_nothing_has_no_reduction_step_without_reactions():
    fight = duel()
    strike(fight, dodge=57)
    assert steps(fight) == BASE


def test_a_hit_is_announced_by_its_phases_and_every_event_names_the_unit_that_hits():
    fight = duel()
    strike(fight, dodge=57)
    assert kinds(fight) == ["skill_used", "hit_incoming", "damage", "hit_concluded"]
    for kind in (EventKind.HIT_INCOMING, EventKind.DAMAGE, EventKind.HIT_CONCLUDED):
        event = last(fight, kind)
        assert (event.cause, event.subject) == ("boss", "ultima")
        assert event.hit == last(fight, EventKind.HIT_INCOMING).hit
    hit = last(fight, EventKind.HIT_INCOMING).hit
    assert (hit.source, hit.target, hit.skill, hit.tags, hit.element) == (
        "boss",
        "ultima",
        "slash",
        (),
        "physical",
    )
    assert (hit.direction, hit.critical) == (Direction.FRONT, False)


def test_an_evaded_hit_is_concluded_with_its_dodge_and_nothing_more():
    fight = duel()
    strike(fight, dodge=12)
    assert kinds(fight) == ["skill_used", "hit_evaded", "hit_concluded"]
    for kind in (EventKind.HIT_EVADED, EventKind.HIT_CONCLUDED):
        event = last(fight, kind)
        assert (event.cause, event.subject) == ("boss", "ultima")
        assert event.hit.element == "physical" and event.hit.skill == "slash"
    assert fight.state.units["ultima"].hp == 100 and fight.state.hits == {}


def test_a_canceled_hit_is_absorbed_and_does_no_damage():
    fight = duel(statuses=[SHIELD])
    fight.state.units["ultima"].statuses.append(
        StatusInstance("shield", None, None, 3, 90, 0)
    )
    strike(fight, dodge=57)
    assert kinds(fight) == [
        "skill_used",
        "hit_incoming",
        "charges_changed",
        "hit_absorbed",
        "hit_concluded",
    ]
    for kind in (EventKind.HIT_ABSORBED, EventKind.HIT_CONCLUDED):
        event = last(fight, kind)
        assert (event.cause, event.subject) == ("boss", "ultima")
        assert event.hit == last(fight, EventKind.HIT_INCOMING).hit
    assert (
        outcomes(fight) == ["absorbed"]
        and fight.state.units["ultima"].hp == 100
        and fight.state.hits == {}
    )


def test_defensive_mode_and_a_shield_both_answer_the_same_announcement():
    fight = duel(
        resources=[AP],
        passives=[DEFENSIVE, ENERGISING],
        statuses=[SHIELD],
        ultima={
            "passives": ["defensive_mode", "energising_pain"],
            "resources": {"ap": {}},
        },
    )
    fight.state.units["ultima"].statuses.append(
        StatusInstance("shield", None, None, 3, 90, 0)
    )
    strike(fight, dodge=57)
    assert outcomes(fight) == ["absorbed"]
    assert (
        fight.state.units["ultima"].resources["ap"].value == 1
        and fight.state.units["ultima"].hp == 100
    )


def test_a_hit_that_was_canceled_and_whose_target_falls_is_missed_not_absorbed():
    cancel_and_kill = reaction(
        "hit_incoming",
        to(None, {"type": "cancel_hit"}),
        to("subject", {"type": "lose_hp", "max_hp_percent": 100}),
    )
    fight = duel(scene={"direction": [cancel_and_kill]})
    strike(fight, dodge=57)
    assert kinds(fight) == [
        "skill_used",
        "hit_incoming",
        "hp_lost",
        "knocked_out",
        "hit_concluded",
    ]
    assert outcomes(fight) == ["missed"] and fight.state.hits == {}


@pytest.mark.parametrize(("hp", "left"), [(25, None), (26, 1)])
def test_damage_that_exactly_takes_the_last_hit_points_knocks_out(hp, left):
    fight = duel(
        resources=[AP],
        passives=[ENERGISING],
        ultima={"hp": hp, "passives": ["energising_pain"], "resources": {"ap": {}}},
    )
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert damage.data["amount"] == 25 and damage.data["hp"] == (left or 0)
    expected = ["skill_used", "hit_incoming", "damage"]
    expected += ["resource_changed"] if left else ["knocked_out"]
    assert kinds(fight) == expected + ["hit_concluded"]
    assert outcomes(fight) == ["landed"]
    assert fight.state.units["ultima"].resources["ap"].value == (3 if left else 2)


def test_the_hit_points_never_go_below_zero_and_the_event_says_the_whole_amount():
    fight = duel(ultima={"hp": 3})
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert (
        damage.data["amount"],
        damage.data["hp"],
        fight.state.units["ultima"].hp,
    ) == (25, 0, 0)


@pytest.mark.parametrize(
    ("dodge", "statuses", "passives"),
    [(57, [], []), (12, [], []), (57, ["shield"], [])],
    ids=["landed", "evaded", "absorbed"],
)
def test_hits_dealt_and_taken_are_heard_only_by_a_hit_that_lands(
    dodge, statuses, passives
):
    dealt = {
        "id": "vengeful",
        "name": "Vengeful",
        "reactions": [
            reaction(
                "hit_dealt",
                to("bearer", {"type": "gain_resource", "resource": "ap", "amount": 1}),
            )
        ],
    }
    fight = duel(
        resources=[AP],
        passives=[ENERGISING, dealt],
        statuses=[SHIELD],
        boss={"passives": ["vengeful"], "resources": {"ap": {}}},
        ultima={"passives": ["energising_pain"], "resources": {"ap": {}}},
    )
    for name in statuses:
        fight.state.units["ultima"].statuses.append(
            StatusInstance(name, None, None, 3, 90, 0)
        )
    strike(fight, dodge=dodge)
    landed = outcomes(fight) == ["landed"]
    assert fight.state.units["boss"].resources["ap"].value == (3 if landed else 2)
    assert fight.state.units["ultima"].resources["ap"].value == (3 if landed else 2)


def test_a_target_that_does_not_fight_is_not_hit_at_all():
    for unit_state, hp in [
        (UnitStatus.KO, 0),
        (UnitStatus.EXITED, 100),
        (UnitStatus.ON_FIELD, 0),
    ]:
        fight = duel()
        ultima = fight.state.units["ultima"]
        ultima.unit_state, ultima.hp = unit_state, hp
        counter, log = fight.state.counter, len(fight.state.log)
        fight.state.dice = ScriptedDice([], [])
        fight.drain([StartHit("boss", "ultima", "slash", SLASH_EFFECT, ())])
        assert (fight.state.counter, len(fight.state.log), fight.state.hits) == (
            counter,
            log,
            {},
        )


def test_a_second_effect_of_the_skill_on_a_target_the_first_one_took_down_makes_no_hit():
    finish = skill(
        "finish", enemies({"type": "lose_hp", "max_hp_percent": 100}), enemies(SLASH)
    )
    fight = duel(skills=[finish], boss={"skills": ["finish"]})
    fight.state.dice = ScriptedDice([], [])
    fight.drain([UseSkill("boss", "finish", "ultima", command=False)])
    assert kinds(fight) == ["skill_used", "hp_lost", "knocked_out"]
    assert EventKind.EFFECT_SKIPPED not in [e.kind for e in fight.state.log]
    assert fight.state.counter == 0


def test_hits_are_numbered_with_the_counter_of_the_battle_and_leave_nothing_behind():
    fight = duel(statuses=[SHIELD])
    fight.state.counter = 41
    strike(fight, dodge=57)
    first = last(fight, EventKind.HIT_INCOMING).hit.id
    strike(fight, dodge=12)
    second = last(fight, EventKind.HIT_EVADED).hit.id
    assert (first, second, fight.state.counter) == (
        42,
        43,
        43,
    ) and fight.state.hits == {}


def test_a_hit_made_by_a_reaction_carries_the_reaction_label():
    for from_reaction, tags in [(True, ("reaction",)), (False, ())]:
        fight = duel()
        fight.state.dice = ScriptedDice([57, 83], [100])
        call = Call(
            me="boss",
            source="boss",
            recipient="ultima",
            skill="slash",
            from_reaction=from_reaction,
        )
        fight.drain([Do(SLASH_EFFECT, call)])
        assert last(fight, EventKind.HIT_INCOMING).hit.tags == tags
        assert last(fight, EventKind.DAMAGE).hit.tags == tags


def test_damage_that_does_not_come_from_a_skill_is_not_a_hit():
    fight = duel()
    fight.state.dice = ScriptedDice([], [])
    call = Call(me="boss", source="boss", recipient="ultima")
    fight.drain([Do(SLASH_EFFECT, call)])
    assert kinds(fight) == ["damage"] and last(fight, EventKind.DAMAGE).hit is None
    assert fight.state.counter == 0


def test_indirect_damage_to_a_unit_that_does_not_fight_is_skipped():
    fight = duel()
    fight.state.units["ultima"].hp = 0
    fight.state.units["ultima"].unit_state = UnitStatus.KO
    call = Call(me="boss", source="boss", recipient="ultima")
    fight.drain([Do(SLASH_EFFECT, call)])
    assert last(fight, EventKind.EFFECT_SKIPPED).data["why"] == "not_fighting"


# --- Reductions and cancellations act on the hit that the event names. ---


def open_hits(fight, count=1):
    """Starts `count` hits without answering them: they stay in progress."""
    fight.state.dice = ScriptedDice([57, 83] * count, [100] * count)
    for _ in range(count):
        StartHit("boss", "ultima", "slash", SLASH_EFFECT, ()).apply(fight.state)
    return list(fight.state.hits.values())


def answer(fight, effect, hit):
    """Applies `effect` as a reaction to the announcement of `hit` (None: of an event without one)."""
    event = Event(
        EventKind.HIT_INCOMING,
        "boss",
        "ultima",
        hit=None if hit is None else hit.snapshot(),
    )
    call = Call(
        me="ultima", source="ultima", recipient=None, event=event, from_reaction=True
    )
    fight.drain([Do(TypeAdapter(EffectDef).validate_python(effect), call)])


def test_reduce_hit_and_cancel_hit_change_the_hit_of_the_event_and_no_other():
    fight = duel()
    first, second = open_hits(fight, 2)
    answer(fight, {"type": "reduce_hit", "percent": 30}, second)
    answer(fight, {"type": "reduce_hit", "percent": 20}, second)
    assert (first.reductions, second.reductions) == ([], [30, 20])
    answer(fight, {"type": "cancel_hit"}, first)
    assert (first.canceled, second.canceled) == (True, False)
    assert kinds(fight) == []


def test_reduce_hit_and_cancel_hit_do_nothing_to_a_hit_that_is_no_longer_in_progress():
    fight = duel()
    (hit,) = open_hits(fight)
    del fight.state.hits[hit.number]
    log = len(fight.state.log)
    answer(fight, {"type": "reduce_hit", "percent": 30}, hit)
    answer(fight, {"type": "cancel_hit"}, hit)
    assert (hit.reductions, hit.canceled, fight.state.hits, len(fight.state.log)) == (
        [],
        False,
        {},
        log,
    )


def test_reduce_hit_and_cancel_hit_do_nothing_for_an_event_that_has_no_hit():
    fight = duel()
    (hit,) = open_hits(fight)
    answer(fight, {"type": "reduce_hit", "percent": 30}, None)
    answer(fight, {"type": "cancel_hit"}, None)
    assert (hit.reductions, hit.canceled) == ([], False)


@pytest.mark.parametrize("order", [["cancel", "reduce"], ["reduce", "cancel"]])
def test_a_canceled_and_reduced_hit_is_absorbed_whatever_the_order(order):
    effects = {
        "cancel": {"type": "cancel_hit"},
        "reduce": {"type": "reduce_hit", "percent": 30},
    }
    fight = duel(
        scene={
            "direction": [
                reaction("hit_incoming", *(to(None, effects[name]) for name in order))
            ]
        }
    )
    strike(fight, dodge=57)
    assert outcomes(fight) == ["absorbed"] and fight.state.units["ultima"].hp == 100


# --- Direction. ---


def grid_duel(facing, boss_at):
    return duel(
        boss={"at": boss_at},
        ultima={"at": (2, 2), "facing": facing},
        scene={"gridless": False},
    )


@pytest.mark.parametrize(
    ("facing", "boss_at", "direction"),
    [
        ("down", (2, 3), Direction.FRONT),
        ("down", (3, 2), Direction.SIDE),
        ("down", (1, 2), Direction.SIDE),
        ("down", (2, 1), Direction.BACK),
        ("right", (3, 2), Direction.FRONT),
        ("right", (2, 3), Direction.SIDE),
        ("right", (1, 2), Direction.BACK),
        ("up", (2, 3), Direction.BACK),
        ("left", (2, 0), Direction.SIDE),
        ("left", (0, 3), Direction.FRONT),
    ],
)
def test_the_direction_comes_from_the_cell_of_the_source_and_the_facing_of_the_target(
    facing, boss_at, direction
):
    fight = grid_duel(facing, boss_at)
    start(fight)
    assert last(fight, EventKind.HIT_INCOMING).hit.direction is direction


def test_a_source_without_a_cell_hits_from_the_front():
    fight = grid_duel("down", (2, 1))
    fight.state.units["boss"].position = None
    start(fight)
    assert last(fight, EventKind.HIT_INCOMING).hit.direction is Direction.FRONT


def test_without_a_grid_hits_come_from_the_front():
    fight = duel()
    start(fight)
    assert last(fight, EventKind.HIT_INCOMING).hit.direction is Direction.FRONT


def test_the_direction_is_read_when_the_hit_starts_not_when_the_skill_is_announced():
    fight = grid_duel("down", (2, 3))
    start(fight)
    assert last(fight, EventKind.HIT_INCOMING).hit.direction is Direction.FRONT
    fight.state.units["ultima"].facing = "up"
    start(fight)
    assert last(fight, EventKind.HIT_INCOMING).hit.direction is Direction.BACK


# --- The effect cap. ---


def test_a_hit_cut_by_the_effect_cap_stays_in_progress_in_a_battle_that_is_over(
    monkeypatch,
):
    monkeypatch.setattr("src.engine.battle.EFFECT_CAP", 5)
    fight = duel()
    strike(fight, dodge=57)
    assert (
        fight.state.outcome is not None
        and fight.state.outcome.result is Result.INTERRUPTED
    )
    assert list(fight.state.hits) == [1] and "damage" not in kinds(fight)
    assert fight.state.log[-1].kind is EventKind.BATTLE_ENDED


def test_damage_inside_a_reaction_stays_indirect_and_the_hit_comes_from_the_source_of_the_call():
    fight = duel()
    fight.state.dice = ScriptedDice([], [])
    call = Call(me="ultima", source="boss", recipient="ultima", from_reaction=True)
    fight.drain([Do(SLASH_EFFECT, call)])
    assert kinds(fight) == ["damage"] and last(fight, EventKind.DAMAGE).hit is None
    fight.state.dice = ScriptedDice([57, 83], [100])
    call = Call(
        me="ultima",
        source="boss",
        recipient="ultima",
        skill="slash",
        from_reaction=True,
    )
    fight.drain([Do(SLASH_EFFECT, call)])
    hit = last(fight, EventKind.HIT_INCOMING).hit
    assert (hit.source, hit.target) == ("boss", "ultima")


# --- Fix round 1: the source falling, indirect damage in reactions, immunity and the full snapshot. ---


def test_a_source_that_falls_before_its_hit_still_hits():
    sacrifice = skill(
        "sacrifice",
        {"to": "user", "effect": {"type": "lose_hp", "max_hp_percent": 100}},
        enemies(SLASH),
    )
    fight = duel(skills=[sacrifice], boss={"skills": ["sacrifice"]})
    fight.state.dice = ScriptedDice([57, 83], [100])
    fight.drain([UseSkill("boss", "sacrifice", "ultima", command=False)])
    assert fight.state.units["boss"].unit_state is UnitStatus.KO
    assert kinds(fight) == [
        "skill_used", "hp_lost", "knocked_out", "hit_incoming", "damage", "hit_concluded",
    ]  # fmt: skip
    assert outcomes(fight) == ["landed"] and fight.state.units["ultima"].hp == 75
    assert fight.state.dice.left() == (0, 0)


def test_a_source_that_falls_during_the_announcement_still_hits():
    fall = reaction(
        "hit_incoming", to("cause", {"type": "lose_hp", "max_hp_percent": 100})
    )
    fight = duel(scene={"direction": [fall]})
    strike(fight, dodge=57)
    assert fight.state.units["boss"].unit_state is UnitStatus.KO
    assert kinds(fight) == [
        "skill_used", "hit_incoming", "hp_lost", "knocked_out", "damage", "hit_concluded",
    ]  # fmt: skip
    assert outcomes(fight) == ["landed"] and fight.state.units["ultima"].hp == 75


def test_damage_in_a_reaction_to_a_hit_is_indirect_and_triggers_no_reaction_to_hits():
    thorns = {
        "id": "thorns",
        "name": "Thorns",
        "reactions": [
            reaction("hit_taken", to("cause", {"type": "damage", "power": 10}))
        ],
    }
    sore = {
        "id": "sore",
        "name": "Sore",
        "reactions": [
            reaction("hit_taken", to("bearer", {"type": "lose_hp", "amount": 7}))
        ],
    }
    spiteful = {
        "id": "spiteful",
        "name": "Spiteful",
        "reactions": [
            reaction("hit_dealt", to("bearer", {"type": "lose_hp", "amount": 3}))
        ],
    }
    fight = duel(
        passives=[thorns, sore, spiteful],
        boss={"passives": ["sore"]},
        ultima={"passives": ["thorns", "spiteful"]},
    )
    strike(fight, dodge=57)
    damages = [e for e in fight.state.log if e.kind == EventKind.DAMAGE]
    assert [(e.subject, e.data["amount"], e.hit is None) for e in damages] == [
        ("ultima", 25, False),
        ("boss", 1, True),
    ]
    assert not [e for e in fight.state.log if e.kind == EventKind.HP_LOST]
    assert (fight.state.units["boss"].hp, fight.state.units["ultima"].hp) == (99, 75)


@pytest.mark.parametrize(
    ("effect", "boss", "ultima"),
    [
        (SLASH, {}, {"incoming_damage": 0}),
        (SLASH, {"outgoing_damage": 0}, {}),
        (FIRE, {}, {"resistances": {"fire": 100}}),
    ],
    ids=["incoming_damage", "outgoing_damage", "resistance"],
)
def test_an_immune_target_stays_immune_when_the_hit_is_also_reduced(
    effect, boss, ultima
):
    fight = duel(
        effect,
        boss={"stats": boss},
        ultima={"stats": ultima},
        scene={"direction": reducing(30)},
    )
    strike(fight, dodge=57)
    damage = last(fight, EventKind.DAMAGE)
    assert steps(fight)[-1] == ("reduction", 0)
    assert (damage.data["amount"], damage.data["immune"]) == (0, True)
    assert fight.state.units["ultima"].hp == 100


@pytest.mark.parametrize(("crit", "multiplier"), [(5, 12), (83, 25)])
def test_the_damage_statistics_are_read_knowing_whether_the_hit_is_critical(
    crit, multiplier
):
    guard = modifier("guard", "incoming_damage", "mul", 50, {"hit": {"critical": True}})
    fight = duel(passives=[guard], ultima={"passives": ["guard"]})
    strike(fight, dodge=57, crit=crit)
    assert steps(fight)[3] == ("multiplier", multiplier)


@pytest.mark.parametrize(
    ("boss_at", "base"),
    [((2, 1), 40), ((2, 3), 30), ((3, 2), 30)],
    ids=["back", "front", "side"],
)
def test_the_damage_statistics_are_read_knowing_where_the_hit_comes_from(boss_at, base):
    stab = modifier("stab", "attack", "add", 10, {"hit": {"from": ["back"]}})
    fight = duel(
        passives=[stab],
        boss={"passives": ["stab"], "at": boss_at},
        ultima={"at": (2, 2), "facing": "down"},
        scene={"gridless": False},
    )
    strike(fight, dodge=57)
    assert steps(fight)[0] == ("base", base)
