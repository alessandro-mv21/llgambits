"""Reactions: who listens to an event, whether a reaction fires and what it does.

The bearers of reactions are the passives and statuses of the units on the
field, the zones, and the direction of the battle. Each reaction of a bearer is
a *listener*, the instance of that reaction on that bearer, with a key of its
own that tells it from every other:

- `<unit>/passive/<passive id>/<i>`
- `<unit>/status/<number of the status instance>/<i>`
- `zone/<number of the zone instance>/<i>`
- `direction/<i>`

where `<i>` is the place of the reaction among those of the definition. Limits
and the arrest of chains belong to the instance, not to the definition: two
units with the same passive have two listeners.

`Battle.drain` uses this module to answer events. The one thing it changes in
the state is the record of the limits that are spent (`spend_limit`); everything
else only reads it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from src.engine.conditions import Context, event_context, holds, relation, who
from src.engine.defs.base import Cell
from src.engine.defs.reactions import ActorFilter, ReactionDef, TriggerDef
from src.engine.effects.base import Call, Effect
from src.engine.effects.do import Do
from src.engine.events import LOG_ONLY, Event, EventKind
from src.engine.state import BattleState, StatusInstance, UnitState, ZoneInstance


@dataclass(frozen=True)
class Listener:
    """A reaction on the bearer that holds it.

    Attributes:
        key: Identifies the instance, as described in the module docstring.
        reaction: The definition of the reaction.
        unit: Id of the unit that has the passive or the status; None for a
            zone and the direction.
        me: Id of the unit that is "I" for the reaction: `unit`, or the creator
            of a zone; None for the direction and for a zone of the board.
        source: Id of the unit its effects come from: whoever has the passive,
            applied the status or created the zone; None for the direction and
            for a zone of the board.
        cell: Cell of the zone; None for the others.
        status: Number of the status instance; None for the others.
        born: Value of `BattleState.applied` when the bearer was created.
    """

    key: str
    reaction: ReactionDef
    unit: str | None
    me: str | None
    source: str | None
    cell: Cell | None
    status: int | None
    born: int


def _unit_listeners(
    state: BattleState, unit: UnitState, statuses: list[StatusInstance] | None = None
) -> list[Listener]:
    """Lists the listeners of the passives and then the statuses of a unit.

    Args:
        state: The battle.
        unit: The unit.
        statuses: The statuses to list; None for the ones the unit has.
    """
    found = [
        Listener(
            key=f"{unit.id}/passive/{passive}/{i}",
            reaction=reaction,
            unit=unit.id,
            me=unit.id,
            source=unit.id,
            cell=None,
            status=None,
            born=unit.born,
        )
        for passive in unit.passives
        for i, reaction in enumerate(state.catalog.passives[passive].reactions)
    ]
    for status in unit.statuses if statuses is None else statuses:
        reactions = state.catalog.statuses[status.status].reactions
        found += [
            Listener(
                key=f"{unit.id}/status/{status.number}/{i}",
                reaction=reaction,
                unit=unit.id,
                me=unit.id,
                source=status.source,
                cell=None,
                status=status.number,
                born=status.born,
            )
            for i, reaction in enumerate(reactions)
        ]
    return found


def _zone_listeners(state: BattleState, zone: ZoneInstance) -> list[Listener]:
    """Lists the listeners of a zone, whose "I" is its creator."""
    return [
        Listener(
            key=f"zone/{zone.number}/{i}",
            reaction=reaction,
            unit=None,
            me=zone.source,
            source=zone.source,
            cell=zone.cell,
            status=None,
            born=zone.born,
        )
        for i, reaction in enumerate(state.catalog.zones[zone.zone].reactions)
    ]


def listeners(state: BattleState, event: Event) -> list[Listener]:
    """Lists who can answer an event, in the order they do.

    First the units on the field with hit points left: the cause of the event,
    then its subject, then the others in the order of the scenario. Each unit
    has its passives first and then its statuses in the order they were
    applied; a bearer has its reactions in the order of its definition. Then
    the zones, by row (y) and then by column (x), whatever order they were
    created in. The direction comes last.

    The subject of a `knocked_out` is listed too, right after its cause, though
    it no longer fights: with its passives and the statuses it had just before
    (`BattleState.fallen_statuses`), in their usual order, but only those
    reactions whose trigger is `knocked_out` with the role `subject`.

    A listener whose bearer has just been created is listed too: whether it
    hears this event is up to `triggered`.

    Args:
        state: The battle.
        event: The event.

    Returns:
        The listeners, in the order their effects go into the queue.
    """

    def rank(unit: UnitState) -> int:
        """Puts the cause first, then the subject, then the others (stable sort)."""
        return 0 if unit.id == event.cause else 1 if unit.id == event.subject else 2

    units = state.fighting_units()
    fallen = event.subject if event.kind is EventKind.KNOCKED_OUT else None
    if fallen is not None and fallen in state.fallen_statuses:
        units.append(state.units[fallen])
    else:
        fallen = None
    found: list[Listener] = []
    for unit in sorted(units, key=rank):
        if unit.id == fallen:
            found += [
                listener
                for listener in _unit_listeners(
                    state, unit, state.fallen_statuses[unit.id]
                )
                if listener.reaction.trigger.event == EventKind.KNOCKED_OUT.value
                and listener.reaction.trigger.role == "subject"
            ]
        else:
            found += _unit_listeners(state, unit)
    for cell in sorted(state.zones, key=lambda cell: (cell[1], cell[0])):
        found += _zone_listeners(state, state.zones[cell])
    found += [
        Listener(
            key=f"direction/{i}",
            reaction=reaction,
            unit=None,
            me=None,
            source=None,
            cell=None,
            status=None,
            born=0,
        )
        for i, reaction in enumerate(state.scenario.direction)
    ]
    return found


def reaction_context(listener: Listener, event: Event) -> Context:
    """Gives the context in which a reaction asks its questions about an event.

    Args:
        listener: The reaction and who has it.
        event: The event it answers.

    Returns:
        The context of `event_context` from the point of view of `listener.me`.
    """
    return event_context(listener.me, event)


def _cell_of(state: BattleState, event: Event, unit_id: str) -> Cell | None:
    """Tells where the unit an event names is, for a zone that listens.

    A step says the cell it arrives on, which the unit may not stand on yet in
    the state.
    """
    if event.kind is EventKind.STEP:
        return cast(Cell, event.data["to"])
    return state.units[unit_id].position


def _plays(state: BattleState, listener: Listener, event: Event, role: str) -> bool:
    """Tells whether the bearer has a role in an event.

    A unit is the cause or the subject if it is that unit. A zone is, if that
    unit stands on its cell. Any role is satisfied by every event.
    """
    if role == "any":
        return True
    named = event.cause if role == "cause" else event.subject
    if named is None:
        return False
    if listener.cell is not None:
        return _cell_of(state, event, named) == listener.cell
    return named == listener.unit


def _actor_matches(
    state: BattleState, listener: Listener, actor: str | None, wanted: ActorFilter
) -> bool:
    """Tells whether an actor of an event is what a filter asks.

    The actor is the cause, the subject or one recipient of a skill. A filter
    does not match an event that has no such actor, nor a relation to a bearer
    that has no "I".
    """
    if actor is None:
        return False
    return (
        (wanted.unit is None or actor == wanted.unit)
        and (wanted.team is None or state.units[actor].team is wanted.team)
        and (
            wanted.relation is None
            or (
                listener.me is not None
                and relation(state, listener.me, actor) in wanted.relation
            )
        )
    )


def _role_to_play(trigger: TriggerDef, event: Event) -> str | None:
    """Tells which role the bearer must have, if the trigger is about this event.

    `hit_dealt` is the damage of a hit with the bearer as its cause and
    `hit_taken` with the bearer as its subject. `any` is every event but those
    of the log only.

    Returns:
        `cause`, `subject` or `any`; None if the kind of the event is not the
        one the trigger listens to.
    """
    match trigger.event:
        case "hit_dealt" | "hit_taken":
            if event.kind is not EventKind.DAMAGE or event.hit is None:
                return None
            return "cause" if trigger.event == "hit_dealt" else "subject"
        case "any":
            return None if event.kind in LOG_ONLY else trigger.role
        case kind:
            return trigger.role if kind == event.kind.value else None


def _trigger_matches(state: BattleState, listener: Listener, event: Event) -> bool:
    """Tells whether an event is one the trigger of a reaction listens to."""
    trigger = listener.reaction.trigger
    role = _role_to_play(trigger, event)
    if role is None or not _plays(state, listener, event, role):
        return False
    for actor, wanted in (
        (event.cause, trigger.cause),
        (event.subject, trigger.subject),
    ):
        if wanted is not None and not _actor_matches(state, listener, actor, wanted):
            return False
    if trigger.recipient is not None and not any(
        _actor_matches(state, listener, recipient, trigger.recipient)
        for recipient in cast(Sequence[str], event.data["recipients"])
    ):
        return False
    skill = event.hit.skill if event.hit is not None else event.data.get("skill")
    about = (
        (trigger.skill, skill),
        (trigger.status, event.data.get("status")),
        (trigger.resource, event.data.get("resource")),
        (trigger.reason, event.data.get("reason")),
        (trigger.outcome, event.data.get("outcome")),
    )
    return all(wanted is None or wanted == actual for wanted, actual in about)


def _limit_spent(state: BattleState, listener: Listener) -> bool:
    """Tells whether the limit of a reaction forbids it to fire now.

    Args:
        state: The battle.
        listener: The reaction and who has it.

    Returns:
        True if the reaction is once per turn and has fired since the turn
        began, or once per battle and has fired in the battle.
    """
    match listener.reaction.limit:
        case "once_per_turn":
            return listener.key in state.fired_this_turn
        case "once_per_battle":
            return listener.key in state.fired_this_battle
        case _:
            return False


def spend_limit(state: BattleState, listener: Listener) -> None:
    """Records that a reaction has fired, for its limit.

    Args:
        state: The battle.
        listener: The reaction and who has it.
    """
    match listener.reaction.limit:
        case "once_per_turn":
            state.fired_this_turn.add(listener.key)
        case "once_per_battle":
            state.fired_this_battle.add(listener.key)


def triggered(state: BattleState, listener: Listener, event: Event) -> bool:
    """Tells whether a reaction answers an event, as far as the event goes.

    It does if all of this holds: its bearer was not created by the effect that
    emitted the event; the event is what the trigger listens to, with the role
    and filters it asks for; its limit is not spent; and its condition holds.
    Whether an earlier reaction of the chain stops it is not asked here.

    Args:
        state: The battle, as it is after the effect that emitted the event.
        listener: The reaction and who has it.
        event: The event.

    Returns:
        True if the reaction fires.
    """
    condition = listener.reaction.condition
    return (
        listener.born != state.applied
        and _trigger_matches(state, listener, event)
        and not _limit_spent(state, listener)
        and (
            condition is None
            or holds(state, condition, reaction_context(listener, event))
        )
    )


def reaction_effects(listener: Listener, event: Event) -> list[Effect]:
    """Builds the effects a reaction puts in the queue when it fires.

    Each effect of the reaction becomes a `Do` for the unit it names, resolved
    now from the event as `reaction_context` sees it.

    Args:
        listener: The reaction and who has it.
        event: The event it answers.

    Returns:
        The effects in the order of the definition.
    """
    context = reaction_context(listener, event)
    return [
        Do(
            entry.effect,
            Call(
                me=listener.me,
                source=listener.source,
                recipient=None if entry.to is None else who(context, entry.to),
                event=event,
                hit=event.hit,
                from_reaction=True,
                status=listener.status,
            ),
            entry.if_,
            entry.chance,
        )
        for entry in listener.reaction.effects
    ]
