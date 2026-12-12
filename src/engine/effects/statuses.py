"""Effects that give statuses to units and take them away.

A unit has at most one instance of each status, and the instances of its
statuses stay in the order they were applied.
"""

from src.engine.defs.effects import (
    ApplyStatusEffect,
    RemoveChargesEffect,
    RemoveStatusEffect,
)
from src.engine.effects.base import Applied, Call, handles, recipient_unit
from src.engine.events import Event, EventKind
from src.engine.state import BattleState, StatusInstance, UnitState
from src.engine.stats import stat


def drop_status(
    state: BattleState, unit: str, instance: StatusInstance, reason: str
) -> list[Event]:
    """Takes a status instance away from a unit.

    Args:
        state: The battle.
        unit: Id of the unit that has the instance.
        instance: The instance.
        reason: Why it goes: `expired`, `consumed`, `replaced`, `removed`,
            `no_charges`, `ko` or `exited`.

    Returns:
        The `status_removed` event.
    """
    state.units[unit].statuses.remove(instance)
    data = {"status": instance.status, "reason": reason}
    return [Event(EventKind.STATUS_REMOVED, subject=unit, data=data)]


def cap_hp(state: BattleState, unit: str) -> list[Event]:
    """Brings the hit points of a unit down to its maximum, if they are above.

    The maximum can fall under the hit points when a status that raised it
    goes, or one that lowers it arrives. Such an effect calls this once it has
    changed the statuses.

    Args:
        state: The battle.
        unit: Id of the unit.

    Returns:
        The `hp_capped` event, whose `amount` is the hit points taken away and
        which has no cause; none if the hit points are within the maximum.
    """
    held = state.units[unit]
    maximum = stat(state, unit, "max_hp")
    if held.hp <= maximum:
        return []
    cut = held.hp - maximum
    held.hp = maximum
    data = {"amount": cut, "hp": maximum}
    return [Event(EventKind.HP_CAPPED, subject=unit, data=data)]


def _instance(unit: UnitState, status: str) -> StatusInstance | None:
    """Finds the instance of a status on a unit, if it has the status."""
    return next((s for s in unit.statuses if s.status == status), None)


def _longer(turns: int | None, other: int | None) -> int | None:
    """Picks the longer of two durations, where None is permanent."""
    return None if turns is None or other is None else max(turns, other)


@handles("apply_status")
def apply_status(state: BattleState, effect: ApplyStatusEffect, call: Call) -> Applied:
    """Gives the recipient a status.

    The other statuses of the group of this one, if it has a group, go first,
    each with the reason `replaced`, in the order they were applied.

    A status that is new goes last. It is born in this effect, so that its own
    reactions do not hear the events of the effect that created it (`born`).
    Its charges are those of the effect, or 1, up to the most the status can
    have.

    A status the unit has already stays the same instance, in its place with
    its reactions' limits: its duration is the longer of the two (a permanent
    status stays permanent), its charges grow by those of the effect, or 1, up
    to the most it can have, and its source is the source of this call.

    Args:
        state: The battle.
        effect: The status, the turns and the charges to give.
        call: Who it acts for and on; `source` is the source of the status.

    Returns:
        The `status_removed` events of the replaced statuses, then
        `status_applied` (which also tells the duration and charges the status
        has now), then `hp_capped` if the maximum hit points fell below the
        hit points.
    """
    unit = recipient_unit(state, call)
    definition = state.catalog.statuses[effect.status]
    events: list[Event] = []
    if definition.group is not None:
        for other in list(unit.statuses):
            rival = state.catalog.statuses[other.status]
            if other.status != effect.status and rival.group == definition.group:
                events += drop_status(state, unit.id, other, "replaced")
    instance = _instance(unit, effect.status)
    if instance is None:
        instance = StatusInstance(
            effect.status,
            call.source,
            effect.turns,
            None,
            state.new_number(),
            state.applied,
        )
        unit.statuses.append(instance)
    else:
        instance.source = call.source
        instance.turns = _longer(instance.turns, effect.turns)
    if definition.charges is not None:
        gained = (instance.charges or 0) + (effect.charges or 1)
        instance.charges = min(gained, definition.charges)
    data = {
        "status": effect.status,
        "turns": instance.turns,
        "charges": instance.charges,
    }
    events.append(Event(EventKind.STATUS_APPLIED, call.source, unit.id, data))
    return Applied(events=tuple(events + cap_hp(state, unit.id)))


@handles("remove_status")
def remove_status(
    state: BattleState, effect: RemoveStatusEffect, call: Call
) -> Applied:
    """Takes a status away from the recipient.

    Args:
        state: The battle.
        effect: The status.
        call: Who it acts for and on. If it comes from a reaction of that very
            instance of the status (`Call.status`), the status is consumed;
            otherwise it is removed.

    Returns:
        The `status_removed` event (reason `consumed` or `removed`), then
        `hp_capped` if the maximum hit points fell below the hit points;
        nothing if the unit lacks the status.
    """
    unit = recipient_unit(state, call)
    instance = _instance(unit, effect.status)
    if instance is None:
        return Applied()
    reason = "consumed" if call.status == instance.number else "removed"
    events = drop_status(state, unit.id, instance, reason)
    return Applied(events=tuple(events + cap_hp(state, unit.id)))


@handles("remove_charges")
def remove_charges(
    state: BattleState, effect: RemoveChargesEffect, call: Call
) -> Applied:
    """Takes charges from a status of the recipient, down to none.

    Args:
        state: The battle.
        effect: The status and the number of charges to take.
        call: Who it acts for and on.

    Returns:
        The `charges_changed` event; if no charge is left, the `status_removed`
        event (reason `no_charges`) and `hp_capped` if the maximum hit points
        fell below the hit points. Nothing if the unit lacks the status.
    """
    unit = recipient_unit(state, call)
    instance = _instance(unit, effect.status)
    if instance is None:
        return Applied()
    assert instance.charges is not None, "only a status with charges loses charges"
    before = instance.charges
    instance.charges = max(before - effect.amount, 0)
    data = {"status": effect.status, "before": before, "after": instance.charges}
    events = [Event(EventKind.CHARGES_CHANGED, subject=unit.id, data=data)]
    if instance.charges == 0:
        events += drop_status(state, unit.id, instance, "no_charges")
        events += cap_hp(state, unit.id)
    return Applied(events=tuple(events))
