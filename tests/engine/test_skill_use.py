import pytest

from src.engine.commands import (
    IllegalCommand,
    aims_for,
    legal_commands,
    recipients_for,
    skill_problem,
    validate,
)
from src.engine.defs.base import Facing, Result, UnitStatus
from src.engine.defs.commands import COMMAND, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.effects.base import Applied, Call
from src.engine.effects.do import Do
from src.engine.effects.skills import AnnounceSkill, UseSkill
from src.engine.events import LOG_ONLY, EventKind
from src.engine.state import Outcome
from tests.engine.helpers import (
    enemies,
    grid,
    make_battle,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)

HIT = {"type": "damage", "power": 100}
AP = {"id": "ap", "name": "AP", "max": 2, "start": 2, "per_turn": 0, "all_units": True}
MOOD = {"id": "mood", "name": "Mood", "max": 5, "start": 0, "per_turn": 0}
COMPLIMENT = skill(
    "compliment", enemies({"type": "gain_resource", "resource": "mood", "amount": 1})
)
PING = skill(
    "ping",
    {"to": "user", "effect": say("ping")},
    free=True,
    costs=[{"resource": "ap", "amount": 1}],
    area={"shape": "all"},
)
DO_PING = SkillCommand(unit="frisk", skill="ping")
DO_COMPLIMENT = SkillCommand(unit="frisk", skill="compliment", target="froggit")


def froggit(passives=(), frisk_passives=(), **fields):
    fight = make_battle(
        make_catalog(
            resources=[AP, MOOD],
            passives=list(passives),
            skills=[COMPLIMENT, PING],
            scenario=scenario(
                unit(
                    "frisk",
                    at=None,
                    skills=["compliment", "ping"],
                    passives=list(frisk_passives),
                ),
                unit("froggit", team="opponent", at=None, resources={"mood": {}}),
                gridless=True,
                **fields,
            ),
        )
    )
    fight.start()
    return fight


def ramza_vs_goblin():
    fight = make_battle(
        make_catalog(
            resources=[dict(AP, max=1, start=1)],
            skills=[
                skill("attack", enemies(HIT)),
                skill(
                    "fire",
                    enemies(HIT),
                    max_distance=3,
                    costs=[{"resource": "ap", "amount": 2}],
                ),
            ],
            scenario=scenario(
                unit(
                    "ramza",
                    at=(0, 1),
                    skills=["attack", "fire"],
                    stats={"movement_range": 2},
                ),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
                board=grid(width=4, height=3),
            ),
        )
    )
    fight.start()
    return fight


def seen(fight, start):
    return [
        (e.kind.value, e.subject)
        for e in fight.state.log[start:]
        if e.kind not in LOG_ONLY
    ]


def test_costs_then_announcement_then_effects():
    fight = froggit(
        direction=[
            reaction(
                {"event": "skill_used", "recipient": {"unit": "froggit"}},
                to(None, say("flattered")),
            ),
            reaction({"event": "skill_used", "skill": "ping"}, to(None, say("heard"))),
        ]
    )
    mark = len(fight.state.log)
    fight.execute(DO_PING)
    fight.execute(DO_COMPLIMENT)
    assert seen(fight, mark) == [
        ("resource_changed", "frisk"),
        ("skill_used", None),
        ("dialogue", None),
        ("dialogue", None),
        ("skill_used", None),
        ("dialogue", None),
        ("resource_changed", "froggit"),
    ]
    used = [
        e.data["recipients"] for e in fight.state.log if e.kind == EventKind.SKILL_USED
    ]
    assert used == [["frisk"], ["froggit"]]


def test_free_skills_do_not_use_the_action():
    fight = froggit()
    fight.execute(DO_PING)
    fight.execute(DO_PING)
    assert legal_commands(fight.state) == [DO_COMPLIMENT, EndTurnCommand(unit="frisk")]
    fight.execute(DO_COMPLIMENT)
    assert legal_commands(fight.state) == [EndTurnCommand(unit="frisk")]
    with pytest.raises(IllegalCommand, match='"frisk" has already acted'):
        fight.execute(DO_COMPLIMENT)


def test_skills_join_the_legal_commands_and_the_hypothetical_questions():
    fight = ramza_vs_goblin()
    assert (
        skill_problem(fight.state, "ramza", "fire") == 'cannot pay 2 ap: "ramza" has 1'
    )
    assert skill_problem(fight.state, "ramza", "attack") == "no valid aim"
    assert aims_for(fight.state, "ramza", "fire") == [(3, 1)]
    assert recipients_for(fight.state, "ramza", "fire", (3, 1)) == ["goblin"]
    fight.execute(MoveCommand(unit="ramza", path=[(1, 1), (2, 1)]))
    assert legal_commands(fight.state) == [
        SkillCommand(unit="ramza", skill="attack", aim=(3, 1))
    ] + [
        EndTurnCommand(unit="ramza", facing=f)
        for f in (Facing.RIGHT, Facing.UP, Facing.DOWN, Facing.LEFT)
    ]


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ({"skill": "cure", "aim": [0, 1]}, '"ramza" does not have skill "cure"'),
        ({"skill": "fire", "aim": [3, 1]}, 'cannot pay 2 ap: "ramza" has 1'),
        ({"skill": "attack"}, "this skill needs an aim"),
        ({"skill": "attack", "target": "goblin"}, "aim at a cell, not a unit"),
        ({"skill": "attack", "aim": [9, 9]}, "(9, 9) is outside the board"),
        ({"skill": "attack", "aim": [3, 1]}, "(3, 1) is out of reach"),
        ({"skill": "attack", "aim": [0, 0]}, "(0, 0) reaches no one"),
    ],
)
def test_illegal_skill_commands_on_a_grid(command, reason):
    """Review Focus 2, skills on a grid."""
    with pytest.raises(IllegalCommand) as error:
        ramza_vs_goblin().execute(
            COMMAND.validate_python({"type": "skill", "unit": "ramza"} | command)
        )
    assert error.value.reason == reason


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ({"skill": "compliment", "aim": [0, 0]}, "aim at a unit, not a cell"),
        ({"skill": "compliment", "target": "nobody"}, '"nobody" cannot be targeted'),
        ({"skill": "compliment", "target": "frisk"}, '"frisk" reaches no one'),
        ({"skill": "ping", "target": "froggit"}, "this skill takes no target"),
    ],
)
def test_illegal_skill_commands_without_a_grid(command, reason):
    """Review Focus 2, skills without a grid."""
    with pytest.raises(IllegalCommand) as error:
        froggit().execute(
            COMMAND.validate_python({"type": "skill", "unit": "frisk"} | command)
        )
    assert error.value.reason == reason


def test_the_command_cap_interrupts_a_turn_that_never_ends():
    refund = {
        "id": "refund",
        "name": "Refund",
        "reactions": [
            reaction(
                {"event": "skill_used", "role": "cause", "skill": "ping"},
                to("bearer", {"type": "gain_resource", "resource": "ap", "amount": 1}),
            )
        ],
    }
    fight = froggit(
        passives=[refund],
        frisk_passives=["refund"],
        direction=[reaction("battle_ended", to(None, say("bye")))],
    )
    for _ in range(101):
        fight.execute(DO_PING)
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "command_cap", turns=1)
    assert fight.state.log[-1].data["lines"][0]["text"] == "bye"
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.execute(DO_PING)


# --- the arena: a grid with heights, many skills, hypothetical questions ----

GAIN = {"type": "gain_resource", "resource": "mood", "amount": 1}
ALL = {"shape": "all"}
MP = {"id": "mp", "name": "MP", "max": 6, "start": 5, "per_turn": 0, "all_units": True}
MOOD_ALL = {
    "id": "mood",
    "name": "Mood",
    "max": 9,
    "start": 0,
    "per_turn": 0,
    "all_units": True,
}
RAGE = {"id": "rage", "name": "Rage", "max": 3, "start": 3, "per_turn": 0}
AP3 = {"id": "ap", "name": "AP", "max": 3, "start": 2, "per_turn": 0, "all_units": True}


def price(resource, amount):
    return {"resource": resource, "amount": amount}


ARENA_SKILLS = [
    skill("jab", enemies(GAIN)),
    skill("bolt", enemies(GAIN), max_distance=3, costs=[price("ap", 2)]),
    skill("arrow", enemies(GAIN), max_distance=4, vertical_range=1),
    skill("mega", enemies(GAIN), max_distance=3, costs=[price("ap", 3)]),
    skill(
        "twin", enemies(GAIN), max_distance=3, costs=[price("mp", 3), price("ap", 1)]
    ),
    skill(
        "twin_rev",
        enemies(GAIN),
        max_distance=3,
        costs=[price("ap", 1), price("mp", 3)],
    ),
    skill(
        "double", enemies(GAIN), max_distance=3, costs=[price("mp", 3), price("mp", 3)]
    ),
    skill("rage_hit", enemies(GAIN), max_distance=3, costs=[price("rage", 1)]),
    skill("slam", enemies(GAIN), max_distance=3, costs=[price("mp", 9)]),
    skill(
        "lance",
        enemies(GAIN),
        max_distance=2,
        area={"shape": "cross", "radius": 1},
    ),
    skill("roar", enemies(GAIN), area=ALL),
    skill("cheer", {"to": "user", "effect": say("cheer")}, area=ALL),
    skill(
        "focus",
        {"to": "user", "effect": say("focus")},
        free=True,
        costs=[price("mp", 1)],
        area=ALL,
    ),
    skill("snipe", enemies(GAIN), free=True, max_distance=4, costs=[price("mp", 2)]),
    skill(
        "nova",
        enemies(GAIN),
        enemies(GAIN, sides=["self", "ally"]),
        enemies(GAIN),
        max_distance=3,
        area={"shape": "ball", "radius": 2},
    ),
]
OWNED = [s["id"] for s in ARENA_SKILLS if s["id"] != "slam"]
BOARD = grid(
    width=7,
    height=5,
    obstacles=[[2, 3]],
    elevation=[[0, 0, 2, 0, 0, 0, 0], [0] * 7, [0, 0, 0, 0, 1, 0, 0], [0] * 7, [0] * 7],
)


def arena(skills=None, **fields):
    """Ramza (2, 2) among lyn (ally), goblin, imp (on a height of 2), bat and wisp."""
    fight = make_battle(
        make_catalog(
            resources=[AP3, MP, MOOD_ALL, RAGE],
            skills=ARENA_SKILLS,
            scenario=scenario(
                unit(
                    "ramza",
                    at=(2, 2),
                    facing="right",
                    skills=OWNED if skills is None else skills,
                    stats={"movement_range": 2},
                ),
                unit("lyn", at=(1, 2), skills=["cheer"], stats={"speed": 10}),
                unit("goblin", team="opponent", at=(4, 2), stats={"speed": 10}),
                unit("imp", team="opponent", at=(2, 0), stats={"speed": 10}),
                unit("bat", team="opponent", at=(6, 2), stats={"speed": 10}),
                unit("wisp", team="opponent", at=(5, 4), stats={"speed": 10}),
                board=BOARD,
                **fields,
            ),
        )
    )
    fight.start()
    return fight


def refusal(fight, unit="ramza", **fields):
    return validate(fight.state, SkillCommand(unit=unit, **fields))


def resources_of(fight, unit="ramza", **values):
    for name, value in values.items():
        fight.state.units[unit].resources[name].value = value


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"skill": "slam", "aim": (9, 9)}, '"ramza" does not have skill "slam"'),
        ({"skill": "bolt", "aim": (4, 2)}, None),
        ({"skill": "bolt", "aim": (2, 0)}, None),
        # needs an aim, then which kind of aim
        ({"skill": "jab"}, "this skill needs an aim"),
        ({"skill": "jab", "target": "goblin"}, "aim at a cell, not a unit"),
        ({"skill": "roar"}, "this skill needs an aim"),
        ({"skill": "roar", "target": "goblin"}, "aim at a cell, not a unit"),
        # outside the board comes before out of reach, on every side
        ({"skill": "jab", "aim": (9, 9)}, "(9, 9) is outside the board"),
        ({"skill": "jab", "aim": (-1, 2)}, "(-1, 2) is outside the board"),
        ({"skill": "jab", "aim": (7, 2)}, "(7, 2) is outside the board"),
        ({"skill": "jab", "aim": (2, 5)}, "(2, 5) is outside the board"),
        ({"skill": "jab", "aim": (2, -1)}, "(2, -1) is outside the board"),
        ({"skill": "roar", "aim": (7, 2)}, "(7, 2) is outside the board"),
        # distance: 3 is in reach (nobody there), 4 is not (even with a unit)
        ({"skill": "bolt", "aim": (5, 2)}, "(5, 2) reaches no one"),
        ({"skill": "bolt", "aim": (5, 3)}, "(5, 3) is out of reach"),
        ({"skill": "bolt", "aim": (6, 2)}, "(6, 2) is out of reach"),
        ({"skill": "nova", "aim": (6, 2)}, "(6, 2) is out of reach"),
        ({"skill": "lance", "aim": (6, 2)}, "(6, 2) is out of reach"),
        # height: a difference of 1 is allowed, 2 is not, at a distance of 2
        ({"skill": "arrow", "aim": (4, 2)}, None),
        ({"skill": "arrow", "aim": (2, 0)}, "(2, 0) is out of reach"),
        ({"skill": "arrow", "aim": (6, 2)}, None),
        ({"skill": "arrow", "aim": (5, 4)}, "(5, 4) is out of reach"),
        # reaching no one: an empty cell, the user's own cell, an obstacle, an ally
        ({"skill": "jab", "aim": (2, 1)}, "(2, 1) reaches no one"),
        ({"skill": "jab", "aim": (2, 2)}, "(2, 2) reaches no one"),
        ({"skill": "jab", "aim": (2, 3)}, "(2, 3) reaches no one"),
        ({"skill": "jab", "aim": (1, 2)}, "(1, 2) reaches no one"),
        # a skill on the whole board is aimed at the cell of its user
        ({"skill": "roar", "aim": (2, 2)}, None),
        ({"skill": "roar", "aim": (3, 2)}, "this skill aims at its user"),
        ({"skill": "roar", "aim": (4, 2)}, "this skill aims at its user"),
        ({"skill": "cheer", "aim": (2, 2)}, None),
        ({"skill": "cheer", "aim": (2, 1)}, "this skill aims at its user"),
    ],
)
def test_skill_commands_on_the_arena(fields, reason):
    assert refusal(arena(), **fields) == reason


def test_a_command_of_another_unit_is_refused_before_the_skill_is_looked_at():
    fight = arena()
    assert (
        refusal(fight, unit="goblin", skill="jab", aim=(9, 9))
        == '"goblin" is not the unit in turn ("ramza")'
    )
    fight.state.units["ramza"].unit_state = UnitStatus.KO
    assert refusal(fight, skill="slam") == '"ramza" is not on the field'


def test_the_skill_must_be_owned_before_the_action_and_the_costs_are_looked_at():
    fight = arena()
    fight.state.turn.acted = True
    assert (
        refusal(fight, skill="slam", aim=(9, 9)) == '"ramza" does not have skill "slam"'
    )


def test_the_action_is_looked_at_before_the_costs_and_the_costs_before_the_aim():
    fight = arena()
    assert refusal(fight, skill="mega", aim=(9, 9)) == 'cannot pay 3 ap: "ramza" has 2'
    fight.state.turn.acted = True
    assert refusal(fight, skill="mega", aim=(9, 9)) == '"ramza" has already acted'
    assert refusal(fight, skill="jab") == '"ramza" has already acted'


def test_a_free_skill_is_legal_after_the_action_if_it_can_be_paid():
    fight = arena()
    fight.state.turn.acted = True
    assert refusal(fight, skill="snipe", aim=(4, 2)) is None
    resources_of(fight, mp=1)
    assert refusal(fight, skill="snipe", aim=(4, 2)) == 'cannot pay 2 mp: "ramza" has 1'


@pytest.mark.parametrize(
    ("have", "skill_id", "reason"),
    [
        ({"ap": 2}, "bolt", None),
        ({"ap": 1}, "bolt", 'cannot pay 2 ap: "ramza" has 1'),
        ({"ap": 0}, "bolt", 'cannot pay 2 ap: "ramza" has 0'),
        # the first cost that is missing is the one named, in the order of the skill
        ({"mp": 2, "ap": 0}, "twin", 'cannot pay 3 mp: "ramza" has 2'),
        ({"mp": 2, "ap": 0}, "twin_rev", 'cannot pay 1 ap: "ramza" has 0'),
        ({"mp": 5, "ap": 0}, "twin", 'cannot pay 1 ap: "ramza" has 0'),
        ({"mp": 3, "ap": 1}, "twin", None),
        ({"mp": 2, "ap": 1}, "twin_rev", 'cannot pay 3 mp: "ramza" has 2'),
        # two costs of the same resource add up
        ({"mp": 6}, "double", None),
        ({"mp": 5}, "double", 'cannot pay 3 mp: "ramza" has 2'),
        # a resource the unit does not have counts as 0
        ({}, "rage_hit", 'cannot pay 1 rage: "ramza" has 0'),
    ],
)
def test_the_costs(have, skill_id, reason):
    fight = arena()
    resources_of(fight, **have)
    assert refusal(fight, skill=skill_id, aim=(4, 2)) == reason


def test_a_skill_on_the_whole_board_that_reaches_no_one_names_the_cell_of_its_user():
    fight = arena()
    for enemy in ("goblin", "imp", "bat", "wisp"):
        fight.state.units[enemy].unit_state = UnitStatus.EXITED
        fight.state.units[enemy].position = None
    assert refusal(fight, skill="roar", aim=(2, 2)) == "(2, 2) reaches no one"
    assert refusal(fight, skill="cheer", aim=(2, 2)) is None


# --- without a grid ---------------------------------------------------------

SCREAM = skill("scream", enemies(GAIN), area=ALL)


def frogs(**fields):
    fight = make_battle(
        make_catalog(
            resources=[AP, MOOD],
            skills=[COMPLIMENT, PING, SCREAM],
            scenario=scenario(
                unit("frisk", at=None, skills=["compliment", "ping", "scream"]),
                unit("toriel", at=None, skills=["compliment"], stats={"speed": 10}),
                unit(
                    "froggit",
                    team="opponent",
                    at=None,
                    resources={"mood": {}},
                    stats={"speed": 10},
                ),
                gridless=True,
                **fields,
            ),
        )
    )
    fight.start()
    return fight


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"skill": "compliment", "target": "froggit"}, None),
        ({"skill": "compliment"}, "this skill needs an aim"),
        ({"skill": "compliment", "aim": (0, 0)}, "aim at a unit, not a cell"),
        ({"skill": "compliment", "target": "nobody"}, '"nobody" cannot be targeted'),
        ({"skill": "compliment", "target": "frisk"}, '"frisk" reaches no one'),
        ({"skill": "compliment", "target": "toriel"}, '"toriel" reaches no one'),
        ({"skill": "ping"}, None),
        ({"skill": "ping", "target": "froggit"}, "this skill takes no target"),
        ({"skill": "ping", "target": "nobody"}, "this skill takes no target"),
        ({"skill": "ping", "target": "frisk"}, "this skill takes no target"),
        ({"skill": "ping", "aim": (0, 0)}, "aim at a unit, not a cell"),
        ({"skill": "scream"}, None),
    ],
)
def test_skill_commands_without_a_grid(fields, reason):
    assert refusal(frogs(), unit="frisk", **fields) == reason


def test_a_target_has_to_be_on_the_field_or_knocked_out():
    fight = frogs()
    fight.state.units["froggit"].hp = 0
    assert (
        refusal(fight, unit="frisk", skill="compliment", target="froggit")
        == '"froggit" reaches no one'
    )
    fight.state.units["froggit"].hp = 5
    fight.state.units["froggit"].unit_state = UnitStatus.KO
    assert (
        refusal(fight, unit="frisk", skill="compliment", target="froggit")
        == '"froggit" reaches no one'
    )
    fight.state.units["froggit"].unit_state = UnitStatus.EXITED
    assert (
        refusal(fight, unit="frisk", skill="compliment", target="froggit")
        == '"froggit" cannot be targeted'
    )


def test_a_skill_on_the_whole_battle_that_reaches_no_one_names_itself():
    fight = frogs()
    fight.state.units["froggit"].unit_state = UnitStatus.EXITED
    assert refusal(fight, unit="frisk", skill="scream") == "this skill reaches no one"
    assert skill_problem(fight.state, "frisk", "scream") == "no valid aim"


# --- the hypothetical questions ---------------------------------------------


def test_skill_problem_gives_the_reasons_in_the_order_of_validation():
    fight = arena()
    state = fight.state
    assert skill_problem(state, "ramza", "bolt") is None
    assert skill_problem(state, "ramza", "slam") == '"ramza" does not have skill "slam"'
    assert skill_problem(state, "ramza", "mega") == 'cannot pay 3 ap: "ramza" has 2'
    assert skill_problem(state, "ramza", "jab") == "no valid aim"
    state.turn.acted = True
    assert skill_problem(state, "ramza", "bolt") == '"ramza" has already acted'
    assert skill_problem(state, "ramza", "mega") == '"ramza" has already acted'
    assert skill_problem(state, "ramza", "jab") == '"ramza" has already acted'
    assert skill_problem(state, "ramza", "snipe") is None
    assert skill_problem(state, "ramza", "focus") is None
    state.turn.acted = False
    state.units["ramza"].resources["mp"].value = 1
    assert skill_problem(state, "ramza", "snipe") == 'cannot pay 2 mp: "ramza" has 1'
    assert skill_problem(state, "ramza", "focus") is None


def test_the_action_is_spent_only_for_the_unit_in_turn():
    fight = arena()
    fight.state.turn.acted = True
    assert skill_problem(fight.state, "lyn", "cheer") is None
    assert skill_problem(fight.state, "ramza", "cheer") == '"ramza" has already acted'
    fight.state.turn = None
    assert skill_problem(fight.state, "ramza", "cheer") is None


@pytest.mark.parametrize(
    "state_of_lyn", [UnitStatus.EXITED, UnitStatus.RESERVE, UnitStatus.KO]
)
def test_a_unit_that_is_not_on_the_field_has_no_skills_and_no_aims(state_of_lyn):
    fight = arena()
    lyn = fight.state.units["lyn"]
    lyn.unit_state = state_of_lyn
    if state_of_lyn is not UnitStatus.KO:
        lyn.position = None
    state = fight.state
    assert skill_problem(state, "lyn", "cheer") == '"lyn" is not on the field'
    assert aims_for(state, "lyn", "cheer") == []
    assert aims_for(state, "lyn", "cheer", at=(3, 3)) == []
    assert recipients_for(state, "lyn", "cheer", (1, 2)) == []
    assert recipients_for(state, "lyn", "cheer", (3, 3), at=(3, 3)) == []


def test_aims_for_lists_the_aims_that_reach_someone_from_the_nearest():
    state = arena().state
    # imp is above goblin, though goblin comes first in the scenario
    assert aims_for(state, "ramza", "bolt") == [(2, 0), (4, 2)]
    assert aims_for(state, "ramza", "arrow") == [(4, 2), (6, 2)]
    assert aims_for(state, "ramza", "jab") == []
    assert aims_for(state, "ramza", "roar") == [(2, 2)]
    assert aims_for(state, "ramza", "cheer") == [(2, 2)]


def test_aims_for_can_ask_from_another_cell_without_moving_the_unit():
    state = arena().state
    assert aims_for(state, "ramza", "bolt", at=(5, 2)) == [(4, 2), (6, 2), (5, 4)]
    assert aims_for(state, "ramza", "roar", at=(5, 2)) == [(5, 2)]
    assert aims_for(state, "ramza", "arrow", at=(2, 1)) == [(4, 2)]
    assert state.units["ramza"].position == (2, 2)


def test_aims_for_does_not_ask_about_the_costs_or_the_action():
    fight = arena()
    fight.state.turn.acted = True
    resources_of(fight, ap=0)
    assert aims_for(fight.state, "ramza", "bolt") == [(2, 0), (4, 2)]
    assert aims_for(fight.state, "ramza", "slam") == [(2, 0), (4, 2)]


def test_recipients_for_follow_the_area_in_the_order_of_the_cells():
    state = arena().state
    # nova: enemies, then the user and allies, then enemies again. The area
    # around (3, 2) has ramza and goblin at 1, lyn at 2; goblin is listed first
    # because the first entry reaches it first, and once.
    assert recipients_for(state, "ramza", "nova", (3, 2)) == ["goblin", "ramza", "lyn"]
    assert recipients_for(state, "ramza", "bolt", (4, 2)) == ["goblin"]
    assert recipients_for(state, "ramza", "bolt", (2, 0)) == ["imp"]


def test_recipients_for_can_put_the_user_somewhere_else():
    state = arena().state
    assert recipients_for(state, "ramza", "nova", (3, 2), at=(5, 2)) == [
        "goblin",
        "lyn",
        "ramza",
    ]
    assert recipients_for(state, "ramza", "bolt", (2, 0), at=(5, 2)) == []


@pytest.mark.parametrize(
    "aim",
    [(6, 4), (9, 9), (-1, 2), "goblin", None, (2, 1)],
    ids=["too far", "outside", "negative", "unit on a grid", "nothing", "empty cell"],
)
def test_recipients_for_an_aim_that_cannot_be_used_is_empty(aim):
    assert recipients_for(arena().state, "ramza", "bolt", aim) == []


def test_recipients_for_an_aim_that_is_not_in_reach_does_not_fail_on_any_battle():
    state = frogs().state
    assert recipients_for(state, "frisk", "compliment", (0, 0)) == []
    assert recipients_for(state, "frisk", "compliment", "nobody") == []
    assert recipients_for(state, "frisk", "compliment", None) == []
    assert recipients_for(state, "frisk", "compliment", "froggit") == ["froggit"]
    assert recipients_for(state, "frisk", "scream", None) == ["froggit"]
    assert recipients_for(state, "frisk", "ping", None) == ["frisk"]
    assert recipients_for(arena().state, "ramza", "cheer", (2, 2)) == ["ramza"]


def test_aims_without_a_grid_are_the_units_that_would_be_reached():
    state = frogs().state
    assert aims_for(state, "frisk", "compliment") == ["froggit"]
    assert aims_for(state, "frisk", "ping") == [None]
    assert aims_for(state, "toriel", "compliment") == ["froggit"]


# --- the legal commands -----------------------------------------------------


def skill_commands(commands):
    return [(c.skill, c.aim) for c in commands if isinstance(c, SkillCommand)]


def test_skills_are_listed_between_the_moves_and_the_ends_of_the_turn():
    fight = arena(skills=["arrow", "jab", "bolt", "cheer", "focus", "mega"])
    commands = legal_commands(fight.state)
    moves = sum(isinstance(c, MoveCommand) for c in commands)
    kinds = [type(c) for c in commands]
    assert moves > 0
    assert kinds == [MoveCommand] * moves + [SkillCommand] * 6 + [EndTurnCommand] * 4
    assert skill_commands(commands) == [
        ("arrow", (4, 2)),
        ("arrow", (6, 2)),
        ("bolt", (2, 0)),
        ("bolt", (4, 2)),
        ("cheer", (2, 2)),
        ("focus", (2, 2)),
    ]
    assert all(validate(fight.state, c) is None for c in commands)


def test_the_skills_follow_the_order_the_unit_has_them_in():
    fight = arena(skills=["focus", "bolt", "arrow"])
    assert [s for s, _ in skill_commands(legal_commands(fight.state))] == [
        "focus",
        "bolt",
        "bolt",
        "arrow",
        "arrow",
    ]


def test_after_the_action_only_free_skills_are_listed_and_the_move_is_still_there():
    fight = arena(skills=["bolt", "snipe", "focus"])
    fight.execute(SkillCommand(unit="ramza", skill="bolt", aim=(4, 2)))
    commands = legal_commands(fight.state)
    assert skill_commands(commands) == [
        ("snipe", (2, 0)),
        ("snipe", (4, 2)),
        ("snipe", (6, 2)),
        ("focus", (2, 2)),
    ]
    assert any(isinstance(c, MoveCommand) for c in commands)
    assert all(validate(fight.state, c) is None for c in commands)


def test_the_aims_are_ordered_from_the_cell_where_the_unit_stands_now():
    fight = arena(skills=["bolt"])
    fight.execute(MoveCommand(unit="ramza", path=[(3, 2)]))
    assert skill_commands(legal_commands(fight.state)) == [
        ("bolt", (4, 2)),
        ("bolt", (2, 0)),
        ("bolt", (6, 2)),
    ]


def test_without_a_grid_the_targets_are_listed_in_the_order_of_the_scenario():
    fight = make_battle(
        make_catalog(
            resources=[MOOD],
            skills=[COMPLIMENT],
            scenario=scenario(
                unit("frisk", at=None, skills=["compliment"]),
                unit(
                    "zed",
                    team="opponent",
                    at=None,
                    resources={"mood": {}},
                    stats={"speed": 10},
                ),
                unit(
                    "amy",
                    team="opponent",
                    at=None,
                    resources={"mood": {}},
                    stats={"speed": 10},
                ),
                gridless=True,
            ),
        )
    )
    fight.start()
    assert aims_for(fight.state, "frisk", "compliment") == ["zed", "amy"]
    assert [
        c.target for c in legal_commands(fight.state) if isinstance(c, SkillCommand)
    ] == ["zed", "amy"]


def listed(fight):
    return [s for s, _ in skill_commands(legal_commands(fight.state))]


def test_a_skill_that_cannot_be_paid_any_more_leaves_the_list():
    fight = arena(skills=["focus", "snipe"])
    resources_of(fight, mp=3)
    assert listed(fight) == ["focus"] + ["snipe"] * 3
    fight.execute(SkillCommand(unit="ramza", skill="focus", aim=(2, 2)))
    assert listed(fight) == ["focus"] + ["snipe"] * 3
    fight.execute(SkillCommand(unit="ramza", skill="focus", aim=(2, 2)))
    assert listed(fight) == ["focus"]
    fight.execute(SkillCommand(unit="ramza", skill="focus", aim=(2, 2)))
    assert skill_commands(legal_commands(fight.state)) == []


def test_without_a_grid_the_skills_aim_at_units_or_at_nothing():
    fight = frogs()
    assert legal_commands(fight.state) == [
        SkillCommand(unit="frisk", skill="compliment", target="froggit"),
        SkillCommand(unit="frisk", skill="ping"),
        SkillCommand(unit="frisk", skill="scream"),
        EndTurnCommand(unit="frisk"),
    ]


# --- carrying a skill out ---------------------------------------------------

BOARD5 = grid(width=5, height=5)
SHOT = skill("shot", enemies(GAIN), max_distance=2, costs=[price("ap", 1)])
HEAVY = skill("heavy", enemies(GAIN), max_distance=2, costs=[price("ap", 2)])
SWEEP = skill(
    "sweep",
    enemies(GAIN),
    {"to": "user", "effect": say("whirl")},
    enemies({"type": "gain_resource", "resource": "mood", "amount": 2}),
    max_distance=2,
    area={"shape": "ball", "radius": 2},
)
SCATTER = skill(
    "scatter",
    {"to": "cells", "effect": {"type": "create_zone", "zone": "fire", "turns": 2}},
    max_distance=2,
    area={"shape": "ball", "radius": 1},
)
GAMBLE = skill(
    "gamble",
    enemies(
        GAIN,
        chance=40,
        **{
            "if": {
                "compare": {"quantity": "hp", "of": "other", "percent": True},
                "op": ">=",
                "value": 50,
            }
        },
    ),
    max_distance=2,
)
BY_ID = {s["id"]: s for s in ARENA_SKILLS}
RING_SKILLS = [SHOT, HEAVY, SWEEP, SCATTER, GAMBLE] + [
    BY_ID[i] for i in ("twin", "twin_rev", "double", "roar", "cheer", "focus")
]
RING_ENEMIES = {
    "north": (2, 0),
    "south": (2, 4),
    "west": (0, 2),
    "east": (4, 2),
    "diag": (3, 3),
}


def ring(facing="right", direction=(), **content):
    """Ramza in the middle of five enemies, all at distance 2."""
    fight = make_battle(
        make_catalog(
            resources=[AP3, MP, MOOD_ALL],
            skills=RING_SKILLS,
            zones=[{"id": "fire", "name": "Fire"}],
            scenario=scenario(
                unit(
                    "ramza",
                    at=(2, 2),
                    facing=facing,
                    skills=[
                        "shot",
                        "heavy",
                        "sweep",
                        "scatter",
                        "gamble",
                        "twin",
                        "twin_rev",
                        "double",
                        "roar",
                        "cheer",
                        "focus",
                    ],
                    stats={"movement_range": 2},
                ),
                *[
                    unit(
                        name,
                        team="opponent",
                        at=at,
                        skills=["shot"],
                        stats={"speed": 10},
                    )
                    for name, at in RING_ENEMIES.items()
                ],
                board=BOARD5,
                direction=list(direction),
            ),
            **content,
        )
    )
    fight.start()
    return fight


def use(fight, skill_id, aim=None, unit="ramza"):
    fight.execute(SkillCommand(unit=unit, skill=skill_id, aim=aim))


def turns_of(fight, mark=0):
    return [
        (e.subject, e.data["before"], e.data["after"], e.data["reason"])
        for e in fight.state.log[mark:]
        if e.kind == EventKind.UNIT_TURNED
    ]


@pytest.mark.parametrize(
    ("facing", "aim", "turned"),
    [
        (Facing.RIGHT, (2, 0), Facing.UP),
        (Facing.RIGHT, (2, 4), Facing.DOWN),
        (Facing.RIGHT, (0, 2), Facing.LEFT),
        (Facing.UP, (4, 2), Facing.RIGHT),
        (Facing.RIGHT, (4, 2), None),
        # on the diagonal the unit keeps a facing that is one of its two directions
        (Facing.RIGHT, (3, 3), None),
        (Facing.DOWN, (3, 3), None),
        (Facing.UP, (3, 3), Facing.RIGHT),
        (Facing.LEFT, (3, 3), Facing.RIGHT),
    ],
)
def test_the_unit_turns_toward_the_aim_only_if_the_facing_changes(facing, aim, turned):
    fight = ring(facing=facing)
    mark = len(fight.state.log)
    use(fight, "shot", aim)
    expected = [] if turned is None else [("ramza", facing, turned, "skill")]
    assert turns_of(fight, mark) == expected
    assert fight.state.units["ramza"].facing == (turned or facing)


def test_a_skill_on_the_whole_board_does_not_turn_the_unit():
    fight = ring(facing=Facing.LEFT)
    mark = len(fight.state.log)
    use(fight, "cheer", (2, 2))
    assert turns_of(fight, mark) == []
    assert fight.state.units["ramza"].facing == Facing.LEFT


def test_a_unit_without_a_grid_is_never_turned():
    fight = frogs()
    fight.execute(SkillCommand(unit="frisk", skill="compliment", target="froggit"))
    assert turns_of(fight) == []
    assert fight.state.units["frisk"].facing is None


def test_the_unit_turns_then_pays_then_announces_then_acts():
    fight = ring()
    mark = len(fight.state.log)
    use(fight, "shot", (2, 0))
    assert seen(fight, mark) == [
        ("unit_turned", "ramza"),
        ("resource_changed", "ramza"),
        ("skill_used", None),
        ("resource_changed", "north"),
    ]


def facts_of(fight, kind, mark=0):
    return [e for e in fight.state.log[mark:] if e.kind == kind]


def test_the_costs_are_paid_in_the_order_of_the_skill():
    fight = ring()
    use(fight, "twin", (2, 0))
    paid = facts_of(fight, EventKind.RESOURCE_CHANGED)
    assert [(e.subject, e.cause, dict(e.data)) for e in paid[:2]] == [
        ("ramza", None, {"resource": "mp", "before": 5, "after": 2, "reason": "cost"}),
        ("ramza", None, {"resource": "ap", "before": 2, "after": 1, "reason": "cost"}),
    ]
    other = ring()
    use(other, "twin_rev", (2, 0))
    assert [
        e.data["resource"] for e in facts_of(other, EventKind.RESOURCE_CHANGED)[:2]
    ] == ["ap", "mp"]


def test_costs_of_the_same_resource_are_paid_one_after_the_other():
    fight = ring()
    resources_of(fight, mp=6)
    use(fight, "double", (2, 0))
    paid = facts_of(fight, EventKind.RESOURCE_CHANGED)
    assert [(e.data["before"], e.data["after"]) for e in paid[:2]] == [(6, 3), (3, 0)]


def test_the_skill_announces_what_it_was_aimed_at_and_whom_it_reaches():
    fight = ring()
    use(fight, "sweep", (4, 2))
    (used,) = facts_of(fight, EventKind.SKILL_USED)
    assert (used.cause, used.subject) == ("ramza", None)
    assert dict(used.data) == {
        "skill": "sweep",
        "aim": (4, 2),
        "target": None,
        "recipients": ["east", "diag", "ramza"],
        "from_reaction": False,
        "from_charge": False,
    }


def test_without_a_grid_the_announcement_names_the_target_and_not_the_aim():
    fight = frogs()
    fight.execute(SkillCommand(unit="frisk", skill="compliment", target="froggit"))
    fight.execute(SkillCommand(unit="frisk", skill="ping"))
    first, second = facts_of(fight, EventKind.SKILL_USED)
    assert (first.data["aim"], first.data["target"], first.data["recipients"]) == (
        None,
        "froggit",
        ["froggit"],
    )
    assert (second.data["aim"], second.data["target"], second.data["recipients"]) == (
        None,
        None,
        ["frisk"],
    )


def test_the_effects_come_entry_by_entry_and_recipient_by_recipient():
    fight = ring()
    mark = len(fight.state.log)
    use(fight, "sweep", (4, 2))
    after = fight.state.log[mark:]
    used = next(i for i, e in enumerate(after) if e.kind == EventKind.SKILL_USED)
    effects = [
        (e.kind.value, e.subject, e.data.get("after"))
        for e in after[used + 1 :]
        if e.kind not in LOG_ONLY
    ]
    assert effects == [
        ("resource_changed", "east", 1),
        ("resource_changed", "diag", 1),
        ("dialogue", None, None),
        ("resource_changed", "east", 3),
        ("resource_changed", "diag", 3),
    ]


def test_the_recipients_are_fixed_when_the_skill_is_announced():
    knock = reaction(
        {"event": "skill_used", "skill": "sweep"},
        to("east", {"type": "lose_hp", "amount": 500}),
    )
    fight = ring(direction=[knock])
    use(fight, "sweep", (4, 2))
    (used,) = facts_of(fight, EventKind.SKILL_USED)
    assert used.data["recipients"] == ["east", "diag", "ramza"]
    assert fight.state.units["east"].unit_state == UnitStatus.KO
    skipped = [
        (e.data["recipient"], e.data["why"])
        for e in facts_of(fight, EventKind.EFFECT_SKIPPED)
    ]
    assert skipped == [("east", "not_fighting"), ("east", "not_fighting")]
    assert fight.state.units["east"].resources["mood"].value == 0
    assert fight.state.units["diag"].resources["mood"].value == 3


def test_a_reaction_to_the_announcement_sees_the_costs_already_paid():
    paid = to(
        None,
        say("paid"),
        **{
            "if": {
                "compare": {"quantity": "resource", "resource": "ap", "of": "ramza"},
                "op": "=",
                "value": 0,
            }
        },
    )
    fight = ring(direction=[reaction({"event": "skill_used"}, paid)])
    use(fight, "heavy", (2, 0))
    assert [
        e.data["lines"][0]["text"] for e in facts_of(fight, EventKind.DIALOGUE)
    ] == ["paid"]


def announce(fight, skill_id, aim, from_reaction=False, from_charge=False):
    return AnnounceSkill("ramza", skill_id, aim, from_reaction, from_charge).apply(
        fight.state
    )


def test_every_effect_is_a_do_for_the_user_with_the_skill_and_the_recipient():
    fight = ring()
    applied = announce(fight, "sweep", (4, 2))
    definition = fight.state.catalog.skills["sweep"]
    expected = []
    for entry, recipients in zip(
        definition.effects, (["east", "diag"], ["ramza"], ["east", "diag"])
    ):
        for recipient in recipients:
            call = Call(me="ramza", source="ramza", recipient=recipient, skill="sweep")
            expected.append(Do(entry.effect, call, entry.if_, entry.chance))
    assert list(applied.children) == expected
    assert all(not child.call.from_reaction for child in applied.children)


def test_the_announcement_takes_the_user_where_it_really_stands():
    fight = arena()
    (event,) = announce(fight, "nova", (3, 2)).events
    assert event.data["recipients"] == ["goblin", "ramza", "lyn"]


def test_a_use_from_a_reaction_marks_the_announcement_and_every_call():
    fight = ring()
    applied = announce(fight, "sweep", (4, 2), from_reaction=True, from_charge=True)
    assert (
        applied.events[0].data["from_reaction"]
        and applied.events[0].data["from_charge"]
    )
    assert [child.call.from_reaction for child in applied.children] == [True] * 5
    fight = ring()
    applied = announce(fight, "sweep", (4, 2), from_reaction=False, from_charge=True)
    assert (
        applied.events[0].data["from_charge"]
        and not applied.events[0].data["from_reaction"]
    )
    assert [child.call.from_reaction for child in applied.children] == [False] * 5


def test_the_chance_and_the_condition_of_an_entry_go_to_its_effects():
    fight = ring()
    applied = announce(fight, "gamble", (4, 2))
    (child,) = applied.children
    entry = fight.state.catalog.skills["gamble"].effects[0]
    assert (child.condition, child.chance) == (entry.if_, 40)
    assert child.condition is not None


def test_an_effect_on_cells_is_done_for_each_cell_of_the_area():
    fight = ring()
    applied = announce(fight, "scatter", (4, 2))
    assert [child.call.recipient for child in applied.children] == [
        (4, 2),
        (4, 1),
        (3, 2),
        (4, 3),
    ]
    assert applied.events[0].data["recipients"] == []


def test_using_a_skill_not_as_a_command_pays_nothing_and_spends_no_action():
    fight = ring()
    mark = len(fight.state.log)
    fight.drain([UseSkill("ramza", "heavy", (2, 0), command=False, from_reaction=True)])
    state = fight.state
    assert state.units["ramza"].resources["ap"].value == 2
    assert state.turn.acted is False
    assert turns_of(fight, mark) == [("ramza", Facing.RIGHT, Facing.UP, "skill")]
    assert seen(fight, mark) == [
        ("unit_turned", "ramza"),
        ("skill_used", None),
        ("resource_changed", "north"),
    ]
    (used,) = facts_of(fight, EventKind.SKILL_USED)
    assert used.data["from_reaction"] is True and used.data["from_charge"] is False


def test_another_unit_that_uses_a_skill_does_not_use_the_action_of_the_unit_in_turn():
    fight = ring()
    fight.drain([UseSkill("north", "shot", (2, 2), command=False)])
    assert fight.state.turn.acted is False
    assert fight.state.units["north"].resources["ap"].value == 2
    assert fight.state.units["ramza"].resources["mood"].value == 1


def knocked_out_by(trigger, **fields):
    """A direction reaction that takes ramza to 0 HP when `trigger` happens."""
    return reaction(trigger, to("ramza", {"type": "lose_hp", "amount": 999}), **fields)


def turned_ramza():
    return {"event": "unit_turned", "subject": {"unit": "ramza"}}


def paid_by_ramza():
    return {"event": "resource_changed", "subject": {"unit": "ramza"}, "reason": "cost"}


def test_a_user_knocked_out_by_the_reaction_to_its_turn_announces_nothing():
    fight = ring(direction=[knocked_out_by(turned_ramza())])
    mark = len(fight.state.log)
    fight.drain([UseSkill("ramza", "shot", (2, 0), command=True)])
    assert seen(fight, mark) == [
        ("unit_turned", "ramza"),
        ("resource_changed", "ramza"),
        ("hp_lost", "ramza"),
        ("knocked_out", "ramza"),
    ]
    state = fight.state
    assert state.units["ramza"].unit_state == UnitStatus.KO
    assert state.units["ramza"].resources["ap"].value == 1
    assert state.turn.acted is True
    assert state.units["north"].resources["mood"].value == 0


def test_a_user_knocked_out_by_the_reaction_to_its_cost_announces_nothing():
    fight = ring(direction=[knocked_out_by(paid_by_ramza())])
    mark = len(fight.state.log)
    fight.drain([UseSkill("ramza", "heavy", (2, 0), command=True)])
    assert seen(fight, mark) == [
        ("unit_turned", "ramza"),
        ("resource_changed", "ramza"),
        ("hp_lost", "ramza"),
        ("knocked_out", "ramza"),
    ]
    assert fight.state.units["ramza"].resources["ap"].value == 0
    assert fight.state.turn.acted is True
    assert fight.state.units["north"].resources["mood"].value == 0


def test_a_free_skill_whose_user_is_knocked_out_leaves_the_action_alone():
    fight = ring(direction=[knocked_out_by(paid_by_ramza())])
    mark = len(fight.state.log)
    fight.drain([UseSkill("ramza", "focus", (2, 2), command=True)])
    assert seen(fight, mark) == [
        ("resource_changed", "ramza"),
        ("hp_lost", "ramza"),
        ("knocked_out", "ramza"),
    ]
    assert fight.state.units["ramza"].resources["mp"].value == 4
    assert fight.state.turn.acted is False


def test_a_user_that_is_hurt_but_still_fights_announces_as_usual():
    hurt = reaction(turned_ramza(), to("ramza", {"type": "lose_hp", "amount": 10}))
    fight = ring(direction=[hurt])
    fight.drain([UseSkill("ramza", "shot", (2, 0), command=True)])
    assert fight.state.units["ramza"].hp == 90
    (used,) = facts_of(fight, EventKind.SKILL_USED)
    assert used.data["recipients"] == ["north"]
    assert fight.state.units["north"].resources["mood"].value == 1


def test_a_user_knocked_out_after_the_announcement_still_has_its_effects_happen():
    knock = knocked_out_by({"event": "skill_used", "skill": "shot"})
    fight = ring(direction=[knock])
    fight.drain([UseSkill("ramza", "shot", (2, 0), command=True)])
    assert fight.state.units["ramza"].unit_state == UnitStatus.KO
    (used,) = facts_of(fight, EventKind.SKILL_USED)
    assert used.data["recipients"] == ["north"]
    assert fight.state.units["north"].resources["mood"].value == 1


@pytest.mark.parametrize("change", ["no hit points", "KO", "exited"])
def test_the_announcement_of_a_user_that_does_not_fight_is_empty(change):
    fight = ring()
    ramza = fight.state.units["ramza"]
    match change:
        case "no hit points":
            ramza.hp = 0
        case "KO":
            ramza.unit_state = UnitStatus.KO
        case "exited":
            ramza.unit_state, ramza.position = UnitStatus.EXITED, None
    assert announce(fight, "sweep", (4, 2)) == Applied()


def test_the_action_is_spent_by_a_skill_that_is_not_free_and_not_by_a_free_one():
    fight = ring()
    use(fight, "focus", (2, 2))
    assert fight.state.turn.acted is False
    use(fight, "focus", (2, 2))
    assert fight.state.turn.acted is False
    use(fight, "shot", (2, 0))
    assert fight.state.turn.acted is True
    use(fight, "focus", (2, 2))
    assert fight.state.turn.acted is True


def test_moving_does_not_use_the_action_and_acting_does_not_use_the_move():
    fight = ring()
    fight.execute(MoveCommand(unit="ramza", path=[(1, 2)]))
    assert (fight.state.turn.moved, fight.state.turn.acted) == (True, False)
    assert (
        validate(fight.state, SkillCommand(unit="ramza", skill="shot", aim=(0, 2)))
        is None
    )
    use(fight, "shot", (0, 2))
    assert (fight.state.turn.moved, fight.state.turn.acted) == (True, True)
    other = ring()
    use(other, "shot", (2, 0))
    assert any(isinstance(c, MoveCommand) for c in legal_commands(other.state))
    other.execute(MoveCommand(unit="ramza", path=[(1, 2)]))
    assert other.state.units["ramza"].position == (1, 2)
    assert (other.state.turn.moved, other.state.turn.acted) == (True, True)


def test_a_skill_command_counts_in_the_turn_and_an_illegal_one_does_not_change_anything():
    fight = ring()
    use(fight, "focus", (2, 2))
    use(fight, "shot", (2, 0))
    assert fight.state.turn.commands == 2
    before = (
        len(fight.state.log),
        fight.state.units["ramza"].resources["ap"].value,
        fight.state.turn.acted,
    )
    with pytest.raises(IllegalCommand, match="has already acted"):
        use(fight, "shot", (2, 0))
    assert before == (
        len(fight.state.log),
        fight.state.units["ramza"].resources["ap"].value,
        fight.state.turn.acted,
    )
    assert fight.state.turn.commands == 2


def test_the_cap_refuses_a_skill_command_before_it_pays():
    refund = {
        "id": "refund",
        "name": "Refund",
        "reactions": [
            reaction(
                {"event": "skill_used", "role": "cause", "skill": "ping"},
                to("bearer", {"type": "gain_resource", "resource": "ap", "amount": 1}),
            )
        ],
    }
    fight = froggit(passives=[refund], frisk_passives=["refund"])
    for _ in range(100):
        fight.execute(DO_PING)
    announced = [e for e in fight.state.log if e.kind == EventKind.SKILL_USED]
    assert len(announced) == 100 and fight.state.outcome is None
    fight.execute(DO_PING)
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "command_cap", turns=1)
    assert [e for e in fight.state.log if e.kind == EventKind.SKILL_USED] == announced
    assert fight.state.units["frisk"].resources["ap"].value == 2
