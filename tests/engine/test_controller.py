import pytest

from src.engine.battle import Battle
from src.engine.commands import IllegalCommand, legal_commands
from src.engine.constants import COMMAND_CAP
from src.engine.controller import CONTROLLERS, choose, controller_named, play_out
from src.engine.defs.base import Facing, Result, UnitStatus
from src.engine.defs.commands import Command, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.events import fingerprint
from src.engine.state import Outcome
from tests.engine.helpers import (
    ScriptedDice,
    enemies,
    grid,
    make_battle,
    make_catalog,
    make_state,
    reaction,
    say,
    scenario,
    skill,
    to,
    unit,
)

ATTACK = skill("attack", enemies({"type": "damage", "power": 100}))
AP = {"id": "ap", "name": "AP", "max": 2, "start": 2, "per_turn": 0, "all_units": True}


def started(catalog):
    fight = make_battle(catalog)
    fight.start()
    return fight


def arena(*units, skills=(), resources=(), scene=None, **board):
    """A started battle on a 9 by 9 grid, whose first turn is the first unit's.

    `board` is what to change in the board, `scene` what to add to the scenario.
    """
    return started(
        make_catalog(
            skills=list(skills),
            resources=list(resources),
            scenario=scenario(
                *units,
                board=grid(9, 9, **board),
                **(scene or {}),
            ),
        )
    )


def test_the_three_rules_on_the_spec_example():
    fight = make_battle(
        make_catalog(
            skills=[ATTACK],
            scenario=scenario(
                unit(
                    "ramza", at=(0, 1), skills=["attack"], stats={"movement_range": 2}
                ),
                unit("goblin", team="opponent", at=(3, 1)),
                board=grid(width=4, height=3),
            ),
        )
    )
    fight.start()
    picks = []
    for _ in range(3):
        picks.append(choose(fight.state))
        fight.execute(picks[-1])
    assert picks == [
        MoveCommand(unit="ramza", path=[(1, 1), (2, 1)]),
        SkillCommand(unit="ramza", skill="attack", aim=(3, 1)),
        EndTurnCommand(unit="ramza", facing=Facing.RIGHT),
    ]
    assert choose(fight.state) == EndTurnCommand(unit="goblin", facing=Facing.LEFT)


def test_an_auto_battle_ends_and_repeats_with_the_same_seed():
    def battle(seed):
        fight = make_battle(
            make_catalog(
                skills=[ATTACK],
                scenario=scenario(
                    unit("frisk", at=None, skills=["attack"]),
                    unit("froggit", team="opponent", at=None, skills=["attack"]),
                    gridless=True,
                ),
            ),
            seed=seed,
        )
        fight.start()
        return fight, play_out(fight)

    (first, outcome), (second, again) = battle(3), battle(3)
    assert outcome == again and outcome.reason == "objective"
    assert fingerprint(first.state.log) == fingerprint(second.state.log)


# Rule 1: use the first skill of the list that reaches an enemy.


def test_rule_1_uses_the_first_skill_that_is_not_free_and_reaches_an_enemy():
    fight = arena(
        unit(
            "ana",
            at=(2, 2),
            skills=["zap", "mend", "aura", "strike", "bash"],
            resources={"ap": {}},
        ),
        unit("bob", at=(1, 2)),
        unit("zed", team="opponent", at=(3, 2)),
        skills=[
            skill(
                "zap",
                enemies({"type": "damage", "power": 10}),
                free=True,
                costs=[{"resource": "ap", "amount": 1}],
            ),
            skill(
                "mend",
                {
                    "to": "units",
                    "sides": ["ally"],
                    "effect": {"type": "damage", "power": 10},
                },
            ),
            skill("aura", {"to": "user", "effect": {"type": "damage", "power": 10}}),
            skill(
                "strike",
                enemies({"type": "damage", "power": 20}),
                costs=[{"resource": "ap", "amount": 1}],
            ),
            skill("bash", enemies({"type": "damage", "power": 30})),
        ],
        resources=[AP],
    )
    assert choose(fight.state) == SkillCommand(unit="ana", skill="strike", aim=(3, 2))


def test_rule_1_takes_the_first_aim_that_reaches_an_enemy_even_among_allies():
    # From (0, 2), blast (reach 3, radius 1) covers: (0, 2) the ally at (1, 2)
    # only; (1, 1) the same; (2, 2) the ally and the enemy at (3, 2); (3, 2) the
    # enemy only. The aim before the mixed one reaches an ally alone.
    blast = skill(
        "blast",
        {
            "to": "units",
            "sides": ["ally", "enemy"],
            "effect": {"type": "damage", "power": 10},
        },
        max_distance=3,
        area={"shape": "ball", "radius": 1},
    )
    fight = arena(
        unit("ana", at=(0, 2), skills=["blast"]),
        unit("bob", at=(1, 2)),
        unit("zed", team="opponent", at=(3, 2)),
        skills=[blast],
    )
    assert choose(fight.state) == SkillCommand(unit="ana", skill="blast", aim=(2, 2))


def test_rule_1_serves_the_opponents_as_well():
    fight = started(
        make_catalog(
            skills=[ATTACK],
            scenario=scenario(
                unit("frisk", at=None, skills=["attack"], stats={"speed": 50}),
                unit(
                    "froggit",
                    team="opponent",
                    at=None,
                    skills=["attack"],
                    stats={"speed": 200},
                ),
                unit("flowey", team="opponent", at=None),
                gridless=True,
            ),
        )
    )
    assert choose(fight.state) == SkillCommand(
        unit="froggit", skill="attack", target="frisk"
    )


# Rule 2: approach the nearest enemy.


def test_rule_2_goes_to_the_cell_nearest_to_the_first_of_the_nearest_enemies():
    # yan (6, 6) and abe (2, 2) are both 4 away from (4, 4); cat, first in the
    # scenario, is 8 away. Yan comes before abe in the scenario, abe before yan
    # in the alphabet and in either order of the cells. Within 2 steps of mia
    # the cells nearest to yan are (6, 4), (5, 5) and (4, 6), at 2 from it:
    # (6, 4) is the first in the list (by y).
    fight = arena(
        unit("mia", at=(4, 4), stats={"movement_range": 2}),
        unit("cat", team="opponent", at=(8, 8)),
        unit("yan", team="opponent", at=(6, 6)),
        unit("abe", team="opponent", at=(2, 2)),
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(5, 4), (6, 4)])


def test_rule_2_picks_the_enemy_from_where_the_unit_stands_not_from_its_cells():
    # yan (4, 1) is 3 from mia, abe (0, 4) is 4. A wall keeps mia, who moves 3,
    # from getting nearer than 2 to yan, while (1, 4) is 1 from abe: she goes
    # toward yan, to (4, 3) (cost 1; (3, 2) and (5, 2) cost 3 and are as near).
    fight = arena(
        unit("mia", at=(4, 4), stats={"movement_range": 3}),
        unit("yan", team="opponent", at=(4, 1)),
        unit("abe", team="opponent", at=(0, 4)),
        obstacles=[(4, 2), (3, 1), (5, 1), (4, 0)],
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(4, 3)])


def test_rule_2_takes_the_first_of_the_cells_equally_near_in_the_list():
    # The enemy at (2, 0) is 4 away from (4, 2), (3, 3) and (2, 4), all at cost 2;
    # in the list they come by y: (4, 2) first.
    fight = arena(
        unit("mia", at=(4, 4), stats={"movement_range": 2}),
        unit("zed", team="opponent", at=(2, 0)),
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(4, 3), (4, 2)])


def wall(movement):
    """Mia at (2, 2) and an enemy at (4, 2), with an obstacle between."""
    return arena(
        unit("mia", at=(2, 2), facing="up", stats={"movement_range": movement}),
        unit("zed", team="opponent", at=(4, 2)),
        obstacles=[(3, 2)],
    )


def test_rule_2_does_not_move_to_a_cell_as_near_as_the_unit_already_is():
    # Mia is 2 from zed; (3, 1) is 2 from it too and no cell is nearer.
    assert choose(wall(2).state) == EndTurnCommand(unit="mia", facing=Facing.RIGHT)


def test_rule_2_moves_to_a_cell_one_step_nearer_than_the_unit_is():
    # With 3 steps (4, 1) is reachable, at 1 from zed.
    assert choose(wall(3).state) == MoveCommand(
        unit="mia", path=[(2, 1), (3, 1), (4, 1)]
    )


def test_rule_2_does_not_approach_after_the_action():
    fight = arena(
        unit("ana", at=(0, 0), skills=["shot"], stats={"movement_range": 3}),
        unit("zed", team="opponent", at=(3, 0), stats={"max_hp": 1000}),
        skills=[skill("shot", enemies({"type": "damage", "power": 1}), max_distance=3)],
    )
    shot = SkillCommand(unit="ana", skill="shot", aim=(3, 0))
    assert choose(fight.state) == shot
    fight.execute(shot)
    assert fight.state.turn.acted and not fight.state.turn.moved
    assert choose(fight.state) == EndTurnCommand(unit="ana", facing=Facing.RIGHT)


def test_rule_2_does_not_move_twice():
    fight = arena(
        unit("mia", at=(4, 4), stats={"movement_range": 2}),
        unit("zed", team="opponent", at=(4, 0)),
    )
    fight.execute(choose(fight.state))
    assert fight.state.units["mia"].position == (4, 2)
    assert choose(fight.state) == EndTurnCommand(unit="mia", facing=Facing.UP)


def test_the_enemies_that_cannot_fight_are_not_the_nearest():
    # kay is KO next to mia, lee has no hit points but is on the field; neither
    # is an enemy to approach or look at: zed is.
    def battle(movement):
        fight = arena(
            unit("mia", at=(2, 2), facing="left", stats={"movement_range": movement}),
            unit("kay", team="opponent", at=(2, 1)),
            unit("lee", team="opponent", at=(1, 2)),
            unit("zed", team="opponent", at=(6, 2)),
        )
        fight.state.units["kay"].unit_state = UnitStatus.KO
        fight.state.units["lee"].hp = 0
        return fight

    assert choose(battle(2).state) == MoveCommand(unit="mia", path=[(3, 2), (4, 2)])
    assert choose(battle(0).state) == EndTurnCommand(unit="mia", facing=Facing.RIGHT)


def test_rule_2_follows_a_rule_1_that_found_only_skills_for_allies():
    fight = arena(
        unit("mia", at=(2, 2), skills=["mend"], stats={"movement_range": 2}),
        unit("bob", at=(1, 2)),
        unit("zed", team="opponent", at=(2, 6)),
        skills=[
            skill(
                "mend",
                {
                    "to": "units",
                    "sides": ["ally"],
                    "effect": {"type": "heal", "amount": 10},
                },
            )
        ],
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(2, 3), (2, 4)])


def test_a_skill_that_reaches_only_a_fallen_enemy_is_not_a_skill_on_an_enemy():
    # `loot` works on KO enemies (`alive: false`) and comes first; kay is KO
    # next to mia, so `loot` is in the list, aimed at her; zed is alive 4 away.
    fight = arena(
        unit("mia", at=(2, 2), skills=["loot"], stats={"movement_range": 2}),
        unit("kay", team="opponent", at=(2, 1)),
        unit("zed", team="opponent", at=(2, 6)),
        skills=[skill("loot", enemies({"type": "damage", "power": 1}, alive=False))],
    )
    fight.state.units["kay"].unit_state = UnitStatus.KO
    assert SkillCommand(unit="mia", skill="loot", aim=(2, 1)) in legal_commands(
        fight.state
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(2, 3), (2, 4)])


def test_allies_are_not_enemies_to_approach():
    fight = arena(
        unit("mia", at=(2, 2), stats={"movement_range": 2}),
        unit("ivy", at=(6, 2)),
        unit("zed", team="opponent", at=(2, 6)),
    )
    assert choose(fight.state) == MoveCommand(unit="mia", path=[(2, 3), (2, 4)])


# Rule 3: end the turn looking at the nearest enemy.


def facing_case(*enemy_cells, facing="left", movement=0):
    """Mia at (3, 3) facing left, by default unable to move; enemies in the given
    order."""
    foes = [
        unit(name, team="opponent", at=cell)
        for name, cell in zip(["yan", "abe", "cat"], enemy_cells, strict=False)
    ]
    lost = {
        "id": "lost",
        "result": "defeat",
        "text": "Mia is down",
        "condition": {"unit_state": "ko", "of": "mia"},
    }
    return arena(
        unit("mia", at=(3, 3), facing=facing, stats={"movement_range": movement}),
        *foes,
        scene={"objectives": [lost]},
    )


def test_rule_3_looks_at_the_nearest_enemy():
    fight = facing_case((3, 0), (4, 3), (0, 6))
    assert choose(fight.state) == EndTurnCommand(unit="mia", facing=Facing.RIGHT)


def test_rule_3_looks_at_the_first_of_equally_near_enemies_in_scenario_order():
    # yan (6, 3) and abe (3, 0) are both 3 away: yan, right, comes first in the
    # scenario; abe, up, in the alphabet and in the order of the cells.
    fight = facing_case((6, 3), (3, 0))
    assert choose(fight.state) == EndTurnCommand(unit="mia", facing=Facing.RIGHT)


def test_rule_3_looks_down_when_there_is_no_enemy_left():
    fight = facing_case()
    assert choose(fight.state) == EndTurnCommand(unit="mia", facing=Facing.DOWN)


def test_rule_3_keeps_the_facing_on_a_diagonal_that_it_already_looks_along():
    # The enemy is on the diagonal toward the bottom right: mia, who looks down,
    # keeps looking down, and one who looks up turns right.
    assert choose(facing_case((5, 5), facing="down").state) == EndTurnCommand(
        unit="mia", facing=Facing.DOWN
    )
    assert choose(facing_case((5, 5), facing="up").state) == EndTurnCommand(
        unit="mia", facing=Facing.RIGHT
    )


def test_a_unit_with_no_enemy_left_stays_and_ends_its_turn():
    fight = facing_case(movement=3)
    assert choose(fight.state) == EndTurnCommand(unit="mia", facing=Facing.DOWN)


def test_without_a_grid_rule_3_ends_the_turn_without_a_facing_and_there_is_no_move():
    fight = started(
        make_catalog(
            skills=[ATTACK],
            scenario=scenario(
                unit("frisk", at=None),
                unit("froggit", team="opponent", at=None),
                gridless=True,
            ),
        )
    )
    assert choose(fight.state) == EndTurnCommand(unit="frisk")


def test_choose_is_a_pure_function_of_the_state():
    fight = arena(
        unit("mia", at=(4, 4), skills=["attack"], stats={"movement_range": 2}),
        unit("zed", team="opponent", at=(4, 0)),
        skills=[ATTACK],
    )
    fight.state.dice = ScriptedDice([], [])
    log = len(fight.state.log)
    assert choose(fight.state) == choose(fight.state)
    assert len(fight.state.log) == log and fight.state.turn.commands == 0


def test_choose_needs_a_command_to_be_due():
    fight = make_battle(
        make_catalog(
            scenario=scenario(unit("a"), unit("b", team="opponent", at=(1, 0)))
        )
    )
    with pytest.raises(ValueError, match="no unit has a command to give"):
        choose(fight.state)
    fight.start()
    fight.state.outcome = Outcome(Result.DRAW, "turn_limit", 1)
    with pytest.raises(ValueError, match="no unit has a command to give"):
        choose(fight.state)


# play_out


def duel(*, turn_limit=3, **fields):
    return started(
        make_catalog(
            resources=[AP],
            scenario=scenario(
                unit("frisk", at=None, skills=[], resources={"ap": {}}),
                unit("froggit", team="opponent", at=None),
                gridless=True,
                turn_limit=turn_limit,
                **fields,
            ),
        )
    )


def end_turn(state):
    return EndTurnCommand(unit=state.turn.unit)


class Tape:
    """A runner that writes down the commands it is given and lets a battle run them."""

    def __init__(self, fight: Battle) -> None:
        self.battle = fight
        self.commands: list[Command] = []

    @property
    def state(self):
        return self.battle.state

    def execute(self, command: Command) -> None:
        self.commands.append(command)
        self.battle.execute(command)


def test_play_out_gives_every_command_to_the_runner_and_returns_the_outcome():
    fight = make_battle(
        make_catalog(
            skills=[ATTACK],
            scenario=scenario(
                unit(
                    "ana",
                    at=None,
                    skills=["attack"],
                    stats={"speed": 50, "max_hp": 15},
                ),
                unit(
                    "zed",
                    team="opponent",
                    at=None,
                    skills=["attack"],
                    stats={"crit_chance": 0},
                ),
                gridless=True,
            ),
        )
    )
    fight.start()
    tape = Tape(fight)
    outcome = play_out(tape)
    assert tape.commands == [
        SkillCommand(unit="zed", skill="attack", target="ana"),
        EndTurnCommand(unit="zed"),
        SkillCommand(unit="zed", skill="attack", target="ana"),
    ]
    assert outcome == fight.state.outcome
    assert (outcome.result, outcome.reason) == (Result.DEFEAT, "objective")


def test_play_out_of_a_finished_battle_plays_nothing():
    fight = duel()
    play_out(fight, end_turn)
    outcome, log = fight.state.outcome, len(fight.state.log)

    def never(state):
        raise AssertionError("nobody has to decide")

    assert play_out(fight, never) == outcome
    assert len(fight.state.log) == log


def test_a_controller_that_only_ends_turns_ends_by_the_turn_limit():
    fight = duel(turn_limit=3)
    assert play_out(fight, end_turn) == Outcome(Result.DRAW, "turn_limit", 3)


def test_a_controller_that_never_ends_the_turn_ends_by_the_command_cap():
    # `ping` is free and refunds its own cost, so it can be used for ever.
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
    ping = skill(
        "ping",
        {"to": "user", "effect": say("ping")},
        free=True,
        costs=[{"resource": "ap", "amount": 1}],
        area={"shape": "all"},
    )
    fight = started(
        make_catalog(
            resources=[AP],
            passives=[refund],
            skills=[ping],
            scenario=scenario(
                unit("frisk", at=None, skills=["ping"], passives=["refund"]),
                unit("froggit", team="opponent", at=None),
                gridless=True,
                turn_limit=1,
            ),
        )
    )
    tape = Tape(fight)
    outcome = play_out(tape, lambda s: SkillCommand(unit="frisk", skill="ping"))
    assert outcome == Outcome(Result.INTERRUPTED, "command_cap", 1)
    assert len(tape.commands) == COMMAND_CAP + 1


def test_a_controller_that_sends_an_illegal_command_is_not_covered_up():
    fight = arena(unit("mia", at=(4, 4)), unit("zed", team="opponent", at=(4, 0)))
    log = len(fight.state.log)
    with pytest.raises(IllegalCommand, match="not next to"):
        play_out(fight, lambda s: MoveCommand(unit="mia", path=[(9, 4)]))
    assert fight.state.outcome is None and len(fight.state.log) == log


class Frozen:
    """A runner whose battle never changes and never ends."""

    def __init__(self, turn_limit: int) -> None:
        self.state = make_state(
            make_catalog(
                scenario=scenario(
                    unit("a", at=None),
                    unit("b", team="opponent", at=None),
                    gridless=True,
                    turn_limit=turn_limit,
                )
            )
        )
        self.executed = 0

    def execute(self, command: Command) -> None:
        self.executed += 1


def test_play_out_gives_up_after_the_most_commands_a_battle_can_take():
    # turn_limit turns, each with COMMAND_CAP accepted commands and the one
    # that is turned down at the cap.
    runner = Frozen(turn_limit=2)
    with pytest.raises(RuntimeError, match="did not end after 202 commands"):
        play_out(runner, lambda s: EndTurnCommand(unit="a"))
    assert runner.executed == 2 * (COMMAND_CAP + 1)


def test_controller_named_basic():
    assert controller_named("basic") is choose
    assert CONTROLLERS["basic"] is choose


def test_controller_named_unknown():
    with pytest.raises(KeyError, match="unknown controller: wise"):
        controller_named("wise")
