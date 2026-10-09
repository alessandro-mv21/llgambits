import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand
from src.sim.effects import ApplyStatusEffect, HealEffect
from src.sim.events import (
    HpCappedEvent,
    RemovalReason,
    StatusAppliedEvent,
    StatusRemovedEvent,
)
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.state import BattleState
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import ATTACK, create_test_unit, use_skill
from src.sim.unit import Team


def max_hp_status(status_id: str, op: ModifierOp, value: int, **changes) -> StatusDef:
    modifier = StatModifier(stat=Stat.MAX_HP, op=op, value=value)
    return StatusDef(id=status_id, name=status_id, modifiers=(modifier,), **changes)


FRAILTY = max_hp_status("frailty", ModifierOp.MULTIPLY, 50)
VIGOUR = max_hp_status("vigour", ModifierOp.ADD, 10)
BLESSING = max_hp_status(
    "blessing", ModifierOp.ADD, 10, consumed_by=Trigger.HIT_RECEIVED
)
WITHER = max_hp_status("wither", ModifierOp.MULTIPLY, 0)
TURNS = {"frailty": 2, "vigour": 1}


@pytest.fixture
def state() -> BattleState:
    # "a" (10 HP) acts first; "b" is its opponent
    return new_battle_state(
        Board(3, 3),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", speed=110, skill_ids=("attack",)
            ),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
        ],
        [ATTACK],
        [FRAILTY, VIGOUR, BLESSING, WITHER],
    )


def apply(state: BattleState, target_id: str, status_id: str):
    effect = ApplyStatusEffect(
        source_id="a",
        target_id=target_id,
        status_id=status_id,
        turns=TURNS.get(status_id),
    )
    return apply_effects(state, [effect])


def test_lower_max_hp_caps_the_current_hp(state: BattleState) -> None:
    events = apply(state, "b", "frailty")

    assert state.unit("b").stat(Stat.MAX_HP) == 5
    assert state.unit("b").current_hp == 5
    assert events == [
        StatusAppliedEvent(source_id="a", target_id="b", status_id="frailty"),
        HpCappedEvent(unit_id="b", hp_lost=5, remaining_hp=5),
    ]


def test_current_hp_below_the_new_max_is_not_changed(state: BattleState) -> None:
    state.unit("b").current_hp = 4

    events = apply(state, "b", "frailty")

    assert state.unit("b").current_hp == 4
    assert not any(isinstance(event, HpCappedEvent) for event in events)


def test_higher_max_hp_does_not_rescale_the_current_hp(state: BattleState) -> None:
    apply(state, "b", "vigour")

    assert state.unit("b").stat(Stat.MAX_HP) == 20
    assert state.unit("b").current_hp == 10


def test_heal_reaches_the_effective_max_hp(state: BattleState) -> None:
    apply(state, "b", "vigour")

    apply_effects(state, [HealEffect(source_id="a", target_id="b", max_hp_percent=50)])

    assert state.unit("b").current_hp == 20


def test_expired_max_hp_bonus_caps_the_current_hp(state: BattleState) -> None:
    apply(state, "b", "vigour")
    state.unit("b").current_hp = 18

    events = execute_command(state, EndTurnCommand(actor_id="a"))  # b's turn starts

    assert state.unit("b").current_hp == 10
    assert events[-2:] == [
        StatusRemovedEvent(
            unit_id="b", status_id="vigour", reason=RemovalReason.EXPIRED
        ),
        HpCappedEvent(unit_id="b", hp_lost=8, remaining_hp=10),
    ]


def test_consumed_max_hp_bonus_caps_the_current_hp(state: BattleState) -> None:
    apply(state, "b", "blessing")
    state.unit("b").current_hp = 20

    events = execute_command(state, use_skill(state, "a", "attack", "b"))

    # the hit takes 2 (18 left), then the bonus ends: 18 is capped to 10
    assert events[-1] == HpCappedEvent(unit_id="b", hp_lost=8, remaining_hp=10)
    assert state.unit("b").current_hp == 10


def test_max_hp_never_drops_below_one(state: BattleState) -> None:
    apply(state, "b", "wither")

    assert state.unit("b").stat(Stat.MAX_HP) == 1
    assert state.unit("b").current_hp == 1
    assert state.unit("b").is_alive
