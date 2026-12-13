import copy

import pytest

from src.engine.commands import (
    IllegalCommand,
    command_effects,
    legal_commands,
    validate,
)
from src.engine.constants import COMMAND_CAP, EFFECT_CAP
from src.engine.defs.base import Facing, Result, UnitStatus
from src.engine.defs.commands import COMMAND, EndTurnCommand, MoveCommand, SkillCommand
from src.engine.effects.base import Applied
from src.engine.effects.life import KnockOut
from src.engine.effects.movement import Commanded, Move, Step, move_cost, occupied
from src.engine.events import LOG_ONLY, EventKind
from src.engine.state import Outcome
from tests.engine.helpers import (
    Emit,
    enemies,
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

HIT = {"type": "damage", "power": 100}
AP = {"id": "ap", "name": "AP", "max": 1, "start": 1, "per_turn": 0, "all_units": True}


def ramza_vs_goblin():
    fight = make_battle(
        make_catalog(
            resources=[AP],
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


def moves(*paths):
    return [MoveCommand(unit="ramza", path=list(path)) for path in paths]


def ends(*facings):
    return [EndTurnCommand(unit="ramza", facing=f) for f in facings]


def test_legal_commands_at_the_start_of_the_turn():
    fight = ramza_vs_goblin()
    assert legal_commands(fight.state) == moves(
        [(0, 0)],
        [(1, 1)],
        [(0, 2)],
        [(0, 0), (1, 0)],
        [(1, 1), (2, 1)],
        [(0, 2), (1, 2)],
    ) + ends(Facing.RIGHT, Facing.UP, Facing.DOWN, Facing.LEFT)


def test_a_move_turns_the_unit_at_every_step():
    fight = ramza_vs_goblin()
    mark = len(fight.state.log)
    fight.execute(MoveCommand(unit="ramza", path=[(0, 2), (1, 2)]))
    steps = [
        (e.kind.value, e.data.get("after"))
        for e in fight.state.log[mark:]
        if e.kind not in LOG_ONLY
    ]
    assert steps == [
        ("unit_turned", "down"),
        ("step", None),
        ("unit_turned", "right"),
        ("step", None),
    ]
    assert fight.state.units["ramza"].position == (1, 2) and fight.state.turn.moved
    assert legal_commands(fight.state) == ends(
        Facing.RIGHT, Facing.UP, Facing.DOWN, Facing.LEFT
    )


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        (
            {"type": "end_turn", "unit": "goblin"},
            '"goblin" is not the unit in turn ("ramza")',
        ),
        (
            {"type": "end_turn", "unit": "nobody"},
            '"nobody" is not the unit in turn ("ramza")',
        ),
        (
            {"type": "move", "unit": "ramza", "path": [[1, 1], [1, 1]]},
            "step 2: (1, 1) is not next to (1, 1)",
        ),
        (
            {"type": "move", "unit": "ramza", "path": [[0, 0], [0, -1]]},
            "step 2: (0, -1) is outside the board",
        ),
        (
            {"type": "move", "unit": "ramza", "path": [[1, 1], [2, 1], [3, 1]]},
            "step 3: (3, 1) is occupied",
        ),
        (
            {"type": "move", "unit": "ramza", "path": [[0, 0], [1, 0], [1, 1]]},
            "the path costs 3, movement is 2",
        ),
    ],
)
def test_illegal_commands_change_nothing(command, reason):
    """Review Focus 2: a malformed command is refused with its reason and leaves the state as it was."""
    fight = ramza_vs_goblin()
    before = copy.deepcopy(
        (
            fight.state.units,
            fight.state.timeline,
            fight.state.turn,
            len(fight.state.log),
        )
    )
    with pytest.raises(IllegalCommand) as error:
        fight.execute(COMMAND.validate_python(command))
    assert error.value.reason == reason
    assert (
        fight.state.units,
        fight.state.timeline,
        fight.state.turn,
        len(fight.state.log),
    ) == before


def test_one_move_per_turn_and_no_command_after_the_end():
    fight = ramza_vs_goblin()
    fight.execute(MoveCommand(unit="ramza", path=[(1, 1)]))
    with pytest.raises(IllegalCommand, match="already moved"):
        fight.execute(MoveCommand(unit="ramza", path=[(1, 0)]))
    fight.state.units["goblin"].hp = 0
    fight.drain([KnockOut("goblin", "ramza")])
    fight.consequences()
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.execute(EndTurnCommand(unit="ramza"))


# --- the rest of the rules --------------------------------------------------

MUD = {"id": "mud", "name": "Mud", "move_cost": 2}
SPRINGS = {
    "id": "springs",
    "name": "Springs",
    "modifiers": [
        {"stat": "movement_range", "op": "add", "value": 1},
        {"stat": "jump", "op": "add", "value": 2},
    ],
}


def rough_ground():
    """Ramza on (0, 1) with movement 2 and jump 1, which his passive raises to 3 and 3.

    Mud (cost 2) on (1, 1), an obstacle on (1, 0), his ally Tank on (1, 2).
    Heights: 3 on (0, 0), 4 on (0, 2), 2 on (2, 1), 6 on (3, 1), 0 elsewhere.
    """
    fight = make_battle(
        make_catalog(
            zones=[MUD],
            passives=[SPRINGS],
            scenario=scenario(
                unit(
                    "ramza",
                    at=(0, 1),
                    passives=["springs"],
                    stats={"movement_range": 2, "jump": 1, "speed": 200},
                ),
                unit("tank", at=(1, 2), stats={"speed": 20}),
                unit("goblin", team="opponent", at=(4, 2), stats={"speed": 10}),
                board=grid(
                    width=5,
                    height=3,
                    obstacles=[(1, 0)],
                    elevation=[[3, 0, 0, 0, 0], [0, 0, 2, 6, 0], [4, 0, 0, 0, 0]],
                    zones=[{"zone": "mud", "cell": (1, 1), "turns": None}],
                ),
            ),
        )
    )
    fight.start()
    return fight


def move(*path, unit="ramza"):
    return MoveCommand(unit=unit, path=list(path))


def reason(fight, command):
    return validate(fight.state, command)


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ([(1, 1), (2, 1)], None),
        ([(0, 0), (1, 0)], "step 2: (1, 0) is an obstacle"),
        ([(1, 1), (1, 2)], "step 2: (1, 2) is occupied"),
        ([(0, 0), (0, 1)], "step 2: (0, 1) is visited twice"),
        ([(0, 2)], "step 1: the climb to (0, 2) is 4, jump is 3"),
        ([(1, 1), (2, 1), (3, 1)], "step 3: the climb to (3, 1) is 4, jump is 3"),
        ([(1, 1), (2, 1), (2, 0)], "the path costs 4, movement is 3"),
        ([(0, 0)], None),
    ],
)
def test_a_path_is_judged_with_the_effective_movement_jump_and_zones(path, expected):
    """Movement 2 and jump 1 are raised to 3 and 3 by a passive; the mud costs 2.

    The path through the mud and onto the ridge costs 2 + 1 = 3, exactly the
    movement; the climb onto (0, 0) is 3, exactly the jump, and onto (0, 2) it
    is 4. A climb that is too high is reported at its step, before the total
    cost (which is 4 as well for the path onto (3, 1)), because that is only
    read at the end.
    """
    assert reason(rough_ground(), move(*path)) == expected


def test_a_step_must_be_next_to_the_last_one_and_on_the_board():
    fight = rough_ground()
    assert reason(fight, move((0, 0), (0, 0))) == "step 2: (0, 0) is not next to (0, 0)"
    assert (
        reason(fight, move((0, 0), (0, -1))) == "step 2: (0, -1) is outside the board"
    )
    assert reason(fight, move((0, 0), (1, 1))) == "step 2: (1, 1) is not next to (0, 0)"


def test_a_unit_that_is_knocked_out_still_blocks_its_cell_and_one_that_left_does_not():
    fight = rough_ground()
    knock_out(fight, "tank")
    assert fight.state.units["tank"].position == (1, 2)
    assert reason(fight, move((1, 1), (1, 2))) == "step 2: (1, 2) is occupied"
    fight.state.units["tank"].unit_state = UnitStatus.EXITED
    assert reason(fight, move((1, 1), (1, 2))) is None
    fight.state.units["tank"].unit_state = UnitStatus.RESERVE
    assert reason(fight, move((1, 1), (1, 2))) is None


def test_the_cell_a_unit_stands_on_costs_nothing_to_leave():
    fight = make_battle(
        make_catalog(
            zones=[MUD],
            scenario=scenario(
                unit("ramza", at=(0, 1), stats={"movement_range": 2}),
                unit("goblin", team="opponent", at=(4, 2), stats={"speed": 50}),
                board=grid(zones=[{"zone": "mud", "cell": (0, 1), "turns": None}]),
            ),
        )
    )
    fight.start()
    assert reason(fight, move((1, 1), (2, 1))) is None
    assert (
        reason(fight, move((1, 1), (2, 1), (3, 1))) == "the path costs 3, movement is 2"
    )


def hills():
    """Ramza on (0, 1) with movement 4 and the default jump 2, on a 5 by 3 board.

    The goblin stands on (4, 2). Heights: 2 on (0, 0), 3 on (0, 2), 0 elsewhere.
    """
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza", at=(0, 1), stats={"movement_range": 4, "speed": 200}),
                unit("goblin", team="opponent", at=(4, 2), stats={"speed": 10}),
                board=grid(
                    width=5,
                    height=3,
                    elevation=[[2, 0, 0, 0, 0], [0] * 5, [3, 0, 0, 0, 0]],
                ),
            )
        )
    )
    fight.start()
    return fight


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ([(0, 0)], None),
        ([(0, 2)], "step 1: the climb to (0, 2) is 3, jump is 2"),
        ([(1, 1), (2, 1), (3, 1), (4, 1)], None),
        (
            [(1, 1), (2, 1), (3, 1), (4, 1), (4, 0)],
            "the path costs 5, movement is 4",
        ),
    ],
)
def test_movement_and_jump_are_two_different_limits(path, expected):
    """With movement 4 and jump 2: a climb of 2 and a cost of 4 are the limits."""
    assert reason(hills(), move(*path)) == expected


def test_the_legal_moves_stop_at_the_movement_and_at_the_jump_of_the_unit():
    fight = hills()
    reached = {
        c.path[-1] for c in legal_commands(fight.state) if isinstance(c, MoveCommand)
    }
    assert reached == {
        (0, 0), (1, 0), (2, 0), (3, 0),
        (1, 1), (2, 1), (3, 1), (4, 1),
        (1, 2), (2, 2), (3, 2),
    }  # fmt: skip


def test_the_legal_moves_are_ordered_by_cost_and_not_by_the_number_of_steps():
    """Mud on (0, 2): that cell costs 2 with one step, so it comes after the
    cells reached by two steps of cost 2 that are above it, but before (1, 2)."""
    fight = make_battle(
        make_catalog(
            zones=[MUD],
            scenario=scenario(
                unit("ramza", at=(0, 1), stats={"movement_range": 2}),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
                board=grid(
                    width=4,
                    height=3,
                    zones=[{"zone": "mud", "cell": (0, 2), "turns": None}],
                ),
            ),
        )
    )
    fight.start()
    walks = [c.path for c in legal_commands(fight.state) if isinstance(c, MoveCommand)]
    assert walks == [
        [(0, 0)],
        [(1, 1)],
        [(0, 0), (1, 0)],
        [(1, 1), (2, 1)],
        [(0, 2)],
        [(1, 1), (1, 2)],
    ]


def test_the_legal_moves_walk_around_what_blocks_and_climb_what_the_unit_can():
    fight = rough_ground()
    walks = [c.path for c in legal_commands(fight.state) if isinstance(c, MoveCommand)]
    assert walks == [[(0, 0)], [(1, 1)], [(1, 1), (2, 1)]]


@pytest.mark.parametrize(
    ("facing", "order"),
    [
        (Facing.UP, [Facing.UP, Facing.DOWN, Facing.LEFT, Facing.RIGHT]),
        (Facing.DOWN, [Facing.DOWN, Facing.UP, Facing.LEFT, Facing.RIGHT]),
        (Facing.LEFT, [Facing.LEFT, Facing.UP, Facing.DOWN, Facing.RIGHT]),
        (Facing.RIGHT, [Facing.RIGHT, Facing.UP, Facing.DOWN, Facing.LEFT]),
    ],
)
def test_the_ends_of_turn_begin_with_the_facing_the_unit_has(facing, order):
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza", at=(0, 1), facing=facing.value),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
            )
        )
    )
    fight.start()
    assert [
        c.facing for c in legal_commands(fight.state) if isinstance(c, EndTurnCommand)
    ] == order


def snapshot(fight):
    state = fight.state
    return copy.deepcopy(
        (
            state.units,
            state.zones,
            state.timeline,
            state.turn,
            state.log,
            state.outcome,
            state.counter,
            state.applied,
            state.battle_turns,
            state.hits,
        )
    )


def test_validating_and_listing_change_nothing_and_every_listed_command_is_legal():
    for fight in (ramza_vs_goblin(), rough_ground()):
        before = snapshot(fight)
        listed = legal_commands(fight.state)
        assert listed
        assert [validate(fight.state, command) for command in listed] == [None] * len(
            listed
        )
        assert validate(fight.state, move((0, 0), (0, -1), (5, 5))) is not None
        assert validate(fight.state, move((9, 9))) is not None
        assert snapshot(fight) == before


def test_the_cells_of_the_units_on_the_field_and_of_the_knocked_out_are_occupied():
    fight = rough_ground()
    state = fight.state
    assert occupied(state) == {(0, 1), (1, 2), (4, 2)}
    knock_out(fight, "tank")
    state.units["goblin"].unit_state = UnitStatus.EXITED
    assert occupied(state) == {(0, 1), (1, 2)}
    state.units["tank"].unit_state = UnitStatus.RESERVE
    assert occupied(state) == {(0, 1)}


def test_nothing_is_occupied_without_a_grid_and_a_zone_sets_the_cost_of_its_cell():
    assert occupied(gridless().state) == set()
    state = rough_ground().state
    assert (
        move_cost(state, (1, 1)),
        move_cost(state, (0, 1)),
        move_cost(state, (4, 0)),
    ) == (2, 1, 1)


def gridless():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("frisk", at=None),
                unit("froggit", team="opponent", at=None, stats={"speed": 60}),
                gridless=True,
            )
        )
    )
    fight.start()
    return fight


def test_without_a_grid_the_only_command_is_to_end_the_turn_and_it_takes_no_facing():
    fight = gridless()
    assert legal_commands(fight.state) == [EndTurnCommand(unit="frisk")]
    assert reason(fight, move((0, 0), unit="frisk")) == "there is no grid to move on"
    assert (
        reason(fight, EndTurnCommand(unit="frisk", facing=Facing.UP))
        == "there is no grid to face"
    )
    assert reason(fight, EndTurnCommand(unit="frisk")) is None
    fight.execute(EndTurnCommand(unit="frisk"))
    assert fight.state.turn.unit == "froggit"
    assert legal_commands(fight.state) == [EndTurnCommand(unit="froggit")]


def test_the_facing_is_judged_after_the_unit_in_turn():
    fight = gridless()
    assert (
        reason(fight, EndTurnCommand(unit="froggit", facing=Facing.UP))
        == '"froggit" is not the unit in turn ("frisk")'
    )


# --- the order of the reasons -----------------------------------------------


def test_before_the_start_nobody_has_the_turn():
    fight = make_battle(
        make_catalog(
            scenario=scenario(unit("ramza"), unit("goblin", team="opponent", at=(3, 1)))
        )
    )
    assert legal_commands(fight.state) == []
    with pytest.raises(IllegalCommand) as error:
        fight.execute(EndTurnCommand(unit="ramza"))
    assert error.value.reason == "the battle has not started"
    assert fight.state.log == [] and fight.state.turn is None


def test_a_battle_that_is_over_takes_no_command_whoever_gives_it_and_whatever_it_says():
    fight = ramza_vs_goblin()
    knock_out(fight, "goblin")
    assert fight.state.outcome is not None
    assert legal_commands(fight.state) == []
    assert reason(fight, move((9, 9), unit="goblin")) == "the battle is over"
    assert reason(fight, EndTurnCommand(unit="nobody")) == "the battle is over"


def test_a_command_from_another_unit_is_refused_before_the_move_is_looked_at():
    fight = ramza_vs_goblin()
    fight.execute(move((1, 1)))
    assert (
        reason(fight, move((9, 9), unit="goblin"))
        == '"goblin" is not the unit in turn ("ramza")'
    )


def test_a_battle_that_ended_between_turns_is_over_and_has_no_turn():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza", at=(0, 1)),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
                turn_limit=1,
            )
        )
    )
    fight.start()
    fight.execute(EndTurnCommand(unit="ramza"))
    assert fight.state.turn is None
    assert fight.state.outcome == Outcome(Result.DRAW, "turn_limit", 1)
    assert reason(fight, EndTurnCommand(unit="ramza")) == "the battle is over"
    assert legal_commands(fight.state) == []
    with pytest.raises(IllegalCommand, match="the battle is over"):
        fight.execute(EndTurnCommand(unit="ramza"))


def test_a_unit_that_is_not_in_turn_is_refused_whatever_its_state():
    fight = rough_ground()
    knock_out(fight, "tank")
    expected = '"tank" is not the unit in turn ("ramza")'
    assert reason(fight, EndTurnCommand(unit="tank")) == expected
    fight.state.units["tank"].unit_state = UnitStatus.EXITED
    assert reason(fight, move((0, 0), unit="tank")) == expected


def test_the_unit_in_turn_must_be_on_the_field_before_anything_about_its_move():
    fight = ramza_vs_goblin()
    ramza = fight.state.units["ramza"]
    fight.state.turn.moved = True
    ramza.unit_state, ramza.position = UnitStatus.EXITED, None
    assert reason(fight, move((9, 9))) == '"ramza" is not on the field'
    assert (
        reason(fight, EndTurnCommand(unit="ramza", facing=Facing.UP))
        == '"ramza" is not on the field'
    )
    assert legal_commands(fight.state) == []
    ramza.unit_state = UnitStatus.KO
    assert reason(fight, EndTurnCommand(unit="ramza")) == '"ramza" is not on the field'


def test_having_moved_is_judged_before_the_grid_and_the_grid_before_the_path():
    fight = gridless()
    assert reason(fight, move((9, 9), unit="frisk")) == "there is no grid to move on"
    fight.state.turn.moved = True
    assert reason(fight, move((9, 9), unit="frisk")) == '"frisk" has already moved'
    fight = ramza_vs_goblin()
    fight.execute(move((1, 1)))
    assert reason(fight, move((9, 9))) == '"ramza" has already moved'


def test_ending_the_turn_is_allowed_after_the_move():
    fight = ramza_vs_goblin()
    fight.execute(move((1, 1)))
    assert reason(fight, EndTurnCommand(unit="ramza", facing=Facing.LEFT)) is None


def test_a_skill_cannot_be_used_yet():
    fight = ramza_vs_goblin()
    command = SkillCommand(unit="ramza", skill="attack", aim=(1, 1))
    with pytest.raises(NotImplementedError):
        validate(fight.state, command)
    with pytest.raises(NotImplementedError):
        command_effects(fight.state, command)


# --- carrying a command out -------------------------------------------------


def facts(fight, mark=0):
    return [
        (e.kind.value, e.subject, dict(e.data))
        for e in fight.state.log[mark:]
        if e.kind not in LOG_ONLY
    ]


def test_a_move_in_the_direction_the_unit_faces_does_not_turn_it():
    fight = ramza_vs_goblin()
    mark = len(fight.state.log)
    fight.execute(move((1, 1), (2, 1)))
    assert facts(fight, mark)[:2] == [
        ("step", "ramza", {"from": (0, 1), "to": (1, 1)}),
        ("step", "ramza", {"from": (1, 1), "to": (2, 1)}),
    ]
    assert fight.state.units["ramza"].facing == Facing.RIGHT


def test_a_move_turns_the_unit_toward_each_step_and_says_what_it_turned_from():
    fight = ramza_vs_goblin()
    mark = len(fight.state.log)
    fight.execute(move((0, 0), (1, 0)))
    assert facts(fight, mark)[:4] == [
        (
            "unit_turned",
            "ramza",
            {"before": Facing.RIGHT, "after": Facing.UP, "reason": "step"},
        ),
        ("step", "ramza", {"from": (0, 1), "to": (0, 0)}),
        (
            "unit_turned",
            "ramza",
            {"before": Facing.UP, "after": Facing.RIGHT, "reason": "step"},
        ),
        ("step", "ramza", {"from": (0, 0), "to": (1, 0)}),
    ]
    assert fight.state.units["ramza"].facing == Facing.RIGHT


def test_a_move_can_end_on_the_last_cell_of_the_board():
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza", at=(0, 0), stats={"movement_range": 3}),
                unit("goblin", team="opponent", at=(2, 0), stats={"speed": 50}),
                board=grid(width=3, height=2),
            )
        )
    )
    fight.start()
    fight.execute(move((0, 1), (1, 1), (2, 1)))
    steps = [data["to"] for kind, _, data in facts(fight) if kind == "step"]
    assert steps == [(0, 1), (1, 1), (2, 1)]
    assert fight.state.units["ramza"].position == (2, 1)


def test_the_commands_of_a_turn_are_counted_and_a_refused_one_is_not():
    fight = ramza_vs_goblin()
    assert fight.state.turn.commands == 0
    fight.execute(move((1, 1)))
    assert fight.state.turn.commands == 1
    with pytest.raises(IllegalCommand):
        fight.execute(move((1, 0)))
    assert fight.state.turn.commands == 1


def test_commanded_counts_the_command_and_says_nothing():
    fight = ramza_vs_goblin()
    assert Commanded().apply(fight.state) == Applied()
    assert fight.state.turn.commands == 1


def test_ending_the_turn_turns_the_unit_and_gives_the_turn_to_the_next():
    fight = ramza_vs_goblin()
    fight.state.timeline.readiness["goblin"] = 900
    mark = len(fight.state.log)
    fight.execute(EndTurnCommand(unit="ramza", facing=Facing.UP))
    assert fight.state.units["ramza"].facing == Facing.UP
    assert [(kind, data.get("reason")) for kind, _, data in facts(fight, mark)[:1]] == [
        ("unit_turned", "end_turn")
    ]
    assert fight.state.turn.unit == "goblin" and fight.state.turn.commands == 0
    assert {c.unit for c in legal_commands(fight.state)} == {"goblin"}


def test_ending_the_turn_without_a_facing_leaves_the_unit_as_it_is():
    fight = ramza_vs_goblin()
    mark = len(fight.state.log)
    fight.execute(EndTurnCommand(unit="ramza"))
    assert fight.state.units["ramza"].facing == Facing.RIGHT
    assert "unit_turned" not in [kind for kind, _, _ in facts(fight, mark)]


def test_a_move_counts_as_used_even_if_its_first_step_is_refused():
    fight = ramza_vs_goblin()
    fight.drain([Move("ramza", ((3, 1),))])
    assert fight.state.turn.moved
    assert fight.state.units["ramza"].position == (0, 1)


# --- the steps --------------------------------------------------------------


def test_a_step_onto_a_cell_that_is_occupied_now_is_skipped_and_ends_the_movement():
    fight = ramza_vs_goblin()
    mark = len(fight.state.log)
    fight.drain([Step("ramza", ((3, 1), (3, 2)), 0)])
    ramza = fight.state.units["ramza"]
    assert (ramza.position, ramza.facing) == ((0, 1), Facing.RIGHT)
    assert [(e.kind.value, dict(e.data)) for e in fight.state.log[mark:]] == [
        ("effect_skipped", {"effect": "step", "recipient": "ramza", "why": "occupied"})
    ]
    assert Step("ramza", ((3, 1), (3, 2)), 0).apply(fight.state).children == ()


def test_a_step_toward_a_knocked_out_unit_is_skipped_too():
    fight = rough_ground()
    knock_out(fight, "tank")
    applied = Step("ramza", ((0, 2), (1, 2), (2, 2)), 1).apply(fight.state)
    assert [e.data["why"] for e in applied.events] == ["occupied"]
    assert applied.children == ()


def test_a_step_that_is_not_the_last_has_the_next_as_its_child_and_the_last_has_none():
    fight = ramza_vs_goblin()
    path = ((1, 1), (2, 1), (2, 2))
    assert Step("ramza", path, 0).apply(fight.state).children == (
        Step("ramza", path, 1),
    )
    assert Step("ramza", path, 1).apply(fight.state).children == (
        Step("ramza", path, 2),
    )
    assert Step("ramza", path, 2).apply(fight.state).children == ()


@pytest.mark.parametrize("state", [UnitStatus.KO, UnitStatus.EXITED])
def test_a_unit_that_no_longer_fights_does_not_step_nor_turn(state):
    fight = ramza_vs_goblin()
    ramza = fight.state.units["ramza"]
    ramza.unit_state = state
    mark = len(fight.state.log)
    assert Step("ramza", ((0, 0),), 0).apply(fight.state) == Applied()
    assert (ramza.position, ramza.facing) == ((0, 1), Facing.RIGHT)
    assert len(fight.state.log) == mark


def test_a_unit_with_no_hit_points_left_does_not_step():
    fight = ramza_vs_goblin()
    fight.state.units["ramza"].hp = 0
    assert Step("ramza", ((0, 0),), 0).apply(fight.state) == Applied()
    assert fight.state.units["ramza"].position == (0, 1)


def test_a_unit_knocked_out_in_the_middle_of_its_move_goes_no_further():
    hurt = {
        "id": "fragile",
        "name": "Fragile",
        "reactions": [
            reaction("step", to("bearer", {"type": "lose_hp", "amount": 100}))
        ],
    }
    fight = make_battle(
        make_catalog(
            passives=[hurt],
            scenario=scenario(
                unit(
                    "ramza",
                    at=(0, 1),
                    passives=["fragile"],
                    stats={"movement_range": 3},
                ),
                unit("tank", at=(0, 2), stats={"speed": 10}),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
            ),
        )
    )
    fight.start()
    fight.execute(move((1, 1), (2, 1), (2, 0)))
    ramza = fight.state.units["ramza"]
    assert [kind for kind, _, _ in facts(fight) if kind in ("step", "knocked_out")] == [
        "step",
        "knocked_out",
    ]
    assert (ramza.unit_state, ramza.position, ramza.facing) == (
        UnitStatus.KO,
        (1, 1),
        Facing.RIGHT,
    )


# --- the caps ---------------------------------------------------------------

DONE = [reaction("battle_ended", to(None, say("done")))]


def spoken(fight):
    return [
        line["text"]
        for e in events_of(fight, EventKind.DIALOGUE)
        for line in e.data["lines"]
    ]


def capped(commands):
    fight = make_battle(
        make_catalog(
            scenario=scenario(
                unit("ramza", at=(0, 1), stats={"movement_range": 2}),
                unit("goblin", team="opponent", at=(3, 1), stats={"speed": 50}),
                direction=DONE,
                board=grid(width=4, height=3),
            )
        )
    )
    fight.start()
    fight.state.turn.commands = commands
    return fight


def test_the_hundredth_command_of_a_turn_is_accepted():
    fight = capped(COMMAND_CAP - 1)
    fight.execute(move((1, 1)))
    assert fight.state.outcome is None
    assert (fight.state.units["ramza"].position, fight.state.turn.commands) == (
        (1, 1),
        COMMAND_CAP,
    )


def test_the_next_command_ends_the_battle_as_interrupted_and_is_not_carried_out():
    fight = capped(COMMAND_CAP)
    fight.execute(move((1, 1)))
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "command_cap", 1)
    assert fight.state.units["ramza"].position == (0, 1)
    assert not fight.state.turn.moved and fight.state.turn.commands == COMMAND_CAP
    ended = events_of(fight, EventKind.BATTLE_ENDED)
    assert ended == [fight.state.outcome.to_event()]
    assert spoken(fight) == ["done"]


def test_a_command_that_is_illegal_is_refused_at_the_cap_as_everywhere_else():
    fight = capped(COMMAND_CAP)
    with pytest.raises(IllegalCommand, match="not the unit in turn"):
        fight.execute(EndTurnCommand(unit="goblin"))
    assert fight.state.outcome is None


def test_a_command_starts_a_chain_of_its_own_and_so_does_the_announcement_of_the_cap():
    fight = capped(0)
    fight.begin_chain()
    fight.drain([Emit([]) for _ in range(EFFECT_CAP - 1)])
    fight.execute(move((1, 1)))
    assert fight.state.outcome is None and fight.state.units["ramza"].position == (1, 1)
    fight = capped(COMMAND_CAP)
    fight.begin_chain()
    fight.drain([Emit([]) for _ in range(EFFECT_CAP)])
    fight.execute(move((1, 1)))
    assert fight.state.outcome == Outcome(Result.INTERRUPTED, "command_cap", 1)
    assert spoken(fight) == ["done"]
