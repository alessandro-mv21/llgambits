from dataclasses import dataclass, field

import pytest

from src.sim.battle import MAX_EFFECTS_PER_COMMAND, apply_effects, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.effects import Effect
from src.sim.events import Event
from src.sim.state import BattleState
from src.sim.testing import create_test_unit
from src.sim.unit import Team


@dataclass(frozen=True, kw_only=True)
class RecordEffect(Effect):
    """Test effect: appends its name to a log and returns preset children."""

    name: str
    log: list[str]
    children: list[Effect] = field(default_factory=list)

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        self.log.append(self.name)
        return self.children, []


@dataclass(frozen=True, kw_only=True)
class LoopEffect(Effect):
    """Test effect that always triggers itself again."""

    def apply(self, state: BattleState) -> tuple[list[Effect], list[Event]]:
        return [self], []


@pytest.fixture
def state() -> BattleState:
    return new_battle_state(
        Board(3, 3),
        [
            create_test_unit(BoardPosition(0, 0)),
            create_test_unit(
                BoardPosition(2, 2), unit_id="opponent", team=Team.OPPONENT
            ),
        ],
    )


def test_children_run_after_parent_and_before_siblings(state: BattleState) -> None:
    log: list[str] = []
    a1 = RecordEffect(name="A1", log=log, children=[RecordEffect(name="A1a", log=log)])
    a2 = RecordEffect(name="A2", log=log)
    a = RecordEffect(name="A", log=log, children=[a1, a2])
    b = RecordEffect(name="B", log=log)

    apply_effects(state, [a, b])

    assert log == ["A", "A1", "A1a", "A2", "B"]


def test_effect_loop_is_stopped(state: BattleState) -> None:
    with pytest.raises(RuntimeError):
        apply_effects(state, [LoopEffect()])


def test_limit_is_not_hit_by_a_long_but_finite_chain(state: BattleState) -> None:
    log: list[str] = []
    effects: list[Effect] = [
        RecordEffect(name=str(i), log=log) for i in range(MAX_EFFECTS_PER_COMMAND)
    ]

    apply_effects(state, effects)

    assert len(log) == MAX_EFFECTS_PER_COMMAND
