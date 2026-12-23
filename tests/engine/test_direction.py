import pytest
from pydantic import TypeAdapter

from src.engine.commands import IllegalCommand
from src.engine.defs.base import Facing, Result, UnitStatus
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.defs.effects import EffectDef
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.effects.hits import StartHit
from src.engine.effects.life import KnockOut
from src.engine.effects.movement import occupied
from src.engine.events import EventKind
from src.engine.state import ChargeEntry, Outcome, StatusInstance
from src.engine.timeline import turn_order
from tests.engine.helpers import (
    ScriptedDice,
    enemies,
    events_of,
    grid,
    knock_out,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    seen,
    skill,
    to,
    unit,
)

HIT = {"type": "damage", "power": 100}
MOOD_OF_FROGGIT = {"quantity": "resource", "resource": "mood", "of": "froggit"}


def line(text):
    return to(None, say(text))


def spoken(fight):
    return [
        ln["text"]
        for e in fight.state.log
        if e.kind == EventKind.DIALOGUE
        for ln in e.data["lines"]
    ]


def test_froggit_is_spared():
    spare_if = {
        "compare": {"quantity": "resource", "resource": "mood", "of": "other"},
        "op": ">=",
        "value": 1,
    }
    fight = make_battle(
        make_catalog(
            resources=[
                {"id": "mood", "name": "Mood", "max": 3, "start": 0, "per_turn": 0}
            ],
            skills=[
                skill("attack", enemies(HIT)),
                skill(
                    "compliment",
                    enemies({"type": "gain_resource", "resource": "mood", "amount": 1}),
                ),
                skill(
                    "spare",
                    enemies({"type": "exit", "reason": "spared"}, **{"if": spare_if}),
                ),
            ],
            scenario=scenario(
                unit("frisk", at=None, skills=["attack", "compliment", "spare"]),
                unit(
                    "froggit",
                    team="opponent",
                    at=None,
                    skills=["attack"],
                    resources={"mood": {}},
                ),
                gridless=True,
                objectives=[
                    {
                        "id": "win",
                        "result": "victory",
                        "text": "Win the encounter",
                        "condition": {
                            "compare": {"quantity": "count", "team": "opponent"},
                            "op": "=",
                            "value": 0,
                        },
                    },
                    {
                        "id": "lose",
                        "result": "defeat",
                        "text": "Frisk must not fall",
                        "condition": {"unit_state": "ko", "of": "frisk"},
                    },
                ],
                direction=[
                    reaction(
                        {
                            "event": "skill_used",
                            "skill": "compliment",
                            "recipient": {"unit": "froggit"},
                        },
                        line("flattered"),
                    ),
                    reaction(
                        {
                            "event": "skill_used",
                            "skill": "spare",
                            "recipient": {"unit": "froggit"},
                        },
                        line("not leaving"),
                        condition={"compare": MOOD_OF_FROGGIT, "op": "=", "value": 0},
                    ),
                    reaction(
                        {"event": "turn_started", "subject": {"unit": "frisk"}},
                        line("reluctant"),
                        condition={"compare": MOOD_OF_FROGGIT, "op": ">=", "value": 1},
                    ),
                ],
            ),
        )
    )
    fight.start()
    act = [
        SkillCommand(unit="froggit", skill="attack", target="frisk"),
        EndTurnCommand(unit="froggit"),
    ]
    for command in [
        SkillCommand(unit="frisk", skill="spare", target="froggit"),
        EndTurnCommand(unit="frisk"),
        *act,
        SkillCommand(unit="frisk", skill="compliment", target="froggit"),
        EndTurnCommand(unit="frisk"),
        *act,
        SkillCommand(unit="frisk", skill="spare", target="froggit"),
    ]:
        fight.execute(command)
    assert spoken(fight) == ["not leaving", "flattered", "reluctant"]
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=5, objectives=("win",)
    )
    [exited] = [e for e in fight.state.log if e.kind == EventKind.UNIT_EXITED]
    assert (exited.cause, exited.subject, exited.data["reason"]) == (
        "frisk",
        "froggit",
        "spared",
    )


def test_a_story_battle_with_reinforcements_and_a_boss_phase():
    fight = make_battle(
        make_catalog(
            statuses=[
                {
                    "id": "fury",
                    "name": "Fury",
                    "modifiers": [{"stat": "attack", "op": "mul", "value": 130}],
                }
            ],
            skills=[skill("holy_sword", enemies(HIT))],
            scenario=scenario(
                unit("ramza", at=(0, 2)),
                unit("rafa", at=(0, 3)),
                unit(
                    "wiegraf",
                    team="opponent",
                    at=(3, 2),
                    boss=True,
                    stats={"max_hp": 300},
                ),
                unit("guard", team="opponent", at=(4, 1)),
                reserve=[
                    unit("knight_1", team="opponent", at=None),
                    unit("knight_2", team="opponent", at=None),
                ],
                objectives=[
                    {
                        "id": "beat",
                        "result": "victory",
                        "text": "Defeat Wiegraf",
                        "condition": {"unit_state": "ko", "of": "wiegraf"},
                    },
                    {
                        "id": "keep",
                        "result": "defeat",
                        "text": "Ramza and Rafa must live",
                        "condition": {
                            "any": [
                                {"unit_state": "ko", "of": "ramza"},
                                {"unit_state": "ko", "of": "rafa"},
                            ]
                        },
                    },
                ],
                direction=[
                    reaction(
                        "turn_started",
                        line("They came!"),
                        to(None, {"type": "enter", "unit": "knight_1", "cell": [4, 1]}),
                        to(None, {"type": "enter", "unit": "knight_2", "cell": [4, 2]}),
                        condition={
                            "compare": {"quantity": "turns"},
                            "op": "=",
                            "value": 4,
                        },
                        limit="once_per_battle",
                    ),
                    reaction(
                        "any",
                        line("Wiegraf rages"),
                        to(
                            "wiegraf",
                            {"type": "apply_status", "status": "fury", "turns": None},
                        ),
                        to("wiegraf", {"type": "give_skill", "skill": "holy_sword"}),
                        condition={
                            "compare": {
                                "quantity": "hp",
                                "of": "wiegraf",
                                "percent": True,
                            },
                            "op": "<",
                            "value": 50,
                        },
                        limit="once_per_battle",
                    ),
                ],
            ),
        )
    )
    fight.start()
    for _ in range(3):
        fight.execute(EndTurnCommand(unit=fight.state.turn.unit))
    entered = [
        (e.subject, e.data["cell"])
        for e in fight.state.log
        if e.kind == EventKind.UNIT_ENTERED
    ]
    assert entered == [("knight_1", (4, 0)), ("knight_2", (4, 2))] and spoken(
        fight
    ) == ["They came!"]
    assert fight.state.timeline.readiness["knight_1"] == 0
    lose = TypeAdapter(EffectDef).validate_python({"type": "lose_hp", "amount": 200})
    fight.drain([Do(lose, Call(me=None, source=None, recipient="wiegraf"))])
    wiegraf = fight.state.units["wiegraf"]
    assert spoken(fight)[-1] == "Wiegraf rages" and wiegraf.skills[-1] == "holy_sword"
    assert [(s.status, s.turns) for s in wiegraf.statuses] == [("fury", None)]


def test_reinforcements_can_block_a_move_or_find_no_room():
    objectives = [
        {
            "id": "beat",
            "result": "victory",
            "text": "Win",
            "condition": {"unit_state": "ko", "of": "goblin"},
        }
    ]
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza"),
                unit("goblin", team="opponent", at=(3, 0)),
                reserve=[unit("r1", team="opponent", at=None)],
                board=grid(width=4, height=1),
                objectives=objectives,
                direction=[
                    reaction(
                        "step",
                        to(None, {"type": "enter", "unit": "r1", "cell": [2, 0]}),
                        limit="once_per_battle",
                    )
                ],
            )
        )
    )
    fight.start()
    fight.execute(MoveCommand(unit="ramza", path=[(1, 0), (2, 0)]))
    assert fight.state.units["ramza"].position == (1, 0)
    assert [
        e.data["why"] for e in fight.state.log if e.kind == EventKind.EFFECT_SKIPPED
    ] == ["occupied"]
    full = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza"),
                unit("goblin", team="opponent", at=(1, 0)),
                reserve=[unit("r1", team="opponent", at=None)],
                board=grid(width=2, height=1),
                objectives=objectives,
                direction=[
                    reaction(
                        "battle_started",
                        to(None, {"type": "enter", "unit": "r1", "cell": [0, 0]}),
                    )
                ],
            )
        )
    )
    full.start()
    assert [
        e.data["unit"] for e in full.state.log if e.kind == EventKind.ENTRY_FAILED
    ] == ["r1"]
    assert full.state.units["r1"].unit_state == "reserve"


# --- Helpers of the tests that follow --------------------------------------------------------

_EFFECT = TypeAdapter(EffectDef)


def run(fight, effect, recipient=None, source=None, me=None):
    """Applies the effect written as `effect` as the direction (or, with `source`
    and `me`, a skill or reaction of those units) would, and lets it settle."""
    call = Call(me=me, source=source, recipient=recipient)
    fight.drain([Do(_EFFECT.validate_python(effect), call)])


def logged(fight, start=0):
    return [
        (e.kind.value, e.cause, e.subject, dict(e.data))
        for e in fight.state.log[start:]
    ]


def exit_effect(reason="fled"):
    return {"type": "exit", "reason": reason}


# --- exit ------------------------------------------------------------------------------------


def crowd(**fields):
    """An unstarted battle where b, an opponent on (2, 1), is poisoned and then burning
    and has two charges of its own around one of c's (and an extra turn waiting),
    next to a and c of the player's."""
    fight = make_battle(
        make_catalog(
            statuses=[
                {"id": "poison", "name": "Poison"},
                {"id": "burn", "name": "Burn"},
            ],
            scenario=scenario(
                unit("a"),
                unit("b", team="opponent", at=(2, 1)),
                unit("c", at=(0, 3)),
                **fields,
            ),
        )
    )
    state = fight.state
    state.units["b"].statuses = [
        StatusInstance("poison", "a", 2, None, 1, 0),
        StatusInstance("burn", None, None, None, 2, 0),
    ]
    state.timeline.charges = [
        ChargeEntry(5, "b", "slash", None, "c", 100, 0),
        ChargeEntry(6, "c", "slash", None, "b", 100, 0),
        ChargeEntry(7, "b", "bolt", (0, 0), None, 50, 300),
    ]
    state.timeline.extra = ["b"]
    return fight


def test_a_unit_that_exits_takes_its_statuses_and_charges_with_it():
    fight = crowd()
    assert occupied(fight.state) == {(0, 0), (2, 1), (0, 3)}
    run(fight, exit_effect("fled"), recipient="b", source="a", me="c")
    assert logged(fight) == [
        ("unit_exited", "a", "b", {"reason": "fled"}),
        ("status_removed", None, "b", {"status": "poison", "reason": "exited"}),
        ("status_removed", None, "b", {"status": "burn", "reason": "exited"}),
        (
            "charge_canceled",
            "b",
            None,
            {"charge": 5, "skill": "slash", "reason": "exited"},
        ),
        (
            "charge_canceled",
            "b",
            None,
            {"charge": 7, "skill": "bolt", "reason": "exited"},
        ),
    ]
    state = fight.state
    b = state.units["b"]
    assert (b.unit_state, b.position, b.statuses) == (UnitStatus.EXITED, None, [])
    assert [c.number for c in state.timeline.charges] == [6]
    assert list(state.timeline.readiness) == ["a", "c"]


def test_the_cell_of_a_unit_that_exits_is_free():
    fight = crowd()
    run(fight, exit_effect(), recipient="b")
    assert occupied(fight.state) == {(0, 0), (0, 3)}
    assert fight.state.timeline.extra == ["b"]


def test_an_exit_without_a_source_has_no_cause():
    fight = crowd()
    run(fight, exit_effect("spared"), recipient="b")
    [exited] = events_of(fight, EventKind.UNIT_EXITED)
    assert (exited.cause, exited.subject, dict(exited.data)) == (
        None,
        "b",
        {"reason": "spared"},
    )


def test_a_unit_that_is_knocked_out_can_exit_and_frees_its_cell():
    fight = crowd()
    fight.state.units["b"].hp = 0
    fight.drain([KnockOut("b", None)])
    assert (2, 1) in occupied(fight.state)
    start = len(fight.state.log)
    run(fight, exit_effect("vanished"), recipient="b", source="a", me="a")
    assert logged(fight, start) == [
        ("unit_exited", "a", "b", {"reason": "vanished"}),
    ]
    b = fight.state.units["b"]
    assert (b.unit_state, b.position) == (UnitStatus.EXITED, None)
    assert occupied(fight.state) == {(0, 0), (0, 3)}


@pytest.mark.parametrize("state", [UnitStatus.EXITED, UnitStatus.RESERVE])
def test_a_unit_that_is_not_on_the_field_nor_knocked_out_cannot_exit(state):
    fight = crowd()
    b = fight.state.units["b"]
    b.unit_state, b.position, b.statuses = state, None, []
    fight.state.timeline.charges = []
    run(fight, exit_effect(), recipient="b", source="a", me="a")
    assert fight.state.log == [] and b.unit_state == state


def test_a_unit_that_exits_with_no_hit_points_left_is_never_knocked_out():
    vanish = {
        "id": "vanish",
        "name": "Vanish",
        "reactions": [reaction("damage", to("subject", exit_effect()))],
    }
    fight = make_battle(
        make_catalog(
            passives=[vanish],
            skills=[skill("hit", enemies(HIT))],
            scenario=scenario(
                unit("a", skills=["hit"], stats={"attack": 500}),
                unit("b", team="opponent", at=(1, 0)),
                unit("c", team="opponent", at=(3, 3), passives=["vanish"]),
            ),
        )
    )
    fight.state.dice = ScriptedDice([57, 83], [100])
    fight.drain([StartHit("a", "b", "hit", _EFFECT.validate_python(HIT), ())])
    assert seen(fight) == [
        ("hit_incoming", "b"),
        ("damage", "b"),
        ("unit_exited", "b"),
        ("hit_concluded", "b"),
    ]
    b = fight.state.units["b"]
    assert (b.unit_state, b.hp) == (UnitStatus.EXITED, 0)


# A unit that exits while its hit is announced: the target cannot be hit.
def closing(passive_effect):
    passive = {
        "id": "duck",
        "name": "Duck",
        "reactions": [
            reaction({"event": "hit_incoming", "role": "subject"}, passive_effect)
        ],
    }
    fight = make_battle(
        make_catalog(
            passives=[passive],
            skills=[skill("hit", enemies(HIT))],
            scenario=scenario(
                unit("a", skills=["hit"]),
                unit("b", team="opponent", at=(1, 0), passives=["duck"]),
                unit("c", team="opponent", at=(3, 3)),
            ),
        )
    )
    fight.state.dice = ScriptedDice([57, 83], [100])
    fight.drain([StartHit("a", "b", "hit", _EFFECT.validate_python(HIT), ())])
    return fight


def test_a_target_that_exits_while_its_hit_is_announced_is_missed():
    fight = closing(to("bearer", exit_effect()))
    assert seen(fight) == [
        ("hit_incoming", "b"),
        ("unit_exited", "b"),
        ("hit_concluded", "b"),
    ]
    assert events_of(fight, EventKind.HIT_CONCLUDED)[0].data["outcome"] == "missed"
    assert fight.state.units["b"].hp == 100


def test_a_source_that_exits_while_its_hit_is_announced_still_hits():
    fight = closing(to("cause", exit_effect()))
    assert seen(fight) == [
        ("hit_incoming", "b"),
        ("unit_exited", "a"),
        ("damage", "b"),
        ("hit_concluded", "b"),
    ]
    assert events_of(fight, EventKind.HIT_CONCLUDED)[0].data["outcome"] == "landed"
    assert fight.state.units["a"].unit_state == UnitStatus.EXITED
    assert fight.state.units["b"].hp == 90


def test_the_unit_in_turn_that_exits_ends_its_turn():
    flee = skill("flee", {"to": "user", "effect": exit_effect()}, max_distance=0)
    fight = make_battle(
        make_catalog(
            skills=[flee],
            scenario=scenario(
                unit("a", skills=["flee"]),
                unit("b", team="opponent", at=(4, 4), stats={"speed": 50}),
                unit("c", at=(0, 4), stats={"speed": 10}),
            ),
        )
    )
    fight.start()
    assert fight.state.turn.unit == "a"
    start = len(fight.state.log)
    fight.execute(SkillCommand(unit="a", skill="flee", aim=(0, 0)))
    assert seen(fight, start) == [
        ("skill_used", None),
        ("unit_exited", "a"),
        ("turn_ended", "a"),
        ("turn_started", "b"),
    ]
    [exited] = events_of(fight, EventKind.UNIT_EXITED)
    assert (exited.cause, dict(exited.data)) == ("a", {"reason": "fled"})
    for _ in range(4):
        fight.execute(EndTurnCommand(unit=fight.state.turn.unit))
    starts = [e.subject for e in events_of(fight, EventKind.TURN_STARTED)]
    assert starts[0] == "a" and "a" not in starts[1:] and len(starts) > 3
    assert fight.state.outcome is None


def test_a_unit_that_exits_stops_listening_and_hears_nothing_of_its_own_exit():
    watch = {
        "id": "watch",
        "name": "Watch",
        "reactions": [
            reaction({"event": "unit_exited"}, line("someone left")),
            reaction("turn_started", line("tick")),
        ],
    }
    fight = make_battle(
        make_catalog(
            passives=[watch],
            scenario=scenario(
                unit("a", passives=["watch"]),
                unit("b", team="opponent", at=(2, 1), passives=["watch"]),
                unit("c", at=(0, 3)),
                unit("d", team="opponent", at=(4, 4)),
            ),
        )
    )
    run(fight, exit_effect(), recipient="b", source="a", me="a")
    assert spoken(fight) == ["someone left"]
    fight.start()
    assert spoken(fight) == ["someone left", "tick"]


def test_the_zones_a_unit_created_stay_when_it_exits():
    fight = make_battle(
        make_catalog(
            zones=[{"id": "mist", "name": "Mist"}],
            scenario=scenario(
                unit("a"),
                unit("b", team="opponent", at=(2, 1)),
                unit("c", at=(0, 3)),
            ),
        )
    )
    run(
        fight,
        {"type": "create_zone", "zone": "mist", "turns": 3},
        recipient="b",
        source="b",
        me="b",
    )
    run(fight, exit_effect(), recipient="b", source="a", me="a")
    assert fight.state.units["b"].unit_state == UnitStatus.EXITED
    zone = fight.state.zones[(2, 1)]
    assert (zone.zone, zone.source, zone.turns) == ("mist", "b", 3)
    assert events_of(fight, EventKind.ZONE_REMOVED) == []


def action_field(*direction, **a_fields):
    """A started battle: a (to play first), c and an opponent b next to a on (1, 0)."""
    hit = skill(
        "hit",
        enemies(HIT),
        costs=[{"resource": "mp", "amount": 3}],
    )
    return make_battle(
        make_catalog(
            resources=[
                {"id": "mp", "name": "MP", "max": 10, "start": 10, "per_turn": 0}
            ],
            skills=[hit],
            scenario=scenario(
                unit("a", skills=["hit"], resources={"mp": {}}, **a_fields),
                unit("b", team="opponent", at=(1, 0), stats={"speed": 50}),
                unit("c", at=(0, 4), stats={"speed": 10}),
                direction=list(direction),
            ),
        )
    )


def test_a_unit_that_exits_during_its_own_move_takes_no_more_steps():
    fight = action_field(
        reaction(
            {"event": "step", "subject": {"unit": "a"}},
            to("a", exit_effect()),
            limit="once_per_battle",
        )
    )
    fight.state.units["b"].position = (4, 4)
    fight.start()
    fight.execute(MoveCommand(unit="a", path=[(1, 0), (2, 0)]))
    assert [
        (e.data["from"], e.data["to"]) for e in events_of(fight, EventKind.STEP)
    ] == [((0, 0), (1, 0))]
    assert seen(fight, fight.state.log.index(events_of(fight, EventKind.STEP)[0])) == [
        ("step", "a"),
        ("unit_exited", "a"),
        ("turn_ended", "a"),
        ("turn_started", "b"),
    ]
    assert fight.state.units["a"].position is None


def test_a_unit_that_exits_before_its_skill_is_announced_uses_nothing_but_has_paid():
    fight = action_field(
        reaction(
            {"event": "unit_turned", "subject": {"unit": "a"}},
            to("a", exit_effect()),
        ),
        facing="up",
    )
    fight.start()
    assert fight.state.units["a"].facing == Facing.UP
    fight.execute(SkillCommand(unit="a", skill="hit", aim=(1, 0)))
    assert events_of(fight, EventKind.SKILL_USED) == []
    assert events_of(fight, EventKind.HIT_INCOMING) == []
    assert fight.state.units["b"].hp == 100
    assert fight.state.units["a"].resources["mp"].value == 7
    assert [e.data["reason"] for e in events_of(fight, EventKind.UNIT_EXITED)] == [
        "fled"
    ]


def test_the_exit_of_the_last_boss_gives_the_default_victory():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("a"),
                unit("boss", team="opponent", at=(2, 0), boss=True),
                unit("minion", team="opponent", at=(3, 0)),
            )
        )
    )
    run(fight, exit_effect("fled"), recipient="boss")
    fight.consequences()
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=0, objectives=("opponents_out",)
    )


# --- enter -----------------------------------------------------------------------------------

LATER = [
    {
        "id": "later",
        "result": "draw",
        "text": "Time runs out",
        "condition": {"compare": {"quantity": "turns"}, "op": ">=", "value": 99},
    }
]


def enter_effect(unit_id="r1", cell=None, readiness=0):
    effect = {"type": "enter", "unit": unit_id, "readiness": readiness}
    return effect | ({"cell": list(cell)} if cell is not None else {})


def reinforced(*units, reserve=None, **fields):
    """An unstarted battle with `units` and, by default, `r1` of the opponents
    in the reserve."""
    if reserve is None:
        reserve = [unit("r1", team="opponent", at=None, hp=7)]
    return make_battle(
        make_catalog(
            scenario=scenario(*units, reserve=reserve, objectives=LATER, **fields)
        )
    )


def duel_of(*extra):
    return (
        unit("ramza", at=(0, 0)),
        unit("goblin", team="opponent", at=(4, 4)),
        *extra,
    )


def test_a_reinforcement_enters_on_its_cell_with_the_readiness_of_the_effect():
    fight = reinforced(*duel_of())
    run(fight, enter_effect("r1", (3, 2), readiness=340))
    assert logged(fight) == [
        ("unit_entered", None, "r1", {"cell": (3, 2)}),
        (
            "unit_turned",
            None,
            "r1",
            {"before": None, "after": Facing.LEFT, "reason": "entered"},
        ),
    ]
    state = fight.state
    r1 = state.units["r1"]
    assert (r1.unit_state, r1.position, r1.facing) == (
        UnitStatus.ON_FIELD,
        (3, 2),
        Facing.LEFT,
    )
    assert (r1.hp, r1.born) == (7, state.applied)
    assert state.timeline.readiness["r1"] == 340
    assert turn_order(state, 3) == ["r1", "ramza", "goblin"]
    assert (3, 2) in occupied(state)


def test_a_reinforcement_ready_at_once_goes_first():
    fight = reinforced(*duel_of())
    run(fight, enter_effect("r1", (3, 2), readiness=1200))
    assert fight.state.timeline.readiness["r1"] == 1200
    assert turn_order(fight.state, 1) == ["r1"]


def test_a_reinforcement_may_come_in_behind_on_the_timeline():
    fight = reinforced(*duel_of())
    run(fight, enter_effect("r1", (3, 2), readiness=-250))
    assert fight.state.timeline.readiness["r1"] == -250
    assert turn_order(fight.state, 3) == ["ramza", "goblin", "r1"]


# Cells, in the order they are chosen when the cell asked for is not free: nearest
# first, then the top row, then the left column.
@pytest.mark.parametrize(
    ("blocked", "cell"),
    [
        ([], (3, 1)),
        ([(3, 1)], (3, 0)),
        ([(3, 1), (3, 0)], (2, 1)),
        ([(3, 1), (3, 0), (2, 1)], (4, 1)),
        ([(3, 1), (3, 0), (2, 1), (4, 1)], (3, 2)),
        ([(3, 1), (3, 0), (2, 1), (4, 1), (3, 2)], (2, 0)),
        ([(3, 1), (3, 0), (2, 1), (4, 1), (3, 2), (2, 0)], (4, 0)),
        ([(3, 1), (3, 0), (2, 1), (4, 1), (3, 2), (2, 0), (4, 0)], (1, 1)),
    ],
)
def test_the_nearest_free_cell_is_chosen_by_distance_then_row_then_column(
    blocked, cell
):
    fight = reinforced(*duel_of(), board=grid(obstacles=[list(c) for c in blocked]))
    run(fight, enter_effect("r1", (3, 1)))
    assert fight.state.units["r1"].position == cell
    assert events_of(fight, EventKind.UNIT_ENTERED)[0].data["cell"] == cell


@pytest.mark.parametrize(
    ("asked", "blocked", "cell"),
    [
        ((0, 4), [(0, 4), (0, 3), (1, 4)], (0, 2)),
        ((4, 2), [(4, 2), (4, 1), (3, 2), (4, 3)], (4, 0)),
    ],
)
def test_the_nearest_free_cell_is_never_outside_the_board(asked, blocked, cell):
    fight = reinforced(
        unit("ramza", at=(0, 0)),
        unit("goblin", team="opponent", at=(2, 4)),
        board=grid(obstacles=[list(c) for c in blocked]),
    )
    run(fight, enter_effect("r1", asked))
    assert fight.state.units["r1"].position == cell


@pytest.mark.parametrize("how", ["on_field", "ko"])
def test_a_cell_held_by_a_unit_on_the_field_or_knocked_out_is_not_free(how):
    fight = reinforced(
        unit("ramza", at=(2, 3)), unit("goblin", team="opponent", at=(4, 4))
    )
    if how == "ko":
        fight.state.units["ramza"].hp = 0
        fight.drain([KnockOut("ramza", None)])
    run(fight, enter_effect("r1", (2, 3)))
    assert fight.state.units["r1"].position == (2, 2)


def test_a_cell_left_by_a_unit_that_exits_is_free_for_a_reinforcement():
    fight = reinforced(
        unit("ramza", at=(2, 3)), unit("goblin", team="opponent", at=(4, 4))
    )
    run(fight, exit_effect(), recipient="ramza")
    run(fight, enter_effect("r1", (2, 3)))
    assert fight.state.units["r1"].position == (2, 3)


def test_a_reinforcement_finds_no_room_and_stays_in_the_reserve():
    fight = reinforced(
        unit("ramza", at=(0, 0)),
        unit("goblin", team="opponent", at=(1, 1)),
        board=grid(width=2, height=2, obstacles=[[1, 0], [0, 1]]),
    )
    run(fight, enter_effect("r1", (0, 0), readiness=500))
    assert logged(fight) == [
        ("entry_failed", None, None, {"unit": "r1", "why": "no_free_cell"})
    ]
    state = fight.state
    r1 = state.units["r1"]
    assert (r1.unit_state, r1.position, r1.facing, r1.born) == (
        UnitStatus.RESERVE,
        None,
        None,
        0,
    )
    assert "r1" not in state.timeline.readiness
    assert occupied(state) == {(0, 0), (1, 1)}


def test_a_reinforcement_without_a_grid_has_no_cell_and_no_facing():
    fight = reinforced(
        unit("ramza", at=None),
        unit("goblin", team="opponent", at=None),
        gridless=True,
    )
    run(fight, enter_effect("r1", readiness=210))
    assert logged(fight) == [("unit_entered", None, "r1", {"cell": None})]
    r1 = fight.state.units["r1"]
    assert (r1.unit_state, r1.position, r1.facing) == (UnitStatus.ON_FIELD, None, None)
    assert fight.state.timeline.readiness["r1"] == 210
    assert turn_order(fight.state, 3) == ["r1", "ramza", "goblin"]


@pytest.mark.parametrize(
    "state", [UnitStatus.ON_FIELD, UnitStatus.KO, UnitStatus.EXITED]
)
def test_only_a_unit_of_the_reserve_can_enter(state):
    fight = reinforced(*duel_of(unit("rafa", at=(1, 2))))
    rafa = fight.state.units["rafa"]
    rafa.unit_state = state
    if state == UnitStatus.EXITED:
        rafa.position = None
    rafa.facing = Facing.UP
    readiness = dict(fight.state.timeline.readiness)
    before = (state, rafa.position, rafa.facing, rafa.born)
    run(fight, enter_effect("rafa", (3, 3), readiness=800))
    assert fight.state.log == []
    assert (rafa.unit_state, rafa.position, rafa.facing, rafa.born) == before
    assert fight.state.timeline.readiness == readiness


@pytest.mark.parametrize(
    ("players", "facing"),
    [
        ([("p1", (4, 3)), ("p2", (1, 0))], Facing.RIGHT),
        ([("p2", (1, 0)), ("p1", (4, 3))], Facing.UP),
        ([("p1", (4, 4)), ("p2", (1, 1)), ("p3", (0, 0))], Facing.UP),
        ([("p1", (3, 1))], Facing.RIGHT),
    ],
)
def test_a_reinforcement_looks_at_the_nearest_enemy_or_the_first_of_two(
    players, facing
):
    fight = reinforced(
        *(unit(name, at=cell) for name, cell in players),
        unit("goblin", team="opponent", at=(4, 0)),
    )
    run(fight, enter_effect("r1", (1, 3)))
    assert fight.state.units["r1"].facing == facing
    assert events_of(fight, EventKind.UNIT_TURNED)[0].data == {
        "before": None,
        "after": facing,
        "reason": "entered",
    }


def test_a_reinforcement_looks_only_at_enemies_that_are_on_the_field():
    fight = reinforced(
        unit("near_ko", at=(1, 2)),
        unit("near_gone", at=(1, 4)),
        unit("ally", team="opponent", at=(0, 3)),
        unit("far", at=(4, 3)),
        unit("farther", at=(4, 4)),
    )
    fight.state.units["near_ko"].hp = 0
    fight.drain([KnockOut("near_ko", None)])
    run(fight, exit_effect(), recipient="near_gone")
    run(fight, enter_effect("r1", (1, 3)))
    assert fight.state.units["r1"].facing == Facing.RIGHT


def test_a_reinforcement_looks_only_at_enemies_with_hit_points_left():
    fight = reinforced(
        unit("near", at=(1, 2)),
        unit("far", at=(4, 3)),
        unit("goblin", team="opponent", at=(0, 0)),
    )
    near = fight.state.units["near"]
    near.hp = 0
    assert near.unit_state == UnitStatus.ON_FIELD
    run(fight, enter_effect("r1", (1, 3)))
    assert fight.state.units["r1"].facing == Facing.RIGHT


def test_a_reinforcement_with_no_enemy_to_look_at_faces_down():
    fight = reinforced(
        unit("ramza", at=(1, 0)), unit("goblin", team="opponent", at=(4, 4))
    )
    run(fight, exit_effect(), recipient="ramza")
    run(fight, enter_effect("r1", (3, 1)))
    assert events_of(fight, EventKind.UNIT_TURNED)[0].data == {
        "before": None,
        "after": Facing.DOWN,
        "reason": "entered",
    }


def test_a_reinforcement_written_with_a_facing_keeps_it_and_says_so():
    fight = reinforced(
        *duel_of(unit("rafa", at=(4, 3))),
        reserve=[unit("r1", team="opponent", at=None, facing="left")],
    )
    assert fight.state.units["r1"].facing == Facing.LEFT
    run(fight, enter_effect("r1", (2, 3)))
    assert fight.state.units["r1"].facing == Facing.LEFT
    assert events_of(fight, EventKind.UNIT_TURNED)[0].data == {
        "before": Facing.LEFT,
        "after": Facing.LEFT,
        "reason": "entered",
    }
    assert seen(fight) == [("unit_entered", "r1"), ("unit_turned", "r1")]


def test_a_reinforcement_does_not_hear_its_own_entry_but_hears_what_follows():
    def hears(who):
        return {
            "id": f"hears_{who}",
            "name": who,
            "reactions": [reaction("unit_entered", line(f"{who} heard"))],
        }

    fight = make_battle(
        make_catalog(
            passives=[hears("ramza"), hears("r1"), hears("r2")],
            scenario=scenario(
                unit("ramza", at=(0, 0), passives=["hears_ramza"]),
                unit("goblin", team="opponent", at=(4, 4)),
                reserve=[
                    unit("r1", team="opponent", at=None, passives=["hears_r1"]),
                    unit("r2", team="opponent", at=None, passives=["hears_r2"]),
                ],
                objectives=LATER,
                direction=[
                    reaction(
                        "battle_started",
                        to(None, enter_effect("r1", (3, 2))),
                        to(None, enter_effect("r2", (3, 3))),
                    )
                ],
            ),
        )
    )
    fight.start()
    assert spoken(fight) == ["ramza heard", "ramza heard", "r1 heard"]


# --- set_objective ---------------------------------------------------------------------------


def stakes(**fields):
    return make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza"),
                unit("goblin", team="opponent", at=(3, 0)),
                objectives=[
                    {
                        "id": "win",
                        "result": "victory",
                        "text": "Defeat the goblin",
                        "condition": {"unit_state": "ko", "of": "goblin"},
                    },
                    {
                        "id": "bonus",
                        "result": "draw",
                        "text": "Never mind",
                        "condition": {"unit_state": "ko", "of": "ramza"},
                        "active": False,
                    },
                ],
                **fields,
            )
        )
    )


@pytest.mark.parametrize(
    ("objective", "active"),
    [("win", False), ("bonus", True)],
)
def test_an_objective_that_changes_says_so(objective, active):
    fight = stakes()
    assert fight.state.objectives[objective] is not active
    run(fight, {"type": "set_objective", "objective": objective, "active": active})
    assert logged(fight) == [
        ("objective_changed", None, None, {"objective": objective, "active": active})
    ]
    assert fight.state.objectives[objective] is active


@pytest.mark.parametrize(("objective", "active"), [("win", True), ("bonus", False)])
def test_an_objective_that_stays_as_it_is_says_nothing(objective, active):
    fight = stakes()
    run(fight, {"type": "set_objective", "objective": objective, "active": active})
    assert fight.state.log == []
    assert fight.state.objectives[objective] is active


def test_an_objective_turned_off_cannot_end_the_battle_and_turned_on_can():
    fight = stakes()
    fight.start()
    run(fight, {"type": "set_objective", "objective": "win", "active": False})
    knock_out(fight, "goblin")
    assert fight.state.outcome is None
    run(fight, {"type": "set_objective", "objective": "win", "active": True})
    fight.consequences()
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", turns=1, objectives=("win",)
    )


def test_an_objective_turned_on_ends_the_battle_by_itself_at_the_next_check():
    fight = stakes(
        direction=[
            reaction(
                "battle_started",
                to(
                    None,
                    {"type": "set_objective", "objective": "bonus", "active": True},
                ),
            )
        ]
    )
    fight.state.units["ramza"].hp = 0
    fight.drain([KnockOut("ramza", None)])
    fight.start()
    assert fight.state.outcome == Outcome(
        Result.DRAW, "objective", turns=0, objectives=("bonus",)
    )


# --- give_skill and take_skill ---------------------------------------------------------------


def lessons():
    return make_battle(
        make_catalog(
            skills=[
                skill("slash", enemies(HIT)),
                skill("guard", enemies(HIT)),
                skill("bolt", enemies(HIT)),
            ],
            scenario=scenario(
                unit("a", skills=["slash", "guard"]),
                unit("b", team="opponent", at=(1, 0), skills=["slash"]),
            ),
        )
    )


def test_a_skill_is_given_at_the_end_of_the_list_once_and_changes_no_definition():
    fight = lessons()
    give = {"type": "give_skill", "skill": "bolt"}
    run(fight, give, recipient="a")
    assert fight.state.units["a"].skills == ["slash", "guard", "bolt"]
    run(fight, {"type": "give_skill", "skill": "heavy"}, recipient="a")
    assert fight.state.units["a"].skills == ["slash", "guard", "bolt", "heavy"]
    run(fight, give, recipient="a")
    run(fight, {"type": "give_skill", "skill": "slash"}, recipient="a")
    assert fight.state.units["a"].skills == ["slash", "guard", "bolt", "heavy"]
    assert fight.state.units["b"].skills == ["slash"]
    assert fight.state.log == []
    assert fight.state.scenario.units[0].skills == ["slash", "guard"]


def test_a_skill_is_taken_away_keeping_the_order_of_the_others():
    fight = lessons()
    run(fight, {"type": "give_skill", "skill": "bolt"}, recipient="a")
    take = {"type": "take_skill", "skill": "guard"}
    run(fight, take, recipient="a")
    assert fight.state.units["a"].skills == ["slash", "bolt"]
    run(fight, take, recipient="a")
    run(fight, {"type": "take_skill", "skill": "bolt"}, recipient="b")
    assert fight.state.units["a"].skills == ["slash", "bolt"]
    assert fight.state.units["b"].skills == ["slash"]
    assert fight.state.log == []


def test_skills_can_be_given_and_taken_even_when_the_unit_does_not_fight():
    fight = lessons()
    run(fight, exit_effect(), recipient="b")
    run(fight, {"type": "give_skill", "skill": "bolt"}, recipient="b")
    run(fight, {"type": "take_skill", "skill": "slash"}, recipient="b")
    assert fight.state.units["b"].skills == ["bolt"]
    assert [k for k, *_ in logged(fight)] == ["unit_exited"]


def test_a_given_skill_can_be_used_and_a_taken_one_cannot():
    fight = lessons()
    fight.start()
    with pytest.raises(IllegalCommand):
        fight.execute(SkillCommand(unit="a", skill="bolt", aim=(1, 0)))
    run(fight, {"type": "give_skill", "skill": "bolt"}, recipient="a")
    run(fight, {"type": "take_skill", "skill": "slash"}, recipient="a")
    with pytest.raises(IllegalCommand):
        fight.execute(SkillCommand(unit="a", skill="slash", aim=(1, 0)))
    fight.execute(SkillCommand(unit="a", skill="bolt", aim=(1, 0)))
    assert events_of(fight, EventKind.SKILL_USED)[0].data["skill"] == "bolt"
