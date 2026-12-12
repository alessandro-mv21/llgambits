"""Effects that change the resources of a unit."""

from collections.abc import Callable

from src.engine.defs.effects import (
    GainResourceEffect,
    LoseResourceEffect,
    SetResourceEffect,
)
from src.engine.effects.base import Applied, Call, handles, recipient_unit
from src.engine.events import Event, EventKind
from src.engine.state import BattleState


def set_resource_value(
    state: BattleState,
    unit: str,
    resource: str,
    value: int,
    reason: str,
    cause: str | None,
) -> list[Event]:
    """Gives a resource of a unit a value, kept between 0 and its maximum.

    Args:
        state: The battle.
        unit: Id of the unit, which has the resource.
        resource: Id of the resource.
        value: The value wanted; a value out of range is brought into it
            (9 of a maximum of 5 becomes 5, -4 becomes 0).
        reason: Why it changes: `cost`, `gain`, `loss`, `recovery` or `set`.
        cause: Id of the unit that made it change, if any.

    Returns:
        The `resource_changed` event, with the value before and after the
        limit; none if the value does not change.
    """
    held = state.units[unit].resources[resource]
    after = min(max(value, 0), held.max)
    before = held.value
    if after == before:
        return []
    held.value = after
    data = {"resource": resource, "before": before, "after": after, "reason": reason}
    return [Event(EventKind.RESOURCE_CHANGED, cause, unit, data)]


def _change(
    state: BattleState,
    call: Call,
    resource: str,
    reason: str,
    new_value: Callable[[int], int],
) -> Applied:
    """Changes a resource of the recipient, if it has it.

    Args:
        state: The battle.
        call: The call; the recipient is a unit that fights and its source is
            the cause.
        resource: Id of the resource.
        reason: The reason of the change.
        new_value: Gives the value wanted from the current one.

    Returns:
        The event of the change, if there is one.
    """
    unit = recipient_unit(state, call)
    held = unit.resources.get(resource)
    if held is None:
        return Applied()
    events = set_resource_value(
        state, unit.id, resource, new_value(held.value), reason, call.source
    )
    return Applied(events=tuple(events))


@handles("gain_resource")
def gain_resource(
    state: BattleState, effect: GainResourceEffect, call: Call
) -> Applied:
    """Gives the recipient some of a resource, up to its maximum.

    Args:
        state: The battle.
        effect: The resource and the amount.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `resource_changed` event (reason `gain`) with the gain that
        really happened; nothing if the unit lacks the resource or has the
        most it can.
    """
    return _change(
        state, call, effect.resource, "gain", lambda value: value + effect.amount
    )


@handles("lose_resource")
def lose_resource(
    state: BattleState, effect: LoseResourceEffect, call: Call
) -> Applied:
    """Takes from the recipient some of a resource, down to 0.

    Args:
        state: The battle.
        effect: The resource and the amount.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `resource_changed` event (reason `loss`) with the loss that really
        happened; nothing if the unit lacks the resource or has none of it.
    """
    return _change(
        state, call, effect.resource, "loss", lambda value: value - effect.amount
    )


@handles("set_resource")
def set_resource(state: BattleState, effect: SetResourceEffect, call: Call) -> Applied:
    """Sets a resource of the recipient, within 0 and its maximum.

    Args:
        state: The battle.
        effect: The resource and the value.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `resource_changed` event (reason `set`); nothing if the unit lacks
        the resource or the value does not change.
    """
    return _change(state, call, effect.resource, "set", lambda value: effect.value)
