"""Effects: the only objects that modify a battle state.

Actions resolve into effects; battle.apply_effects applies them in order. An
effect can return child effects, which are applied right after it, and events
reporting what it did.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.sim.board import BoardPosition
from src.sim.damage import DamageHit, compute_damage
from src.sim.events import (
    DamagedEvent,
    Event,
    HealedEvent,
    KOEvent,
    MovedEvent,
    StatusAppliedEvent,
    TurnEndedEvent,
)
from src.sim.skills import ApplyStatusDef, DamageDef, EffectDef, HealDef
from src.sim.state import BattleState, TurnState
from src.sim.timeline import next_unit_id, turn_delay

type EffectResult = tuple[list[Effect], list[Event]]
"""Child effects to apply next, in order, and the events an effect emitted."""


@dataclass(frozen=True, kw_only=True)
class Effect(ABC):
    """Base class of every effect."""

    @abstractmethod
    def apply(self, state: BattleState) -> EffectResult:
        """Modify the state.

        Args:
            state: The battle state to modify in place.

        Returns:
            The child effects and the events produced.
        """


@dataclass(frozen=True, kw_only=True)
class MoveEffect(Effect):
    """Place a unit on a cell, without checking the path.

    Attributes:
        unit_id: ID of the unit to move.
        destination: The cell the unit ends on.
    """

    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> EffectResult:
        """Move the unit and emit a MovedEvent."""
        unit = state.unit(self.unit_id)
        origin = unit.position
        unit.position = self.destination
        moved = MovedEvent(
            unit_id=self.unit_id, origin=origin, destination=self.destination
        )
        return [], [moved]


@dataclass(frozen=True, kw_only=True)
class DamageEffect(Effect):
    """Remove hit points from a unit; the only effect that deals damage.

    Attributes:
        hit: The damage to deal; the amount comes from damage.compute_damage.
    """

    hit: DamageHit

    def apply(self, state: BattleState) -> EffectResult:
        """Lower the target's HP, never below 0, and emit a DamagedEvent.

        A knocked out target is not affected, so a hit queued before its
        knockout does nothing.

        Returns:
            A KOEffect as child when the target reaches 0 HP, and the
            DamagedEvent; nothing if the target was already knocked out.
        """
        target = state.unit(self.hit.target_id)
        if not target.is_alive:
            return [], []
        result = compute_damage(state, self.hit)
        hp_before = target.current_hp
        target.current_hp = max(0, target.current_hp - result.final)
        damaged = DamagedEvent(
            source_id=self.hit.source_id,
            target_id=self.hit.target_id,
            damage=hp_before - target.current_hp,
            remaining_hp=target.current_hp,
            result=result,
        )
        children: list[Effect] = []
        if not target.is_alive:
            children.append(KOEffect(unit_id=self.hit.target_id))
        return children, [damaged]


@dataclass(frozen=True, kw_only=True)
class HealEffect(Effect):
    """Restore a share of a unit's maximum hit points.

    Knocked out units are not affected: healing never brings a unit back.

    Attributes:
        source_id: ID of the unit healing.
        target_id: ID of the unit to heal.
        max_hp_percent: Percentage of the target's max_hp to restore.
    """

    source_id: str
    target_id: str
    max_hp_percent: int

    def apply(self, state: BattleState) -> EffectResult:
        """Raise the target's HP, never above max_hp, and emit a HealedEvent.

        The amount is max_hp_percent of max_hp, rounded down.

        Returns:
            No child effects; a HealedEvent, or no events when the target is
            knocked out.
        """
        target = state.unit(self.target_id)
        if not target.is_alive:
            return [], []
        hp_before = target.current_hp
        amount = self.max_hp_percent * target.base_stats.max_hp // 100
        target.current_hp = min(target.base_stats.max_hp, hp_before + amount)
        healed = HealedEvent(
            source_id=self.source_id,
            target_id=self.target_id,
            amount_healed=target.current_hp - hp_before,
            remaining_hp=target.current_hp,
        )
        return [], [healed]


@dataclass(frozen=True, kw_only=True)
class KOEffect(Effect):
    """Take a knocked out unit out of the turn order and clear its statuses.

    The unit stays on the board and keeps occupying its cell.

    Attributes:
        unit_id: ID of the knocked out unit.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Remove the unit from next_turn_time and its statuses; emit a KOEvent."""
        state.next_turn_time.pop(self.unit_id, None)
        state.unit(self.unit_id).statuses.clear()
        return [], [KOEvent(unit_id=self.unit_id)]


@dataclass(frozen=True, kw_only=True)
class SpendMoveEffect(Effect):
    """Mark the current turn's move as spent.

    Attributes:
        unit_id: ID of the unit whose move is spent.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Set turn_state.has_moved; emit no events."""
        state.turn_state.has_moved = True
        return [], []


@dataclass(frozen=True, kw_only=True)
class SpendActionEffect(Effect):
    """Mark the current turn's action as spent.

    Attributes:
        unit_id: ID of the unit whose action is spent.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Set turn_state.has_acted; emit no events."""
        state.turn_state.has_acted = True
        return [], []


@dataclass(frozen=True, kw_only=True)
class EndTurnEffect(Effect):
    """End a unit's turn and start the next one.

    Attributes:
        unit_id: ID of the unit ending its turn.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Schedule the unit's next turn, then start the turn of the next unit.

        The unit's next turn comes turn_delay ticks after its current
        scheduled time; a knocked out unit, already out of the timeline, is
        not scheduled again. The new turn starts with no resources spent.

        Returns:
            No child effects and a TurnEndedEvent.
        """
        unit = state.unit(self.unit_id)
        if unit.is_alive:
            state.next_turn_time[self.unit_id] += turn_delay(unit)
        next_id = next_unit_id(state.units, state.next_turn_time)
        state.turn_state = TurnState(unit_id=next_id)
        return [], [TurnEndedEvent(unit_id=self.unit_id)]


@dataclass(frozen=True, kw_only=True)
class ApplyStatusEffect(Effect):
    """Put a status on a unit.

    Attributes:
        source_id: ID of the unit applying the status.
        target_id: ID of the unit receiving it.
        status_id: ID of a status in the battle's catalog.
    """

    source_id: str
    target_id: str
    status_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Give the target a fresh instance of the status.

        A status of the same kind already on the target is replaced. A knocked
        out target receives nothing.

        Returns:
            No child effects, and a StatusAppliedEvent unless the target is
            knocked out.
        """
        target = state.unit(self.target_id)
        if not target.is_alive:
            return [], []
        status = state.status_def(self.status_id).new_status(self.source_id)
        target.statuses[self.status_id] = status
        event = StatusAppliedEvent(
            source_id=self.source_id,
            target_id=self.target_id,
            status_id=self.status_id,
        )
        return [], [event]


def effects_from_def(
    effect_def: EffectDef, actor_id: str, target_id: str
) -> list[Effect]:
    """Turn one effect description of a skill into effects for a specific use.

    Args:
        effect_def: The effect description from the skill definition.
        actor_id: ID of the unit using the skill.
        target_id: ID of the chosen target.

    Returns:
        The effects that apply the description to these units.

    Raises:
        TypeError: If the type of effect_def is not supported.
    """
    match effect_def:
        case DamageDef(amount=amount):
            hit = DamageHit(source_id=actor_id, target_id=target_id, base=amount)
            return [DamageEffect(hit=hit)]
        case HealDef(max_hp_percent=percent):
            heal = HealEffect(
                source_id=actor_id, target_id=target_id, max_hp_percent=percent
            )
            return [heal]
        case ApplyStatusDef(status_id=status_id):
            apply_status = ApplyStatusEffect(
                source_id=actor_id, target_id=target_id, status_id=status_id
            )
            return [apply_status]
        case _:
            raise TypeError(
                f"Unsupported effect definition: {type(effect_def).__name__}"
            )
