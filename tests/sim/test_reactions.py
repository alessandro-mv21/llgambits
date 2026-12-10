import pytest

from src.sim.battle import begin_battle, execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand, UseSkillCommand
from src.sim.conditions import HasStatus, Subject
from src.sim.events import (
    APGainedEvent,
    Event,
    HealedEvent,
    ReactionFiredEvent,
    StatusAppliedEvent,
)
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.passives import PassiveDef, Reaction, ReactionEffect, ReactionTrigger
from src.sim.skills import (
    ApplyStatusDef,
    Area,
    AreaShape,
    CreateZoneDef,
    DamageDef,
    GainAPDef,
    HealDef,
    MaxHpDamageDef,
    Relation,
    SkillDef,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef, Trigger
from src.sim.testing import ATTACK, create_test_unit, effects_on
from src.sim.unit import BattleUnit, Team

MARK = StatusDef(
    id="mark",
    name="Mark",
    modifiers=(
        StatModifier(stat=Stat.INCOMING_DAMAGE, op=ModifierOp.MULTIPLY, value=200),
    ),
    consumed_by=Trigger.HIT_RECEIVED,
)
BURN = StatusDef(id="burn", name="Burn")
POISON = StatusDef(
    id="poison", name="Poison", periodic=(MaxHpDamageDef(max_hp_percent=10),)
)
SWEEP = SkillDef(
    id="sweep",
    name="Sweep",
    max_distance=1,
    area=Area(shape=AreaShape.BALL, radius=1),
    effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=1)),
)


def passive(*reactions: Reaction) -> PassiveDef:
    return PassiveDef(id="test_passive", name="Test passive", reactions=reactions)


def to_bearer(effect) -> ReactionEffect:
    return ReactionEffect(to=Subject.BEARER, effect=effect)


def to_other(effect) -> ReactionEffect:
    return ReactionEffect(to=Subject.OTHER, effect=effect)


ENERGISING_PAIN = passive(
    Reaction(
        trigger=ReactionTrigger.HIT_RECEIVED,
        effects=(to_bearer(GainAPDef(amount=1)),),
    )
)
BURNING_MARK = passive(
    Reaction(
        trigger=ReactionTrigger.HIT_DEALT,
        condition=HasStatus(subject=Subject.OTHER, status_id="mark"),
        effects=(to_other(ApplyStatusDef(status_id="burn", turns=3)),),
    )
)
HEALING_FIRE = passive(
    Reaction(
        trigger=ReactionTrigger.HIT_DEALT,
        condition=HasStatus(subject=Subject.OTHER, status_id="burn"),
        effects=(to_bearer(HealDef(max_hp_percent=25)),),
        once_per_turn=True,
    )
)


def battle(*extra: BattleUnit) -> BattleState:
    # "a" acts first, next to "b"; both have 100 max HP and 10 AP
    return new_battle_state(
        Board(4, 3),
        [
            create_test_unit(
                BoardPosition(0, 1),
                unit_id="a",
                max_hp=100,
                speed=120,
                skill_ids=("attack", "sweep"),
            ),
            create_test_unit(
                BoardPosition(1, 1), unit_id="b", team=Team.OPPONENT, max_hp=100
            ),
            *extra,
        ],
        [ATTACK, SWEEP],
        [MARK, BURN, POISON],
    )


def use(state: BattleState, skill_id: str, x: int = 1, y: int = 1) -> list[Event]:
    actor = state.turn_state.unit_id
    command = UseSkillCommand(
        actor_id=actor, skill_id=skill_id, aim=BoardPosition(x, y)
    )
    return execute_command(state, command)


def fired(events: list[Event]) -> list[str]:
    return [e.unit_id for e in events if isinstance(e, ReactionFiredEvent)]


def test_battle_start_reaction_fires_before_the_first_turn() -> None:
    state = battle()
    state.unit("b").passives = (
        passive(
            Reaction(
                trigger=ReactionTrigger.BATTLE_START,
                effects=(to_bearer(ApplyStatusDef(status_id="burn", turns=None)),),
            )
        ),
    )

    events = begin_battle(state)

    assert events[:2] == [
        ReactionFiredEvent(unit_id="b", passive_id="test_passive"),
        StatusAppliedEvent(source_id="b", target_id="b", status_id="burn"),
    ]
    assert "burn" in state.unit("b").statuses


def test_hit_received_reaction_gives_ap_to_the_bearer() -> None:
    state = battle()
    state.unit("b").passives = (ENERGISING_PAIN,)
    state.unit("b").current_ap = 0

    events = use(state, "attack")

    assert fired(events) == ["b"]
    assert state.unit("b").current_ap == 1
    assert APGainedEvent(unit_id="b", amount=1, remaining_ap=1) in events


def test_condition_sees_the_status_the_hit_consumes() -> None:
    state = battle()
    state.unit("a").passives = (BURNING_MARK,)
    state.unit("b").add_status(MARK.new_status("a", turns=None))

    use(state, "attack")

    assert "mark" not in state.unit("b").statuses
    assert state.unit("b").statuses["burn"].remaining_turns == 3
    assert state.unit("b").statuses["burn"].source_id == "a"


def test_reaction_does_not_fire_when_its_condition_fails() -> None:
    state = battle()
    state.unit("a").passives = (BURNING_MARK,)

    events = use(state, "attack")

    assert fired(events) == []
    assert "burn" not in state.unit("b").statuses


def test_once_per_turn_reaction_fires_once_for_many_hits() -> None:
    other = create_test_unit(
        BoardPosition(1, 2), unit_id="c", team=Team.OPPONENT, max_hp=100
    )
    state = battle(other)
    state.unit("a").passives = (HEALING_FIRE,)
    state.unit("a").current_hp = 10
    for target in ("b", "c"):
        state.unit(target).add_status(BURN.new_status("a", turns=None))

    events = use(state, "sweep")

    assert fired(events) == ["a"]
    healed = [e.amount_healed for e in events if isinstance(e, HealedEvent)]
    assert healed == [25]


def test_once_per_turn_reaction_fires_again_in_a_later_turn() -> None:
    state = battle()
    state.unit("a").passives = (HEALING_FIRE,)
    state.unit("b").add_status(BURN.new_status("a", turns=None))
    use(state, "attack")
    execute_command(state, EndTurnCommand(actor_id="a"))
    execute_command(state, EndTurnCommand(actor_id="b"))

    events = use(state, "attack")

    assert fired(events) == ["a"]


def test_knocked_out_bearer_does_not_react() -> None:
    state = battle()
    state.unit("b").passives = (ENERGISING_PAIN,)
    state.unit("b").current_hp = 1
    state.unit("b").current_ap = 0

    events = use(state, "attack")

    assert fired(events) == []
    assert state.unit("b").current_ap == 0


def test_reaction_damage_is_not_a_hit_and_triggers_no_reaction() -> None:
    # "b" strikes back at whoever hits it; "a" would gain AP when hit
    thorns = passive(
        Reaction(
            trigger=ReactionTrigger.HIT_RECEIVED,
            effects=(to_other(MaxHpDamageDef(max_hp_percent=10)),),
        )
    )
    state = battle()
    state.unit("a").passives = (ENERGISING_PAIN,)
    state.unit("b").passives = (thorns,)
    state.unit("a").current_ap = 0

    events = use(state, "attack")

    assert fired(events) == ["b"]
    assert state.unit("a").current_hp == 90
    assert state.unit("a").current_ap == 0


def test_indirect_damage_triggers_no_hit_reaction() -> None:
    state = battle()
    state.unit("b").passives = (ENERGISING_PAIN,)
    state.unit("b").add_status(POISON.new_status("a", turns=None))
    state.unit("b").current_ap = 0

    events = execute_command(state, EndTurnCommand(actor_id="a"))  # poison ticks

    assert state.unit("b").current_hp == 90
    assert fired(events) == []


def test_reaction_needs_an_effect() -> None:
    with pytest.raises(ValueError):
        Reaction(trigger=ReactionTrigger.HIT_DEALT, effects=())


def test_reaction_without_a_hit_cannot_affect_the_other_unit() -> None:
    with pytest.raises(ValueError):
        Reaction(
            trigger=ReactionTrigger.BATTLE_START,
            effects=(to_other(GainAPDef(amount=1)),),
        )


def test_reaction_cannot_act_on_cells() -> None:
    with pytest.raises(ValueError):
        to_bearer(CreateZoneDef(zone_id="fire", turns=1))


def test_battle_rejects_a_passive_naming_an_unknown_status() -> None:
    unit = create_test_unit(BoardPosition(0, 0), unit_id="a")
    unit.passives = (BURNING_MARK,)
    enemy = create_test_unit(BoardPosition(1, 0), unit_id="b", team=Team.OPPONENT)

    with pytest.raises(ValueError, match="burn"):
        new_battle_state(Board(2, 1), [unit, enemy], [], [])
