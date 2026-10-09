import pytest

from src.sim.battle import apply_effects, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.effects import ApplyStatusEffect, KOEffect, StartTurnEffect
from src.sim.events import (
    HpCappedEvent,
    RemovalReason,
    StatusRemovedEvent,
)
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import (
    RemoveStatusDef,
    SkillDef,
    TargetingArea,
    TargetingRule,
    TargetingShape,
    TargetSide,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.testing import create_test_unit, use_skill
from src.sim.unit import Team

ANYONE = TargetSide.SELF | TargetSide.ALLY | TargetSide.ENEMY

POISON = StatusDef(id="poison", name="Poison")
FRAILTY = StatusDef(
    id="frailty",
    name="Frailty",
    modifiers=(StatModifier(stat=Stat.MAX_HP, op=ModifierOp.MULTIPLY, value=50),),
)
VIGOUR = StatusDef(
    id="vigour",
    name="Vigour",
    modifiers=(StatModifier(stat=Stat.MAX_HP, op=ModifierOp.ADD, value=10),),
)
ANTIDOTE = StatusDef(
    id="antidote", name="Antidote", periodic=(RemoveStatusDef(status_id="poison"),)
)


def cleanse(status_id: str) -> SkillDef:
    return SkillDef(
        id=f"cleanse_{status_id}",
        name=f"Cleanse {status_id}",
        targeting=TargetingRule(side=ANYONE, max_distance=5, requires_alive=False),
        effects=(RemoveStatusDef(status_id=status_id),),
    )


PURIFY = SkillDef(
    id="purify",
    name="Purify",
    targeting=TargetingRule(
        side=TargetSide.SELF | TargetSide.ALLY,
        max_distance=0,
        targeting_area=TargetingArea(shape=TargetingShape.BALL, radius=1),
    ),
    effects=(RemoveStatusDef(status_id="poison"),),
)
SKILLS = [cleanse("poison"), cleanse("frailty"), cleanse("vigour"), PURIFY]


@pytest.fixture
def state() -> BattleState:
    # "a" acts first; "b" is its opponent next to it, "c" its ally below it
    return new_battle_state(
        Board(3, 3),
        [
            create_test_unit(
                BoardPosition(0, 0),
                unit_id="a",
                speed=110,
                skill_ids=tuple(skill.id for skill in SKILLS),
            ),
            create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
            create_test_unit(BoardPosition(0, 1), unit_id="c"),
        ],
        SKILLS,
        [POISON, FRAILTY, VIGOUR, ANTIDOTE],
    )


def give(state: BattleState, unit_id: str, *status_ids: str) -> None:
    apply_effects(
        state,
        [
            ApplyStatusEffect(
                source_id="a",
                target_id=unit_id,
                status_id=status_id,
                turns=3 if status_id == "poison" else None,
            )
            for status_id in status_ids
        ],
    )


def removed(unit_id: str, status_id: str) -> StatusRemovedEvent:
    return StatusRemovedEvent(
        unit_id=unit_id, status_id=status_id, reason=RemovalReason.CONSUMED
    )


def test_skill_removes_the_status(state: BattleState) -> None:
    give(state, "b", "poison", "frailty")

    events = execute_command(state, use_skill(state, "a", "cleanse_poison", "b"))

    assert events == [removed("b", "poison")]
    assert list(state.unit("b").statuses) == ["frailty"]


def test_missing_status_is_ignored(state: BattleState) -> None:
    give(state, "b", "frailty")

    events = execute_command(state, use_skill(state, "a", "cleanse_poison", "b"))

    assert events == []
    assert list(state.unit("b").statuses) == ["frailty"]


def test_knocked_out_unit_is_not_affected(state: BattleState) -> None:
    give(state, "c", "poison")
    state.unit("c").current_hp = 0
    apply_effects(state, [KOEffect(unit_id="c")])

    events = execute_command(state, use_skill(state, "a", "cleanse_poison", "c"))

    assert events == []


def test_removing_a_lower_max_hp_keeps_the_current_hp(state: BattleState) -> None:
    give(state, "b", "frailty")

    events = execute_command(state, use_skill(state, "a", "cleanse_frailty", "b"))

    assert events == [removed("b", "frailty")]
    assert state.unit("b").stat(Stat.MAX_HP) == 10
    assert state.unit("b").current_hp == 5


def test_removing_a_higher_max_hp_caps_the_current_hp(state: BattleState) -> None:
    give(state, "b", "vigour")
    state.unit("b").current_hp = 20

    events = execute_command(state, use_skill(state, "a", "cleanse_vigour", "b"))

    assert events == [
        removed("b", "vigour"),
        HpCappedEvent(unit_id="b", hp_lost=10, remaining_hp=10),
    ]


def test_area_removes_the_status_from_every_recipient(state: BattleState) -> None:
    give(state, "a", "poison")
    give(state, "b", "poison")
    give(state, "c", "poison")

    events = execute_command(state, use_skill(state, "a", "purify", "a"))

    assert events == [removed("a", "poison"), removed("c", "poison")]
    assert "poison" in state.unit("b").statuses


def test_periodic_effect_removes_a_status(state: BattleState) -> None:
    give(state, "c", "poison", "antidote")

    events = apply_effects(state, [StartTurnEffect(unit_id="c")])

    assert removed("c", "poison") in events
    assert list(state.unit("c").statuses) == ["antidote"]


def test_unknown_status_is_rejected_from_skills_and_statuses() -> None:
    units = [
        create_test_unit(BoardPosition(0, 0), skill_ids=("cleanse_ghost",)),
        create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT),
    ]
    with pytest.raises(ValueError, match="Skill cleanse_ghost names unknown status"):
        new_battle_state(Board(3, 3), units, [cleanse("ghost")])

    units[0].skill_ids = ()
    with pytest.raises(ValueError, match="Status antidote names unknown status"):
        new_battle_state(Board(3, 3), units, [], [ANTIDOTE])
