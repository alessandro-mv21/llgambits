from dataclasses import replace

import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import IllegalCommandError, UseSkillCommand
from src.sim.effects import ApplyStatusEffect, LoseHpEffect
from src.sim.events import DamagedEvent, HpLostEvent, KOEvent
from src.sim.skills import (
    Area,
    AreaShape,
    CreateZoneDef,
    DamageDef,
    GainAPDef,
    LoseHpDef,
    Relation,
    SkillDef,
    SkillEffect,
    SkillUser,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import create_test_unit, use_skill
from src.sim.unit import Team

BLOOD_STRIKE = SkillDef(
    id="blood_strike",
    name="Blood Strike",
    max_distance=1,
    effects=(
        SkillEffect(on=SkillUser(), effect=LoseHpDef(max_hp_percent=30)),
        SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=3)),
    ),
)
BLOOD_BLAST = SkillDef(
    id="blood_blast",
    name="Blood Blast",
    max_distance=3,
    area=Area(shape=AreaShape.BALL, radius=1),
    effects=(
        SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=1)),
        SkillEffect(on=SkillUser(), effect=LoseHpDef(max_hp_percent=10)),
    ),
)
SIPHON = SkillDef(
    id="siphon",
    name="Siphon",
    max_distance=3,
    effects=(
        SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=1)),
        SkillEffect(on=SkillUser(), effect=GainAPDef(amount=1)),
    ),
)
MARK = StatusDef(id="mark", name="Mark", consumed_by=Trigger.HIT_RECEIVED)


@pytest.fixture
def state() -> BattleState:
    # "a" acts first; "ally" keeps the player team standing if "a" falls;
    # "e1" and "e2" are next to each other, "e1" next to "a"
    a = create_test_unit(BoardPosition(0, 0), unit_id="a", speed=120)
    return new_battle_state(
        Board(5, 5),
        [
            replace(a, skill_ids=("blood_strike", "blood_blast", "siphon")),
            create_test_unit(BoardPosition(4, 4), unit_id="ally"),
            create_test_unit(
                BoardPosition(1, 0), unit_id="e1", team=Team.OPPONENT, defence=5
            ),
            create_test_unit(BoardPosition(2, 0), unit_id="e2", team=Team.OPPONENT),
        ],
        [BLOOD_STRIKE, BLOOD_BLAST, SIPHON],
        [MARK],
    )


def lose_hp(state: BattleState, target_id: str, percent: int) -> list:
    effect = LoseHpEffect(source_id="a", target_id=target_id, max_hp_percent=percent)
    return apply_effects(state, [effect])


def test_lose_hp_removes_a_share_of_max_hp_ignoring_defence(
    state: BattleState,
) -> None:
    events = lose_hp(state, "e1", 30)

    assert state.unit("e1").current_hp == 7
    assert events == [
        HpLostEvent(source_id="a", target_id="e1", hp_lost=3, remaining_hp=7)
    ]


def test_lose_hp_amount_is_rounded_down(state: BattleState) -> None:
    lose_hp(state, "e1", 15)  # 15% of 10 is 1.5

    assert state.unit("e1").current_hp == 9


def test_lose_hp_is_not_a_hit(state: BattleState) -> None:
    apply_effects(
        state,
        [
            ApplyStatusEffect(
                source_id="a", target_id="e1", status_id="mark", turns=None
            )
        ],
    )

    lose_hp(state, "e1", 10)

    assert "mark" in state.unit("e1").statuses


def test_lose_hp_can_knock_out(state: BattleState) -> None:
    state.unit("e1").current_hp = 2

    events = lose_hp(state, "e1", 30)

    assert state.unit("e1").current_hp == 0
    assert events == [
        HpLostEvent(source_id="a", target_id="e1", hp_lost=2, remaining_hp=0),
        KOEvent(unit_id="e1"),
    ]


def test_lose_hp_does_not_affect_knocked_out_units(state: BattleState) -> None:
    lose_hp(state, "e1", 100)

    assert lose_hp(state, "e1", 10) == []


def test_self_effect_goes_to_the_user(state: BattleState) -> None:
    events = execute_command(state, use_skill(state, "a", "blood_strike", "e1"))

    assert state.unit("a").current_hp == 7
    assert events[0] == HpLostEvent(
        source_id="a", target_id="a", hp_lost=3, remaining_hp=7
    )
    assert isinstance(events[1], DamagedEvent)
    assert events[1].target_id == "e1"


def test_self_effect_applies_once_whatever_the_recipients(
    state: BattleState,
) -> None:
    execute_command(state, use_skill(state, "a", "blood_blast", "e1"))

    assert state.unit("e1").current_hp < 10
    assert state.unit("e2").current_hp < 10
    assert state.unit("a").current_hp == 9


def test_skill_goes_on_after_its_user_is_knocked_out(state: BattleState) -> None:
    state.unit("a").current_hp = 3

    events = execute_command(state, use_skill(state, "a", "blood_strike", "e1"))

    assert KOEvent(unit_id="a") in events
    assert state.unit("e1").current_hp == 9
    assert state.turn_state.unit_id != "a"


def test_self_effects_do_not_make_an_aim_valid(state: BattleState) -> None:
    empty_cell = BoardPosition(0, 2)
    command = UseSkillCommand(actor_id="a", skill_id="siphon", aim=empty_cell)

    with pytest.raises(IllegalCommandError):
        execute_command(state, command)


def test_cell_effects_cannot_go_to_the_user() -> None:
    with pytest.raises(ValueError):
        SkillEffect(on=SkillUser(), effect=CreateZoneDef(zone_id="fire", turns=None))


@pytest.mark.parametrize("percent", [-1, 101])
def test_invalid_lose_hp_percent_is_rejected(percent: int) -> None:
    with pytest.raises(ValueError):
        LoseHpDef(max_hp_percent=percent)
