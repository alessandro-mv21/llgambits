"""A battle without a grid, from the first command to the outcome.

A scenario without a `board` is played as a classic turn-based game. Nobody has
a cell or a facing, so there are no moves and the end of a turn has no facing:
the only way to end a turn is `EndTurnCommand(unit)`. A skill is aimed at a unit
(`target`), or at no one if its area is `all`; distance, `vertical_range` and
heights do not count. Hits always come from the front, recipients come in the
order of the scenario, and reinforcements enter without a cell. Skills with a
`ball` or `cross` area, effects on cells and conditions on cells are refused
when the content is loaded.

Example: Mira (speed 120) has `strike` (power 100, attack 40) and faces Zed
(listed first in the scenario) and Abe. With `strike` alone her legal commands
are `strike` on Zed, `strike` on Abe, then the single end of turn: the order of
the scenario, not alphabetical and not by distance. `strike` on Abe takes 40
hit points from Abe and none from Zed.
"""

import pytest

from src.engine.commands import (
    IllegalCommand,
    aims_for,
    legal_commands,
    recipients_for,
    skill_problem,
)
from src.engine.content.errors import ContentErrors
from src.engine.defs.base import Direction, Facing, Result, UnitStatus
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.events import EventKind, fingerprint
from src.engine.state import Outcome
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
    say,
    scenario,
    seen,
    skill,
    to,
    unit,
)

MOOD = {"id": "mood", "name": "Mood", "max": 3, "start": 0, "per_turn": 0}
SKILLS = [
    skill("attack", enemies({"type": "damage", "power": 100})),
    skill(
        "compliment",
        enemies({"type": "gain_resource", "resource": "mood", "amount": 1}),
    ),
    skill("spare", enemies({"type": "exit", "reason": "spared"})),
]


def froggit():
    fight = make_battle(
        make_catalog(
            resources=[MOOD],
            skills=SKILLS,
            scenario=scenario(
                unit("frisk", at=None, skills=["attack", "compliment", "spare"]),
                unit("froggit", team="opponent", at=None, resources={"mood": {}}),
                reserve=[unit("whimsun", team="opponent", at=None)],
                gridless=True,
                objectives=[
                    {
                        "id": "win",
                        "result": "victory",
                        "text": "Win",
                        "condition": {
                            "compare": {"quantity": "count", "team": "opponent"},
                            "op": "=",
                            "value": 0,
                        },
                    }
                ],
                direction=[
                    reaction(
                        {"event": "turn_started", "subject": {"unit": "froggit"}},
                        to(None, {"type": "enter", "unit": "whimsun"}),
                        limit="once_per_battle",
                    )
                ],
            ),
        )
    )
    fight.start()
    return fight


def test_a_battle_without_a_grid():
    fight = froggit()
    assert legal_commands(fight.state) == [
        SkillCommand(unit="frisk", skill=s, target="froggit")
        for s in ("attack", "compliment", "spare")
    ] + [EndTurnCommand(unit="frisk")]
    with pytest.raises(IllegalCommand, match="there is no grid to move on"):
        fight.execute(MoveCommand(unit="frisk", path=[(0, 0)]))
    with pytest.raises(IllegalCommand, match="there is no grid to face"):
        fight.execute(EndTurnCommand(unit="frisk", facing=Facing.UP))
    fight.state.dice = ScriptedDice([90, 90], [100])
    fight.execute(SkillCommand(unit="frisk", skill="attack", target="froggit"))
    [damage] = [e for e in fight.state.log if e.kind == EventKind.DAMAGE]
    assert damage.hit.direction is Direction.FRONT
    fight.execute(EndTurnCommand(unit="frisk"))
    [entered] = [e for e in fight.state.log if e.kind == EventKind.UNIT_ENTERED]
    whimsun = fight.state.units["whimsun"]
    assert (entered.data["cell"], whimsun.position, whimsun.facing) == (
        None,
        None,
        None,
    )
    assert "whimsun" in fight.state.timeline.readiness


# --- Helpers. ---

HIT = {"type": "damage", "power": 100}
BLOW = skill("blow", enemies(HIT))


def gl(id, team="player", **fields):
    """A unit of a battle without a grid."""
    return unit(id, team, at=None, **fields)


def started(*units, reserve=(), seed=1, scene=None, **content):
    """A battle without a grid, started, on the units given in the order of the scenario."""
    fields = {"reserve": list(reserve)} | (scene or {})
    fight = make_battle(
        make_catalog(scenario=scenario(*units, gridless=True, **fields), **content),
        seed,
    )
    fight.start()
    return fight


def steady(fight, hits=40):
    """Dice that never dodge, never crit and always roll 100%."""
    fight.state.dice = ScriptedDice([90] * 2 * hits, [100] * hits)


def end(fight):
    """The unit in turn ends its turn."""
    fight.execute(EndTurnCommand(unit=fight.state.turn.unit))


def last_blow(state):
    """The last skill that is legal for the unit in turn, else the end of its turn."""
    commands = legal_commands(state)
    skills = [c for c in commands if isinstance(c, SkillCommand)]
    return (skills or commands)[-1]


def play(fight, choose, commands=60):
    """Gives the commands `choose` picks until the battle is over; at most `commands`."""
    for _ in range(commands):
        if fight.state.outcome is not None:
            return
        fight.execute(choose(fight.state))
    raise AssertionError("the battle is still going on")


def started_turns(fight):
    """The units that began a turn, in order."""
    return [e.subject for e in events_of(fight, EventKind.TURN_STARTED)]


# --- A whole battle, to each of its ends. ---


def test_the_opponents_are_out_and_the_battle_is_won():
    fight = started(
        gl("mira", stats={"speed": 120, "attack": 60}, skills=["blow"]),
        gl("zed", "opponent", stats={"speed": 90, "max_hp": 50}),
        gl("abe", "opponent", stats={"speed": 80, "max_hp": 70}),
        skills=[BLOW],
    )
    steady(fight)
    play(
        fight,
        lambda state: (
            last_blow(state) if state.turn.unit == "mira" else legal_commands(state)[-1]
        ),
    )
    assert fight.state.outcome == Outcome(
        Result.VICTORY, "objective", 6, ("opponents_out",)
    )
    assert started_turns(fight) == ["mira", "zed", "abe", "mira", "zed", "mira"]
    assert [(e.subject, e.data["hp"]) for e in events_of(fight, EventKind.DAMAGE)] == [
        ("abe", 10),
        ("abe", 0),
        ("zed", 0),
    ]
    assert fight.state.log[-1].data["result"] == "victory"


def test_the_players_are_out_and_the_battle_is_lost():
    fight = started(
        gl("mira", stats={"speed": 80, "max_hp": 40}),
        gl("zed", "opponent", stats={"speed": 150, "attack": 30}, skills=["blow"]),
        gl("abe", "opponent", stats={"speed": 100, "attack": 25}, skills=["blow"]),
        skills=[BLOW],
    )
    steady(fight)
    play(fight, last_blow)
    assert fight.state.outcome == Outcome(
        Result.DEFEAT, "objective", 2, ("players_out",)
    )
    assert started_turns(fight) == ["zed", "abe"]
    assert [(e.subject, e.data["hp"]) for e in events_of(fight, EventKind.DAMAGE)] == [
        ("mira", 10),
        ("mira", 0),
    ]


def test_the_turn_limit_draws_the_battle_before_the_turn_that_would_pass_it():
    fight = started(
        gl("mira", stats={"speed": 100}),
        gl("zed", "opponent", stats={"speed": 70}),
        scene={"turn_limit": 3},
    )
    play(fight, last_blow)
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", 3)
    assert started_turns(fight) == ["mira", "zed", "mira"]


def test_nobody_who_can_act_draws_the_battle_in_the_middle_of_it():
    flee = skill(
        "flee",
        {"to": "user", "effect": {"type": "exit", "reason": "fled"}},
        area={"shape": "all"},
    )
    fight = started(
        gl("mira", skills=["flee"]),
        gl("zed", "opponent", stats={"speed": 0}),
        skills=[flee],
        scene={
            "objectives": [
                {
                    "id": "rout",
                    "result": "victory",
                    "text": "Rout them",
                    "condition": {"unit_state": "ko", "of": "zed"},
                }
            ]
        },
    )
    assert legal_commands(fight.state) == [
        SkillCommand(unit="mira", skill="flee"),
        EndTurnCommand(unit="mira"),
    ]
    fight.execute(SkillCommand(unit="mira", skill="flee"))
    assert fight.state.outcome == Outcome(Result.DRAW, "no_one_can_act", 1)
    assert legal_commands(fight.state) == []
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.execute(EndTurnCommand(unit="zed"))


def test_a_battle_where_nobody_has_speed_is_a_draw_before_the_first_turn():
    fight = started(
        gl("mira", stats={"speed": 0}), gl("zed", "opponent", stats={"speed": 0})
    )
    assert fight.state.outcome == Outcome(Result.DRAW, "no_one_can_act", 0)
    assert fight.state.turn is None and started_turns(fight) == []


# --- Skills aimed at units, and the areas. ---

HEAL = {"type": "heal", "amount": 30}
STRIKE = skill(
    "strike",
    enemies(HIT),
    max_distance=0,
    vertical_range=0,
    area={"shape": "point", "vertical": 0},
)
MEND = skill("mend", {"to": "units", "sides": ["ally", "self"], "effect": HEAL})
SWEEP = skill("sweep", enemies({"type": "damage", "power": 50}), area={"shape": "all"})
RALLY = skill(
    "rally",
    {
        "to": "units",
        "sides": ["ally", "self"],
        "effect": {"type": "heal", "amount": 10},
    },
    area={"shape": "all"},
)
ARENA_SKILLS = [STRIKE, MEND, SWEEP, RALLY]


def arena(**content):
    """Mira (40 attack, the fastest) and the hurt Ivy against Zed and Abe, in this order."""
    fight = started(
        gl("ivy", hp=50),
        gl(
            "mira",
            stats={"speed": 120, "attack": 40},
            skills=["strike", "mend", "sweep", "rally"],
        ),
        gl("zed", "opponent", stats={"max_hp": 90}),
        gl("abe", "opponent", stats={"max_hp": 80}),
        **{"skills": ARENA_SKILLS} | content,
    )
    steady(fight)
    return fight


def hp(fight):
    return {unit_id: u.hp for unit_id, u in fight.state.units.items()}


def test_a_point_skill_is_aimed_at_a_unit_and_reaches_that_unit_alone():
    fight = arena()
    assert legal_commands(fight.state) == [
        SkillCommand(unit="mira", skill="strike", target="zed"),
        SkillCommand(unit="mira", skill="strike", target="abe"),
        SkillCommand(unit="mira", skill="mend", target="ivy"),
        SkillCommand(unit="mira", skill="mend", target="mira"),
        SkillCommand(unit="mira", skill="sweep"),
        SkillCommand(unit="mira", skill="rally"),
        EndTurnCommand(unit="mira"),
    ]
    fight.execute(SkillCommand(unit="mira", skill="strike", target="abe"))
    assert hp(fight) == {"ivy": 50, "mira": 100, "zed": 90, "abe": 40}
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert (used.cause, used.data["aim"], used.data["target"]) == ("mira", None, "abe")
    assert used.data["recipients"] == ["abe"]
    assert [e.subject for e in events_of(fight, EventKind.DAMAGE)] == ["abe"]


def test_a_point_skill_that_helps_is_aimed_at_an_ally_or_at_its_user():
    fight = arena()
    fight.execute(SkillCommand(unit="mira", skill="mend", target="ivy"))
    assert hp(fight) == {"ivy": 80, "mira": 100, "zed": 90, "abe": 80}
    [healed] = events_of(fight, EventKind.HEAL)
    assert (healed.subject, healed.data["amount"], healed.data["hp"]) == ("ivy", 30, 80)


def test_an_all_skill_is_not_aimed_and_reaches_everyone_in_the_order_of_the_scenario():
    fight = arena()
    fight.execute(SkillCommand(unit="mira", skill="sweep"))
    assert hp(fight) == {"ivy": 50, "mira": 100, "zed": 70, "abe": 60}
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert (used.data["aim"], used.data["target"]) == (None, None)
    assert used.data["recipients"] == ["zed", "abe"]
    assert [e.subject for e in events_of(fight, EventKind.DAMAGE)] == ["zed", "abe"]


def test_an_all_skill_on_allies_keeps_the_order_of_the_scenario_with_the_user_in_it():
    fight = arena()
    fight.execute(SkillCommand(unit="mira", skill="rally"))
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert used.data["recipients"] == ["ivy", "mira"]
    assert [(e.subject, e.data["hp"]) for e in events_of(fight, EventKind.HEAL)] == [
        ("ivy", 60)
    ]
    assert hp(fight) == {"ivy": 60, "mira": 100, "zed": 90, "abe": 80}


def test_a_skill_is_not_limited_by_distance_or_height_without_a_grid():
    close = skill("close", enemies(HIT), max_distance=0, vertical_range=0)
    fight = started(
        gl("mira", skills=["close"]),
        gl("zed", "opponent"),
        gl("abe", "opponent"),
        skills=[close],
    )
    assert [c.target for c in legal_commands(fight.state)[:-1]] == ["zed", "abe"]
    assert aims_for(fight.state, "mira", "close") == ["zed", "abe"]
    assert aims_for(fight.state, "mira", "close", at=(3, 3)) == ["zed", "abe"]
    assert skill_problem(fight.state, "mira", "close") is None


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        (SkillCommand(unit="mira", skill="strike"), "this skill needs an aim"),
        (
            SkillCommand(unit="mira", skill="strike", aim=(1, 1)),
            "aim at a unit, not a cell",
        ),
        (
            SkillCommand(unit="mira", skill="strike", target="ghost"),
            '"ghost" cannot be targeted',
        ),
        (
            SkillCommand(unit="mira", skill="strike", target="ivy"),
            '"ivy" reaches no one',
        ),
        (
            SkillCommand(unit="mira", skill="sweep", target="zed"),
            "this skill aims at its user",
        ),
        (
            SkillCommand(unit="mira", skill="sweep", aim=(0, 0)),
            "aim at a unit, not a cell",
        ),
    ],
)
def test_illegal_aims_say_why_and_change_nothing(command, reason):
    fight = arena()
    before = (len(fight.state.log), hp(fight), fight.state.turn)
    with pytest.raises(IllegalCommand) as error:
        fight.execute(command)
    assert error.value.reason == reason
    assert (len(fight.state.log), hp(fight), fight.state.turn) == before


def test_a_unit_that_is_knocked_out_or_has_left_cannot_be_aimed_at():
    fight = arena()
    knock_out(fight, "zed")
    assert aims_for(fight.state, "mira", "strike") == ["abe"]
    with pytest.raises(IllegalCommand, match='"zed" cannot be targeted'):
        fight.execute(SkillCommand(unit="mira", skill="strike", target="zed"))
    do(fight, {"type": "exit", "reason": "fled"}, recipient="abe", me="mira")
    assert aims_for(fight.state, "mira", "strike") == []
    assert skill_problem(fight.state, "mira", "strike") == "no valid aim"
    assert skill_problem(fight.state, "mira", "sweep") == "no valid aim"
    for gone in ("zed", "abe"):
        assert aims_for(fight.state, gone, "strike") == []
        assert aims_for(fight.state, gone, "sweep") == []
        assert recipients_for(fight.state, gone, "sweep", None) == []
        assert (
            skill_problem(fight.state, gone, "strike")
            == f'"{gone}" is not on the field'
        )
    with pytest.raises(IllegalCommand, match="this skill reaches no one"):
        fight.execute(SkillCommand(unit="mira", skill="sweep"))
    with pytest.raises(IllegalCommand, match='"abe" cannot be targeted'):
        fight.execute(SkillCommand(unit="mira", skill="strike", target="abe"))


def test_the_questions_about_aims_and_recipients_answer_with_units():
    state = arena().state
    assert aims_for(state, "mira", "strike") == ["zed", "abe"]
    assert aims_for(state, "mira", "mend") == ["ivy", "mira"]
    assert aims_for(state, "mira", "sweep") == [None]
    assert aims_for(state, "ivy", "rally") == [None]
    assert recipients_for(state, "mira", "strike", "abe") == ["abe"]
    assert recipients_for(state, "mira", "mend", "mira") == ["mira"]
    assert recipients_for(state, "mira", "sweep", None) == ["zed", "abe"]
    assert recipients_for(state, "ivy", "sweep", None) == ["zed", "abe"]
    assert recipients_for(state, "mira", "rally", None) == ["ivy", "mira"]
    assert recipients_for(state, "mira", "strike", "ivy") == []
    assert recipients_for(state, "mira", "strike", "ghost") == []
    assert recipients_for(state, "mira", "strike", None) == []
    assert recipients_for(state, "mira", "sweep", "zed") == []
    assert recipients_for(state, "mira", "strike", (1, 1)) == []
    assert skill_problem(state, "mira", "strike") is None
    assert skill_problem(state, "mira", "sweep") is None


# --- Hits. ---


def bonus(id, direction, value):
    """A passive that adds `value` to the attack of hits that come from `direction`."""
    return {
        "id": id,
        "name": id,
        "modifiers": [
            {
                "stat": "attack",
                "op": "add",
                "value": value,
                "if": {"hit": {"from": [direction]}},
            }
        ],
    }


def test_every_hit_comes_from_the_front_so_only_the_front_modifier_counts():
    fight = started(
        gl(
            "mira",
            stats={"attack": 40},
            skills=["blow"],
            passives=["head_on", "flank", "backstab"],
        ),
        gl("zed", "opponent"),
        skills=[BLOW],
        passives=[
            bonus("head_on", "front", 5),
            bonus("flank", "side", 20),
            bonus("backstab", "back", 10),
        ],
    )
    steady(fight)
    fight.execute(SkillCommand(unit="mira", skill="blow", target="zed"))
    [damage] = events_of(fight, EventKind.DAMAGE)
    assert damage.data["amount"] == 45
    hits = [e.hit for e in fight.state.log if e.hit is not None]
    assert len(hits) == 3  # incoming, damage, concluded
    assert {h.direction for h in hits} == {Direction.FRONT}


def elevation(id, op, value):
    """A passive that adds `value` to the attack if my cell is `op` than the other's."""
    return {
        "id": id,
        "name": id,
        "modifiers": [
            {
                "stat": "attack",
                "op": "add",
                "value": value,
                "if": {"compare": {"quantity": "elevation_diff"}, "op": op, "value": 0},
            }
        ],
    }


def test_without_a_grid_nobody_is_higher_than_anybody():
    fight = started(
        gl(
            "mira",
            stats={"attack": 40},
            skills=["blow"],
            passives=["level", "above", "below"],
        ),
        gl("zed", "opponent"),
        skills=[BLOW],
        passives=[
            elevation("level", "=", 8),
            elevation("above", ">", 100),
            elevation("below", "<", 200),
        ],
    )
    steady(fight)
    fight.execute(SkillCommand(unit="mira", skill="blow", target="zed"))
    assert events_of(fight, EventKind.DAMAGE)[0].data["amount"] == 48


# --- Statuses, resources and time. ---

POISON = {
    "id": "poison",
    "name": "Poison",
    "reactions": [
        reaction(
            {"event": "turn_closing", "role": "subject"},
            to("bearer", {"type": "lose_hp", "amount": 7}),
        )
    ],
}
AP = {"id": "ap", "name": "AP", "max": 3, "start": 2, "per_turn": 1}
VENOM = skill(
    "venom", enemies({"type": "apply_status", "status": "poison", "turns": 3})
)
HEX = skill(
    "hex",
    enemies({"type": "delay_turn", "percent": 50}),
    costs=[{"resource": "ap", "amount": 2}],
)
HASTE = skill(
    "haste",
    {"to": "user", "effect": {"type": "extra_turn"}},
    area={"shape": "all"},
    free=True,
    costs=[{"resource": "ap", "amount": 1}],
)


def timed(**content):
    """Mira (120), Zed (100) and Abe (70) in a race; Mira is the one in turn."""
    return started(
        gl(
            "mira",
            stats={"speed": 120},
            skills=["venom", "hex", "haste"],
            resources={"ap": {"start": 1}},
        ),
        gl("zed", "opponent", stats={"speed": 100}),
        gl("abe", "opponent", stats={"speed": 70}),
        skills=[VENOM, HEX, HASTE],
        resources=[AP],
        statuses=[POISON],
        **content,
    )


def until(fight, unit_id, turns=20):
    """Ends turns until `unit_id` is the one in turn."""
    for _ in range(turns):
        if fight.state.turn.unit == unit_id:
            return
        end(fight)
    raise AssertionError(f"{unit_id} never had the turn")


def test_a_status_with_a_reaction_hurts_its_bearer_at_the_end_of_each_of_its_turns():
    fight = timed()
    fight.execute(SkillCommand(unit="mira", skill="venom", target="abe"))
    [applied] = events_of(fight, EventKind.STATUS_APPLIED)
    assert (applied.cause, applied.subject, applied.data["turns"]) == ("mira", "abe", 3)
    until(fight, "abe")
    end(fight)
    assert fight.state.units["abe"].hp == 93
    until(fight, "abe")
    end(fight)
    assert {u: v.hp for u, v in fight.state.units.items()} == {
        "mira": 100,
        "zed": 100,
        "abe": 86,
    }
    assert [s.turns for s in fight.state.units["abe"].statuses] == [1]
    assert [e.data["cell"] for e in events_of(fight, EventKind.TURN_CLOSING)][
        -1
    ] is None
    until(fight, "abe")
    [removed] = events_of(fight, EventKind.STATUS_REMOVED)
    assert (removed.subject, removed.data["reason"]) == ("abe", "expired")
    end(fight)
    assert fight.state.units["abe"].hp == 86


def test_costs_are_paid_and_recovered_and_a_skill_that_cannot_be_paid_is_not_offered():
    fight = timed()
    assert skill_problem(fight.state, "mira", "hex") is None
    fight.execute(SkillCommand(unit="mira", skill="haste"))
    assert fight.state.units["mira"].resources["ap"].value == 1
    recovery, cost = events_of(fight, EventKind.RESOURCE_CHANGED)
    assert (recovery.data["before"], recovery.data["after"]) == (1, 2)
    assert (cost.data["before"], cost.data["after"], cost.data["reason"]) == (
        2,
        1,
        "cost",
    )
    assert skill_problem(fight.state, "mira", "hex") == 'cannot pay 2 ap: "mira" has 1'
    assert [(c.skill, c.target) for c in legal_commands(fight.state)[:-1]] == [
        ("venom", "zed"),
        ("venom", "abe"),
        ("haste", None),
    ]
    end(fight)
    assert fight.state.turn.unit == "mira" and fight.state.turn.extra
    assert fight.state.units["mira"].resources["ap"].value == 2


def test_the_turn_bar_is_previewed_and_followed_without_a_grid():
    fight = timed()
    assert turn_order(fight.state, 6) == ["zed", "abe", "mira", "zed", "mira", "abe"]
    assert fight.state.timeline.readiness == {"mira": 80, "zed": 900, "abe": 630}
    fight.execute(SkillCommand(unit="mira", skill="hex", target="abe"))
    assert fight.state.timeline.readiness == {"mira": 80, "zed": 900, "abe": 130}
    [delayed] = events_of(fight, EventKind.READINESS_CHANGED)
    assert (delayed.subject, delayed.data["before"], delayed.data["after"]) == (
        "abe",
        630,
        130,
    )
    preview = turn_order(fight.state, 6)
    assert preview == ["zed", "mira", "zed", "abe", "mira", "zed"]
    played = []
    for _ in range(6):
        end(fight)
        played.append(fight.state.turn.unit)
    assert played == preview


def test_an_extra_turn_comes_first_in_the_preview_and_keeps_the_readiness():
    fight = timed()
    fight.execute(SkillCommand(unit="mira", skill="haste"))
    assert turn_order(fight.state, 3) == ["mira", "zed", "abe"]
    end(fight)
    assert (fight.state.turn.unit, fight.state.turn.extra) == ("mira", True)
    assert fight.state.timeline.readiness["mira"] == 80
    assert turn_order(fight.state, 2) == ["zed", "abe"]


# --- Charges. ---

BOLT = skill("bolt", enemies(HIT), charge_speed=50)
QUAKE = skill(
    "quake",
    enemies({"type": "damage", "power": 50}),
    area={"shape": "all"},
    charge_speed=100,
)


def caster(**content):
    """Mira (40 attack) charges against Zed (100) and Abe (70), in this order."""
    fight = started(
        gl("mira", stats={"speed": 120, "attack": 40}, skills=["bolt", "quake"]),
        gl("zed", "opponent", stats={"speed": 100, "max_hp": 90}),
        gl("abe", "opponent", stats={"speed": 70, "max_hp": 80}),
        skills=[BOLT, QUAKE],
        **content,
    )
    steady(fight)
    return fight


def turns_until_used(fight, limit=12):
    """Ends turns until a skill is announced; the units that then have the turn."""
    turns = []
    for _ in range(limit):
        if events_of(fight, EventKind.SKILL_USED):
            return turns
        end(fight)
        turns.append(fight.state.turn.unit)
    raise AssertionError("no skill was announced")


def test_a_charge_remembers_the_unit_it_is_aimed_at_and_hits_it_when_it_resolves():
    fight = caster()
    fight.execute(SkillCommand(unit="mira", skill="bolt", target="abe"))
    [started_charge] = events_of(fight, EventKind.CHARGE_STARTED)
    assert started_charge.data == {
        "charge": 1,
        "skill": "bolt",
        "aim": None,
        "target": "abe",
        "wait": 20,
    }
    [entry] = fight.state.timeline.charges
    assert (entry.unit, entry.aim, entry.target, entry.speed) == (
        "mira",
        None,
        "abe",
        50,
    )
    assert not events_of(fight, EventKind.SKILL_USED)
    assert turn_order(fight.state, 6) == [
        "zed",
        "abe",
        "mira",
        "zed",
        "mira",
        "charge:1",
    ]
    assert turns_until_used(fight) == ["zed", "abe", "mira", "zed", "mira", "abe"]
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert (used.data["aim"], used.data["target"]) == (None, "abe")
    assert used.data["from_charge"] and used.data["recipients"] == ["abe"]
    assert hp(fight) == {"mira": 100, "zed": 90, "abe": 40}
    assert not fight.state.timeline.charges


def test_a_charge_aimed_at_a_unit_that_left_has_no_recipient():
    fight = caster()
    fight.execute(SkillCommand(unit="mira", skill="bolt", target="abe"))
    do(fight, {"type": "exit", "reason": "fled"}, recipient="abe", me="mira")
    turns_until_used(fight)
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert used.data["target"] == "abe" and used.data["recipients"] == []
    assert not events_of(fight, EventKind.DAMAGE)


def test_a_charged_all_skill_is_aimed_at_no_one_and_reaches_whoever_is_there_later():
    fight = caster()
    fight.execute(SkillCommand(unit="mira", skill="quake"))
    [started_charge] = events_of(fight, EventKind.CHARGE_STARTED)
    assert (started_charge.data["aim"], started_charge.data["target"]) == (None, None)
    assert started_charge.data["wait"] == 10
    knock_out(fight, "zed")
    turns_until_used(fight)
    [used] = events_of(fight, EventKind.SKILL_USED)
    assert used.data["recipients"] == ["abe"]
    assert hp(fight) == {"mira": 100, "zed": 0, "abe": 60}


def test_a_charge_is_canceled_when_its_caster_is_knocked_out():
    fight = caster()
    fight.execute(SkillCommand(unit="mira", skill="bolt", target="abe"))
    knock_out(fight, "mira")
    [canceled] = events_of(fight, EventKind.CHARGE_CANCELED)
    assert (canceled.cause, canceled.data["reason"]) == ("mira", "ko")
    assert not fight.state.timeline.charges


# --- Reactions and the direction of the battle. ---

NOVA = skill("nova", enemies({"type": "damage", "power": 50}), area={"shape": "all"})


def riposte(use):
    """A passive that answers a hit it receives by using `use` on who made it."""
    return {
        "id": "riposte",
        "name": "Riposte",
        "reactions": [
            reaction(
                {"event": "hit_concluded", "role": "subject"},
                to("other", {"type": "use_skill", "skill": use}),
                condition={"not": {"hit": {"tag": "reaction"}}},
            )
        ],
    }


def duelist(use):
    """Abe (the fastest) hits Mira, who answers with the skill `use`; Zed looks on."""
    fight = started(
        gl(
            "mira",
            stats={"speed": 50, "attack": 30},
            passives=["riposte"],
            skills=["blow"],
        ),
        gl("zed", "opponent", stats={"speed": 100}),
        gl("abe", "opponent", stats={"speed": 150, "attack": 20}, skills=["blow"]),
        skills=[BLOW, NOVA],
        passives=[riposte(use)],
    )
    steady(fight)
    assert fight.state.turn.unit == "abe"
    fight.execute(SkillCommand(unit="abe", skill="blow", target="mira"))
    return fight


def test_a_counterattack_is_aimed_at_the_unit_that_hit_not_at_the_first_unit():
    fight = duelist("blow")
    assert hp(fight) == {"mira": 80, "zed": 100, "abe": 70}
    used = events_of(fight, EventKind.SKILL_USED)
    assert [(e.cause, e.data["target"], e.data["from_reaction"]) for e in used] == [
        ("abe", "mira", False),
        ("mira", "abe", True),
    ]
    counter = [e.hit for e in events_of(fight, EventKind.DAMAGE)][-1]
    assert (counter.source, counter.target, counter.tags) == (
        "mira",
        "abe",
        ("reaction",),
    )
    assert counter.direction is Direction.FRONT


def test_a_counterattack_with_an_all_skill_is_aimed_at_no_one_and_reaches_everyone():
    fight = duelist("nova")
    assert hp(fight) == {"mira": 80, "zed": 85, "abe": 85}
    counter = events_of(fight, EventKind.SKILL_USED)[-1]
    assert (counter.data["aim"], counter.data["target"]) == (None, None)
    assert counter.data["recipients"] == ["zed", "abe"]


def test_a_counterattack_does_not_answer_a_hit_that_knocked_its_unit_out():
    fight = started(
        gl(
            "mira",
            stats={"speed": 50, "max_hp": 15},
            passives=["riposte"],
            skills=["blow"],
        ),
        gl("abe", "opponent", stats={"speed": 150, "attack": 20}, skills=["blow"]),
        skills=[BLOW],
        passives=[riposte("blow")],
    )
    steady(fight)
    fight.execute(SkillCommand(unit="abe", skill="blow", target="mira"))
    assert [e.cause for e in events_of(fight, EventKind.SKILL_USED)] == ["abe"]
    assert fight.state.units["abe"].hp == 100
    assert fight.state.outcome == Outcome(
        Result.DEFEAT, "objective", 1, ("players_out",)
    )


def when_turn_starts(unit_id, *entries, **fields):
    """A reaction of the direction to the start of the turn of `unit_id`."""
    return reaction(
        {"event": "turn_started", "subject": {"unit": unit_id}}, *entries, **fields
    )


def test_the_direction_gives_and_takes_skills_and_the_legal_commands_follow():
    fight = started(
        gl("mira", stats={"speed": 120}),
        gl("zed", "opponent", stats={"speed": 100}, skills=["blow"]),
        gl("abe", "opponent", stats={"speed": 110}),
        skills=[BLOW],
        scene={
            "direction": [
                when_turn_starts(
                    "abe",
                    to("mira", {"type": "give_skill", "skill": "blow"}),
                    to("zed", {"type": "take_skill", "skill": "blow"}),
                )
            ]
        },
    )
    assert legal_commands(fight.state) == [EndTurnCommand(unit="mira")]
    end(fight)
    assert fight.state.turn.unit == "abe"
    assert fight.state.units["mira"].skills == ["blow"]
    assert fight.state.units["zed"].skills == []
    until(fight, "zed")
    assert legal_commands(fight.state) == [EndTurnCommand(unit="zed")]
    until(fight, "mira")
    assert legal_commands(fight.state) == [
        SkillCommand(unit="mira", skill="blow", target="zed"),
        SkillCommand(unit="mira", skill="blow", target="abe"),
        EndTurnCommand(unit="mira"),
    ]
    assert aims_for(fight.state, "zed", "blow") == ["mira"]


def test_the_direction_turns_an_objective_on_and_the_battle_ends_with_it():
    fight = started(
        gl("mira", stats={"speed": 120}),
        gl("zed", "opponent", stats={"speed": 100}),
        scene={
            "objectives": [
                {
                    "id": "late",
                    "result": "draw",
                    "text": "Hold out",
                    "active": False,
                    "condition": {"unit_state": "on_field", "of": "mira"},
                }
            ],
            "direction": [
                when_turn_starts(
                    "zed",
                    to(
                        None,
                        {"type": "set_objective", "objective": "late", "active": True},
                    ),
                )
            ],
        },
    )
    assert fight.state.outcome is None and fight.state.objectives == {"late": False}
    end(fight)
    assert fight.state.outcome == Outcome(Result.DRAW, "objective", 2, ("late",))
    [changed] = events_of(fight, EventKind.OBJECTIVE_CHANGED)
    assert changed.data == {"objective": "late", "active": True}
    assert not events_of(fight, EventKind.TURN_CLOSING)[1:]


def test_a_reinforcement_enters_without_a_cell_and_comes_last_in_the_order_of_the_scenario():
    fight = started(
        gl("zed", "opponent", stats={"speed": 90}),
        gl("mira", stats={"speed": 120}, skills=["blow"]),
        gl("abe", "opponent", stats={"speed": 80}),
        reserve=[gl("cal", "opponent", facing="left", stats={"speed": 200})],
        skills=[BLOW],
        scene={
            "objectives": [
                {
                    "id": "win",
                    "result": "victory",
                    "text": "Win",
                    "condition": {
                        "compare": {"quantity": "count", "team": "opponent"},
                        "op": "=",
                        "value": 0,
                    },
                }
            ],
            "direction": [
                when_turn_starts(
                    "zed",
                    to(None, {"type": "enter", "unit": "cal", "readiness": 600}),
                    limit="once_per_battle",
                )
            ],
        },
    )
    assert aims_for(fight.state, "mira", "blow") == ["zed", "abe"]
    assert "cal" not in fight.state.timeline.readiness
    end(fight)
    assert fight.state.turn.unit == "zed"
    cal = fight.state.units["cal"]
    assert (cal.position, cal.facing) == (None, None) and cal.on_field
    assert fight.state.timeline.readiness["cal"] == 600
    assert not events_of(fight, EventKind.UNIT_TURNED)
    assert not events_of(fight, EventKind.ENTRY_FAILED)
    assert aims_for(fight.state, "mira", "blow") == ["zed", "abe", "cal"]
    assert turn_order(fight.state, 3) == ["abe", "cal", "mira"]


FLEE = skill(
    "flee",
    {"to": "user", "effect": {"type": "exit", "reason": "fled"}},
    area={"shape": "all"},
)


def test_a_unit_that_leaves_in_its_own_turn_ends_it_and_nobody_can_aim_at_it_again():
    fight = started(
        gl("mira", stats={"speed": 120}, skills=["flee"]),
        gl("ivy", stats={"speed": 30}),
        gl("zed", "opponent", stats={"speed": 100}, skills=["blow"]),
        skills=[FLEE, BLOW],
    )
    mark = len(fight.state.log)
    fight.execute(SkillCommand(unit="mira", skill="flee"))
    assert seen(fight, mark) == [
        ("skill_used", None),
        ("unit_exited", "mira"),
        ("turn_ended", "mira"),
        ("turn_started", "zed"),
    ]
    assert "mira" not in fight.state.timeline.readiness
    assert fight.state.turn.unit == "zed"
    assert legal_commands(fight.state) == [
        SkillCommand(unit="zed", skill="blow", target="ivy"),
        EndTurnCommand(unit="zed"),
    ]
    with pytest.raises(IllegalCommand, match='"mira" cannot be targeted'):
        fight.execute(SkillCommand(unit="zed", skill="blow", target="mira"))


def test_a_unit_knocked_out_by_a_counter_in_its_own_turn_ends_it_without_closing_it():
    fight = started(
        gl("mira", stats={"speed": 120, "attack": 30, "max_hp": 15}, skills=["blow"]),
        gl("ivy", stats={"speed": 30}),
        gl("abe", "opponent", stats={"speed": 100, "attack": 20}, passives=["riposte"]),
        skills=[BLOW],
        passives=[riposte("blow")],
    )
    steady(fight)
    mark = len(fight.state.log)
    fight.execute(SkillCommand(unit="mira", skill="blow", target="abe"))
    assert seen(fight, mark)[-4:] == [
        ("knocked_out", "mira"),
        ("hit_concluded", "mira"),
        ("turn_ended", "mira"),
        ("turn_started", "abe"),
    ]
    assert not events_of(fight, EventKind.TURN_CLOSING)
    assert hp(fight) == {"mira": 0, "ivy": 100, "abe": 70}
    assert fight.state.units["mira"].unit_state is UnitStatus.KO
    assert fight.state.turn.unit == "abe"
    assert aims_for(fight.state, "abe", "blow") == ["ivy"]


# --- The caps. ---

REFUND = {
    "id": "refund",
    "name": "Refund",
    "reactions": [
        reaction(
            {"event": "skill_used", "role": "cause", "skill": "focus"},
            to("bearer", {"type": "gain_resource", "resource": "ap", "amount": 1}),
        )
    ],
}
FOCUS = skill(
    "focus",
    {"to": "user", "effect": say("focus")},
    area={"shape": "all"},
    free=True,
    costs=[{"resource": "ap", "amount": 1}],
)


def test_a_free_skill_that_pays_for_itself_is_cut_by_the_command_cap():
    fight = started(
        gl(
            "mira",
            skills=["focus"],
            passives=["refund"],
            resources={"ap": {"start": 1}},
        ),
        gl("zed", "opponent"),
        skills=[FOCUS],
        resources=[AP],
        passives=[REFUND],
        scene={"direction": [reaction("battle_ended", to(None, say("enough")))]},
    )
    focus = SkillCommand(unit="mira", skill="focus")
    for _ in range(100):
        fight.execute(focus)
    assert fight.state.outcome is None and fight.state.turn.commands == 100
    fight.execute(focus)
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "command_cap", 1)
    assert len(events_of(fight, EventKind.SKILL_USED)) == 100
    assert fight.state.log[-1].data["lines"][0]["text"] == "enough"
    assert legal_commands(fight.state) == []


def test_the_effect_cap_cuts_a_hit_in_the_middle_without_a_grid(monkeypatch):
    monkeypatch.setattr("src.engine.battle.EFFECT_CAP", 5)
    fight = started(
        gl("mira", stats={"speed": 120}, skills=["blow"]),
        gl("zed", "opponent"),
        skills=[BLOW],
    )
    steady(fight)
    fight.execute(SkillCommand(unit="mira", skill="blow", target="zed"))
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "effect_cap", 1)
    assert fight.state.log[-1].kind is EventKind.BATTLE_ENDED
    assert not events_of(fight, EventKind.DAMAGE)
    assert fight.state.units["zed"].hp == 100


# --- The whole engine without a grid, replayed. ---

RICH_SKILLS = [
    skill("jab", enemies(HIT)),
    skill("sweep", enemies({"type": "damage", "power": 40}), area={"shape": "all"}),
    skill("bolt", enemies({"type": "damage", "power": 150}), charge_speed=40),
    skill("venom", enemies({"type": "apply_status", "status": "poison", "turns": 3})),
    skill("mend", {"to": "units", "sides": ["ally", "self"], "effect": HEAL}),
    skill(
        "haste", {"to": "user", "effect": {"type": "extra_turn"}}, area={"shape": "all"}
    ),
]


def rich(seed):
    """Two against two with a reinforcement, statuses, charges and counters, from `seed`."""
    skills = ["jab", "sweep", "bolt", "venom", "mend", "haste"]
    return started(
        gl(
            "mira",
            stats={"speed": 120, "attack": 25},
            skills=skills,
            passives=["riposte"],
        ),
        gl("ivy", stats={"speed": 90, "max_hp": 60, "attack": 20}, skills=skills),
        gl(
            "zed",
            "opponent",
            stats={"speed": 100, "max_hp": 70, "attack": 20},
            skills=skills,
            passives=["riposte"],
        ),
        gl(
            "abe",
            "opponent",
            stats={"speed": 80, "max_hp": 50, "attack": 30},
            skills=skills,
        ),
        reserve=[
            gl("cal", "opponent", stats={"speed": 110, "max_hp": 40}, skills=skills)
        ],
        seed=seed,
        skills=RICH_SKILLS,
        statuses=[POISON],
        passives=[riposte("jab")],
        scene={
            "turn_limit": 30,
            "objectives": [
                {
                    "id": "win",
                    "result": "victory",
                    "text": "Win",
                    "condition": {
                        "compare": {"quantity": "count", "team": "opponent"},
                        "op": "=",
                        "value": 0,
                    },
                },
                {
                    "id": "lose",
                    "result": "defeat",
                    "text": "Lose",
                    "condition": {
                        "compare": {"quantity": "count", "team": "player"},
                        "op": "=",
                        "value": 0,
                    },
                },
            ],
            "direction": [
                reaction(
                    {"event": "knocked_out", "subject": {"unit": "abe"}},
                    to(None, {"type": "enter", "unit": "cal"}),
                    limit="once_per_battle",
                )
            ],
        },
    )


def rotate(state):
    """Any legal command, picked from the log so that the choice is a function of the state."""
    commands = legal_commands(state)
    return commands[len(state.log) % len(commands)]


def replay(seed):
    fight = rich(seed)
    play(fight, rotate, commands=300)
    return fight


def test_the_same_scenario_seed_and_commands_give_the_same_log():
    first, second = replay(5), replay(5)
    assert fingerprint(first.state.log) == fingerprint(second.state.log)
    assert first.state.outcome == second.state.outcome
    assert fingerprint(replay(6).state.log) != fingerprint(first.state.log)


def test_nothing_of_space_appears_in_a_whole_battle_without_a_grid():
    fight = replay(5)
    kinds = {e.kind for e in fight.state.log}
    assert {
        EventKind.CHARGE_STARTED,
        EventKind.UNIT_ENTERED,
        EventKind.STATUS_APPLIED,
        EventKind.EXTRA_TURN,
        EventKind.KNOCKED_OUT,
    } <= kinds
    assert not kinds & {
        EventKind.UNIT_TURNED,
        EventKind.STEP,
        EventKind.ZONE_CREATED,
        EventKind.ZONE_REMOVED,
    }
    assert {e.hit.direction for e in fight.state.log if e.hit} == {Direction.FRONT}
    cells = [
        e.data["cell"]
        for e in fight.state.log
        if e.kind in (EventKind.TURN_CLOSING, EventKind.UNIT_ENTERED)
    ]
    assert cells and set(cells) == {None}
    assert {(u.position, u.facing) for u in fight.state.units.values()} == {
        (None, None)
    }


# --- What a scenario without a grid may not contain. ---

ZONE = [{"id": "fire", "name": "Fire"}]
CREATE_FIRE = {"type": "create_zone", "zone": "fire", "turns": 2}


def refused(**content):
    """The errors, one per line, that loading `content` gives."""
    with pytest.raises(ContentErrors) as error:
        make_catalog(**content)
    return str(error.value).splitlines()


@pytest.mark.parametrize(
    "area", [{"shape": "ball", "radius": 1}, {"shape": "cross", "radius": 2}]
)
def test_a_skill_with_a_ball_or_a_cross_cannot_be_used_without_a_grid(area):
    burst = skill("burst", enemies(HIT), area=area)
    assert refused(
        skills=[burst], scenario=scenario(gl("mira", skills=["burst"]), gridless=True)
    ) == [
        'scenarios/test.json: units[0].skills[0]: skill "burst" needs a grid, and scenario "test" has none'
    ]
    make_catalog(skills=[burst], scenario=scenario(gl("mira"), gridless=True))
    make_catalog(skills=[burst], scenario=scenario(unit("mira", skills=["burst"])))


def test_zones_cannot_be_created_without_a_grid_from_any_reaction():
    passive = {
        "id": "scorch",
        "name": "Scorch",
        "reactions": [reaction("battle_started", to("bearer", CREATE_FIRE))],
    }
    status = {
        "id": "burning",
        "name": "Burning",
        "reactions": [reaction("battle_started", to("bearer", CREATE_FIRE))],
    }
    where = 'create_zone needs a grid, and scenario "test" has none'
    assert refused(
        zones=ZONE,
        passives=[passive],
        scenario=scenario(gl("mira", passives=["scorch"]), gridless=True),
    ) == [f"passives/scorch.json: reactions[0].effects[0].effect: {where}"]
    assert refused(
        zones=ZONE,
        statuses=[status],
        skills=[
            skill(
                "ignite",
                enemies({"type": "apply_status", "status": "burning", "turns": 1}),
            )
        ],
        scenario=scenario(gl("mira", skills=["ignite"]), gridless=True),
    ) == [f"statuses/burning.json: reactions[0].effects[0].effect: {where}"]
    assert refused(
        zones=ZONE,
        scenario=scenario(
            gl("mira"),
            gridless=True,
            direction=[reaction("battle_started", to("mira", CREATE_FIRE))],
        ),
    ) == [f"scenarios/test.json: direction[0].effects[0].effect: {where}"]


def test_a_unit_of_a_scenario_without_a_grid_cannot_stand_anywhere():
    assert refused(
        scenario=scenario(
            gl("mira"),
            reserve=[unit("cal", team="opponent", at=(1, 1))],
            objectives=[
                {
                    "id": "win",
                    "result": "victory",
                    "text": "Win",
                    "condition": {"unit_state": "ko", "of": "mira"},
                }
            ],
            gridless=True,
        )
    ) == [
        'scenarios/test.json: reserve[0].position: scenario "test" has no grid: units have no position'
    ]


def test_what_only_matters_on_a_grid_is_left_out_or_ignored():
    mira = gl("mira", facing="up", skills=["blow"], stats={"jump": 5})
    del mira["stats"]["movement_range"]
    fight = started(mira, gl("zed", "opponent"), skills=[BLOW])
    assert fight.state.units["mira"].facing is None
    assert legal_commands(fight.state) == [
        SkillCommand(unit="mira", skill="blow", target="zed"),
        EndTurnCommand(unit="mira"),
    ]
    end(fight)
    assert fight.state.turn.unit == "zed"
