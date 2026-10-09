from dataclasses import replace

import pytest

from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand
from src.sim.events import APGainedEvent, DamagedEvent, Event, KOEvent
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import (
    GainAPDef,
    MaxHpDamageDef,
    SkillDef,
    TargetingRule,
    TargetSide,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.testing import create_test_unit, use_skill
from src.sim.unit import Team

RECHARGE = SkillDef(
    id="recharge",
    name="Recharge",
    targeting=TargetingRule(side=TargetSide.ALLY, max_distance=2),
    effects=(GainAPDef(amount=3),),
)
POISON = StatusDef(
    id="poison", name="Poison", periodic=(MaxHpDamageDef(max_hp_percent=20),)
)
FOCUS = StatusDef(
    id="focus",
    name="Focus",
    modifiers=(StatModifier(stat=Stat.AP_PER_TURN, op=ModifierOp.ADD, value=2),),
)


def battle() -> BattleState:
    # "a" acts first, then "b"; "ally" is the slowest
    return new_battle_state(
        Board(5, 5),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", speed=120, skill_ids=("recharge",)
            ),
            create_test_unit(
                BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT, speed=110
            ),
            create_test_unit(BoardPosition(0, 1), unit_id="ally", speed=100),
        ],
        [RECHARGE],
        [POISON, FOCUS],
    )


def end_turn(state: BattleState) -> list[Event]:
    return execute_command(state, EndTurnCommand(actor_id=state.turn_state.unit_id))


def test_turn_start_regains_ap_per_turn() -> None:
    state = battle()
    state.unit("b").current_ap = 4

    events = end_turn(state)  # a -> b

    assert state.unit("b").current_ap == 5
    assert APGainedEvent(unit_id="b", amount=1, remaining_ap=5) in events


def test_regained_ap_stop_at_max_ap_and_the_event_says_so() -> None:
    state = battle()
    b = state.unit("b")
    b.base_stats = replace(b.base_stats, ap_per_turn=3)
    state.unit("b").current_ap = 9

    events = end_turn(state)

    assert state.unit("b").current_ap == 10
    assert APGainedEvent(unit_id="b", amount=1, remaining_ap=10) in events


def test_unit_at_max_ap_gains_nothing_and_emits_no_event() -> None:
    state = battle()

    events = end_turn(state)

    assert state.unit("b").current_ap == 10
    assert not any(isinstance(event, APGainedEvent) for event in events)


def test_status_modifier_changes_ap_per_turn() -> None:
    state = battle()
    state.unit("b").statuses["focus"] = FOCUS.new_status("b", turns=None)
    state.unit("b").current_ap = 0

    end_turn(state)

    assert state.unit("b").current_ap == 1 + 2


def test_ap_are_regained_before_periodic_effects() -> None:
    state = battle()
    state.unit("b").statuses["poison"] = POISON.new_status("a", turns=2)
    state.unit("b").current_ap = 0
    state.unit("b").current_hp = 1

    events = end_turn(state)  # b regains AP, then dies of poison

    kinds = [type(event) for event in events]
    assert kinds.index(APGainedEvent) < kinds.index(DamagedEvent)
    assert KOEvent(unit_id="b") in events
    assert state.unit("b").current_ap == 1


def test_gain_ap_effect_gives_ap_to_the_target_up_to_max_ap() -> None:
    state = battle()
    state.unit("ally").current_ap = 8

    events = execute_command(state, use_skill(state, "a", "recharge", "ally"))

    assert state.unit("ally").current_ap == 10
    assert events[0] == APGainedEvent(unit_id="ally", amount=2, remaining_ap=10)


def test_negative_gain_ap_is_rejected() -> None:
    with pytest.raises(ValueError, match="amount"):
        GainAPDef(amount=-1)
