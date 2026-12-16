"""Life of a unit: dealing damage, healing, losing hit points, going down and
leaving the fight."""

from dataclasses import dataclass

from src.engine.damage import DamageResult
from src.engine.defs.base import UnitStatus
from src.engine.defs.effects import HealEffect, LoseHpEffect, ReviveEffect
from src.engine.effects.base import Applied, Call, handles, recipient_unit, skipped
from src.engine.effects.statuses import drop_status
from src.engine.effects.time import cancel_charges
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.numbers import percent_of
from src.engine.state import BattleState
from src.engine.stats import stat


def withdraw(state: BattleState, unit_id: str, reason: str) -> list[Event]:
    """Takes from a unit that stops fighting what only a fighting unit keeps.

    The unit leaves the timeline, loses all its statuses and has its charges
    canceled. Its pending extra turns stay where they are, and are lost when
    their turn comes. Whoever calls this has already changed the state of the
    unit and builds the event that says why.

    Args:
        state: The battle.
        unit_id: Id of the unit.
        reason: Why it stops fighting: `ko` or `exited`.

    Returns:
        A `status_removed` for each of its statuses in the order they were
        applied, then a `charge_canceled` for each of its charges in the order
        they were started, all with `reason`.
    """
    state.timeline.readiness.pop(unit_id, None)
    events = []
    for status in list(state.units[unit_id].statuses):
        events += drop_status(state, unit_id, status, reason)
    return events + cancel_charges(state, unit_id, reason)


@dataclass(frozen=True)
class KnockOut:
    """A unit that has no hit points left goes down.

    Attributes:
        unit: Id of the unit.
        source: Id of the unit whose damage or loss of hit points did it, if
            any; it is the cause of the events.
    """

    unit: str
    source: str | None

    def apply(self, state: BattleState) -> Applied:
        """Makes the unit KO, if it is on the field with no hit points.

        A KO unit stays on its cell and keeps occupying it, but no longer has
        what a fighting unit keeps (`withdraw`). The statuses it had are kept
        in `state.fallen_statuses` so that they can answer its `knocked_out`,
        and if it is the unit in turn, the turn is marked as lost
        (`Turn.knocked_out`).

        Args:
            state: The battle.

        Returns:
            Nothing if the unit is not on the field or has hit points left;
            else, in this order, `knocked_out`, a `status_removed` (reason
            `ko`) for each of its statuses in the order they were applied,
            and a `charge_canceled` (reason `ko`) for each of its charges in
            the order they were started.
        """
        unit = state.units[self.unit]
        if not unit.on_field or unit.hp > 0:
            return Applied()
        unit.unit_state = UnitStatus.KO
        state.fallen_statuses[self.unit] = list(unit.statuses)
        if state.turn is not None and state.turn.unit == self.unit:
            state.turn.knocked_out = True
        knocked_out = Event(EventKind.KNOCKED_OUT, self.source, self.unit)
        return Applied(events=(knocked_out, *withdraw(state, self.unit, "ko")))


def deal_damage(
    state: BattleState,
    target: str,
    source: str | None,
    result: DamageResult,
    hit: HitSnapshot | None,
) -> Applied:
    """Takes the damage off the hit points of a unit.

    Args:
        state: The battle.
        target: Id of the unit that takes it.
        source: Id of the unit it comes from, if any; the cause of the event.
        result: The damage, as computed.
        hit: The hit it belongs to, if it is the damage of a hit.

    Returns:
        The `damage` event, which says the whole amount even if it is more than
        the hit points the unit had; the hit points left are never below 0.
        The child is the `KnockOut` of the unit, if it has no hit points left.
    """
    unit = state.units[target]
    unit.hp = max(unit.hp - result.amount, 0)
    data = {
        "amount": result.amount,
        "element": result.element,
        "hp": unit.hp,
        "steps": list(result.steps),
        "immune": result.immune,
    }
    event = Event(EventKind.DAMAGE, source, target, data, hit)
    children = (KnockOut(target, source),) if unit.hp == 0 else ()
    return Applied(events=(event,), children=children)


def _hp_amount(
    state: BattleState, unit_id: str, effect: HealEffect | LoseHpEffect | ReviveEffect
) -> int:
    """Gives the hit points an effect of healing, loss or reviving is about.

    A percentage is of the effective maximum hit points, rounded down:
    25% of 50 is 12. Both operands are positive. A product beyond 64 bits is
    noted for the calculation `"hit points of <unit_id>"`.
    """
    if effect.amount is not None:
        return effect.amount
    assert effect.max_hp_percent is not None
    max_hp = stat(state, unit_id, "max_hp")
    return percent_of(state, f"hit points of {unit_id}", max_hp, effect.max_hp_percent)


@handles("heal")
def heal(state: BattleState, effect: HealEffect, call: Call) -> Applied:
    """Gives hit points back to the recipient, up to its maximum.

    Args:
        state: The battle.
        effect: The amount, or the percentage of the maximum.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `heal` event with the hit points really given and the hit points
        now; nothing if none is given (the unit is at its maximum).
    """
    unit = recipient_unit(state, call)
    room = stat(state, unit.id, "max_hp") - unit.hp
    healed = min(_hp_amount(state, unit.id, effect), room)
    if healed <= 0:
        return Applied()
    unit.hp += healed
    data = {"amount": healed, "hp": unit.hp}
    return Applied(events=(Event(EventKind.HEAL, call.source, unit.id, data),))


@handles("revive")
def revive(state: BattleState, effect: ReviveEffect, call: Call) -> Applied:
    """Brings the recipient back on the field, if it is KO.

    The hit points are the amount, or the percentage of the effective maximum,
    rounded down; at least 1 and at most the effective maximum. The unit stays
    on its cell with its facing and resources as they were. It has no statuses
    (a KO unit has none) and joins the timeline with readiness 0, as a
    reinforcement does. Its passives hear the event, and an extra turn it was
    waiting for is played when its turn comes.

    Args:
        state: The battle.
        effect: The amount, or the percentage of the maximum.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `revived` event with the hit points given and the hit points now
        (the same). The `effect_skipped` event (reason `not_ko`) if the unit
        is not KO: fighting, exited or in the reserve.
    """
    unit = recipient_unit(state, call)
    if unit.unit_state is not UnitStatus.KO:
        return skipped(effect, call, "not_ko")
    unit.hp = min(
        max(_hp_amount(state, unit.id, effect), 1), stat(state, unit.id, "max_hp")
    )
    unit.unit_state = UnitStatus.ON_FIELD
    state.timeline.readiness[unit.id] = 0
    data = {"amount": unit.hp, "hp": unit.hp}
    return Applied(events=(Event(EventKind.REVIVED, call.source, unit.id, data),))


@handles("lose_hp")
def lose_hp(state: BattleState, effect: LoseHpEffect, call: Call) -> Applied:
    """Takes hit points from the recipient, whatever its defences.

    Args:
        state: The battle.
        effect: The amount, or the percentage of the maximum.
        call: Who it acts for and on; `source` is the cause of the event.

    Returns:
        The `hp_lost` event with the whole amount, even if it is more than the
        hit points the unit had, and the hit points left (never below 0); its
        child is the `KnockOut` of the unit if none is left. Nothing if the
        amount is 0, as a percentage of a small maximum can be.
    """
    unit = recipient_unit(state, call)
    amount = _hp_amount(state, unit.id, effect)
    if amount == 0:
        return Applied()
    unit.hp = max(unit.hp - amount, 0)
    data = {"amount": amount, "hp": unit.hp}
    event = Event(EventKind.HP_LOST, call.source, unit.id, data)
    children = (KnockOut(unit.id, call.source),) if unit.hp == 0 else ()
    return Applied(events=(event,), children=children)
