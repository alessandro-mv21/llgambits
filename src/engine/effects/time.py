"""Effects on the timeline: shifting a turn, extra turns and canceling charges.

These are the effects a skill, a reaction or the direction can write to play
with the order of the turns (the timeline itself is `src.engine.timeline`):

- `delay_turn` and `advance_turn` lower or raise the readiness of the turn of
  the recipient by a percentage of the threshold (1000): `percent * 1000 //
  100`, always a whole number of tenths (both operands are positive, so the
  division rounds the same way in every language). Nothing limits the result:
  a delayed turn may go below 0, an advanced one above the threshold. A turn
  with readiness 800 delayed by 50% goes to 300; delayed by 90% it goes to -100
  and needs more time than a turn that started from 0. A turn with readiness 900
  advanced by 25% goes to 1150: it is ready at once, and ahead of every ready
  turn with less readiness. Delaying by 33% a turn at 100 gives -230.
- `extra_turn` appends the unit to the queue of extra turns. They are played in
  the order they were granted, before any other entry; a unit may be in the
  queue more than once.
- `cancel_charging` takes out the charges the recipient has started and not
  resolved, each with a `charge_canceled` event. The same cancellation happens
  by itself when a unit goes KO or leaves the battle (`cancel_charges`).

Every one of the four acts only on a unit that fights: a unit that is KO,
has exited or is in the reserve is not in the timeline, and the effect says
`not_fighting` (`Do` checks it).
"""

from src.engine.constants import THRESHOLD
from src.engine.defs.effects import (
    AdvanceTurnEffect,
    CancelChargingEffect,
    DelayTurnEffect,
    ExtraTurnEffect,
)
from src.engine.effects.base import Applied, Call, handles, recipient_unit
from src.engine.events import Event, EventKind
from src.engine.numbers import note_overflow
from src.engine.state import BattleState

_PERCENT = 100


def _shift_readiness(
    state: BattleState, call: Call, percent: int, sign: int
) -> Applied:
    """Moves the readiness of the recipient's turn by a percentage of the threshold.

    The shift is `percent * THRESHOLD // 100`, rounded down (it is never
    negative here), with the sign of `sign`: 50% of 1000 is 500. The product
    is checked against 64 bits and noted for the calculation
    `"turn of <recipient>"`.

    Args:
        state: The battle.
        call: Who it acts for and on.
        percent: Percentage of the threshold, 1 or more.
        sign: 1 to raise the readiness, -1 to lower it.

    Returns:
        The `readiness_changed` event, with the readiness before and after.
    """
    unit = recipient_unit(state, call)
    product = percent * THRESHOLD
    note_overflow(state, f"turn of {unit.id}", product)
    before = state.timeline.readiness[unit.id]
    after = before + sign * (product // _PERCENT)
    state.timeline.readiness[unit.id] = after
    data = {"before": before, "after": after}
    event = Event(EventKind.READINESS_CHANGED, call.source, unit.id, data)
    return Applied(events=(event,))


@handles("delay_turn")
def delay_turn(state: BattleState, effect: DelayTurnEffect, call: Call) -> Applied:
    """Makes the next turn of the recipient come later.

    Args:
        state: The battle.
        effect: The percentage of the threshold to take off the readiness.
        call: Who it acts for and on; the recipient is a unit that fights and
            `source` is the cause of the event.

    Returns:
        The `readiness_changed` event (readiness before and after), which may
        go below 0.
    """
    return _shift_readiness(state, call, effect.percent, -1)


@handles("advance_turn")
def advance_turn(state: BattleState, effect: AdvanceTurnEffect, call: Call) -> Applied:
    """Makes the next turn of the recipient come sooner.

    Args:
        state: The battle.
        effect: The percentage of the threshold to add to the readiness.
        call: Who it acts for and on; the recipient is a unit that fights and
            `source` is the cause of the event.

    Returns:
        The `readiness_changed` event (readiness before and after), which may
        go above the threshold.
    """
    return _shift_readiness(state, call, effect.percent, 1)


@handles("extra_turn")
def extra_turn(state: BattleState, effect: ExtraTurnEffect, call: Call) -> Applied:
    """Gives the recipient a turn right after the one in play.

    Args:
        state: The battle.
        effect: The effect.
        call: Who it acts for and on; the recipient is a unit that fights and
            `source` is the cause of the event.

    Returns:
        The `extra_turn` event; the unit is last in the queue of extra turns.
    """
    unit = recipient_unit(state, call)
    state.timeline.extra.append(unit.id)
    return Applied(events=(Event(EventKind.EXTRA_TURN, call.source, unit.id),))


@handles("cancel_charging")
def cancel_charging(
    state: BattleState, effect: CancelChargingEffect, call: Call
) -> Applied:
    """Cancels the charges of the recipient.

    In a reaction to `charge_started` the charge of that event is spared: only
    the ones started before are canceled. So a unit that cancels its own
    charges whenever it starts one keeps at most the newest.

    Args:
        state: The battle.
        effect: The effect.
        call: Who it acts for and on; the recipient is a unit that fights.

    Returns:
        A `charge_canceled` event (reason `canceled`) for each charge the
        recipient has, in the order they were started; nothing if it has none.
    """
    unit = recipient_unit(state, call)
    spared = None
    if call.event is not None and call.event.kind is EventKind.CHARGE_STARTED:
        spared = call.event.data["charge"]
        assert isinstance(spared, int), "charge_started carries the charge number"
    return Applied(events=tuple(cancel_charges(state, unit.id, "canceled", spared)))


def cancel_charges(
    state: BattleState, unit: str, reason: str, keep: int | None = None
) -> list[Event]:
    """Takes the charges of a unit out of the timeline.

    Args:
        state: The battle.
        unit: Id of the unit that started them.
        reason: Why they go: `ko`, `exited` or `canceled`.
        keep: Number of a charge to leave where it is, if any.

    Returns:
        A `charge_canceled` event (cause the unit) for each charge canceled,
        in the order they were started.
    """
    kept = []
    events = []
    for charge in state.timeline.charges:
        if charge.unit != unit or charge.number == keep:
            kept.append(charge)
            continue
        data = {"charge": charge.number, "skill": charge.skill, "reason": reason}
        events.append(Event(EventKind.CHARGE_CANCELED, cause=unit, data=data))
    state.timeline.charges = kept
    return events
