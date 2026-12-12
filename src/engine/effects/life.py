"""Effects of the life of a unit: going down."""

from dataclasses import dataclass

from src.engine.defs.base import UnitStatus
from src.engine.effects.base import Applied
from src.engine.events import Event, EventKind
from src.engine.state import BattleState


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
        events += [
            Event(
                EventKind.STATUS_REMOVED,
                subject=self.unit,
                data={"status": status.status, "reason": "ko"},
            )
            for status in unit.statuses
        ]
        unit.statuses.clear()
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
