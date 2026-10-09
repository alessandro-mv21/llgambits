import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import UseSkillCommand
from src.sim.events import DamagedEvent, StatusAppliedEvent
from src.sim.skills import (
    ApplyStatusDef,
    DamageDef,
    SkillDef,
    TargetingArea,
    TargetingRule,
    TargetingShape,
    TargetSide,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.targeting import area_cells, recipients, valid_aims
from src.sim.testing import create_test_unit
from src.sim.unit import Team

ANYONE = TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY
BLAST_AREA = TargetingArea(shape=TargetingShape.BALL, radius=1)


def rule(side: TargetSide = ANYONE, area: TargetingArea = BLAST_AREA) -> TargetingRule:
    return TargetingRule(side=side, max_distance=5, targeting_area=area)


SLOW = StatusDef(id="slow", name="Slow")
BLAST = SkillDef(
    id="blast",
    name="Blast",
    targeting=rule(),
    effects=(DamageDef(power=2), ApplyStatusDef(status_id="slow", turns=2)),
)


@pytest.fixture
def state() -> BattleState:
    # "a" casts; enemies "e1" and "e2" stand side by side, "c" is a's ally
    return new_battle_state(
        Board(5, 5),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", speed=110, skill_ids=("blast",)
            ),
            create_test_unit(BoardPosition(2, 1), unit_id="e1", team=Team.OPPONENT),
            create_test_unit(BoardPosition(3, 1), unit_id="e2", team=Team.OPPONENT),
            create_test_unit(BoardPosition(2, 2), unit_id="c"),
        ],
        [BLAST],
        [SLOW],
    )


def test_ball_area_hits_everyone_around_the_aim_with_friendly_fire(
    state: BattleState,
) -> None:
    # the aimed unit first, then by distance, row and column
    assert recipients(state, "a", rule(), BoardPosition(2, 1)) == ["e1", "e2", "c"]


def test_side_leaves_allies_out_of_the_area(state: BattleState) -> None:
    enemies_only = rule(side=TargetSide.ENEMY)

    assert recipients(state, "a", enemies_only, BoardPosition(2, 1)) == ["e1", "e2"]


def test_user_is_hit_by_its_own_area_only_with_self(state: BattleState) -> None:
    near_user = BoardPosition(1, 0)

    assert recipients(state, "a", rule(), near_user) == ["a"]
    assert recipients(state, "a", rule(side=TargetSide.ENEMY), near_user) == []


def test_cross_area_follows_row_and_column(state: BattleState) -> None:
    cross = TargetingArea(shape=TargetingShape.CROSS, radius=2)

    # the arm towards (0, 0) reaches the user itself
    assert recipients(state, "a", rule(area=cross), BoardPosition(2, 0)) == [
        "e1",
        "a",
        "c",
    ]


def test_empty_cells_are_valid_aims_when_the_area_reaches_someone(
    state: BattleState,
) -> None:
    aims = valid_aims(state, "a", rule(side=TargetSide.ENEMY))

    assert BoardPosition(2, 0) in aims  # empty, next to e1
    assert BoardPosition(0, 4) not in aims  # empty, nobody around


def test_area_cells_are_left_out_outside_the_board(state: BattleState) -> None:
    assert area_cells(state, rule(), BoardPosition(0, 0)) == [
        BoardPosition(0, 0),
        BoardPosition(1, 0),
        BoardPosition(0, 1),
    ]


def test_each_effect_hits_every_recipient_before_the_next(state: BattleState) -> None:
    command = UseSkillCommand(
        actor_id="a", skill_id="blast", target_position=BoardPosition(3, 2)
    )

    events = execute_command(state, command)

    hit_order = [
        (type(event).__name__, event.target_id)
        for event in events
        if isinstance(event, DamagedEvent | StatusAppliedEvent)
    ]
    assert hit_order == [
        ("DamagedEvent", "e2"),
        ("DamagedEvent", "c"),
        ("StatusAppliedEvent", "e2"),
        ("StatusAppliedEvent", "c"),
    ]


@pytest.mark.parametrize(
    ("shape", "radius"),
    [
        (TargetingShape.POINT, 1),
        (TargetingShape.BALL, 0),
        (TargetingShape.CROSS, 0),
    ],
)
def test_radius_must_suit_the_shape(shape: TargetingShape, radius: int) -> None:
    with pytest.raises(ValueError, match="radius"):
        TargetingArea(shape=shape, radius=radius)
