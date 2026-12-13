import pytest

from src.engine.commands import IllegalCommand
from src.engine.content.errors import ContentErrors
from src.engine.defs.base import Result, UnitStatus
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.defs.effects import CreateZoneEffect
from src.engine.effects.base import Call
from src.engine.effects.do import Do
from src.engine.effects.movement import move_cost
from src.engine.effects.skills import UseSkill
from src.engine.events import EventKind
from src.engine.state import ChargeEntry, Outcome
from tests.engine.helpers import (
    do,
    events_of,
    grid,
    knock_out,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)


def bell(id):
    return {
        "id": id,
        "name": id,
        "reactions": [reaction("turn_started", to(None, say(id)))],
    }


ZONES = [
    {
        "id": "fire",
        "name": "Fire",
        "reactions": [
            reaction(
                {"event": "step", "role": "subject"},
                to("subject", {"type": "lose_hp", "amount": 10}),
            )
        ],
    },
    {
        "id": "spring",
        "name": "Spring",
        "reactions": [
            reaction(
                {"event": "turn_closing", "role": "subject"},
                to("subject", {"type": "heal", "amount": 5}),
            )
        ],
    },
    {
        "id": "wildfire",
        "name": "Wildfire",
        "reactions": [
            reaction(
                "zone_created", to("bearer", {"type": "use_skill", "skill": "spread"})
            )
        ],
    },
    bell("a"),
    bell("b"),
    bell("c"),
]
SKILLS = [
    skill(
        "spring",
        {
            "to": "cells",
            "effect": {"type": "create_zone", "zone": "spring", "turns": None},
        },
        max_distance=0,
    ),
    skill(
        "spread",
        {
            "to": "cells",
            "effect": {"type": "create_zone", "zone": "wildfire", "turns": 1},
        },
        max_distance=0,
        area={"shape": "ball", "radius": 1},
    ),
]


def field(board_zones=(), **ramza):
    fight = make_battle(
        make_catalog(
            zones=ZONES,
            skills=SKILLS,
            scenario=scenario(
                unit("ramza", skills=["spring", "spread"], **ramza),
                unit("rafa", at=(0, 4), stats={"speed": 10}),
                unit("goblin", team="opponent", at=(4, 4), stats={"speed": 50}),
                board=grid(zones=list(board_zones)),
            ),
        )
    )
    fight.start()
    return fight


def of_kind(fight, kind):
    return [e for e in fight.state.log if e.kind == kind]


def test_a_unit_burning_down_mid_path_stops_there():
    fight = field(
        [
            {"zone": "fire", "cell": [1, 0], "turns": None},
            {"zone": "fire", "cell": [2, 0], "turns": None},
        ],
        hp=15,
    )
    fight.execute(MoveCommand(unit="ramza", path=[(1, 0), (2, 0), (3, 0)]))
    assert [e.data["to"] for e in of_kind(fight, EventKind.STEP)] == [(1, 0), (2, 0)]
    ramza = fight.state.units["ramza"]
    assert (ramza.position, ramza.unit_state) == ((2, 0), UnitStatus.KO)
    assert [e.subject for e in of_kind(fight, EventKind.TURN_CLOSING)] == []


def test_a_zone_acts_on_its_subject_even_its_creator():
    fight = field(hp=50)
    fight.execute(SkillCommand(unit="ramza", skill="spring", aim=(0, 0)))
    fight.execute(EndTurnCommand(unit="ramza"))
    assert (
        fight.state.units["ramza"].hp == 55
        and fight.state.zones[(0, 0)].source == "ramza"
    )
    fight.drain([UseSkill("ramza", "spring", (0, 0), command=False)])
    assert [e.data["reason"] for e in of_kind(fight, EventKind.ZONE_REMOVED)] == [
        "replaced"
    ]


def test_zones_react_by_row_then_column_and_expire_at_turn_start():
    fight = field(
        [
            {"zone": "a", "cell": [1, 2], "turns": 2},
            {"zone": "b", "cell": [3, 0], "turns": None},
            {"zone": "c", "cell": [0, 2], "turns": None},
        ]
    )
    fight.execute(EndTurnCommand(unit="ramza"))
    spoken = [
        line["text"]
        for e in of_kind(fight, EventKind.DIALOGUE)
        for line in e.data["lines"]
    ]
    assert spoken == ["b", "c", "a", "b", "c"]
    assert [
        (e.data["zone"], e.data["reason"])
        for e in of_kind(fight, EventKind.ZONE_REMOVED)
    ] == [("a", "expired")]


def test_zones_that_spawn_zones_forever_interrupt_the_battle():
    """Review Focus 1: a chain that keeps creating new bearers ends the battle, it does not hang."""
    fight = field(at=(2, 2))
    fight.execute(SkillCommand(unit="ramza", skill="spread", aim=(2, 2)))
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", turns=1)
    assert fight.state.log[-1].kind == EventKind.BATTLE_ENDED
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.execute(EndTurnCommand(unit="ramza"))


# --- Creating, replacing and counting -------------------------------------------------

YARD_ZONES = [
    {"id": "fire", "name": "Fire"},
    {"id": "mud", "name": "Mud", "move_cost": 2},
    {"id": "p", "name": "P"},
    {"id": "q", "name": "Q"},
    {"id": "r", "name": "R"},
    {"id": "s", "name": "S"},
    {
        "id": "echo",
        "name": "Echo",
        "reactions": [reaction("zone_created", to(None, say("echo")))],
    },
    {
        "id": "tonic",
        "name": "Tonic",
        "reactions": [
            reaction(
                {"event": "turn_closing", "role": "subject"},
                to("bearer", {"type": "lose_hp", "amount": 3}),
                to("subject", {"type": "lose_hp", "amount": 11}),
            )
        ],
    },
    {
        "id": "sower",
        "name": "Sower",
        "reactions": [
            reaction(
                {"event": "turn_closing", "role": "subject"},
                to("subject", {"type": "create_zone", "zone": "p", "turns": None}),
            )
        ],
    },
    {
        "id": "ward",
        "name": "Ward",
        "reactions": [
            reaction(
                {"event": "knocked_out", "role": "subject"},
                to(None, say("ward")),
                to("subject", {"type": "lose_hp", "amount": 1}),
            )
        ],
    },
]
YARD_PASSIVES = [
    {
        "id": "scorch",
        "name": "Scorch",
        "reactions": [
            reaction(
                {"event": "turn_started", "role": "subject"},
                to("bearer", {"type": "create_zone", "zone": "fire", "turns": 2}),
            )
        ],
    },
    {
        "id": "mark",
        "name": "Mark",
        "reactions": [
            reaction(
                {"event": "turn_started", "role": "subject"},
                to("rafa", {"type": "create_zone", "zone": "q", "turns": 1}),
            )
        ],
    },
]
YARD_STATUSES = [
    {
        "id": "haunt",
        "name": "Haunt",
        "reactions": [
            reaction(
                {"event": "turn_started", "role": "subject"},
                to("bearer", {"type": "create_zone", "zone": "p", "turns": None}),
            )
        ],
    },
]
YARD_SKILLS = [
    skill(
        "blaze",
        {"to": "cells", "effect": {"type": "create_zone", "zone": "fire", "turns": 2}},
        max_distance=3,
        area={"shape": "cross", "radius": 1},
    ),
    skill(
        "swamp",
        {
            "to": "cells",
            "effect": {"type": "create_zone", "zone": "mud", "turns": None},
        },
        max_distance=3,
    ),
]


def yard(board_zones=(), passives=(), **ramza):
    fight = make_battle(
        make_catalog(
            zones=YARD_ZONES,
            passives=YARD_PASSIVES,
            statuses=YARD_STATUSES,
            skills=YARD_SKILLS,
            scenario=scenario(
                unit(
                    "ramza",
                    at=(1, 1),
                    skills=["blaze", "swamp"],
                    passives=list(passives),
                    **ramza,
                ),
                unit("rafa", at=(0, 4), stats={"speed": 10}),
                unit("goblin", team="opponent", at=(4, 3), stats={"speed": 50}),
                board=grid(zones=list(board_zones)),
            ),
        )
    )
    fight.start()
    return fight


def lay(fight, zone, turns, cell, source="ramza"):
    """Applies `create_zone` on `cell` as `source` does, and lets its consequences settle."""
    effect = CreateZoneEffect(type="create_zone", zone=zone, turns=turns)
    fight.drain([Do(effect, Call(me=source, source=source, recipient=cell))])


def next_turn(fight):
    """Ends the turn of the unit that plays."""
    fight.execute(EndTurnCommand(unit=fight.state.turn.unit))


def kinds(fight, start=0):
    return [
        e.kind.value
        for e in fight.state.log[start:]
        if e.kind is not EventKind.REACTION_FIRED
    ]


def test_a_skill_creates_a_zone_on_each_cell_of_its_area_in_order_with_their_own_numbers():
    fight = yard()
    first = fight.state.counter
    fight.execute(SkillCommand(unit="ramza", skill="blaze", aim=(3, 1)))
    created = events_of(fight, EventKind.ZONE_CREATED)
    cells = [(3, 0), (2, 1), (4, 1), (3, 2)]
    assert [(e.cause, e.subject, dict(e.data)) for e in created] == [
        ("ramza", None, {"zone": "fire", "cell": cell, "turns": 2}) for cell in cells
    ]
    assert events_of(fight, EventKind.ZONE_REMOVED) == []
    assert [fight.state.zones[cell].number for cell in cells] == [
        first + n for n in range(1, 5)
    ]
    assert [fight.state.zones[cell].source for cell in cells] == ["ramza"] * 4
    assert [fight.state.zones[cell].turns for cell in cells] == [2] * 4
    assert [fight.state.zones[cell].cell for cell in cells] == cells


def test_a_new_zone_is_born_in_its_own_effect():
    fight = yard()
    lay(fight, "p", None, (2, 3))
    first = fight.state.zones[(2, 3)]
    assert first.born == fight.state.applied
    lay(fight, "q", None, (3, 3))
    second = fight.state.zones[(3, 3)]
    assert second.born == fight.state.applied > first.born


def test_a_zone_on_a_cell_is_replaced_first_removed_then_created():
    fight = yard(
        [
            {"zone": "fire", "cell": [3, 1], "turns": 5},
            {"zone": "p", "cell": [0, 2], "turns": None},
        ]
    )
    old = fight.state.zones[(3, 1)]
    start = len(fight.state.log)
    fight.execute(SkillCommand(unit="ramza", skill="swamp", aim=(3, 1)))
    changes = [
        e
        for e in fight.state.log[start:]
        if e.kind in (EventKind.ZONE_REMOVED, EventKind.ZONE_CREATED)
    ]
    assert [(e.kind.value, e.cause, e.subject, dict(e.data)) for e in changes] == [
        (
            "zone_removed",
            None,
            None,
            {"zone": "fire", "cell": (3, 1), "reason": "replaced"},
        ),
        ("zone_created", "ramza", None, {"zone": "mud", "cell": (3, 1), "turns": None}),
    ]
    new = fight.state.zones[(3, 1)]
    assert (new.zone, new.source, new.turns) == ("mud", "ramza", None)
    assert new.number > old.number and new.number != old.number
    assert fight.state.zones.keys() == {(3, 1), (0, 2)}


def test_replacing_a_zone_does_not_carry_its_turns_over():
    fight = yard(
        [
            {"zone": "fire", "cell": [3, 1], "turns": 5},
            {"zone": "p", "cell": [0, 2], "turns": None},
        ]
    )
    lay(fight, "q", None, (3, 1))
    lay(fight, "r", 1, (0, 2))
    assert fight.state.zones[(3, 1)].turns is None
    assert fight.state.zones[(0, 2)].turns == 1
    next_turn(fight)
    assert fight.state.zones.keys() == {(3, 1)}


def test_a_zone_is_removed_with_no_cause_whoever_laid_it():
    fight = yard(
        [
            {"zone": "fire", "cell": [3, 1], "turns": 5},
            {"zone": "p", "cell": [0, 2], "turns": None},
        ]
    )
    lay(fight, "q", None, (3, 1))
    lay(fight, "r", 1, (0, 2))
    lay(fight, "s", None, (3, 1), source="rafa")
    next_turn(fight)
    removed = events_of(fight, EventKind.ZONE_REMOVED)
    assert [(e.cause, e.subject, dict(e.data)) for e in removed] == [
        (None, None, {"zone": "fire", "cell": (3, 1), "reason": "replaced"}),
        (None, None, {"zone": "p", "cell": (0, 2), "reason": "replaced"}),
        (None, None, {"zone": "q", "cell": (3, 1), "reason": "replaced"}),
        (None, None, {"zone": "r", "cell": (0, 2), "reason": "expired"}),
    ]
    assert fight.state.zones[(3, 1)].source == "rafa"


@pytest.mark.parametrize("turns", [1, 2, 3, None])
def test_a_zone_lasts_as_many_starts_of_turn_as_it_has_turns(turns):
    fight = yard()
    lay(fight, "p", turns, (2, 3))
    for start_number in range(1, 5):
        before = len(events_of(fight, EventKind.TURN_STARTED))
        next_turn(fight)
        assert len(events_of(fight, EventKind.TURN_STARTED)) == before + 1
        assert ((2, 3) in fight.state.zones) == (turns is None or start_number < turns)
    removed = events_of(fight, EventKind.ZONE_REMOVED)
    expected = (
        [] if turns is None else [{"zone": "p", "cell": (2, 3), "reason": "expired"}]
    )
    assert [dict(e.data) for e in removed] == expected


def test_a_zone_that_runs_out_is_removed_before_the_turn_starts():
    fight = yard()
    lay(fight, "p", 1, (2, 3))
    start = len(fight.state.log)
    next_turn(fight)
    names = kinds(fight, start)
    assert names.index("zone_removed") < names.index("turn_started")
    assert fight.state.zones == {}


def test_several_zones_run_out_together_by_row_then_column():
    cells = [(4, 1), (0, 3), (3, 0), (2, 1)]
    fight = make_battle(
        make_catalog(
            zones=YARD_ZONES,
            scenario=scenario(
                unit("ramza", at=(1, 1)),
                unit("goblin", team="opponent", at=(4, 3)),
                board=grid(
                    zones=[
                        {"zone": z, "cell": list(c), "turns": 1}
                        for z, c in zip("pqrs", cells, strict=True)
                    ]
                ),
            ),
        )
    )
    fight.start()
    removed = events_of(fight, EventKind.ZONE_REMOVED)
    assert [(e.cause, e.subject, dict(e.data)) for e in removed] == [
        (None, None, {"zone": zone, "cell": cell, "reason": "expired"})
        for zone, cell in [("r", (3, 0)), ("s", (2, 1)), ("p", (4, 1)), ("q", (0, 3))]
    ]
    assert fight.state.log.index(removed[-1]) < fight.state.log.index(
        events_of(fight, EventKind.TURN_STARTED)[0]
    )


# --- Who a zone is -------------------------------------------------------------------


def play_until(fight, unit_id):
    while fight.state.turn.unit != unit_id:
        next_turn(fight)


def test_the_creator_is_i_of_its_zone_and_the_standing_unit_its_subject():
    fight = yard()
    lay(fight, "tonic", None, (0, 4))
    play_until(fight, "rafa")
    next_turn(fight)
    hurt = [
        (e.cause, e.subject, e.data["amount"])
        for e in events_of(fight, EventKind.HP_LOST)
    ]
    assert hurt == [("ramza", "ramza", 3), ("ramza", "rafa", 11)]
    assert (fight.state.units["ramza"].hp, fight.state.units["rafa"].hp) == (97, 89)


def test_the_creator_standing_on_its_zone_is_both_i_and_the_subject():
    fight = yard()
    lay(fight, "tonic", None, (1, 1))
    next_turn(fight)
    hurt = [
        (e.cause, e.subject, e.data["amount"])
        for e in events_of(fight, EventKind.HP_LOST)
    ]
    assert hurt == [("ramza", "ramza", 3), ("ramza", "ramza", 11)]
    assert fight.state.units["ramza"].hp == 86


def test_a_zone_of_the_board_has_no_i_and_no_source():
    rain = {
        "id": "rain",
        "name": "Rain",
        "reactions": [
            reaction(
                {"event": "turn_closing", "role": "subject"},
                to("subject", {"type": "lose_hp", "amount": 11}),
            )
        ],
    }
    fight = make_battle(
        make_catalog(
            zones=[rain],
            scenario=scenario(
                unit("ramza", at=(1, 1)),
                unit("goblin", team="opponent", at=(4, 3)),
                board=grid(zones=[{"zone": "rain", "cell": [1, 1], "turns": None}]),
            ),
        )
    )
    fight.start()
    assert fight.state.zones[(1, 1)].source is None
    next_turn(fight)
    hurt = [
        (e.cause, e.subject, e.data["amount"])
        for e in events_of(fight, EventKind.HP_LOST)
    ]
    assert hurt == [(None, "ramza", 11)]


def test_a_zone_of_the_board_cannot_name_its_bearer():
    with pytest.raises(ContentErrors, match="needs a bearer"):
        yard([{"zone": "tonic", "cell": [0, 4], "turns": None}])


# --- What a new zone hears --------------------------------------------------------------


def echoes(fight):
    return [
        line["text"]
        for e in events_of(fight, EventKind.DIALOGUE)
        for line in e.data["lines"]
    ]


def test_a_new_zone_does_not_hear_its_creation_but_hears_the_events_after():
    fight = yard()
    lay(fight, "echo", None, (1, 3))
    assert echoes(fight) == []
    lay(fight, "echo", None, (2, 3))
    assert echoes(fight) == ["echo"]
    lay(fight, "p", None, (3, 3))
    assert echoes(fight) == ["echo"] * 3


def test_a_zone_that_replaces_another_hears_neither_the_removal_nor_its_creation():
    fight = yard()
    lay(fight, "echo", None, (1, 3))
    lay(fight, "echo", None, (1, 3))
    assert echoes(fight) == []
    lay(fight, "p", None, (1, 3))
    assert echoes(fight) == []
    lay(fight, "q", None, (2, 3))
    lay(fight, "echo", None, (1, 3))
    assert echoes(fight) == []


def test_the_zone_that_is_replaced_does_not_hear_the_creation_of_its_replacement():
    fight = yard([{"zone": "echo", "cell": [1, 3], "turns": None}])
    lay(fight, "p", None, (1, 3))
    assert echoes(fight) == []


def test_a_zone_hears_the_removal_of_another():
    listener = {
        "id": "mourner",
        "name": "Mourner",
        "reactions": [reaction("zone_removed", to(None, say("gone")))],
    }
    fight = make_battle(
        make_catalog(
            zones=[*YARD_ZONES, listener],
            scenario=scenario(
                unit("ramza", at=(1, 1)),
                unit("goblin", team="opponent", at=(4, 3)),
                board=grid(
                    zones=[
                        {"zone": "mourner", "cell": [4, 4], "turns": None},
                        {"zone": "p", "cell": [2, 2], "turns": None},
                    ]
                ),
            ),
        )
    )
    fight.start()
    lay(fight, "q", None, (2, 2))
    assert [
        line["text"]
        for e in events_of(fight, EventKind.DIALOGUE)
        for line in e.data["lines"]
    ] == ["gone"]


# --- Units on and around zones -------------------------------------------------------------


def test_a_zone_created_under_a_unit_does_not_act_until_something_happens_to_it():
    fight = field(hp=50)
    fight.execute(SkillCommand(unit="ramza", skill="spring", aim=(0, 0)))
    assert fight.state.units["ramza"].hp == 50
    assert events_of(fight, EventKind.HEAL) == []
    fight.execute(EndTurnCommand(unit="ramza"))
    assert [e.subject for e in events_of(fight, EventKind.HEAL)] == ["ramza"]


def test_a_zone_hears_the_knock_out_of_the_unit_lying_on_its_cell_and_cannot_act_on_it():
    fight = yard([{"zone": "ward", "cell": [0, 4], "turns": None}])
    knock_out(fight, "rafa")
    assert echoes(fight) == ["ward"]
    skipped = events_of(fight, EventKind.EFFECT_SKIPPED)
    assert [
        (e.data["effect"], e.data["recipient"], e.data["why"]) for e in skipped
    ] == [("lose_hp", "rafa", "not_fighting")]
    assert fight.state.units["rafa"].position == (0, 4)


def test_a_zone_can_be_created_on_the_cell_of_a_unit_knocked_out():
    fight = yard()
    knock_out(fight, "rafa")
    lay(fight, "p", None, (0, 4))
    assert fight.state.zones[(0, 4)].zone == "p"


def test_a_created_zone_sets_the_cost_of_moving_through_its_cell():
    fight = yard()
    fight.execute(SkillCommand(unit="ramza", skill="swamp", aim=(1, 3)))
    assert move_cost(fight.state, (1, 3)) == 2
    with pytest.raises(IllegalCommand):
        fight.execute(MoveCommand(unit="ramza", path=[(1, 2), (1, 3), (1, 4)]))
    lay(fight, "p", None, (1, 3))
    assert move_cost(fight.state, (1, 3)) == 1
    fight.execute(MoveCommand(unit="ramza", path=[(1, 2), (1, 3), (1, 4)]))
    assert fight.state.units["ramza"].position == (1, 4)


# --- Zones created by reactions ------------------------------------------------------------


def test_a_reaction_creates_a_zone_on_the_cell_of_its_recipient():
    fight = yard(passives=["scorch"])
    created = events_of(fight, EventKind.ZONE_CREATED)
    assert [(e.cause, e.subject, dict(e.data)) for e in created] == [
        ("ramza", None, {"zone": "fire", "cell": (1, 1), "turns": 2})
    ]
    zone = fight.state.zones[(1, 1)]
    assert (zone.zone, zone.source, zone.turns) == ("fire", "ramza", 2)


def second_turn_of_ramza(fight):
    next_turn(fight)
    play_until(fight, "ramza")


def test_a_reaction_creates_a_zone_under_another_unit_even_one_knocked_out():
    fight = yard(passives=["mark"])
    assert fight.state.zones[(0, 4)].zone == "q"
    knock_out(fight, "rafa")
    second_turn_of_ramza(fight)
    created = events_of(fight, EventKind.ZONE_CREATED)
    assert [(e.cause, dict(e.data)) for e in created] == [
        ("ramza", {"zone": "q", "cell": (0, 4), "turns": 1})
    ] * 2
    assert fight.state.zones[(0, 4)].source == "ramza"
    assert fight.state.units["rafa"].unit_state is UnitStatus.KO


def test_a_reaction_to_a_unit_with_no_cell_creates_nothing():
    fight = yard(passives=["mark"])
    rafa = fight.state.units["rafa"]
    rafa.unit_state, rafa.position = UnitStatus.EXITED, None
    second_turn_of_ramza(fight)
    skipped = events_of(fight, EventKind.EFFECT_SKIPPED)
    assert [
        (e.data["effect"], e.data["recipient"], e.data["why"]) for e in skipped
    ] == [("create_zone", "rafa", "no_recipient")]
    assert [e.cause for e in events_of(fight, EventKind.ZONE_CREATED)] == ["ramza"]
    assert fight.state.zones == {}


def test_a_zone_made_by_a_zone_of_the_board_has_no_source_and_replaces_it():
    fight = yard([{"zone": "sower", "cell": [1, 1], "turns": None}])
    next_turn(fight)
    changes = [
        e
        for e in fight.state.log
        if e.kind in (EventKind.ZONE_REMOVED, EventKind.ZONE_CREATED)
    ]
    assert [(e.kind.value, e.cause, dict(e.data)) for e in changes] == [
        ("zone_removed", None, {"zone": "sower", "cell": (1, 1), "reason": "replaced"}),
        ("zone_created", None, {"zone": "p", "cell": (1, 1), "turns": None}),
    ]
    assert fight.state.zones[(1, 1)].source is None


def test_a_zone_made_by_a_zone_has_the_creator_of_the_first_as_its_source():
    fight = yard()
    lay(fight, "sower", None, (1, 1))
    lay(fight, "p", None, (4, 4), source="rafa")
    next_turn(fight)
    assert fight.state.zones[(1, 1)].zone == "p"
    assert fight.state.zones[(1, 1)].source == "ramza"
    assert fight.state.zones[(4, 4)].source == "rafa"
    removed = events_of(fight, EventKind.ZONE_REMOVED)
    assert [(e.cause, e.subject, dict(e.data)) for e in removed] == [
        (None, None, {"zone": "sower", "cell": (1, 1), "reason": "replaced"})
    ]


def test_the_zone_a_status_makes_comes_from_whoever_applied_the_status():
    fight = yard()
    do(
        fight,
        {"type": "apply_status", "status": "haunt", "turns": None},
        recipient="ramza",
        source="goblin",
        me="goblin",
    )
    second_turn_of_ramza(fight)
    created = events_of(fight, EventKind.ZONE_CREATED)
    assert [(e.cause, dict(e.data)) for e in created] == [
        ("goblin", {"zone": "p", "cell": (1, 1), "turns": None})
    ]
    assert fight.state.zones[(1, 1)].source == "goblin"


def test_a_reaction_cannot_create_a_zone_in_a_battle_without_a_grid():
    passive = {
        "id": "scorch",
        "name": "Scorch",
        "reactions": [
            reaction(
                {"event": "turn_started", "role": "subject"},
                to("bearer", {"type": "create_zone", "zone": "fire", "turns": 2}),
            )
        ],
    }
    with pytest.raises(ContentErrors, match="needs a grid"):
        make_catalog(
            zones=YARD_ZONES,
            passives=[passive],
            scenario=scenario(
                unit("ramza", at=None, passives=["scorch"]),
                unit("goblin", team="opponent", at=None),
                gridless=True,
            ),
        )


# --- Zones count the starts of turns, not the charges ---------------------------------------

CHARGED_SKILLS = [
    skill(
        "meteor",
        {"to": "units", "sides": ["enemy"], "effect": {"type": "damage", "power": 100}},
        max_distance=5,
        charge_speed=50,
    )
]


@pytest.mark.parametrize("aim", [(3, 0), (4, 3)])
@pytest.mark.parametrize("turns", [1, 2])
def test_a_charge_that_resolves_does_not_count_a_turn_on_the_zones(turns, aim):
    fight = make_battle(
        make_catalog(
            zones=YARD_ZONES,
            skills=CHARGED_SKILLS,
            scenario=scenario(
                unit("ramza", at=(1, 1), stats={"speed": 30}),
                unit("rafa", at=(0, 4), stats={"speed": 10}),
                unit("goblin", team="opponent", at=(4, 3), stats={"speed": 40}),
            ),
        )
    )
    fight.start()
    state = fight.state
    state.timeline.readiness = dict.fromkeys(state.timeline.readiness, 0)
    state.timeline.charges.append(
        ChargeEntry(state.new_number(), "ramza", "meteor", aim, None, 50, 0)
    )
    lay(fight, "p", turns, (3, 1))
    start = len(state.log)
    next_turn(fight)
    names = kinds(fight, start)
    used = [e for e in state.log[start:] if e.kind is EventKind.SKILL_USED]
    assert [e.data["from_charge"] for e in used] == [True]
    assert used[0].data["recipients"] == (["goblin"] if aim == (4, 3) else [])
    assert state.turn.unit == "goblin"
    assert names.index("skill_used") < names.index("turn_started")
    assert names.count("turn_started") == 1
    if turns == 1:
        assert names.index("skill_used") < names.index("zone_removed")
        assert names.index("zone_removed") < names.index("turn_started")
        assert (3, 1) not in state.zones
    else:
        assert "zone_removed" not in names
        assert state.zones[(3, 1)].turns == 1
