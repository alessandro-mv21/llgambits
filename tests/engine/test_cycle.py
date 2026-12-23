import copy
from dataclasses import replace

import pytest
from pydantic import TypeAdapter

from src.engine.conditions import Context
from src.engine.defs.base import Direction, Result, UnitStatus
from src.engine.defs.conditions import Condition
from src.engine.defs.effects import EffectDef
from src.engine.effects.base import HANDLERS, Applied, Call, handles
from src.engine.effects.do import Do
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.reactions import (
    listeners,
    reaction_context,
    reaction_effects,
    triggered,
)
from src.engine.state import Outcome, StatusInstance, ZoneInstance
from tests.engine.helpers import (
    Emit,
    ScriptedDice,
    enemies,
    events_of,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)

DAMAGE = Event(
    EventKind.DAMAGE,
    cause="a",
    subject="b",
    data={"amount": 1, "hp": 99, "element": "physical", "steps": [], "immune": False},
)
ENDED = Event(EventKind.TURN_ENDED, subject="a")
HIT = HitSnapshot(
    id=1,
    source="a",
    target="b",
    skill="slash",
    tags=(),
    direction=Direction.FRONT,
    critical=False,
    element="physical",
)
HIT_DAMAGE = Event(
    EventKind.DAMAGE,
    cause="a",
    subject="b",
    hit=HIT,
    data={"amount": 1, "hp": 99, "element": "physical", "steps": [], "immune": False},
)
CONTENT = {
    "skills": [
        skill("slash", enemies({"type": "damage", "power": 100})),
        skill("fireball", enemies({"type": "damage", "power": 100})),
    ],
    "statuses": [{"id": "burn", "name": "Burn"}, {"id": "chill", "name": "Chill"}],
    "resources": [
        {"id": "ap", "name": "AP", "max": 3, "start": 0, "per_turn": 0},
        {"id": "mp", "name": "MP", "max": 3, "start": 0, "per_turn": 0},
    ],
}
EFFECT = TypeAdapter(EffectDef)
CONDITION = TypeAdapter(Condition)


def talker(id, trigger, text, **fields):
    return {
        "id": id,
        "name": id,
        "reactions": [reaction(trigger, to(None, say(text)), **fields)],
    }


def battle(*passives, owned=None, ids="cab", opponents="b", content=None, **fields):
    owned = owned or {}
    units = [
        unit(
            u,
            team="opponent" if u in opponents else "player",
            at=(x, 0),
            passives=owned.get(u, []),
        )
        for x, u in enumerate(ids)
    ]
    return make_battle(
        make_catalog(
            passives=list(passives),
            **(content or {}),
            scenario=scenario(*units, **fields),
        )
    )


def spoken(fight):
    return [
        line["text"]
        for e in fight.state.log
        if e.kind == EventKind.DIALOGUE
        for line in e.data["lines"]
    ]


def logged(fight, kind):
    return [e for e in fight.state.log if e.kind == kind]


class Birth:
    def apply(self, state):
        state.units["c"].born = state.applied
        return Applied(events=(DAMAGE,))


class Forever:
    def apply(self, state):
        return Applied(events=(ENDED,), children=(self,))


class Chain:
    """`length` effects one after the other, each one the child of the one before."""

    def __init__(self, length):
        self.length = length

    def apply(self, state):
        return Applied(
            events=(ENDED,),
            children=(Chain(self.length - 1),) if self.length > 1 else (),
        )


def test_reactions_come_right_after_their_effect_in_rule_2_order():
    fight = battle(
        talker("pa", "damage", "cause"),
        talker("pb", "damage", "subject"),
        talker("pc", "damage", "other"),
        owned={"a": ["pa"], "b": ["pb"], "c": ["pc"]},
        direction=[reaction("damage", to(None, say("direction")))],
    )
    fight.drain(
        [
            Emit([DAMAGE], children=[Emit([ENDED])]),
            Emit([Event(EventKind.BATTLE_STARTED)]),
        ]
    )
    assert spoken(fight) == ["cause", "subject", "other", "direction"]
    kinds = [
        e.kind for e in fight.state.log if e.kind not in {EventKind.REACTION_FIRED}
    ]
    assert kinds == ["damage"] + ["dialogue"] * 4 + ["turn_ended", "battle_started"]


def test_reactions_to_one_event_see_the_same_state():
    fight = battle(
        variables={"v": 0},
        direction=[
            reaction(
                "damage",
                to(None, {"type": "set_variable", "variable": "v", "value": 1}),
            ),
            reaction(
                "damage",
                to(None, say("old value")),
                condition={
                    "compare": {"quantity": "variable", "variable": "v"},
                    "op": "=",
                    "value": 0,
                },
            ),
        ],
    )
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["old value"] and fight.state.variables == {"v": 1}


def test_limits_are_spent_when_a_reaction_fires():
    fight = battle(
        direction=[
            reaction("damage", to(None, say("turn")), limit="once_per_turn"),
            reaction("damage", to(None, say("battle")), limit="once_per_battle"),
        ]
    )
    fight.drain([Emit([DAMAGE, DAMAGE])])
    fight.state.fired_this_turn.clear()
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["turn", "battle", "turn"]


def test_a_reaction_never_fires_on_its_own_consequences():
    fight = battle(talker("echo", "dialogue", "echo"), owned={"a": ["echo"]})
    fight.drain([Emit([Event(EventKind.DIALOGUE, data={"id": None, "lines": []})])])
    assert spoken(fight) == ["echo"]
    blocked = [
        e.data["instance"]
        for e in fight.state.log
        if e.kind == EventKind.REACTION_BLOCKED
    ]
    assert blocked == ["a/passive/echo/0"]


def test_effect_conditions_and_chances_always_draw():
    fight = battle(
        direction=[
            reaction(
                "damage",
                to(None, say("never"), **{"if": {"any": []}, "chance": 50}),
                to(None, say("lucky"), chance=50),
                to(None, say("unlucky"), chance=50),
            )
        ]
    )
    fight.state.dice = ScriptedDice(percents=[10, 49, 50])
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["lucky"]
    assert [
        e.data["why"] for e in fight.state.log if e.kind == EventKind.EFFECT_SKIPPED
    ] == ["condition", "chance"]
    assert fight.state.dice.left() == (0, 0)


def test_any_event_skips_the_log_only_ones():
    fight = battle(direction=[reaction("any", to(None, say("seen")))])
    skipped = Event(
        EventKind.EFFECT_SKIPPED,
        data={"effect": "heal", "recipient": None, "why": "chance"},
    )
    fight.drain([Emit([skipped, ENDED])])
    assert spoken(fight) == ["seen"]


def test_bearers_out_of_the_fight_and_newborns_do_not_listen():
    fight = battle(
        talker("pa", "damage", "cause"),
        talker("pb", "damage", "subject"),
        talker("pc", "damage", "other"),
        owned={"a": ["pa"], "b": ["pb"], "c": ["pc"]},
    )
    fight.state.units["b"].hp = 0
    fight.drain([Birth(), Emit([DAMAGE])])
    assert spoken(fight) == ["cause", "cause", "other"]


def test_the_effect_cap_interrupts_the_battle():
    fight = battle(direction=[reaction("battle_ended", to(None, say("never")))])
    fight.drain([Forever()])
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", turns=0)
    assert [e.kind for e in fight.state.log].count(EventKind.TURN_ENDED) == 1000
    assert fight.state.log[-1].kind == EventKind.BATTLE_ENDED and spoken(fight) == []


# Rule 1: where the effects of a reaction go.


def test_the_reactions_of_an_effect_go_event_by_event_and_listener_by_listener():
    def answers(name):
        return [
            reaction("turn_ended", to(None, say(f"{name} ended"))),
            reaction("damage", to(None, say(f"{name} damage"))),
        ]

    fight = battle(
        {"id": "pa", "name": "pa", "reactions": answers("a")},
        {"id": "pb", "name": "pb", "reactions": answers("b")},
        owned={"a": ["pa"], "b": ["pb"]},
        direction=answers("direction"),
    )
    fight.drain([Emit([ENDED, DAMAGE])])
    assert spoken(fight) == [
        "a ended",
        "b ended",
        "direction ended",
        "a damage",
        "b damage",
        "direction damage",
    ]


def test_the_children_of_an_effect_keep_their_order_after_its_reactions():
    one, two = (
        Event(EventKind.TURN_ENDED, subject="a"),
        Event(EventKind.TURN_ENDED, subject="c"),
    )
    fight = battle(direction=[reaction("damage", to(None, say("reaction")))])
    fight.drain([Emit([DAMAGE], children=[Emit([one]), Emit([two])])])
    assert [
        (e.kind.value, e.subject)
        for e in fight.state.log
        if e.kind != EventKind.REACTION_FIRED
    ] == [("damage", "b"), ("dialogue", None), ("turn_ended", "a"), ("turn_ended", "c")]


def test_each_effect_is_applied_with_its_own_number():
    seen = []

    class Probe:
        def apply(self, state):
            seen.append(state.applied)
            return Applied(events=(DAMAGE,) if len(seen) == 1 else ())

    fight = battle(direction=[reaction("damage", to(None, say("x")))])
    fight.drain([Probe(), Probe()])
    # The reaction to the first damage is the second effect; the second probe is the third.
    assert seen == [1, 3] and fight.state.applied == 3


# Rule 2: who listens, and in which order.


def keys(fight, event=DAMAGE):
    return [listener.key for listener in listeners(fight.state, event)]


def test_cause_then_subject_then_the_others_in_scenario_order_then_zones_then_the_direction():
    fight = battle(
        *(talker(f"p{u}", "damage", u) for u in "abcde"),
        owned={u: [f"p{u}"] for u in "abcde"},
        ids="dcabe",
        content={"zones": [talker("zone", "damage", "zone")]},
        direction=[reaction("damage", to(None, say("direction")))],
    )
    fight.state.zones[(3, 3)] = ZoneInstance("zone", (3, 3), None, None, 1, 0)
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["a", "b", "d", "c", "e", "zone", "direction"]


def test_inside_a_unit_passives_come_first_then_statuses_in_order_of_application():
    def twin(name):
        return {
            "id": name,
            "name": name,
            "reactions": [
                reaction("damage", to(None, say(f"{name}0"))),
                reaction("damage", to(None, say(f"{name}1"))),
            ],
        }

    fight = battle(
        twin("pz"),
        twin("pa"),
        talker("pc", "damage", "c"),
        owned={"a": ["pz", "pa"], "c": ["pc"]},
        content={
            "statuses": [
                talker("zeta", "damage", "zeta"),
                talker("alpha", "damage", "alpha"),
            ]
        },
    )
    fight.state.units["a"].statuses += [
        StatusInstance("zeta", None, None, None, 2, 0),
        StatusInstance("alpha", None, None, None, 5, 0),
    ]
    assert keys(fight) == [
        "a/passive/pz/0",
        "a/passive/pz/1",
        "a/passive/pa/0",
        "a/passive/pa/1",
        "a/status/2/0",
        "a/status/5/0",
        "c/passive/pc/0",
    ]
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["pz0", "pz1", "pa0", "pa1", "zeta", "alpha", "c"]


def test_zones_are_heard_by_row_then_column_whatever_the_order_they_were_put_in():
    names = ("old", "a", "b", "c")
    fight = battle(content={"zones": [talker(f"zone_{n}", "damage", n) for n in names]})
    # The dict keeps the place of (0, 2) when its zone is replaced: it is first, then (1, 2), then (3, 0).
    for number, (name, cell) in enumerate(
        [("old", (0, 2)), ("a", (1, 2)), ("b", (3, 0)), ("c", (0, 2))], 1
    ):
        fight.state.zones[cell] = ZoneInstance(
            f"zone_{name}", cell, None, None, number, 0
        )
    assert list(fight.state.zones) == [(0, 2), (1, 2), (3, 0)]
    assert keys(fight) == ["zone/3/0", "zone/4/0", "zone/2/0"]


def test_a_unit_that_does_not_fight_does_not_listen_but_its_zone_does():
    fight = battle(
        talker("p", "damage", "x"),
        owned={"b": ["p"]},
        content={"zones": [talker("zone", "damage", "zone")]},
    )
    fight.state.zones[(3, 3)] = ZoneInstance("zone", (3, 3), "b", None, 1, 0)
    assert keys(fight) == ["b/passive/p/0", "zone/1/0"]
    for state in (UnitStatus.KO, UnitStatus.EXITED, UnitStatus.RESERVE):
        fight.state.units["b"].unit_state = state
        assert keys(fight) == ["zone/1/0"]
    fight.state.units["b"].unit_state = UnitStatus.ON_FIELD
    fight.state.units["b"].hp = 0
    assert keys(fight) == ["zone/1/0"]


def test_what_a_listener_knows_depends_on_what_it_belongs_to():
    fight = battle(
        talker("p", "damage", "x"),
        owned={"c": ["p"]},
        content={
            "statuses": [talker("s", "damage", "x")],
            "zones": [talker("z", "damage", "x")],
        },
        direction=[reaction("damage", to(None, say("x")))],
    )
    fight.state.units["c"].born = 4
    fight.state.units["a"].statuses.append(StatusInstance("s", "b", 2, None, 7, 9))
    fight.state.zones[(3, 3)] = ZoneInstance("z", (3, 3), "a", None, 8, 11)
    found = {
        (l.key, l.unit, l.me, l.source, l.cell, l.status, l.born)
        for l in listeners(fight.state, DAMAGE)
    }
    assert found == {
        ("a/status/7/0", "a", "a", "b", None, 7, 9),
        ("c/passive/p/0", "c", "c", "c", None, None, 4),
        ("zone/8/0", None, "a", "a", (3, 3), None, 11),
        ("direction/0", None, None, None, None, None, 0),
    }


def test_the_cause_and_the_subject_come_first_even_when_they_are_the_same_unit():
    fight = battle(
        *(talker(f"p{u}", "damage", u) for u in "cab"),
        owned={u: [f"p{u}"] for u in "cab"},
    )
    own = Event(EventKind.DAMAGE, cause="b", subject="b", data=DAMAGE.data)
    assert keys(fight, own) == ["b/passive/pb/0", "c/passive/pc/0", "a/passive/pa/0"]


# Trigger: the role of the bearer.


def test_a_unit_hears_the_role_it_plays():
    def roles(unit_id):
        return {
            "id": f"p{unit_id}",
            "name": unit_id,
            "reactions": [
                reaction(
                    {"event": "damage", "role": role},
                    to(None, say(f"{unit_id} {role}")),
                )
                for role in ("cause", "subject", "any")
            ],
        }

    fight = battle(
        roles("a"),
        roles("b"),
        roles("c"),
        owned={"a": ["pa"], "b": ["pb"], "c": ["pc"]},
    )
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["a cause", "a any", "b subject", "b any", "c any"]


def test_a_zone_hears_the_unit_on_its_cell():
    def zone(id, role):
        return {
            "id": id,
            "name": id,
            "reactions": [
                reaction({"event": "damage", "role": role}, to(None, say(id)))
            ],
        }

    placed = {
        (1, 0): zone("cause_here", "cause"),
        (2, 0): zone("subject_here", "subject"),
        (4, 4): zone("subject_elsewhere", "subject"),
        (2, 1): zone("cause_elsewhere", "cause"),
        (3, 3): zone("anyone", "any"),
    }
    fight = battle(content={"zones": list(placed.values())})
    for number, (cell, definition) in enumerate(placed.items(), 1):
        fight.state.zones[cell] = ZoneInstance(
            definition["id"], cell, None, None, number, 0
        )
    # a, the cause, is on (1, 0) and b, the subject, on (2, 0).
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["cause_here", "subject_here", "anyone"]


def test_a_zone_hears_a_step_where_it_arrives_not_where_the_unit_still_is():
    arrives = {"event": "step", "role": "subject"}
    fight = battle(
        content={
            "zones": [
                talker("here", arrives, "here"),
                talker("there", arrives, "there"),
            ]
        }
    )
    fight.state.zones[(1, 0)] = ZoneInstance("here", (1, 0), None, None, 1, 0)
    fight.state.zones[(3, 3)] = ZoneInstance("there", (3, 3), None, None, 2, 0)
    # The unit is still on (1, 0) in the state: the event alone says where the step ends.
    fight.drain(
        [
            Emit(
                [
                    Event(
                        EventKind.STEP, subject="a", data={"from": (1, 0), "to": (3, 3)}
                    )
                ]
            )
        ]
    )
    assert spoken(fight) == ["there"]


def test_hits_dealt_and_taken_are_damage_with_a_hit_where_the_bearer_is_the_cause_or_the_subject():
    fight = battle(
        talker("dealt", "hit_dealt", "dealt"),
        talker("taken", "hit_taken", "taken"),
        talker("any", "damage", "any damage"),
        owned={"a": ["dealt", "taken"], "b": ["dealt", "taken"], "c": ["any"]},
    )
    fight.drain([Emit([HIT_DAMAGE])])
    assert spoken(fight) == ["dealt", "taken", "any damage"]
    fight.state.log.clear()
    fight.drain([Emit([DAMAGE]), Emit([CONCLUDED])])
    assert spoken(fight) == ["any damage"]


def test_the_reports_of_reactions_follow_the_event_they_answer_in_the_log():
    fight = battle(
        direction=[
            reaction("turn_ended", to(None, say("ended"))),
            reaction("damage", to(None, say("damage"))),
        ]
    )
    fight.drain([Emit([ENDED, DAMAGE])])
    # Each event is followed at once by the reports of its reactions, not all
    # the events first; the effects of the reactions come after both.
    assert [e.kind.value for e in fight.state.log] == [
        "turn_ended",
        "reaction_fired",
        "damage",
        "reaction_fired",
        "dialogue",
        "dialogue",
    ]


def test_the_role_of_a_status_is_that_of_the_unit_that_carries_it_not_of_who_applied_it():
    taken = {"event": "damage", "role": "subject"}
    mark = {
        "id": "mark",
        "name": "Mark",
        "reactions": [
            reaction(taken, to(None, say("role"))),
            reaction("hit_taken", to(None, say("hit"))),
        ],
    }
    fight = battle(content={"statuses": [mark]})
    # c applied the mark that b carries.
    fight.state.units["b"].statuses.append(
        StatusInstance("mark", "c", None, None, 3, 0)
    )
    hit_on_c = replace(HIT, target="c")
    on_c = Event(
        EventKind.DAMAGE, cause="a", subject="c", hit=hit_on_c, data=DAMAGE.data
    )
    fight.drain([Emit([on_c])])
    assert spoken(fight) == []
    fight.drain([Emit([HIT_DAMAGE])])
    assert spoken(fight) == ["role", "hit"]


def test_a_zone_hears_hits_dealt_and_taken_by_the_cells_of_the_units():
    def zone(event):
        return talker(f"zone_{event}", event, event)

    fight = battle(content={"zones": [zone("hit_dealt"), zone("hit_taken")]})
    # a stands on (1, 0) and b on (2, 0).
    fight.state.zones[(1, 0)] = ZoneInstance("zone_hit_dealt", (1, 0), None, None, 1, 0)
    fight.state.zones[(2, 0)] = ZoneInstance("zone_hit_taken", (2, 0), None, None, 2, 0)
    fight.drain([Emit([HIT_DAMAGE])])
    assert spoken(fight) == ["hit_dealt", "hit_taken"]
    back = Event(
        EventKind.DAMAGE,
        cause="b",
        subject="a",
        hit=replace(HIT, source="b", target="a"),
        data=DAMAGE.data,
    )
    fight.state.log.clear()
    fight.drain([Emit([back])])
    assert spoken(fight) == []


# Trigger: the filters.


def fires(trigger, event, owner="a"):
    """Whether the reaction of a passive of `owner` with this trigger passes the trigger of rule 2."""
    fight = battle(talker("p", trigger, "x"), owned={owner: ["p"]}, content=CONTENT)
    fight.state.applied = 1  # Inside a chain: what the scenario created was born at 0.
    return any(
        l.key == f"{owner}/passive/p/0" and triggered(fight.state, l, event)
        for l in listeners(fight.state, event)
    )


SKILL_USED = Event(
    EventKind.SKILL_USED,
    cause="a",
    data={
        "skill": "slash",
        "aim": (2, 0),
        "target": None,
        "recipients": ["b", "c"],
        "from_reaction": False,
        "from_charge": False,
    },
)
APPLIED = Event(
    EventKind.STATUS_APPLIED,
    cause="c",
    subject="b",
    data={"status": "burn", "turns": 2, "charges": None},
)
REMOVED = Event(
    EventKind.STATUS_REMOVED, subject="b", data={"status": "burn", "reason": "expired"}
)
GAINED = Event(
    EventKind.RESOURCE_CHANGED,
    subject="a",
    data={"resource": "ap", "before": 0, "after": 1, "reason": "gain"},
)
CONCLUDED = Event(
    EventKind.HIT_CONCLUDED, cause="a", subject="b", hit=HIT, data={"outcome": "landed"}
)
FIRED = Event(EventKind.REACTION_FIRED, data={"instance": "x", "event": 0})
# fmt: off
FILTERS = [
    # The kind of event.
    ({"event": "damage"}, DAMAGE, True),
    ({"event": "heal"}, DAMAGE, False),
    ({"event": "any"}, DAMAGE, True),
    ({"event": "any"}, FIRED, False),
    # The cause and the subject, by unit, team and relation to me (a, a player).
    ({"event": "damage", "cause": {"unit": "a"}}, DAMAGE, True),
    ({"event": "damage", "cause": {"unit": "c"}}, DAMAGE, False),
    ({"event": "damage", "subject": {"unit": "b"}}, DAMAGE, True),
    ({"event": "damage", "subject": {"unit": "a"}}, DAMAGE, False),
    ({"event": "damage", "cause": {"team": "player"}}, DAMAGE, True),
    ({"event": "damage", "cause": {"team": "opponent"}}, DAMAGE, False),
    ({"event": "damage", "subject": {"team": "opponent"}}, DAMAGE, True),
    ({"event": "damage", "subject": {"team": "player"}}, DAMAGE, False),
    ({"event": "damage", "cause": {"relation": ["self"]}}, DAMAGE, True),
    ({"event": "damage", "cause": {"relation": ["ally", "enemy"]}}, DAMAGE, False),
    ({"event": "damage", "subject": {"relation": ["enemy"]}}, DAMAGE, True),
    ({"event": "damage", "subject": {"relation": ["self", "ally"]}}, DAMAGE, False),
    ({"event": "status_applied", "cause": {"relation": ["ally"]}}, APPLIED, True),
    ({"event": "status_applied", "cause": {"relation": ["enemy"]}}, APPLIED, False),
    ({"event": "damage", "cause": {"unit": "a", "team": "opponent"}}, DAMAGE, False),
    ({"event": "damage", "cause": {"unit": "a", "team": "player"}, "subject": {"unit": "b"}}, DAMAGE, True),
    # An actor the event does not have fails any filter on it.
    ({"event": "turn_ended", "cause": {"unit": "a"}}, ENDED, False),
    ({"event": "turn_ended", "cause": {"team": "player"}}, ENDED, False),
    ({"event": "turn_ended", "cause": {"relation": ["self"]}}, ENDED, False),
    # The data of the event.
    # The recipients of a skill: one of them has to match (a, the user, a player; b, an opponent; c, a player).
    ({"event": "skill_used", "recipient": {"unit": "b"}}, SKILL_USED, True),
    ({"event": "skill_used", "recipient": {"unit": "a"}}, SKILL_USED, False),
    ({"event": "skill_used", "recipient": {"team": "opponent"}}, SKILL_USED, True),
    ({"event": "skill_used", "recipient": {"team": "player"}}, SKILL_USED, True),
    ({"event": "skill_used", "recipient": {"unit": "b", "team": "player"}}, SKILL_USED, False),
    ({"event": "skill_used", "recipient": {"relation": ["enemy"]}}, SKILL_USED, True),
    ({"event": "skill_used", "recipient": {"relation": ["ally"]}}, SKILL_USED, True),
    ({"event": "skill_used", "recipient": {"relation": ["self"]}}, SKILL_USED, False),
    ({"event": "skill_used", "recipient": {"unit": "c", "relation": ["enemy"]}}, SKILL_USED, False),
    ({"event": "skill_used", "recipient": {"unit": "c", "relation": ["ally"]}}, SKILL_USED, True),
    ({"event": "skill_used", "skill": "slash"}, SKILL_USED, True),
    ({"event": "skill_used", "skill": "fireball"}, SKILL_USED, False),
    ({"event": "damage", "skill": "slash"}, HIT_DAMAGE, True),
    ({"event": "damage", "skill": "fireball"}, HIT_DAMAGE, False),
    ({"event": "damage", "skill": "slash"}, DAMAGE, False),
    ({"event": "status_applied", "status": "burn"}, APPLIED, True),
    ({"event": "status_applied", "status": "chill"}, APPLIED, False),
    ({"event": "resource_changed", "resource": "ap"}, GAINED, True),
    ({"event": "resource_changed", "resource": "mp"}, GAINED, False),
    ({"event": "status_removed", "reason": "expired"}, REMOVED, True),
    ({"event": "status_removed", "reason": "consumed"}, REMOVED, False),
    ({"event": "hit_concluded", "outcome": "landed"}, CONCLUDED, True),
    ({"event": "hit_concluded", "outcome": "missed"}, CONCLUDED, False),
    # All of them together.
    ({"event": "status_removed", "status": "burn", "reason": "expired", "subject": {"team": "opponent"}}, REMOVED, True),
    ({"event": "status_removed", "status": "burn", "reason": "consumed", "subject": {"team": "opponent"}}, REMOVED, False),
]
# fmt: on


@pytest.mark.parametrize(("trigger", "event", "expected"), FILTERS)
def test_a_trigger_matches_the_kind_of_the_event_and_every_filter_it_gives(
    trigger, event, expected
):
    assert fires(trigger, event) is expected


def test_a_reaction_with_a_failing_condition_or_a_spent_limit_does_not_pass_either():
    trigger = {"event": "damage"}
    condition = {"compare": {"quantity": "hp", "of": "bearer"}, "op": "<", "value": 50}
    fight = battle(
        talker("p", trigger, "x", condition=condition, limit="once_per_battle"),
        owned={"a": ["p"]},
    )
    fight.state.applied = 1
    (heard,) = [l for l in listeners(fight.state, DAMAGE) if l.key == "a/passive/p/0"]
    assert not triggered(fight.state, heard, DAMAGE)
    fight.state.units["a"].hp = 49
    assert triggered(fight.state, heard, DAMAGE)
    fight.state.fired_this_battle.add(heard.key)
    assert not triggered(fight.state, heard, DAMAGE)


# The context a reaction is asked about, and what its effects carry.


def passive_listener(fight, owner, passive="p"):
    return next(
        l
        for l in listeners(fight.state, DAMAGE)
        if l.key.startswith(f"{owner}/passive/{passive}/")
    )


def test_one_constructor_makes_the_context_of_every_reaction():
    fight = battle(
        talker("p", "damage", "x"),
        owned={"a": ["p"], "b": ["p"], "c": ["p"]},
        direction=[reaction("damage", to(None, say("x")))],
    )
    contexts = {
        l.key: reaction_context(l, HIT_DAMAGE)
        for l in listeners(fight.state, HIT_DAMAGE)
    }
    assert contexts == {
        "a/passive/p/0": Context("a", "b", HIT_DAMAGE, HIT),
        "b/passive/p/0": Context("b", "a", HIT_DAMAGE, HIT),
        "c/passive/p/0": Context("c", "b", HIT_DAMAGE, HIT),
        "direction/0": Context(None, "b", HIT_DAMAGE, HIT),
    }
    assert reaction_context(passive_listener(fight, "a"), DAMAGE).hit is None


def test_the_context_of_a_zone_is_that_of_its_creator():
    fight = battle(content={"zones": [talker("z", "damage", "x")]})
    fight.state.zones[(3, 3)] = ZoneInstance("z", (3, 3), "b", None, 1, 0)
    (zone,) = listeners(fight.state, DAMAGE)
    assert reaction_context(zone, DAMAGE) == Context("b", "a", DAMAGE, None)


def test_conditions_of_reactions_read_the_hit_of_the_event():
    slash = {"hit": {"skill": "slash"}}
    fight = battle(
        direction=[
            reaction("damage", to(None, say("condition")), condition=slash),
            reaction("damage", to(None, say("effect"), **{"if": slash})),
        ],
        content=CONTENT,
    )
    fight.drain([Emit([DAMAGE]), Emit([HIT_DAMAGE])])
    assert spoken(fight) == ["condition", "effect"]


def test_the_effects_of_a_reaction_name_their_recipients_by_role():
    fight = battle(
        content={
            "statuses": [
                {
                    "id": "s",
                    "name": "S",
                    "reactions": [
                        reaction(
                            "damage",
                            to("bearer", {"type": "heal", "amount": 1}),
                            to("other", {"type": "heal", "amount": 2}),
                            to("cause", {"type": "heal", "amount": 3}),
                            to("subject", {"type": "heal", "amount": 4}),
                            to(
                                "c",
                                {"type": "heal", "amount": 5},
                                chance=40,
                                **{"if": {"any": []}},
                            ),
                            to(None, say("x")),
                        )
                    ],
                }
            ]
        }
    )
    # The status is on b, the subject of the event, and was applied by c.
    fight.state.units["b"].statuses.append(StatusInstance("s", "c", None, None, 6, 0))
    (heard,) = [l for l in listeners(fight.state, HIT_DAMAGE) if l.status == 6]
    effects = reaction_effects(heard, HIT_DAMAGE)
    assert [e.effect.type for e in effects] == ["heal"] * 5 + ["dialogue"]
    assert [e.call for e in effects] == [
        Call(
            me="b",
            source="c",
            recipient=who,
            event=HIT_DAMAGE,
            hit=HIT,
            from_reaction=True,
            status=6,
        )
        for who in ("b", "a", "a", "b", "c", None)
    ]
    assert [e.chance for e in effects] == [None, None, None, None, 40, None]
    assert [e.condition for e in effects] == [None] * 4 + [
        CONDITION.validate_python({"any": []}),
        None,
    ]


def test_a_recipient_the_event_does_not_have_skips_the_effect(healed):
    fight = battle(
        direction=[
            reaction(
                "turn_ended",
                to("cause", {"type": "heal", "amount": 1}),
                to("subject", {"type": "heal", "amount": 1}),
            )
        ]
    )
    fight.drain([Emit([ENDED])])
    skipped = logged(fight, EventKind.EFFECT_SKIPPED)
    assert [dict(e.data) for e in skipped] == [
        {"effect": "heal", "recipient": None, "why": "no_recipient"}
    ]
    assert [call.recipient for _, _, call in healed] == ["a"]


# The log: what is told about reactions.


def test_a_fired_reaction_says_which_event_of_the_log_it_answers():
    fight = battle(
        {
            "id": "p",
            "name": "p",
            "reactions": [reaction("turn_ended", to(None, say("a")))],
        },
        owned={"a": ["p"]},
        direction=[reaction("damage", to(None, say("b")))],
    )
    fight.drain([Emit([ENDED, DAMAGE, ENDED])])
    fired = logged(fight, EventKind.REACTION_FIRED)
    assert [
        (e.data["instance"], fight.state.log[e.data["event"]].kind) for e in fired
    ] == [
        ("a/passive/p/0", "turn_ended"),
        ("direction/0", "damage"),
        ("a/passive/p/0", "turn_ended"),
    ]
    assert len({e.data["event"] for e in fired}) == 3
    assert fired[0].cause is None and fired[0].subject is None


def test_a_blocked_reaction_says_which_event_it_would_have_answered():
    fight = battle(talker("echo", "dialogue", "echo"), owned={"a": ["echo"]})
    fight.drain([Emit([Event(EventKind.DIALOGUE, data={"id": None, "lines": []})])])
    (blocked,) = logged(fight, EventKind.REACTION_BLOCKED)
    answered = fight.state.log[blocked.data["event"]]
    assert blocked.data["instance"] == "a/passive/echo/0"
    assert (
        answered.kind == EventKind.DIALOGUE
        and answered.data["lines"][0]["text"] == "echo"
    )


# Rule 3: arrest.


def test_a_chain_of_reactions_stops_when_it_comes_back_to_one_of_its_own():

    def one(amount):
        return {"type": "add_variable", "variable": "v", "amount": amount}

    fight = battle(
        variables={"v": 0},
        direction=[
            reaction("damage", to(None, one(1))),
            reaction("variable_changed", to(None, one(10))),
            reaction("variable_changed", to(None, say("r2"))),
        ],
    )
    fight.drain([Emit([DAMAGE])])
    # direction/1 adds 10 once and is blocked by its own change; direction/2 answers both changes.
    assert fight.state.variables == {"v": 11} and fight.state.outcome is None
    assert spoken(fight) == ["r2", "r2"]
    assert [e.data["instance"] for e in logged(fight, EventKind.REACTION_BLOCKED)] == [
        "direction/1"
    ]
    assert [e.data["instance"] for e in logged(fight, EventKind.REACTION_FIRED)] == [
        "direction/0",
        "direction/1",
        "direction/2",
        "direction/2",
    ]


def test_an_event_points_at_the_report_of_the_nearest_reaction_it_comes_from():
    fight = battle(
        direction=[
            reaction(
                "battle_started",
                to(None, {"type": "set_variable", "variable": "x", "value": 1}),
                to(None, say("hello")),
            ),
            reaction("variable_changed", to(None, say("changed"))),
        ],
        variables={"x": 0},
    )
    fight.start()
    log = fight.state.log
    first, second = [i for i, e in enumerate(log) if e.kind is EventKind.REACTION_FIRED]
    assert log[first].reaction is None
    assert log[first + 1].kind is EventKind.VARIABLE_CHANGED
    assert log[first + 1].reaction == first
    assert log[second].reaction == first
    assert [
        (e.data["lines"][0]["text"], e.reaction)
        for e in events_of(fight, EventKind.DIALOGUE)
    ] == [("changed", second), ("hello", first)]
    assert all(e.reaction is None for e in events_of(fight, EventKind.TURN_STARTED))


def test_the_children_of_an_effect_keep_its_reaction():
    fight = battle(
        direction=[
            reaction("battle_started", to("b", {"type": "lose_hp", "amount": 100}))
        ]
    )
    fight.start()
    log = fight.state.log
    (fired,) = [i for i, e in enumerate(log) if e.kind is EventKind.REACTION_FIRED]
    (lost,) = events_of(fight, EventKind.HP_LOST)
    (down,) = events_of(fight, EventKind.KNOCKED_OUT)
    (ended,) = events_of(fight, EventKind.BATTLE_ENDED)
    assert (lost.reaction, down.reaction) == (fired, fired)
    assert ended.reaction is None


def test_a_blocked_report_has_the_reaction_of_the_effect_it_answers():
    def one(amount):
        return {"type": "add_variable", "variable": "v", "amount": amount}

    fight = battle(
        variables={"v": 0},
        direction=[
            reaction("damage", to(None, one(1))),
            reaction("variable_changed", to(None, one(10))),
        ],
    )
    fight.drain([Emit([DAMAGE])])
    log = fight.state.log
    fired = [i for i, e in enumerate(log) if e.kind is EventKind.REACTION_FIRED]
    (blocked,) = events_of(fight, EventKind.REACTION_BLOCKED)
    answered = log[blocked.data["event"]]
    assert answered.kind is EventKind.VARIABLE_CHANGED and answered.reaction == fired[1]
    assert blocked.reaction == answered.reaction


def test_the_same_reaction_fires_again_for_independent_events_and_commands():
    fight = battle(talker("p", "damage", "hit"), owned={"a": ["p"]})
    fight.drain([Emit([DAMAGE, DAMAGE]), Emit([DAMAGE])])
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["hit"] * 4


def spawning(monkeypatch, *children):
    """Makes every dialogue say its first line and leave `children` behind it."""

    def handler(state, effect, call):
        line = {"speaker": "x", "unit": None, "text": effect.lines[0].text}
        return Applied(
            events=(Event(EventKind.DIALOGUE, data={"id": None, "lines": [line]}),),
            children=children,
        )

    monkeypatch.setitem(HANDLERS, "dialogue", handler)


def test_children_inherit_the_origin_of_their_parent(monkeypatch):
    spawning(monkeypatch, Emit([ENDED]))
    fight = battle(direction=[reaction("any", to(None, say("loop")))])
    fight.drain([Emit([DAMAGE])])
    # Its dialogue and the turn that ends as a child of that dialogue are both consequences of the reaction.
    assert spoken(fight) == ["loop"] and fight.state.outcome is None
    assert [
        fight.state.log[e.data["event"]].kind
        for e in logged(fight, EventKind.REACTION_BLOCKED)
    ] == ["dialogue", "turn_ended"]


def test_a_blocked_reaction_spends_no_limit(monkeypatch):
    class ClearAndHit:
        def apply(self, state):
            state.fired_this_turn.clear()
            return Applied(events=(DAMAGE,))

    spawning(monkeypatch, ClearAndHit())
    fight = battle(
        direction=[reaction("damage", to(None, say("x")), limit="once_per_turn")]
    )
    fight.drain([Emit([DAMAGE])])
    assert (
        len(logged(fight, EventKind.REACTION_BLOCKED)) == 1
        and fight.state.fired_this_turn == set()
    )


def test_a_reaction_that_would_not_fire_anyway_is_not_reported_as_blocked(monkeypatch):
    class Raise:
        def apply(self, state):
            state.variables["v"] = 1
            return Applied(events=(DAMAGE,))

    spawning(monkeypatch, Raise())
    fight = battle(
        variables={"v": 0},
        direction=[
            reaction(
                "damage",
                to(None, say("x")),
                condition={
                    "compare": {"quantity": "variable", "variable": "v"},
                    "op": "=",
                    "value": 0,
                },
            )
        ],
    )
    fight.drain([Emit([DAMAGE])])
    assert spoken(fight) == ["x"] and logged(fight, EventKind.REACTION_BLOCKED) == []


def test_the_origin_holds_every_reaction_an_effect_descends_from(monkeypatch):
    spawning(monkeypatch, Emit([DAMAGE]))
    fight = battle(
        variables={"v": 0},
        direction=[
            reaction(
                "damage",
                to(None, {"type": "add_variable", "variable": "v", "amount": 1}),
            ),
            reaction("variable_changed", to(None, say("x"))),
        ],
    )
    fight.drain([Emit([DAMAGE])])
    # direction/0 -> direction/1 -> a new damage, which direction/0 may not answer again.
    assert fight.state.variables == {"v": 1} and fight.state.outcome is None
    assert [e.data["instance"] for e in logged(fight, EventKind.REACTION_BLOCKED)] == [
        "direction/0"
    ]


def test_a_zone_does_not_hear_the_role_of_an_actor_the_event_does_not_have():
    as_cause = {"event": "turn_ended", "role": "cause"}
    fight = battle(content={"zones": [talker("zone", as_cause, "zone")]})
    fight.state.zones[(1, 0)] = ZoneInstance("zone", (1, 0), None, None, 1, 0)
    fight.drain([Emit([ENDED])])
    assert spoken(fight) == []


def test_a_relation_to_a_bearer_that_has_no_i_never_matches():
    trigger = {"event": "damage", "cause": {"relation": ["self"]}}
    fight = battle(talker("p", trigger, "x"), owned={"a": ["p"]})
    fight.state.applied = 1
    (heard,) = listeners(fight.state, DAMAGE)
    assert triggered(fight.state, heard, DAMAGE)
    assert not triggered(fight.state, replace(heard, me=None), DAMAGE)


def test_a_bearer_hears_a_skill_used_on_it_and_not_one_used_on_others():
    trigger = {"event": "skill_used", "recipient": {"relation": ["self"]}}
    for owner, heard in (("a", False), ("b", True), ("c", True)):
        assert fires(trigger, SKILL_USED, owner) is heard
    elsewhere = replace(SKILL_USED, data={**SKILL_USED.data, "recipients": ["b"]})
    assert fires(trigger, elsewhere, "b")
    assert not fires(trigger, elsewhere, "c")


def test_a_recipient_filter_holds_for_one_recipient_as_a_whole():
    # a (player) hits b (opponent) and c (player); d and e look on, e for the opponents.
    trigger = {
        "event": "skill_used",
        "recipient": {"team": "opponent", "relation": ["enemy"]},
    }
    owners = {unit: ["p"] for unit in "abcde"}
    fight = battle(talker("p", trigger, "x"), owned=owners, ids="abcde", opponents="be")
    fight.state.applied = 1
    heard = {
        l.key.split("/")[0]
        for l in listeners(fight.state, SKILL_USED)
        if l.key.endswith("/passive/p/0") and triggered(fight.state, l, SKILL_USED)
    }
    assert heard == {"a", "c", "d"}


def test_a_skill_with_no_recipients_matches_no_recipient_filter():
    nobody = replace(SKILL_USED, data={**SKILL_USED.data, "recipients": []})
    assert not fires({"event": "skill_used", "recipient": {"team": "player"}}, nobody)
    assert fires({"event": "skill_used"}, nobody)


# Limits.


def test_a_limit_belongs_to_the_instance_and_to_its_kind():
    fight = battle(
        talker("p", "damage", "p", limit="once_per_battle"),
        owned={"a": ["p"], "c": ["p"]},
        direction=[
            reaction("damage", to(None, say("turn")), limit="once_per_turn"),
            reaction("damage", to(None, say("battle")), limit="once_per_battle"),
        ],
    )
    fight.drain([Emit([DAMAGE, DAMAGE])])
    assert spoken(fight) == ["p", "p", "turn", "battle"]
    assert fight.state.fired_this_turn == {"direction/0"}
    assert fight.state.fired_this_battle == {
        "a/passive/p/0",
        "c/passive/p/0",
        "direction/1",
    }


def test_a_limit_is_spent_only_by_a_reaction_whose_condition_holds():
    fight = battle(
        variables={"v": 0},
        direction=[
            reaction(
                "damage",
                to(None, say("x")),
                limit="once_per_battle",
                condition={
                    "compare": {"quantity": "variable", "variable": "v"},
                    "op": "=",
                    "value": 1,
                },
            )
        ],
    )
    fight.drain([Emit([DAMAGE])])
    fight.state.variables["v"] = 1
    fight.drain([Emit([DAMAGE, DAMAGE])])
    assert spoken(fight) == ["x"]


# Rule 3 of the specification, T13: a bearer does not hear the events of the effect that created it.


def test_statuses_and_zones_do_not_hear_the_events_of_the_effect_that_created_them():
    class Create:
        def apply(self, state):
            state.units["a"].statuses.append(
                StatusInstance("s", None, None, None, 1, state.applied)
            )
            state.zones[(3, 3)] = ZoneInstance(
                "z", (3, 3), None, None, 2, state.applied
            )
            return Applied(events=(DAMAGE,))

    fight = battle(
        content={
            "statuses": [talker("s", "damage", "status")],
            "zones": [talker("z", "damage", "zone")],
        }
    )
    fight.drain([Create(), Emit([DAMAGE])])
    assert spoken(fight) == ["status", "zone"]


# The cap of effects.


def test_a_chain_of_exactly_one_thousand_effects_is_not_interrupted():
    fight = battle()
    fight.drain([Chain(1000)])
    assert fight.state.outcome is None and fight.state.applied == 1000


def test_the_first_effect_over_the_cap_is_not_applied_and_the_rest_of_the_queue_is_dropped():
    fight = battle()
    fight.state.battle_turns = 7
    fight.drain([Chain(1001), Emit([Event(EventKind.BATTLE_STARTED)])])
    assert fight.state.applied == 1000
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", turns=7)
    assert [e.kind for e in fight.state.log].count(EventKind.TURN_ENDED) == 1000
    assert EventKind.BATTLE_STARTED not in [e.kind for e in fight.state.log]
    ended = fight.state.log[-1]
    assert ended.kind == EventKind.BATTLE_ENDED
    assert ended.data == {
        "result": Result.INTERRUPTED,
        "reason": "effect_cap",
        "objectives": [],
    }


def test_no_reaction_listens_to_the_end_by_the_cap_but_other_events_still_do():
    fight = battle(
        direction=[
            reaction("battle_ended", to(None, say("never"))),
            reaction("turn_ended", to(None, say("always")), limit="once_per_battle"),
        ]
    )
    fight.drain([Chain(1001)])
    assert (
        spoken(fight) == ["always"]
        and fight.state.log[-1].kind == EventKind.BATTLE_ENDED
    )


def test_the_count_of_the_cap_runs_over_every_drain_of_a_chain_until_it_is_begun_again():
    fight = battle()
    fight.drain([Chain(600)])
    fight.begin_chain()
    fight.drain([Chain(600)])
    assert fight.state.outcome is None
    fight.drain([Chain(401)])
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", turns=0)


def test_a_battle_that_is_already_over_keeps_its_outcome_when_the_cap_stops_what_follows():
    fight = battle()
    fight.state.outcome = Outcome(
        Result.VICTORY, "objective", turns=3, objectives=("win",)
    )
    fight.drain([Forever()])
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=3, objectives=("win",)
    )
    assert EventKind.BATTLE_ENDED not in [e.kind for e in fight.state.log]


# The state stays copiable.


def test_a_state_with_reactions_in_its_log_copies_and_the_copy_is_independent():
    fight = battle(
        talker("p", "damage", "x"),
        owned={"a": ["p"]},
        direction=[reaction("damage", to(None, say("y")))],
    )
    fight.drain([Emit([DAMAGE])])
    twin = copy.deepcopy(fight.state)
    assert twin.log == fight.state.log and twin.log[0] is fight.state.log[0]
    twin.log.append(ENDED)
    twin.fired_this_battle.add("z")
    assert (
        len(twin.log) == len(fight.state.log) + 1
        and "z" not in fight.state.fired_this_battle
    )


def test_make_battle_starts_a_battle_that_has_not_begun():
    fight = battle()
    assert (
        list(fight.state.units) == ["c", "a", "b"]
        and fight.state.log == []
        and fight.state.turn is None
    )
    assert fight.state.applied == 0 and fight.state.scenario.id == "test"


# `Do`: chance, condition, recipient.


def heal(amount=1):
    return EFFECT.validate_python({"type": "heal", "amount": amount})


@pytest.fixture
def healed(monkeypatch):
    """Records what the handler of `heal` is called with."""
    calls = []

    def handler(state, effect, call):
        calls.append((state, effect, call))
        return Applied(
            events=(
                Event(
                    EventKind.HEAL, subject=call.recipient, data={"amount": 1, "hp": 1}
                ),
            )
        )

    monkeypatch.setitem(HANDLERS, "heal", handler)
    return calls


TRUE = CONDITION.validate_python(
    {"compare": {"quantity": "hp", "of": "bearer"}, "op": ">", "value": 0}
)
FALSE = CONDITION.validate_python(
    {"compare": {"quantity": "hp", "of": "bearer"}, "op": ">", "value": 1000}
)


@pytest.mark.parametrize(
    ("condition", "chance", "roll", "recipient", "why"),
    [
        (TRUE, 50, 10, "b", None),
        (TRUE, 50, 49, "b", None),
        (TRUE, 50, 50, "b", "chance"),
        (TRUE, 0, 0, "b", "chance"),
        (TRUE, 1, 0, "b", None),
        (TRUE, 100, 99, "b", None),
        (FALSE, 50, 10, "b", "condition"),
        (FALSE, 50, 99, "b", "condition"),
        (TRUE, 50, 10, None, "no_recipient"),
        (TRUE, 50, 99, None, "chance"),
        (FALSE, 50, 10, None, "condition"),
        (None, 50, 99, "b", "chance"),
        (None, 50, 10, None, "no_recipient"),
    ],
)
def test_do_rolls_the_chance_first_and_gives_the_reasons_in_order(
    healed, condition, chance, roll, recipient, why
):
    fight = battle()
    fight.state.dice = ScriptedDice(percents=[roll])
    fight.drain(
        [Do(heal(), Call(me="a", source="a", recipient=recipient), condition, chance)]
    )
    skipped = logged(fight, EventKind.EFFECT_SKIPPED)
    assert [e.data for e in skipped] == (
        [] if why is None else [{"effect": "heal", "recipient": recipient, "why": why}]
    )
    assert len(healed) == (why is None)
    assert fight.state.dice.left() == (0, 0)


def test_do_without_a_chance_rolls_nothing_and_hands_the_call_to_the_handler(healed):
    fight = battle()
    fight.state.dice = ScriptedDice(percents=[])
    call = Call(me="a", source="c", recipient="b", skill="slash", from_reaction=True)
    fight.drain([Do(heal(5), call)])
    ((state, effect, got),) = healed
    assert state is fight.state and effect == heal(5) and got is call
    assert [e.kind for e in fight.state.log] == ["heal"]


def test_an_effect_that_acts_on_nobody_needs_no_recipient():
    fight = battle(variables={"v": 0})
    fight.drain(
        [
            Do(
                EFFECT.validate_python(
                    {"type": "set_variable", "variable": "v", "value": 3}
                ),
                Call(me=None, source=None, recipient=None),
            )
        ]
    )
    assert fight.state.variables == {"v": 3}


def condition_of(of, op, value, quantity="hp"):
    return CONDITION.validate_python(
        {"compare": {"quantity": quantity, "of": of}, "op": op, "value": value}
    )


def test_the_condition_of_an_effect_sees_me_the_recipient_as_the_other_and_the_event(
    healed,
):
    fight = battle(ids="dcab")
    for unit_id, hp in {"d": 94, "c": 93, "b": 92, "a": 91}.items():
        fight.state.units[unit_id].hp = hp
    # d is I, c the recipient; the event is a's damage to b.
    call = Call(me="d", source="b", recipient="c", event=DAMAGE)
    asked = [
        ("bearer", 94),
        ("bearer", 93),
        ("other", 93),
        ("other", 94),
        ("cause", 91),
        ("cause", 92),
        ("subject", 92),
        ("subject", 91),
        ("a", 91),
        ("a", 92),
    ]
    fight.drain([Do(heal(), call, condition_of(who, "=", hp)) for who, hp in asked])
    assert len(healed) == 5
    assert len(logged(fight, EventKind.EFFECT_SKIPPED)) == 5


def test_the_recipient_of_an_effect_is_the_other_only_when_it_is_a_unit(healed):
    fight = battle()
    on_a_unit = condition_of("other", ">", 0)
    fight.drain(
        [
            Do(heal(), Call(me="a", source="a", recipient="b"), on_a_unit),
            Do(heal(), Call(me="a", source="a", recipient=(1, 1)), on_a_unit),
        ]
    )
    assert [e.data["recipient"] for e in logged(fight, EventKind.EFFECT_SKIPPED)] == [
        (1, 1)
    ]
    assert len(healed) == 1


def test_the_condition_of_an_effect_sees_the_hit_of_its_call(healed):
    fight = battle()
    slash = CONDITION.validate_python({"hit": {"skill": "slash"}})
    fight.drain(
        [
            Do(heal(), Call(me="a", source="a", recipient="b", hit=HIT), slash),
            Do(heal(), Call(me="a", source="a", recipient="b"), slash),
        ]
    )
    assert len(healed) == 1 and len(logged(fight, EventKind.EFFECT_SKIPPED)) == 1


def test_handles_registers_a_handler_for_each_type_it_is_given(monkeypatch):
    for kind in ("first", "second"):
        monkeypatch.setitem(HANDLERS, kind, None)

    @handles("first", "second")
    def handler(state, effect, call):
        return Applied()

    assert HANDLERS["first"] is handler and HANDLERS["second"] is handler
    assert {"dialogue", "set_variable", "add_variable"} <= set(HANDLERS)


# Dialogue.


def lines_said(fight):
    return [e.data for e in logged(fight, EventKind.DIALOGUE)]


def test_a_dialogue_names_who_speaks_from_the_point_of_view_of_whoever_hears():
    words = ("bearer", "other", "cause", "subject", "c", "Narrator")
    talk = {
        "type": "dialogue",
        "id": "talk",
        "lines": [{"speaker": w, "text": f"{w} speaks"} for w in words],
    }
    fight = battle(
        {"id": "p", "name": "p", "reactions": [reaction("damage", to(None, talk))]},
        owned={"a": ["p"], "b": ["p"]},
        direction=[reaction("damage", to(None, talk))],
    )
    fight.drain([Emit([DAMAGE])])

    def said(*who):
        return {
            "id": "talk",
            "lines": [
                {"speaker": name, "unit": unit_id, "text": f"{word} speaks"}
                for word, (name, unit_id) in zip(words, who)
            ],
        }

    a, b, c = ("A", "a"), ("B", "b"), ("C", "c")
    assert lines_said(fight) == [
        said(
            a, b, a, b, c, ("Narrator", None)
        ),  # a is the cause: the other is the subject
        said(
            b, a, a, b, c, ("Narrator", None)
        ),  # b is the subject: the other is the cause
        said(
            ("bearer", None), b, a, b, c, ("Narrator", None)
        ),  # the direction has no bearer
    ]


def test_a_dialogue_in_a_skill_has_a_speaker_for_its_user_and_no_one_else():
    talk = EFFECT.validate_python(
        {
            "type": "dialogue",
            "lines": [
                {"speaker": "bearer", "text": "one"},
                {"speaker": "other", "text": "two"},
                {"speaker": "cause", "text": "three"},
            ],
        }
    )
    fight = battle()
    fight.drain([Do(talk, Call(me="c", source="c", recipient=None))])
    assert lines_said(fight) == [
        {
            "id": None,
            "lines": [
                {"speaker": "C", "unit": "c", "text": "one"},
                {"speaker": "other", "unit": None, "text": "two"},
                {"speaker": "cause", "unit": None, "text": "three"},
            ],
        }
    ]


# Variables.


def variable_events(fight):
    return [e.data for e in logged(fight, EventKind.VARIABLE_CHANGED)]


def test_set_variable_and_add_variable_emit_only_when_the_value_changes():
    fight = battle(variables={"v": 5})

    def run(kind, **fields):
        fight.drain(
            [
                Do(
                    EFFECT.validate_python({"type": kind, "variable": "v", **fields}),
                    Call(me=None, source=None, recipient=None),
                )
            ]
        )

    run("set_variable", value=5)
    run("add_variable", amount=0)
    assert variable_events(fight) == []
    run("set_variable", value=8)
    run("add_variable", amount=-3)
    run("add_variable", amount=0)
    run("set_variable", value=5)
    assert variable_events(fight) == [
        {"variable": "v", "before": 5, "after": 8},
        {"variable": "v", "before": 8, "after": 5},
    ]
    assert fight.state.variables == {"v": 5}
    run("add_variable", amount=4)
    assert variable_events(fight)[-1] == {"variable": "v", "before": 5, "after": 9}
    assert fight.state.variables == {"v": 9}
