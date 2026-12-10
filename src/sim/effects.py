"""Effects: the only objects that modify a battle state.

Actions resolve into effects; battle.apply_effects applies them in order. An
effect can return child effects, which are applied right after it, and events
reporting what it did.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, replace

from src.sim.board import BoardPosition
from src.sim.conditions import HitContext, Subject
from src.sim.damage import DamageHit, DamageKind, compute_damage, draw_roll
from src.sim.events import (
    APGainedEvent,
    APSpentEvent,
    DamagedEvent,
    Event,
    HealedEvent,
    HpCappedEvent,
    HpLostEvent,
    KOEvent,
    MovedEvent,
    ReactionFiredEvent,
    RemovalReason,
    StatusAppliedEvent,
    StatusRemovedEvent,
    TurnEndedEvent,
    TurnStartedEvent,
    ZoneCreatedEvent,
    ZoneRemovedEvent,
)
from src.sim.modifiers import Stat
from src.sim.passives import ReactionTrigger
from src.sim.skills import (
    ApplyStatusDef,
    CellEffectDef,
    CreateZoneDef,
    DamageDef,
    EffectDef,
    GainAPDef,
    HealDef,
    LoseHpDef,
    MaxHpDamageDef,
    RemoveStatusDef,
)
from src.sim.state import BattleState, TurnState
from src.sim.statuses import Trigger, longer_turns
from src.sim.timeline import next_unit_id, turn_delay
from src.sim.unit import BattleUnit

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
    """Place a unit on a cell, without checking how it gets there.

    A move along a path is one MoveEffect per step.

    Attributes:
        unit_id: ID of the unit to move.
        destination: The cell the unit ends on.
    """

    unit_id: str
    destination: BoardPosition

    def apply(self, state: BattleState) -> EffectResult:
        """Move the unit, emit a MovedEvent and trigger the zone it enters.

        A knocked out unit is not moved, so the rest of a path stops where
        the unit was knocked out. The on_enter effects of the zone on the
        destination are applied as children, before the next step: crossing
        three cells of a zone triggers it three times.

        Returns:
            The on_enter effects of the zone on the destination, if any,
            indirect, with the zone's source as actor and the unit as target;
            and a MovedEvent. Nothing if the unit is knocked out.
        """
        unit = state.unit(self.unit_id)
        if not unit.is_alive:
            return [], []
        origin = unit.position
        unit.position = self.destination
        moved = MovedEvent(
            unit_id=self.unit_id, origin=origin, destination=self.destination
        )
        children = _on_enter_effects(state, self.destination, self.unit_id)
        return children, [moved]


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
        knockout does nothing and draws nothing. The random part of a direct
        hit is drawn from the battle's dice when the hit is applied. A direct
        hit then fires the reactions of the source to HIT_DEALT and those of
        the target to HIT_RECEIVED, whose conditions see the statuses as they
        were when the hit landed; then it consumes the statuses of the target
        whose consumed_by is HIT_RECEIVED and those of the source whose
        consumed_by is HIT_DEALT: they still applied to this hit.

        Returns:
            A KOEffect as child when the target reaches 0 HP, followed by the
            effects of the reactions; the DamagedEvent, a ReactionFiredEvent
            per reaction and a StatusRemovedEvent per consumed status.
            Nothing if the target was already knocked out.
        """
        target = state.unit(self.hit.target_id)
        if not target.is_alive:
            return [], []
        result = compute_damage(state, self.hit, draw_roll(state, self.hit))
        hp_before = target.current_hp
        target.current_hp = max(0, target.current_hp - result.final)
        events: list[Event] = [
            DamagedEvent(
                source_id=self.hit.source_id,
                target_id=self.hit.target_id,
                damage=hp_before - target.current_hp,
                remaining_hp=target.current_hp,
                element=self.hit.element,
                result=result,
            )
        ]
        children: list[Effect] = []
        if not target.is_alive:
            children.append(KOEffect(unit_id=self.hit.target_id))
        # a direct hit always has a source: DamageHit checks it
        if self.hit.kind == DamageKind.DIRECT and self.hit.source_id is not None:
            for bearer_id, trigger, seen in (
                (
                    self.hit.source_id,
                    ReactionTrigger.HIT_DEALT,
                    self.hit.seen_by_source(state),
                ),
                (
                    self.hit.target_id,
                    ReactionTrigger.HIT_RECEIVED,
                    self.hit.seen_by_target(state),
                ),
            ):
                reaction_effects, reaction_events = fire_reactions(
                    state, bearer_id, trigger, seen
                )
                children.extend(reaction_effects)
                events.extend(reaction_events)
            events.extend(
                _consume_statuses(state, self.hit.target_id, Trigger.HIT_RECEIVED)
            )
            events.extend(
                _consume_statuses(state, self.hit.source_id, Trigger.HIT_DEALT)
            )
        return children, events


def fire_reactions(
    state: BattleState,
    bearer_id: str,
    trigger: ReactionTrigger,
    hit: HitContext | None,
) -> EffectResult:
    """Fire the reactions of a unit's passives to a trigger.

    A knocked out unit does not react. A reaction fires when its condition
    holds for the unit and the hit, unless it is limited to once per turn and
    already fired in this turn. Its effects are built as indirect, with the
    unit as source; those meant for the other unit of the hit are left out
    when the hit has none.

    Args:
        state: The battle state; the turn records the reactions limited to
            once per turn that fire.
        bearer_id: ID of the unit whose passives react.
        trigger: What happened to the unit.
        hit: The hit seen from the unit, for HIT_DEALT and HIT_RECEIVED;
            None for a trigger without a hit.

    Returns:
        The effects of every reaction that fires, in the order of the
        passives and of their reactions, and a ReactionFiredEvent for each.
    """
    bearer = state.unit(bearer_id)
    if not bearer.is_alive:
        return [], []
    effects: list[Effect] = []
    events: list[Event] = []
    fired = state.turn_state.fired_reactions
    for passive in bearer.passives:
        for index, reaction in enumerate(passive.reactions):
            key = (bearer_id, passive.id, index)
            if reaction.trigger != trigger or (reaction.once_per_turn and key in fired):
                continue
            if reaction.condition is not None and not reaction.condition.holds(
                bearer, hit
            ):
                continue
            if reaction.once_per_turn:
                fired.add(key)
            events.append(ReactionFiredEvent(unit_id=bearer_id, passive_id=passive.id))
            for reaction_effect in reaction.effects:
                match reaction_effect.to:
                    case Subject.BEARER:
                        recipient = bearer
                    case Subject.OTHER:
                        recipient = None if hit is None else hit.other
                if recipient is None:
                    continue
                effects.extend(
                    effects_from_def(
                        reaction_effect.effect,
                        bearer_id,
                        recipient.id,
                        damage_kind=DamageKind.INDIRECT,
                    )
                )
    return effects, events


@dataclass(frozen=True, kw_only=True)
class StartBattleEffect(Effect):
    """Fire the reactions of every unit to the start of the battle."""

    def apply(self, state: BattleState) -> EffectResult:
        """Fire the BATTLE_START reactions of the units, in the state's order.

        Returns:
            The effects of the reactions as children, and a
            ReactionFiredEvent per reaction.
        """
        effects: list[Effect] = []
        events: list[Event] = []
        for unit_id in state.units:
            unit_effects, unit_events = fire_reactions(
                state, unit_id, ReactionTrigger.BATTLE_START, None
            )
            effects.extend(unit_effects)
            events.extend(unit_events)
        return effects, events


def _capped_events(unit: BattleUnit, hp_lost: int) -> list[Event]:
    """Report HP lost to a lower max HP, if any.

    Args:
        unit: The unit whose statuses just changed.
        hp_lost: HP it lost, as returned by its status methods.

    Returns:
        An HpCappedEvent, or nothing when no HP was lost.
    """
    if hp_lost == 0:
        return []
    return [
        HpCappedEvent(unit_id=unit.id, hp_lost=hp_lost, remaining_hp=unit.current_hp)
    ]


def _consume_statuses(
    state: BattleState, unit_id: str, trigger: Trigger
) -> list[Event]:
    """Remove a unit's statuses that the trigger consumes.

    Args:
        state: The battle state to modify in place.
        unit_id: ID of the unit.
        trigger: The event that just happened to the unit.

    Returns:
        A StatusRemovedEvent with reason CONSUMED per removed status, each
        followed by an HpCappedEvent if the removal lowered the max HP below
        the current HP.
    """
    unit = state.unit(unit_id)
    events: list[Event] = []
    for status_id, status in list(unit.statuses.items()):
        if status.definition.consumed_by == trigger:
            events.extend(_remove_status(unit, status_id, RemovalReason.CONSUMED))
    return events


def _remove_status(
    unit: BattleUnit, status_id: str, reason: RemovalReason
) -> list[Event]:
    """Remove one of a unit's statuses and report it.

    Args:
        unit: The unit carrying the status.
        status_id: ID of the definition of one of its active statuses.
        reason: Why the status is removed.

    Returns:
        A StatusRemovedEvent, followed by an HpCappedEvent if the removal
        lowered the max HP below the current HP.
    """
    hp_lost = unit.remove_status(status_id)
    removed = StatusRemovedEvent(unit_id=unit.id, status_id=status_id, reason=reason)
    return [removed, *_capped_events(unit, hp_lost)]


@dataclass(frozen=True, kw_only=True)
class HealEffect(Effect):
    """Restore a share of a unit's maximum hit points.

    Knocked out units are not affected: healing never brings a unit back.

    Attributes:
        source_id: ID of the unit healing; None for a zone without a source.
        target_id: ID of the unit to heal.
        max_hp_percent: Percentage of the target's max_hp to restore.
    """

    source_id: str | None
    target_id: str
    max_hp_percent: int

    def apply(self, state: BattleState) -> EffectResult:
        """Raise the target's HP, never above its max HP, and emit a HealedEvent.

        The amount is max_hp_percent of the target's effective max HP, rounded
        down.

        Returns:
            No child effects; a HealedEvent, or no events when the target is
            knocked out.
        """
        target = state.unit(self.target_id)
        if not target.is_alive:
            return [], []
        hp_before = target.current_hp
        max_hp = target.stat(Stat.MAX_HP)
        amount = self.max_hp_percent * max_hp // 100
        target.current_hp = min(max_hp, hp_before + amount)
        healed = HealedEvent(
            source_id=self.source_id,
            target_id=self.target_id,
            amount_healed=target.current_hp - hp_before,
            remaining_hp=target.current_hp,
        )
        return [], [healed]


@dataclass(frozen=True, kw_only=True)
class LoseHpEffect(Effect):
    """Remove a share of a unit's maximum hit points, without the damage formula.

    It is not a hit: it does not consume statuses. Knocked out units are not
    affected.

    Attributes:
        source_id: ID of the unit whose skill or status removes the HP; None
            for a zone without a source.
        target_id: ID of the unit losing the HP.
        max_hp_percent: Percentage of the target's max_hp to remove.
    """

    source_id: str | None
    target_id: str
    max_hp_percent: int

    def apply(self, state: BattleState) -> EffectResult:
        """Lower the target's HP, never below 0, and emit an HpLostEvent.

        The amount is max_hp_percent of the target's effective max HP, rounded
        down.

        Returns:
            A KOEffect as child when the target reaches 0 HP; an HpLostEvent,
            or no events when the target is knocked out.
        """
        target = state.unit(self.target_id)
        if not target.is_alive:
            return [], []
        hp_before = target.current_hp
        amount = self.max_hp_percent * target.stat(Stat.MAX_HP) // 100
        target.current_hp = max(0, hp_before - amount)
        lost = HpLostEvent(
            source_id=self.source_id,
            target_id=self.target_id,
            hp_lost=hp_before - target.current_hp,
            remaining_hp=target.current_hp,
        )
        children: list[Effect] = []
        if not target.is_alive:
            children.append(KOEffect(unit_id=self.target_id))
        return children, [lost]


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
        state.unit(self.unit_id).clear_statuses()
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
class EndingTurnEffect(Effect):
    """Mark the current turn as ending; resolve_consequences then passes it on.

    Attributes:
        unit_id: ID of the unit whose turn is ending.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Set turn_state.is_ending; emit no events."""
        state.turn_state.is_ending = True
        return [], []


@dataclass(frozen=True, kw_only=True)
class EndTurnEffect(Effect):
    """End a unit's turn and choose the next unit, whose turn then starts.

    Attributes:
        unit_id: ID of the unit ending its turn.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Schedule the unit's next turn, then pass the turn to the next unit.

        The unit's next turn comes turn_delay ticks after its current
        scheduled time; a knocked out unit, already out of the timeline, is
        not scheduled again. The new turn starts with no resources spent.

        Returns:
            A StartTurnEffect for the next unit, and a TurnEndedEvent.
        """
        unit = state.unit(self.unit_id)
        if unit.is_alive:
            state.next_turn_time[self.unit_id] += turn_delay(unit)
        next_id = next_unit_id(state.units, state.next_turn_time)
        state.turn_state = TurnState(unit_id=next_id)
        return [StartTurnEffect(unit_id=next_id)], [
            TurnEndedEvent(unit_id=self.unit_id)
        ]


@dataclass(frozen=True, kw_only=True)
class ApplyStatusEffect(Effect):
    """Put a status on a unit.

    Attributes:
        source_id: ID of the unit applying the status; None for a zone
            without a source.
        target_id: ID of the unit receiving it.
        status_id: ID of a status in the battle's catalog.
        turns: How many starts of the target's turns the status lasts; None
            for no limit.
    """

    source_id: str | None
    target_id: str
    status_id: str
    turns: int | None

    def apply(self, state: BattleState) -> EffectResult:
        """Give the target a fresh instance of the status.

        A status of the same kind already on the target is replaced by one
        from the new source that lasts the longer of the turns it had left
        and turns. A knocked out target receives nothing.

        Returns:
            No child effects; a StatusAppliedEvent, followed by an
            HpCappedEvent if the status lowered the max HP below the current
            HP. No events if the target is knocked out.
        """
        target = state.unit(self.target_id)
        if not target.is_alive:
            return [], []
        turns = self.turns
        if old := target.statuses.get(self.status_id):
            turns = longer_turns(old.remaining_turns, turns)
        status = state.status_def(self.status_id).new_status(self.source_id, turns)
        hp_lost = target.add_status(status)
        event = StatusAppliedEvent(
            source_id=self.source_id,
            target_id=self.target_id,
            status_id=self.status_id,
        )
        return [], [event, *_capped_events(target, hp_lost)]


@dataclass(frozen=True, kw_only=True)
class RemoveStatusEffect(Effect):
    """Remove a status from a unit, if it has one of that kind.

    Attributes:
        target_id: ID of the unit losing the status.
        status_id: ID of a status in the battle's catalog.
    """

    target_id: str
    status_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Remove the status with reason CONSUMED.

        A unit without the status, knocked out units included since they
        have no statuses, is not affected.

        Returns:
            No child effects; a StatusRemovedEvent, followed by an
            HpCappedEvent if the removal lowered the max HP below the current
            HP. No events if the unit did not have the status.
        """
        target = state.unit(self.target_id)
        if self.status_id not in target.statuses:
            return [], []
        return [], _remove_status(target, self.status_id, RemovalReason.CONSUMED)


@dataclass(frozen=True, kw_only=True)
class AdvanceStatusesEffect(Effect):
    """Count one turn off a unit's statuses, removing those that run out.

    Attributes:
        unit_id: ID of the unit whose turn is starting.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Lower remaining_turns of every status with a turn limit.

        Statuses without a turn limit are left as they are. A knocked out
        unit has no statuses, so nothing happens.

        Returns:
            No child effects, and a StatusRemovedEvent with reason EXPIRED for
            every status that reached 0 turns, each followed by an
            HpCappedEvent if its end lowered the max HP below the current HP.
        """
        unit = state.unit(self.unit_id)
        events: list[Event] = []
        for status_id, status in list(unit.statuses.items()):
            if status.remaining_turns is None:
                continue
            remaining = status.remaining_turns - 1
            if remaining <= 0:
                events.extend(_remove_status(unit, status_id, RemovalReason.EXPIRED))
            else:
                unit.add_status(replace(status, remaining_turns=remaining))
        return [], events


@dataclass(frozen=True, kw_only=True)
class StartTurnEffect(Effect):
    """Start a unit's turn: zones count down, then its statuses act.

    Attributes:
        unit_id: ID of the unit whose turn starts.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Count the turn and queue what happens at its start.

        In order: the zones lose a turn, so one that runs out does not act;
        the unit gains its action points, so a unit knocked out by a periodic
        effect has already received them; the periodic effects of each status
        apply, in status order, with the unit that applied the status as
        source and the bearer as target; last, the statuses count down. The
        zone under the unit acts at the end of the turn instead, see
        EndTurnCommand.

        Returns:
            An AdvanceZonesEffect, a GainAPEffect for the unit's effective
            ap_per_turn, the periodic effects and an AdvanceStatusesEffect;
            and a TurnStartedEvent.
        """
        state.turns_passed += 1
        unit = state.unit(self.unit_id)
        effects: list[Effect] = [
            AdvanceZonesEffect(),
            GainAPEffect(unit_id=self.unit_id, amount=unit.stat(Stat.AP_PER_TURN)),
        ]
        for status in unit.statuses.values():
            for definition in status.definition.periodic:
                effects.extend(
                    effects_from_def(
                        definition,
                        status.source_id,
                        self.unit_id,
                        damage_kind=DamageKind.INDIRECT,
                    )
                )
        effects.append(AdvanceStatusesEffect(unit_id=self.unit_id))
        return effects, [TurnStartedEvent(unit_id=self.unit_id)]


@dataclass(frozen=True, kw_only=True)
class AdvanceZonesEffect(Effect):
    """Count one turn off every zone on the board, removing those that run out."""

    def apply(self, state: BattleState) -> EffectResult:
        """Lower remaining_turns of every zone with a turn limit.

        Zones without a turn limit are left as they are.

        Returns:
            No child effects, and a ZoneRemovedEvent for every zone that
            reached 0 turns, in board order.
        """
        events: list[Event] = []
        for cell, zone in list(state.zones.items()):
            if zone.remaining_turns is None:
                continue
            remaining = zone.remaining_turns - 1
            if remaining <= 0:
                del state.zones[cell]
                events.append(ZoneRemovedEvent(cell=cell, zone_id=zone.definition.id))
            else:
                state.zones[cell] = replace(zone, remaining_turns=remaining)
        return [], events


@dataclass(frozen=True, kw_only=True)
class ZoneStayEffect(Effect):
    """Apply the on_stay effects of the zone under a unit.

    The zone is looked up when this effect applies, not when it is queued,
    so it sees the board as the effects before it left it.

    Attributes:
        unit_id: ID of the unit on the zone.
    """

    unit_id: str

    def apply(self, state: BattleState) -> EffectResult:
        """Queue the on_stay effects of the zone on the unit's cell.

        Returns:
            The zone's on_stay effects as children, indirect, with the zone's
            source as actor and the unit as target; no events. Nothing if the
            unit is knocked out or not on a zone.
        """
        unit = state.unit(self.unit_id)
        zone = state.zones.get(unit.position)
        if zone is None or not unit.is_alive:
            return [], []
        effects: list[Effect] = []
        for definition in zone.definition.on_stay:
            effects.extend(
                effects_from_def(
                    definition,
                    zone.source_id,
                    self.unit_id,
                    damage_kind=DamageKind.INDIRECT,
                )
            )
        return effects, []


@dataclass(frozen=True, kw_only=True)
class SpendAPEffect(Effect):
    """Subtract action points from a unit.

    Attributes:
        unit_id: ID of the unit spending the action points.
        amount: How many action points to spend; the unit must have at
            least this many.
    """

    unit_id: str
    amount: int

    def apply(self, state: BattleState) -> EffectResult:
        """Lower the unit's current_ap by amount.

        Returns:
            No effects, and an APSpentEvent.
        """
        unit = state.unit(self.unit_id)
        unit.current_ap -= self.amount
        return [], [
            APSpentEvent(
                unit_id=self.unit_id, amount=self.amount, remaining_ap=unit.current_ap
            )
        ]


@dataclass(frozen=True, kw_only=True)
class GainAPEffect(Effect):
    """Give action points to a unit, up to its max_ap.

    Attributes:
        unit_id: ID of the unit receiving the action points.
        amount: How many action points to give at most.
    """

    unit_id: str
    amount: int

    def apply(self, state: BattleState) -> EffectResult:
        """Raise the unit's current_ap by amount, without exceeding max_ap.

        Returns:
            No effects; an APGainedEvent with the points actually gained, or
            no event if the unit gained none.
        """
        unit = state.unit(self.unit_id)
        if not unit.is_alive:
            return [], []
        gained = min(self.amount, unit.base_stats.max_ap - unit.current_ap)
        if gained <= 0:
            return [], []
        unit.current_ap += gained
        return [], [
            APGainedEvent(
                unit_id=self.unit_id, amount=gained, remaining_ap=unit.current_ap
            )
        ]


def _on_enter_effects(
    state: BattleState, cell: BoardPosition, unit_id: str
) -> list[Effect]:
    """Build the on_enter effects of the zone on a cell for a unit.

    Args:
        state: The battle state.
        cell: The cell the unit enters, or where a zone appears under it.
        unit_id: ID of the unit.

    Returns:
        The zone's on_enter effects, indirect, with the zone's source as
        actor and the unit as target; empty if the cell has no zone.
    """
    zone = state.zones.get(cell)
    if zone is None:
        return []
    effects: list[Effect] = []
    for definition in zone.definition.on_enter:
        effects.extend(
            effects_from_def(
                definition, zone.source_id, unit_id, damage_kind=DamageKind.INDIRECT
            )
        )
    return effects


@dataclass(frozen=True, kw_only=True)
class CreateZoneEffect(Effect):
    """Put a zone on a cell, replacing the one there, if any.

    Attributes:
        source_id: ID of the unit creating the zone; None for no source.
        cell: The cell of the zone; never an obstacle.
        zone_id: ID of a zone in the battle's catalog.
        turns: How many turn starts, of any unit, the zone lasts; None for no
            limit.
    """

    source_id: str | None
    cell: BoardPosition
    zone_id: str
    turns: int | None

    def apply(self, state: BattleState) -> EffectResult:
        """Put a fresh zone on the cell and trigger it on the unit there.

        The replaced zone, if any, is gone without acting. The unit on the
        cell, knocked out or not, gets the new zone's on_enter effects, as if
        it had entered the cell; each effect decides what a knocked out unit
        takes, so a zone could one day revive.

        Returns:
            The on_enter effects of the zone for the unit on the cell, if
            any; and a ZoneCreatedEvent.

        Raises:
            ValueError: If the cell is an obstacle.
        """
        if state.board.is_blocked(self.cell):
            raise ValueError(f"Cannot create a zone on the obstacle at {self.cell}.")
        old_zone = state.zones.get(self.cell)
        definition = state.zone_defs[self.zone_id]
        state.zones[self.cell] = definition.new_zone(self.source_id, self.turns)
        created = ZoneCreatedEvent(
            cell=self.cell,
            zone_id=self.zone_id,
            source_id=self.source_id,
            replaced_id=old_zone.definition.id if old_zone else None,
        )
        unit = state.unit_at(self.cell)
        children = _on_enter_effects(state, self.cell, unit.id) if unit else []
        return children, [created]


def effects_from_def(
    effect_def: EffectDef,
    actor_id: str | None,
    target_id: str,
    *,
    damage_kind: DamageKind,
    skill_id: str | None = None,
) -> list[Effect]:
    """Turn one effect description into effects for a specific use.

    Args:
        effect_def: The effect description, from a skill or a status.
        actor_id: ID of the unit using the skill, or that applied the status;
            None for effects of a zone without a source, which cannot deal
            DamageDef damage.
        target_id: ID of the unit the effect goes to: one of its recipients
            in a skill (see SkillEffect), the status's bearer or the unit on
            the zone's cell.
        damage_kind: The kind of the damage this use deals: DIRECT from a
            skill, INDIRECT from a status. Ignored by effects that deal none.
        skill_id: ID of the skill being used; None outside a skill. Recorded
            in the hits, for the conditions that look at the skill.

    Returns:
        The effects that apply the description to these units.

    Raises:
        TypeError: If the type of effect_def is not supported.
    """
    match effect_def:
        case DamageDef() | MaxHpDamageDef():
            hit = DamageHit(
                source_id=actor_id,
                target_id=target_id,
                kind=damage_kind,
                damage_definition=effect_def,
                skill_id=skill_id,
            )
            return [DamageEffect(hit=hit)]
        case HealDef(max_hp_percent=percent):
            heal = HealEffect(
                source_id=actor_id, target_id=target_id, max_hp_percent=percent
            )
            return [heal]
        case LoseHpDef(max_hp_percent=percent):
            lose_hp = LoseHpEffect(
                source_id=actor_id, target_id=target_id, max_hp_percent=percent
            )
            return [lose_hp]
        case ApplyStatusDef(status_id=status_id, turns=turns):
            apply_status = ApplyStatusEffect(
                source_id=actor_id,
                target_id=target_id,
                status_id=status_id,
                turns=turns,
            )
            return [apply_status]
        case RemoveStatusDef(status_id=status_id):
            return [RemoveStatusEffect(target_id=target_id, status_id=status_id)]
        case GainAPDef(amount=amount):
            gain_ap = GainAPEffect(unit_id=target_id, amount=amount)
            return [gain_ap]
        case _:
            raise TypeError(
                f"Unsupported effect definition: {type(effect_def).__name__}"
            )


def cell_effects_from_def(
    effect_def: CellEffectDef, actor_id: str | None, cell: BoardPosition
) -> list[Effect]:
    """Turn one cell effect description into effects for a specific cell.

    Args:
        effect_def: The cell effect description, from a skill.
        actor_id: ID of the unit using the skill; None for no source.
        cell: The cell to act on; never an obstacle.

    Returns:
        The effects that apply the description to the cell.

    Raises:
        TypeError: If the type of effect_def is not supported.
    """
    match effect_def:
        case CreateZoneDef(zone_id=zone_id, turns=turns):
            create_zone = CreateZoneEffect(
                source_id=actor_id, cell=cell, zone_id=zone_id, turns=turns
            )
            return [create_zone]
        case _:
            raise TypeError(
                f"Unsupported cell effect definition: {type(effect_def).__name__}"
            )
