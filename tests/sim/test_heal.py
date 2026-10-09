from copy import deepcopy
from dataclasses import replace

import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import IllegalCommandError, UseSkillCommand
from src.sim.damage import DamageHit, DamageKind
from src.sim.effects import DamageEffect, HealEffect
from src.sim.events import HealedEvent
from src.sim.skills import DamageDef, HealDef, Relation, SkillDef, UnitsInArea
from src.sim.state import BattleState
from src.sim.testing import create_test_unit, effects_on, units_at, use_skill
from src.sim.unit import Team

HEAL = SkillDef(
    id="heal",
    name="Cura",
    max_distance=2,
    effects=effects_on(
        UnitsInArea(side=Relation.SELF | Relation.ALLY | Relation.ENEMY),
        HealDef(max_hp_percent=50),
    ),
)


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first; every unit has 10 max HP
    a = create_test_unit(BoardPosition(0, 0), unit_id="a", team=Team.PLAYER, speed=110)
    return new_battle_state(
        Board(5, 5),
        [
            replace(a, skill_ids=("heal",)),
            create_test_unit(BoardPosition(1, 0), unit_id="ally", team=Team.PLAYER),
            create_test_unit(BoardPosition(0, 1), unit_id="enemy", team=Team.OPPONENT),
            create_test_unit(BoardPosition(4, 4), unit_id="far", team=Team.OPPONENT),
        ],
        [HEAL],
    )


def heal(state: BattleState, target_id: str, percent: int) -> list:
    effect = HealEffect(source_id="a", target_id=target_id, max_hp_percent=percent)
    return apply_effects(state, [effect])


def test_heal_adds_percentage_of_max_hp(state: BattleState) -> None:
    state.unit("ally").current_hp = 2

    events = heal(state, "ally", 50)

    assert state.unit("ally").current_hp == 7
    assert events == [
        HealedEvent(source_id="a", target_id="ally", amount_healed=5, remaining_hp=7)
    ]


def test_heal_stops_at_max_hp(state: BattleState) -> None:
    state.unit("ally").current_hp = 9

    events = heal(state, "ally", 50)

    assert state.unit("ally").current_hp == 10
    assert events == [
        HealedEvent(source_id="a", target_id="ally", amount_healed=1, remaining_hp=10)
    ]


def test_heal_amount_is_rounded_down(state: BattleState) -> None:
    state.unit("ally").current_hp = 1

    heal(state, "ally", 15)  # 15% of 10 is 1.5

    assert state.unit("ally").current_hp == 2


def test_heal_does_not_revive_knocked_out_units(state: BattleState) -> None:
    hit = DamageHit(
        source_id="enemy",
        target_id="ally",
        kind=DamageKind.DIRECT,
        damage_definition=DamageDef(power=10),
    )
    apply_effects(state, [DamageEffect(hit=hit)])
    before = deepcopy(state)

    events = heal(state, "ally", 100)

    assert events == []
    assert state == before
    assert "ally" not in state.next_turn_time


def test_heal_skill_spends_action(state: BattleState) -> None:
    state.unit("a").current_hp = 4

    events = execute_command(state, use_skill(state, "a", "heal", "a"))

    assert state.unit("a").current_hp == 9
    assert state.turn_state.has_acted
    assert events == [
        HealedEvent(source_id="a", target_id="a", amount_healed=5, remaining_hp=9)
    ]


def test_heal_skill_with_any_side_targets_every_unit_in_range(
    state: BattleState,
) -> None:
    assert units_at(state, UseSkillCommand.valid_aims(state, "a", "heal")) == [
        "a",
        "ally",
        "enemy",
    ]


def test_heal_skill_rejects_targets_out_of_range(state: BattleState) -> None:
    with pytest.raises(IllegalCommandError):
        execute_command(state, use_skill(state, "a", "heal", "far"))


@pytest.mark.parametrize("percent", [-1, 101])
def test_invalid_heal_percent_is_rejected(percent: int) -> None:
    with pytest.raises(ValueError):
        HealDef(max_hp_percent=percent)
