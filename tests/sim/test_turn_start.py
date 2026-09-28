from src.sim.battle import begin_battle, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand, UseSkillCommand
from src.sim.events import (
    BattleEndedEvent,
    DamagedEvent,
    Event,
    KOEvent,
    RemovalReason,
    StatusRemovedEvent,
    TurnEndedEvent,
    TurnStartedEvent,
)
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.skills import MaxHpDamageDef
from src.sim.state import BattleOutcome, BattleState
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import ATTACK, create_test_unit
from src.sim.unit import Team

POISON = StatusDef(
    id="poison", name="Poison", periodic=(MaxHpDamageDef(max_hp_percent=20),), turns=2
)
GUARD = StatusDef(id="guard", name="Guard", turns=1)
BLESSING = StatusDef(id="blessing", name="Blessing")
MARK = StatusDef(id="mark", name="Mark", consumed_by=Trigger.HIT_RECEIVED)


def battle(*opponents: str) -> BattleState:
    # "a" is the only player unit and the fastest; opponents act in the given order
    units = [
        create_test_unit(
            BoardPosition(0, 0), unit_id="a", speed=120, skill_ids=("attack",)
        )
    ]
    for index, unit_id in enumerate(opponents):
        units.append(
            create_test_unit(
                BoardPosition(index + 1, 0),
                unit_id=unit_id,
                team=Team.OPPONENT,
                speed=110 - index,
            )
        )
    return new_battle_state(Board(5, 5), units, [ATTACK])


def give(state: BattleState, unit_id: str, status: StatusDef) -> None:
    state.unit(unit_id).statuses[status.id] = status.new_status("a")


def end_turn(state: BattleState) -> list[Event]:
    return execute_command(state, EndTurnCommand(actor_id=state.turn_state.unit_id))


def removed(unit_id: str, status_id: str, reason: RemovalReason) -> StatusRemovedEvent:
    return StatusRemovedEvent(unit_id=unit_id, status_id=status_id, reason=reason)


def test_end_of_turn_starts_the_next_one() -> None:
    state = battle("b")

    assert end_turn(state) == [
        TurnEndedEvent(unit_id="a"),
        TurnStartedEvent(unit_id="b"),
    ]


def test_poison_hits_at_each_turn_start_then_expires() -> None:
    state = battle("b")
    give(state, "b", POISON)

    first = end_turn(state)  # a -> b: first hit, 1 turn left
    assert state.unit("b").current_hp == 8
    assert state.unit("b").statuses["poison"].remaining_turns == 1
    damaged = first[2]
    assert isinstance(damaged, DamagedEvent)
    assert (damaged.source_id, damaged.target_id) == ("a", "b")

    end_turn(state)  # b -> a
    second = end_turn(state)  # a -> b: second hit, then it expires

    assert state.unit("b").current_hp == 6
    assert "poison" not in state.unit("b").statuses
    assert second[-1] == removed("b", "poison", RemovalReason.EXPIRED)


def test_one_turn_status_lasts_until_the_next_own_turn() -> None:
    state = battle("b")
    give(state, "a", GUARD)

    end_turn(state)  # a -> b
    assert "guard" in state.unit("a").statuses

    events = end_turn(state)  # b -> a

    assert "guard" not in state.unit("a").statuses
    assert events[-1] == removed("a", "guard", RemovalReason.EXPIRED)


def test_status_without_turn_limit_never_expires() -> None:
    state = battle("b")
    give(state, "b", BLESSING)

    for _ in range(6):
        end_turn(state)

    assert state.unit("b").statuses["blessing"].remaining_turns is None


def test_poison_knockout_at_turn_start_passes_the_turn() -> None:
    state = battle("b", "c")
    give(state, "b", POISON)
    state.unit("b").current_hp = 1

    events = end_turn(state)  # a -> b dies of poison -> c

    assert KOEvent(unit_id="b") in events
    assert events[-2:] == [TurnEndedEvent(unit_id="b"), TurnStartedEvent(unit_id="c")]
    assert state.turn_state.unit_id == "c"
    assert state.unit("b").statuses == {}


def test_poison_knockout_of_the_last_unit_ends_the_battle() -> None:
    state = battle("b")
    give(state, "b", POISON)
    state.unit("b").current_hp = 1

    events = end_turn(state)

    assert events[-1] == BattleEndedEvent(winner=Team.PLAYER)
    assert state.outcome == BattleOutcome(winner=Team.PLAYER)


def test_knockouts_in_a_row_at_turn_start_are_all_skipped() -> None:
    state = battle("b", "c", "d")
    for unit_id in ["b", "c"]:
        give(state, unit_id, POISON)
        state.unit(unit_id).current_hp = 1

    end_turn(state)  # a -> b dies -> c dies -> d

    assert state.turn_state.unit_id == "d"
    assert state.outcome is None


def test_mark_is_consumed_by_the_next_hit() -> None:
    state = battle("b")
    give(state, "b", MARK)

    events = execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    assert isinstance(events[0], DamagedEvent)
    assert events[1] == removed("b", "mark", RemovalReason.CONSUMED)
    assert "mark" not in state.unit("b").statuses


def test_first_turn_starts_like_any_other() -> None:
    state = battle("b")
    give(state, "a", POISON)

    events = begin_battle(state)

    assert events[0] == TurnStartedEvent(unit_id="a")
    assert state.unit("a").current_hp == 8
    assert state.turn_state.unit_id == "a"


def test_indirect_damage_does_not_consume_the_mark() -> None:
    state = battle("b")
    give(state, "b", POISON)
    give(state, "b", MARK)

    end_turn(state)  # a -> b: the poison hits "b"

    assert "mark" in state.unit("b").statuses


def test_next_hit_buff_is_consumed_by_the_hit_dealt() -> None:
    focus = StatusDef(
        id="focus",
        name="Focus",
        modifiers=(
            StatModifier(stat=Stat.OUTGOING_DAMAGE, op=ModifierOp.MULTIPLY, value=200),
        ),
        consumed_by=Trigger.HIT_DEALT,
    )
    state = battle("b")
    give(state, "a", focus)

    events = execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="attack", target_id="b")
    )

    damaged = events[0]
    assert isinstance(damaged, DamagedEvent)
    assert damaged.damage == 4  # ATTACK power 2, doubled
    assert events[1] == removed("a", "focus", RemovalReason.CONSUMED)
    assert "focus" not in state.unit("a").statuses
