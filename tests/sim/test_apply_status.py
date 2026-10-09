from dataclasses import replace

import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand, UseSkillCommand
from src.sim.effects import ApplyStatusEffect
from src.sim.events import StatusAppliedEvent
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import (
    ApplyStatusDef,
    DamageDef,
    SkillDef,
    TargetingRule,
    TargetSide,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.testing import create_test_unit, use_skill
from src.sim.unit import Team

SLOW = StatusDef(
    id="slow",
    name="Slow",
    modifiers=(StatModifier(stat=Stat.MOVEMENT_RANGE, op=ModifierOp.ADD, value=-2),),
)
FROST = SkillDef(
    id="frost",
    name="Frost",
    targeting=TargetingRule(
        side=TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY,
        max_distance=5,
        requires_alive=False,
    ),
    effects=(DamageDef(power=1), ApplyStatusDef(status_id="slow", turns=2)),
)


def frost(state: BattleState, actor_id: str, target_id: str) -> UseSkillCommand:
    return use_skill(state, actor_id, "frost", target_id)


@pytest.fixture
def state() -> BattleState:
    # "a" is the fastest, so it acts first, then "b"; "c" is a spare ally of "a"
    return new_battle_state(
        Board(5, 5),
        [
            create_test_unit(
                BoardPosition(0, 0), unit_id="a", speed=110, skill_ids=("frost",)
            ),
            create_test_unit(
                BoardPosition(1, 0),
                unit_id="b",
                team=Team.OPPONENT,
                movement_range=3,
                speed=105,
                skill_ids=("frost",),
            ),
            create_test_unit(BoardPosition(0, 1), unit_id="c"),
        ],
        [FROST],
        [SLOW],
    )


def test_skill_applies_its_status(state: BattleState) -> None:
    events = execute_command(state, frost(state, "a", "b"))

    assert events[-1] == StatusAppliedEvent(
        source_id="a", target_id="b", status_id="slow"
    )
    status = state.unit("b").statuses["slow"]
    assert status.source_id == "a"
    assert status.remaining_turns == 2
    assert state.unit("b").stat(Stat.MOVEMENT_RANGE) == 1


def test_applying_it_again_replaces_it(state: BattleState) -> None:
    execute_command(state, frost(state, "a", "c"))
    execute_command(state, EndTurnCommand(actor_id="a"))
    target = state.unit("c")
    target.statuses["slow"] = replace(target.statuses["slow"], remaining_turns=1)

    execute_command(state, frost(state, "b", "c"))

    assert list(target.statuses) == ["slow"]
    assert target.statuses["slow"].source_id == "b"
    assert target.statuses["slow"].remaining_turns == 2


def test_applying_it_again_keeps_the_longer_duration(state: BattleState) -> None:
    execute_command(state, frost(state, "a", "c"))
    execute_command(state, EndTurnCommand(actor_id="a"))
    target = state.unit("c")
    target.statuses["slow"] = replace(target.statuses["slow"], remaining_turns=5)

    execute_command(state, frost(state, "b", "c"))

    assert target.statuses["slow"].source_id == "b"
    assert target.statuses["slow"].remaining_turns == 5


@pytest.mark.parametrize(("old", "new"), [(None, 2), (2, None)])
def test_a_duration_without_limit_is_the_longest(
    state: BattleState, old: int | None, new: int | None
) -> None:
    def apply(turns: int | None) -> None:
        effect = ApplyStatusEffect(
            source_id="a", target_id="c", status_id="slow", turns=turns
        )
        apply_effects(state, [effect])

    apply(old)
    apply(new)

    assert state.unit("c").statuses["slow"].remaining_turns is None


def test_apply_status_turns_below_one_are_rejected() -> None:
    with pytest.raises(ValueError, match="turns"):
        ApplyStatusDef(status_id="slow", turns=0)


def test_knocked_out_unit_receives_no_status(state: BattleState) -> None:
    state.unit("c").current_hp = 0

    events = execute_command(state, frost(state, "a", "c"))

    assert state.unit("c").statuses == {}
    assert not any(isinstance(event, StatusAppliedEvent) for event in events)


def test_knockout_clears_the_statuses(state: BattleState) -> None:
    execute_command(state, frost(state, "a", "c"))
    execute_command(state, EndTurnCommand(actor_id="a"))
    state.unit("c").current_hp = 1

    execute_command(state, frost(state, "b", "c"))

    assert not state.unit("c").is_alive
    assert state.unit("c").statuses == {}


def test_unknown_or_duplicate_statuses_are_rejected() -> None:
    units = [
        create_test_unit(BoardPosition(0, 0), skill_ids=("frost",)),
        create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
    ]

    with pytest.raises(ValueError, match="unknown status"):
        new_battle_state(Board(3, 3), units, [FROST])
    with pytest.raises(ValueError, match="unique"):
        new_battle_state(Board(3, 3), units, [FROST], [SLOW, SLOW])
