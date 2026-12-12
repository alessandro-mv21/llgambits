"""Effects of the life of a unit: damage, healing, losing hit points and going down."""

from dataclasses import dataclass

from src.engine.damage import DamageResult, indirect_damage
from src.engine.defs.base import UnitStatus
from src.engine.defs.effects import DamageEffect, HealEffect, LoseHpEffect
from src.engine.effects.base import Applied, Call, handles, recipient_unit, skipped
from src.engine.effects.statuses import drop_status
from src.engine.events import Event, EventKind, HitSnapshot
from src.engine.state import BattleState
from src.engine.stats import stat

_PERCENT = 100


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

        A KO unit stays on its cell and keeps occupying it. It leaves the
        timeline and loses all its statuses. Its charges are canceled; its
        pending extra turns stay where they are, and are lost when their turn
        comes.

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
        del state.timeline.readiness[self.unit]
        events = [Event(EventKind.KNOCKED_OUT, self.source, self.unit)]
        for status in list(unit.statuses):
            events += drop_status(state, self.unit, status, "ko")
        charges = state.timeline.charges
        events += [
            Event(
                EventKind.CHARGE_CANCELED,
                cause=self.unit,
                data={"charge": charge.number, "skill": charge.skill, "reason": "ko"},
            )
            for charge in charges
            if charge.unit == self.unit
        ]
        state.timeline.charges = [c for c in charges if c.unit != self.unit]
        return Applied(events=tuple(events))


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


@handles("damage")
def damage(state: BattleState, effect: DamageEffect, call: Call) -> Applied:
    """Does indirect damage to the recipient: no defence, no roll, no dodge.

    Args:
        state: The battle.
        effect: The damage.
        call: Who it acts for and on; `source` is the unit whose attack a
            power reads and the cause of the event.

    Returns:
        The result of `deal_damage`; or, for a recipient that does not fight,
        the `effect_skipped` event (reason `not_fighting`).
    """
    unit = recipient_unit(state, call)
    if not unit.fighting:
        return skipped(effect, call, "not_fighting")
    result = indirect_damage(state, effect, unit.id, call.source)
    return deal_damage(state, unit.id, call.source, result, None)


def _hp_amount(
    state: BattleState, unit_id: str, effect: HealEffect | LoseHpEffect
) -> int:
    """Gives the hit points an effect of healing or loss is about.

    A percentage is of the effective maximum hit points, rounded down:
    25% of 50 is 12. Both operands are positive.
    """
    if effect.amount is not None:
        return effect.amount
    assert effect.max_hp_percent is not None
    return stat(state, unit_id, "max_hp") * effect.max_hp_percent // _PERCENT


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
