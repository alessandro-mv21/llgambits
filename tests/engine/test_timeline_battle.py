import copy

import pytest

from src.engine.defs.base import Facing, Result, UnitStatus
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.effects.life import KnockOut
from src.engine.effects.skills import StartCharge, UseSkill
from src.engine.effects.time import cancel_charges
from src.engine.events import EventKind
from src.engine.state import ChargeEntry, Outcome
from src.engine.timeline import turn_order
from tests.engine.helpers import (
    ScriptedDice,
    do,
    enemies,
    events_of,
    knock_out,
    make_battle,
    make_catalog,
    reaction,
    scenario,
    seen,
    skill,
    to,
    unit,
)

SLOWED = {
    "id": "slowed",
    "name": "Slowed",
    "modifiers": [{"stat": "speed", "op": "mul", "value": 75}],
}
FOCUS = {
    "id": "focus",
    "name": "Focus",
    "reactions": [
        reaction(
            {"event": "charge_started", "role": "cause"},
            to("bearer", {"type": "cancel_charging"}),
        )
    ],
}
AP = {"id": "ap", "name": "AP", "max": 3, "start": 3, "per_turn": 0, "all_units": True}
KILL_ON_TURN = {
    "id": "kill_on_turn",
    "name": "Kill on turn",
    "reactions": [
        reaction(
            {"event": "unit_turned", "role": "subject"},
            to("bearer", {"type": "lose_hp", "max_hp_percent": 100}),
        )
    ],
}
KILL_ON_COST = {
    "id": "kill_on_cost",
    "name": "Kill on cost",
    "reactions": [
        reaction(
            {"event": "resource_changed", "role": "subject"},
            to("bearer", {"type": "lose_hp", "max_hp_percent": 100}),
        )
    ],
}
WATCHER = {
    "id": "watcher",
    "name": "Watcher",
    "reactions": [reaction("charge_started", to("cause", {"type": "cancel_charging"}))],
}
CALM = {
    "id": "calm",
    "name": "Calm",
    "reactions": [
        reaction(
            {"event": "turn_ended", "role": "subject"},
            to("bearer", {"type": "cancel_charging"}),
        )
    ],
}
SKILLS = [
    skill("attack", enemies({"type": "damage", "power": 100}), max_distance=5),
    skill(
        "bolt",
        enemies({"type": "damage", "power": 100}),
        costs=[{"resource": "ap", "amount": 2}],
        max_distance=5,
        charge_speed=30,
    ),
    skill(
        "gelo",
        enemies({"type": "apply_status", "status": "slowed", "turns": 3}),
        enemies({"type": "delay_turn", "percent": 50}),
        max_distance=5,
    ),
    skill(
        "meteor",
        enemies({"type": "damage", "power": 100}),
        max_distance=5,
        charge_speed=50,
    ),
    skill(
        "smite",
        enemies({"type": "damage", "power": 100}),
        max_distance=5,
        charge_speed=50,
    ),
    skill(
        "again", {"to": "user", "effect": {"type": "extra_turn"}}, area={"shape": "all"}
    ),
]


def ali_vs_boss(
    boss_speed=80,
    ali_ready=0,
    boss_ready=0,
    ali_passives=(),
    boss_at=(3, 0),
    boss_passives=(),
    passives=(),
    more=(),
    **fields,
):
    fight = make_battle(
        make_catalog(
            resources=[AP],
            statuses=[SLOWED],
            skills=SKILLS,
            passives=[FOCUS, WATCHER, CALM, KILL_ON_TURN, KILL_ON_COST, *passives],
            scenario=scenario(
                unit(
                    "ali",
                    skills=["gelo", "meteor", "smite", "bolt", "attack", "again"],
                    readiness=ali_ready,
                    passives=list(ali_passives),
                ),
                unit(
                    "boss",
                    team="opponent",
                    at=boss_at,
                    readiness=boss_ready,
                    stats={"speed": boss_speed},
                    passives=list(boss_passives),
                ),
                *more,
                **fields,
            ),
        )
    )
    fight.start()
    return fight


def of_kind(fight, kind):
    return [e for e in fight.state.log if e.kind == kind]


def end(fight, unit_id):
    assert fight.state.turn.unit == unit_id
    fight.execute(EndTurnCommand(unit=unit_id))


def test_example_1_delay_and_slow():
    fight = ali_vs_boss()
    fight.execute(SkillCommand(unit="ali", skill="gelo", aim=(3, 0)))
    assert [
        (e.data["before"], e.data["after"])
        for e in of_kind(fight, EventKind.READINESS_CHANGED)
    ] == [(800, 300)]
    assert turn_order(fight.state, 3) == ["ali", "boss", "ali"]
    end(fight, "ali")
    assert (fight.state.turn.unit, fight.state.timeline.readiness) == (
        "ali",
        {"ali": 0, "boss": 900},
    )
    end(fight, "ali")
    assert (fight.state.turn.unit, fight.state.timeline.readiness) == (
        "boss",
        {"ali": 200, "boss": 20},
    )


def test_example_2_a_charge_resolves_where_it_was_aimed():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    fight.execute(SkillCommand(unit="ali", skill="meteor", aim=(3, 0)))
    [started] = of_kind(fight, EventKind.CHARGE_STARTED)
    assert started.data["wait"] == 20
    assert turn_order(fight.state, 5) == [
        "boss",
        "ali",
        "boss",
        f"charge:{started.data['charge']}",
        "ali",
    ]
    end(fight, "ali")
    fight.execute(MoveCommand(unit="boss", path=[(3, 1)]))
    for unit_id in ("boss", "ali", "boss"):
        end(fight, unit_id)
    resolved = of_kind(fight, EventKind.SKILL_USED)[-1]
    assert (resolved.data["from_charge"], resolved.data["recipients"]) == (True, [])
    assert fight.state.turn.unit == "ali" and not of_kind(fight, EventKind.DAMAGE)


def test_extra_turns_come_first_and_keep_readiness():
    fight = ali_vs_boss()
    fight.execute(SkillCommand(unit="ali", skill="again", aim=(0, 0)))
    end(fight, "ali")
    started = of_kind(fight, EventKind.TURN_STARTED)[-1]
    assert (started.subject, started.data["extra"]) == ("ali", True)
    assert fight.state.timeline.readiness == {"ali": 0, "boss": 800}
    end(fight, "ali")
    assert fight.state.turn.unit == "boss"


def test_cancel_charging_spares_the_charge_being_announced():
    fight = ali_vs_boss(ali_passives=["focus"])
    for _ in range(2):
        fight.drain([UseSkill("ali", "meteor", (3, 0), command=False)])
    first, second = [e.data["charge"] for e in of_kind(fight, EventKind.CHARGE_STARTED)]
    assert [
        (e.data["charge"], e.data["reason"])
        for e in of_kind(fight, EventKind.CHARGE_CANCELED)
    ] == [(first, "canceled")]
    assert [c.number for c in fight.state.timeline.charges] == [second]
    fight.state.units["ali"].hp = 0
    fight.drain([KnockOut("ali", None)])
    assert of_kind(fight, EventKind.CHARGE_CANCELED)[-1].data == {
        "charge": second,
        "skill": "meteor",
        "reason": "ko",
    }


# --- the timeline effects -----------------------------------------------------


def trio():
    """a (0, 0), b (2, 0) and c (4, 4), not started, with readiness set by hand."""
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("a"), unit("b", team="opponent", at=(2, 0)), unit("c", at=(4, 4))
            )
        )
    )
    fight.state.timeline.readiness = {"a": 0, "b": 800, "c": 300}
    return fight


def charge(number, owner, skill_id="meteor", readiness=0, speed=50, aim=(3, 0)):
    return ChargeEntry(number, owner, skill_id, aim, None, speed, readiness)


def logged(fight, kind):
    return [(e.cause, e.subject, dict(e.data)) for e in events_of(fight, kind)]


SHIFTS = [
    ("delay_turn", 800, 50, 300),
    ("delay_turn", 500, 50, 0),
    ("delay_turn", 100, 90, -800),
    ("delay_turn", 800, 33, 470),
    ("delay_turn", 800, 1, 790),
    ("delay_turn", 300, 150, -1200),
    ("advance_turn", 750, 25, 1000),
    ("advance_turn", 900, 25, 1150),
    ("advance_turn", 100, 33, 430),
    ("advance_turn", -200, 100, 800),
    ("advance_turn", 800, 7, 870),
    ("advance_turn", 0, 150, 1500),
]


@pytest.mark.parametrize(("effect", "before", "percent", "after"), SHIFTS)
def test_a_shift_moves_readiness_by_a_percentage_of_the_threshold(
    effect, before, percent, after
):
    fight = trio()
    fight.state.timeline.readiness["b"] = before
    do(fight, {"type": effect, "percent": percent}, source="c", me="a")
    assert fight.state.timeline.readiness == {"a": 0, "b": after, "c": 300}
    assert logged(fight, EventKind.READINESS_CHANGED) == [
        ("c", "b", {"before": before, "after": after})
    ]


def test_a_shift_without_a_source_has_no_cause():
    fight = trio()
    do(fight, {"type": "delay_turn", "percent": 10}, source=None)
    [event] = events_of(fight, EventKind.READINESS_CHANGED)
    assert (event.cause, event.subject) == (None, "b")


def test_an_extra_turn_goes_last_in_the_queue_and_changes_no_readiness():
    fight = trio()
    fight.state.timeline.extra = ["c", "b"]
    do(fight, {"type": "extra_turn"}, recipient="a", source="c")
    do(fight, {"type": "extra_turn"}, recipient="c")
    assert fight.state.timeline.extra == ["c", "b", "a", "c"]
    assert fight.state.timeline.readiness == {"a": 0, "b": 800, "c": 300}
    assert logged(fight, EventKind.EXTRA_TURN) == [("c", "a", {}), ("a", "c", {})]


def not_fighting(fight, how):
    unit_state = fight.state.units["b"]
    if how == "hit_points":
        unit_state.hp = 0
    elif how == "ko":
        unit_state.hp = 0
        fight.drain([KnockOut("b", None)])
    else:
        unit_state.unit_state = UnitStatus.EXITED
        del fight.state.timeline.readiness["b"]


@pytest.mark.parametrize("how", ["hit_points", "ko", "exited"])
@pytest.mark.parametrize(
    "effect",
    [
        {"type": "delay_turn", "percent": 40},
        {"type": "advance_turn", "percent": 40},
        {"type": "extra_turn"},
        {"type": "cancel_charging"},
    ],
)
def test_nothing_changes_for_a_unit_that_does_not_fight(effect, how):
    fight = trio()
    not_fighting(fight, how)
    if how == "hit_points":
        fight.state.timeline.charges = [charge(9, "b")]
    readiness = dict(fight.state.timeline.readiness)
    charges = list(fight.state.timeline.charges)
    mark = len(fight.state.log)
    do(fight, effect)
    assert [(e.kind, dict(e.data)) for e in fight.state.log[mark:]] == [
        (
            EventKind.EFFECT_SKIPPED,
            {"effect": effect["type"], "recipient": "b", "why": "not_fighting"},
        )
    ]
    assert fight.state.timeline.readiness == readiness
    assert fight.state.timeline.extra == []
    assert fight.state.timeline.charges == charges


def test_cancel_charging_takes_every_charge_of_the_recipient_in_order():
    fight = trio()
    fight.state.timeline.charges = [
        charge(5, "b", "bolt"),
        charge(6, "a"),
        charge(7, "b", "meteor", readiness=200),
    ]
    do(fight, {"type": "cancel_charging"})
    assert logged(fight, EventKind.CHARGE_CANCELED) == [
        ("b", None, {"charge": 5, "skill": "bolt", "reason": "canceled"}),
        ("b", None, {"charge": 7, "skill": "meteor", "reason": "canceled"}),
    ]
    assert [c.number for c in fight.state.timeline.charges] == [6]


def test_cancel_charging_with_no_charge_does_nothing():
    fight = trio()
    fight.state.timeline.charges = [charge(6, "a")]
    do(fight, {"type": "cancel_charging"})
    assert fight.state.log == []
    assert [c.number for c in fight.state.timeline.charges] == [6]


def test_cancel_charges_spares_only_the_charge_it_is_told_to_keep():
    fight = trio()
    timeline = fight.state.timeline
    timeline.charges = [charge(5, "b"), charge(6, "a"), charge(7, "b"), charge(8, "b")]
    events = cancel_charges(fight.state, "b", "exited", keep=7)
    assert [(e.cause, e.subject, dict(e.data)) for e in events] == [
        ("b", None, {"charge": 5, "skill": "meteor", "reason": "exited"}),
        ("b", None, {"charge": 8, "skill": "meteor", "reason": "exited"}),
    ]
    assert [c.number for c in timeline.charges] == [6, 7]
    assert fight.state.log == []
    other = cancel_charges(fight.state, "b", "ko", keep=6)
    assert [e.data["charge"] for e in other] == [7]
    assert [c.number for c in timeline.charges] == [6]
    assert cancel_charges(fight.state, "b", "ko") == []


# --- turn_order ----------------------------------------------------------------


def previewed():
    fight = trio()
    for unit_id, speed in {"a": 100, "b": 80, "c": 50}.items():
        fight.state.units[unit_id].stats = fight.state.units[unit_id].stats.model_copy(
            update={"speed": speed}
        )
    fight.state.timeline.readiness = {"a": 300, "b": 500, "c": 0}
    return fight


def test_the_turn_order_is_the_forecast_of_the_racers():
    fight = previewed()
    assert turn_order(fight.state, 6) == ["b", "a", "a", "b", "c", "a"]
    assert turn_order(fight.state, 3) == ["b", "a", "a"]
    assert turn_order(fight.state, 0) == []


def test_pending_extra_turns_come_first_in_order():
    fight = previewed()
    fight.state.timeline.extra = ["c", "a", "c"]
    assert turn_order(fight.state, 5) == ["c", "a", "c", "b", "a"]
    assert turn_order(fight.state, 2) == ["c", "a"]


@pytest.mark.parametrize("how", ["hit_points", "ko", "exited"])
def test_the_extra_turns_of_a_unit_that_does_not_fight_are_left_out(how):
    fight = previewed()
    not_fighting(fight, how)
    fight.state.timeline.extra = ["c", "b", "a", "b"]
    assert turn_order(fight.state, 4) == ["c", "a", "a", "a"]
    assert fight.state.timeline.extra == ["c", "b", "a", "b"]


def test_charges_are_part_of_the_preview_and_a_resolved_one_leaves_it():
    fight = previewed()
    fight.state.timeline.charges = [charge(9, "c", speed=250, readiness=500)]
    assert turn_order(fight.state, 6) == ["charge:9", "b", "a", "a", "b", "c"]
    fight.state.timeline.charges = [charge(9, "c", speed=250, readiness=0)]
    assert turn_order(fight.state, 4) == ["charge:9", "b", "a", "a"]


def test_the_preview_stops_when_nobody_can_act_any_more():
    fight = previewed()
    for unit_id in fight.state.units:
        fight.state.units[unit_id].stats = fight.state.units[unit_id].stats.model_copy(
            update={"speed": 0}
        )
    assert turn_order(fight.state, 5) == []
    fight.state.timeline.extra = ["b", "a"]
    assert turn_order(fight.state, 5) == ["b", "a"]


def test_the_preview_changes_nothing_and_rolls_no_dice():
    fight = previewed()
    fight.state.timeline.extra = ["a"]
    fight.state.timeline.charges = [charge(9, "c")]
    fight.state.dice = ScriptedDice([], [])
    before = copy.deepcopy(fight.state.timeline), fight.state.counter
    turn_order(fight.state, 8)
    assert (fight.state.timeline, fight.state.counter) == before
    assert fight.state.log == []


# --- starting a charge ---------------------------------------------------------


def play_until_used(fight, uses=1, turns=12):
    """Ends the turns that come, until `uses` skills have been announced."""
    for _ in range(turns):
        if len(of_kind(fight, EventKind.SKILL_USED)) >= uses:
            return
        end(fight, fight.state.turn.unit)
    raise AssertionError("the skills were not announced in time")


def test_a_charged_skill_turns_and_pays_now_and_starts_a_charge_instead_of_announcing():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1200, boss_ready=500)
    fight.state.units["ali"].facing = Facing.UP
    mark = len(fight.state.log)
    fight.execute(SkillCommand(unit="ali", skill="bolt", aim=(3, 0)))
    assert seen(fight, mark) == [
        ("unit_turned", "ali"),
        ("resource_changed", "ali"),
        ("charge_started", None),
    ]
    [started] = of_kind(fight, EventKind.CHARGE_STARTED)
    assert (started.cause, started.subject) == ("ali", None)
    assert dict(started.data) == {
        "charge": started.data["charge"],
        "skill": "bolt",
        "aim": (3, 0),
        "target": None,
        "wait": 34,
    }
    assert fight.state.timeline.readiness["ali"] == 200
    assert fight.state.timeline.charges == [
        ChargeEntry(started.data["charge"], "ali", "bolt", (3, 0), None, 30, 0)
    ]
    assert fight.state.turn.acted
    assert fight.state.units["ali"].resources["ap"].value == 1
    assert not of_kind(fight, EventKind.SKILL_USED)


def test_a_charge_goes_at_the_speed_of_the_skill_whatever_the_speed_of_its_user():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    fight.execute(SkillCommand(unit="ali", skill="gelo", aim=(3, 0)))
    fight.drain([UseSkill("ali", "bolt", (3, 0), command=False)])
    [entry] = fight.state.timeline.charges
    assert entry.speed == 30
    assert of_kind(fight, EventKind.CHARGE_STARTED)[0].data["wait"] == 34


def test_costs_are_paid_when_the_charge_starts_and_not_when_it_resolves():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    fight.state.units["ali"].facing = Facing.UP
    fight.execute(SkillCommand(unit="ali", skill="bolt", aim=(3, 0)))
    play_until_used(fight)
    resolved = of_kind(fight, EventKind.SKILL_USED)[0]
    assert resolved.cause == "ali"
    assert dict(resolved.data) == {
        "skill": "bolt",
        "aim": (3, 0),
        "target": None,
        "recipients": ["boss"],
        "from_reaction": False,
        "from_charge": True,
    }
    assert fight.state.units["ali"].resources["ap"].value == 1
    assert len(of_kind(fight, EventKind.UNIT_TURNED)) == 1
    [damage] = of_kind(fight, EventKind.DAMAGE)
    assert (damage.subject, damage.hit.tags) == ("boss", ())
    assert fight.state.timeline.charges == []


@pytest.mark.parametrize("trigger", ["kill_on_turn", "kill_on_cost"])
def test_a_user_knocked_out_before_its_charge_starts_leaves_no_charge(trigger):
    fight = ali_vs_boss(
        boss_speed=100,
        ali_ready=1000,
        boss_ready=500,
        ali_passives=[trigger],
        more=(unit("bea", at=(0, 4)),),
    )
    fight.state.units["ali"].facing = Facing.UP
    numbers = fight.state.counter
    fight.execute(SkillCommand(unit="ali", skill="bolt", aim=(3, 0)))
    assert fight.state.units["ali"].unit_state == UnitStatus.KO
    assert not of_kind(fight, EventKind.CHARGE_STARTED)
    assert not of_kind(fight, EventKind.CHARGE_CANCELED)
    assert fight.state.timeline.charges == []
    assert fight.state.counter == numbers
    assert not any(key.startswith("charge:") for key in turn_order(fight.state, 6))


@pytest.mark.parametrize(
    "state", [None, UnitStatus.KO, UnitStatus.EXITED], ids=["0 hp", "ko", "exited"]
)
def test_starting_a_charge_does_nothing_for_a_user_that_does_not_fight(state):
    fight = ali_vs_boss()
    fight.state.units["ali"].hp = 0
    if state is not None:
        fight.state.units["ali"].unit_state = state
    numbers, mark = fight.state.counter, len(fight.state.log)
    fight.drain([StartCharge("ali", "meteor", (3, 0))])
    assert fight.state.log[mark:] == [] and fight.state.timeline.charges == []
    assert fight.state.counter == numbers


# --- resolving a charge --------------------------------------------------------


def cast(fight, skill_id="meteor", aim=(3, 0)):
    fight.execute(SkillCommand(unit="ali", skill=skill_id, aim=aim))
    return fight.state.timeline.charges[-1].number


def test_who_walks_into_the_aimed_cell_is_hit_and_the_charge_does_not_turn_its_user():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    fight.drain([UseSkill("ali", "meteor", (3, 2), command=False)])
    end(fight, "ali")
    fight.execute(MoveCommand(unit="boss", path=[(3, 1), (3, 2)]))
    for unit_id in ("boss", "ali", "boss"):
        end(fight, unit_id)
    resolved = of_kind(fight, EventKind.SKILL_USED)[-1]
    assert (resolved.data["aim"], resolved.data["recipients"]) == ((3, 2), ["boss"])
    assert [e.subject for e in of_kind(fight, EventKind.DAMAGE)] == ["boss"]


def test_a_charge_resolves_from_where_its_user_stands_without_turning_or_checking_reach():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    cast(fight)
    end(fight, "ali")
    end(fight, "boss")
    fight.execute(MoveCommand(unit="ali", path=[(0, 1), (0, 2), (0, 3)]))
    assert fight.state.units["ali"].facing == Facing.DOWN
    mark = len(fight.state.log)
    for unit_id in ("ali", "boss"):
        end(fight, unit_id)
    assert fight.state.units["ali"].position == (0, 3)
    resolved = of_kind(fight, EventKind.SKILL_USED)[-1]
    assert (resolved.data["from_charge"], resolved.data["recipients"]) == (
        True,
        ["boss"],
    )
    assert [
        e.kind for e in fight.state.log[mark:] if e.kind == EventKind.UNIT_TURNED
    ] == []
    assert fight.state.units["ali"].facing == Facing.DOWN
    assert [e.subject for e in of_kind(fight, EventKind.DAMAGE)] == ["boss"]


def test_a_user_knocked_out_while_charging_never_resolves_it():
    fight = ali_vs_boss(
        boss_speed=100, ali_ready=1000, boss_ready=500, more=(unit("bea", at=(0, 4)),)
    )
    number = cast(fight)
    knock_out(fight, "ali")
    assert [
        (e.data["charge"], e.data["reason"])
        for e in of_kind(fight, EventKind.CHARGE_CANCELED)
    ] == [(number, "ko")]
    assert not any(key.startswith("charge:") for key in turn_order(fight.state, 8))
    for _ in range(6):
        end(fight, fight.state.turn.unit)
    assert not of_kind(fight, EventKind.SKILL_USED)
    assert fight.state.outcome is None


def test_two_charges_of_the_same_unit_resolve_in_the_order_they_were_started():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500)
    for skill_id in ("smite", "meteor"):
        fight.drain([UseSkill("ali", skill_id, (3, 0), command=False)])
    first, second = [c.number for c in fight.state.timeline.charges]
    assert first < second
    assert turn_order(fight.state, 6) == [
        "boss",
        "ali",
        "boss",
        f"charge:{first}",
        f"charge:{second}",
        "ali",
    ]
    play_until_used(fight, uses=2)
    assert [e.data["skill"] for e in of_kind(fight, EventKind.SKILL_USED)] == [
        "smite",
        "meteor",
    ]
    assert fight.state.timeline.charges == []


def test_a_ready_charge_goes_before_a_turn_that_is_ready_with_the_same_readiness():
    fight = ali_vs_boss(boss_speed=80, ali_ready=1000, boss_ready=760)
    timeline = fight.state.timeline
    timeline.charges = [
        ChargeEntry(21, "ali", "smite", (3, 0), None, 100, 400),
        ChargeEntry(22, "ali", "meteor", (3, 0), None, 50, 850),
    ]
    end(fight, "ali")
    [resolved] = of_kind(fight, EventKind.SKILL_USED)
    assert resolved.data["skill"] == "meteor"
    assert [c.number for c in timeline.charges] == [21]
    assert timeline.charges[0].readiness == 700
    assert timeline.readiness == {"ali": 300, "boss": 0}
    assert fight.state.turn.unit == "boss" and not fight.state.turn.extra
    kinds = [e.kind for e in fight.state.log]
    assert kinds.index(EventKind.SKILL_USED) < kinds.index(EventKind.TURN_STARTED, 2)


def test_a_charge_does_not_count_toward_the_turn_limit():
    fight = ali_vs_boss(boss_speed=100, ali_ready=1000, boss_ready=500, turn_limit=5)
    cast(fight)
    for _ in range(8):
        if fight.state.outcome is not None:
            break
        end(fight, fight.state.turn.unit)
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", turns=5)
    assert [e.data["battle_turns"] for e in of_kind(fight, EventKind.TURN_STARTED)] == [
        1,
        2,
        3,
        4,
        5,
    ]
    [resolved] = of_kind(fight, EventKind.SKILL_USED)
    assert resolved.data["from_charge"]


# --- reactions -----------------------------------------------------------------


def test_a_reaction_of_another_unit_cancels_the_charges_that_came_before_the_one_announced():
    fight = ali_vs_boss(boss_passives=["watcher"])
    for skill_id in ("smite", "meteor", "bolt"):
        fight.drain([UseSkill("ali", skill_id, (3, 0), command=False)])
    first, second, third = [
        e.data["charge"] for e in of_kind(fight, EventKind.CHARGE_STARTED)
    ]
    assert [
        (e.cause, e.data["charge"], e.data["skill"], e.data["reason"])
        for e in of_kind(fight, EventKind.CHARGE_CANCELED)
    ] == [("ali", first, "smite", "canceled"), ("ali", second, "meteor", "canceled")]
    assert [c.number for c in fight.state.timeline.charges] == [third]


def test_a_reaction_to_another_event_cancels_every_charge_of_its_bearer():
    fight = ali_vs_boss(
        boss_speed=100, ali_ready=1000, boss_ready=500, ali_passives=["calm"]
    )
    for skill_id in ("smite", "meteor"):
        fight.drain([UseSkill("ali", skill_id, (3, 0), command=False)])
    first, second = [c.number for c in fight.state.timeline.charges]
    end(fight, "ali")
    assert [
        (e.data["charge"], e.data["reason"])
        for e in of_kind(fight, EventKind.CHARGE_CANCELED)
    ] == [(first, "canceled"), (second, "canceled")]
    assert fight.state.timeline.charges == []
    assert fight.state.turn.unit == "boss"
    assert turn_order(fight.state, 4) == ["ali", "boss", "ali", "boss"]


COUNTER = {
    "id": "counter",
    "name": "Counter",
    "reactions": [
        reaction(
            {"event": "hit_concluded", "role": "subject"},
            to("other", {"type": "use_skill", "skill": "bolt"}),
        )
    ],
}


def test_a_charged_skill_used_by_a_reaction_charges_for_free_and_stays_a_reaction():
    fight = ali_vs_boss(
        boss_speed=100,
        ali_ready=1000,
        boss_ready=500,
        passives=[COUNTER],
        boss_at=(1, 0),
        boss_passives=["counter"],
    )
    fight.state.dice = ScriptedDice([90] * 8, [100] * 8)
    fight.drain([UseSkill("ali", "attack", (1, 0), command=False)])
    [started] = of_kind(fight, EventKind.CHARGE_STARTED)
    assert (started.cause, started.data["skill"], started.data["aim"]) == (
        "boss",
        "bolt",
        (0, 0),
    )
    [entry] = fight.state.timeline.charges
    assert (entry.unit, entry.from_reaction) == ("boss", True)
    assert fight.state.timeline.readiness["boss"] == 500
    assert (entry.readiness, started.data["wait"]) == (0, 34)
    assert fight.state.units["boss"].resources["ap"].value == 3
    assert [e for e in of_kind(fight, EventKind.SKILL_USED) if e.cause == "boss"] == []
    damage = len(of_kind(fight, EventKind.DAMAGE))
    play_until_used(fight, uses=2)
    [resolved] = [e for e in of_kind(fight, EventKind.SKILL_USED) if e.cause == "boss"]
    assert (resolved.data["from_reaction"], resolved.data["from_charge"]) == (
        True,
        True,
    )
    assert resolved.data["recipients"] == ["ali"]
    late = of_kind(fight, EventKind.DAMAGE)[damage:]
    assert [(e.subject, e.hit.tags) for e in late] == [("ali", ("reaction",))]


def gridless(boss_state=None):
    fight = make_battle(
        make_catalog(
            skills=SKILLS,
            resources=[AP],
            statuses=[SLOWED],
            scenario=scenario(
                unit("ali", at=None, skills=["meteor"], readiness=1000),
                unit("boss", team="opponent", at=None),
                unit("imp", team="opponent", at=None),
                gridless=True,
            ),
        )
    )
    fight.start()
    fight.execute(SkillCommand(unit="ali", skill="meteor", target="boss"))
    if boss_state is not None:
        fight.state.units["boss"].unit_state = boss_state
        del fight.state.timeline.readiness["boss"]
    return fight


def test_a_charge_without_a_grid_is_aimed_at_a_unit():
    fight = gridless()
    [started] = of_kind(fight, EventKind.CHARGE_STARTED)
    assert (started.data["aim"], started.data["target"]) == (None, "boss")
    [entry] = fight.state.timeline.charges
    assert (entry.aim, entry.target) == (None, "boss")
    play_until_used(fight)
    resolved = of_kind(fight, EventKind.SKILL_USED)[0]
    assert (resolved.data["aim"], resolved.data["target"]) == (None, "boss")
    assert resolved.data["recipients"] == ["boss"]
    assert resolved.data["from_charge"]


def test_a_charge_without_a_grid_hits_no_one_if_the_unit_aimed_at_left():
    fight = gridless(UnitStatus.EXITED)
    play_until_used(fight)
    resolved = of_kind(fight, EventKind.SKILL_USED)[0]
    assert (resolved.data["target"], resolved.data["recipients"]) == ("boss", [])
    assert not of_kind(fight, EventKind.DAMAGE)
