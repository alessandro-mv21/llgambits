"""Effects of the course of a battle: its start, its turns and its end.

A turn is a chain of effects. `NextEntry` picks who acts, `StartTurn` begins
the turn and has `CheckSkip` as its child, which has `TickStatuses` as its own;
then the unit gives its commands (or the turn is skipped), and `CloseTurn`
ends it with `FinishTurn` as its child. `Battle.consequences` decides which of
them comes next.
"""

from dataclasses import dataclass

from src.engine.constants import THRESHOLD
from src.engine.defs.base import Facing
from src.engine.effects.base import Applied
from src.engine.events import Event, EventKind
from src.engine.state import BattleState, StatusInstance, Turn, UnitState
from src.engine.timeline import CHARGE_PREFIX, next_racer, racers


@dataclass(frozen=True)
class StartBattle:
    """The battle begins."""

    def apply(self, state: BattleState) -> Applied:
        """Announces the battle, so that reactions can answer it.

        Args:
            state: The battle.

        Returns:
            The `battle_started` event.
        """
        return Applied(events=(Event(EventKind.BATTLE_STARTED),))


@dataclass(frozen=True)
class NextEntry:
    """The timeline gives the turn to someone."""

    def apply(self, state: BattleState) -> Applied:
        """Takes the next entry of the timeline and starts its turn.

        The pending extra turns come first, in the order they were granted:
        one that belongs to a unit that does not fight any more is lost. With
        none left, the entry is chosen as `next_racer` does among the turns of
        the units on the field with hit points left and the charges, at their
        effective speeds, and time passes: every entry gains its speed times
        the wait. The turn of the unit is then started.

        Args:
            state: The battle, whose timeline has an entry that can act.

        Returns:
            No events; as its child, the start of the turn.

        Raises:
            NotImplementedError: If the next entry is a charge, whose
                resolution does not exist yet.
        """
        timeline = state.timeline
        while timeline.extra:
            unit_id = timeline.extra.pop(0)
            if state.units[unit_id].fighting:
                return Applied(children=(StartTurn(unit_id, True),))
        entries = racers(state)
        found = next_racer(entries)
        assert found is not None, "NextEntry needs an entry that can act"
        delta, key = found
        if key.startswith(CHARGE_PREFIX):
            raise NotImplementedError("a charge cannot be resolved yet")
        for entry in entries:
            if not entry.is_charge:
                timeline.readiness[entry.key] += entry.speed * delta
        for charge in timeline.charges:
            charge.readiness += charge.speed * delta
        return Applied(children=(StartTurn(key, False),))


def _count_zones(state: BattleState) -> list[Event]:
    """Counts a turn on every zone that lasts, removing those that run out.

    Returns:
        A `zone_removed` event (reason `expired`) for each zone removed, by row
        and then by column.
    """
    events = []
    for cell in sorted(state.zones, key=lambda cell: (cell[1], cell[0])):
        zone = state.zones[cell]
        if zone.turns is None:
            continue
        zone.turns -= 1
        if zone.turns == 0:
            del state.zones[cell]
            events.append(
                Event(
                    EventKind.ZONE_REMOVED,
                    data={"zone": zone.zone, "cell": cell, "reason": "expired"},
                )
            )
    return events


def _recover_resources(unit: UnitState) -> list[Event]:
    """Gives a unit what its resources recover each turn, up to their maximum.

    Returns:
        A `resource_changed` event (reason `recovery`) for each resource whose
        value changes, in the order of the resources of the unit.
    """
    events = []
    for resource_id, resource in unit.resources.items():
        before = resource.value
        resource.value = min(before + resource.per_turn, resource.max)
        if resource.value != before:
            events.append(
                Event(
                    EventKind.RESOURCE_CHANGED,
                    subject=unit.id,
                    data={
                        "resource": resource_id,
                        "before": before,
                        "after": resource.value,
                        "reason": "recovery",
                    },
                )
            )
    return events


@dataclass(frozen=True)
class StartTurn:
    """A unit begins its turn.

    Attributes:
        unit: Id of the unit.
        extra: Whether it is an extra turn.
    """

    unit: str
    extra: bool

    def apply(self, state: BattleState) -> Applied:
        """Does everything that happens when a turn begins, in this order.

        1. The readiness of the unit drops by the threshold, which leaves any
           excess; not for an extra turn.
        2. The turns started count one more, in the battle and for the unit.
        3. The limits "once per turn" of every reaction are cleared.
        4. Every zone that lasts counts a turn, and those that run out are
           removed.
        5. The resources of the unit recover.
        6. The turn is the one being played (`state.turn`), and starts.

        Args:
            state: The battle.

        Returns:
            In order, `zone_removed` for each zone that ran out,
            `resource_changed` for each resource that recovered, and
            `turn_started`, whose data are `battle_turns` and `unit_turns` (the
            turns started, this one included) and `extra`. Its child is the
            check for a skipped turn.
        """
        unit = state.units[self.unit]
        if not self.extra:
            state.timeline.readiness[self.unit] -= THRESHOLD
        state.battle_turns += 1
        unit.turns += 1
        state.fired_this_turn.clear()
        events = _count_zones(state) + _recover_resources(unit)
        state.turn = Turn(state.battle_turns, self.unit, self.extra)
        events.append(
            Event(
                EventKind.TURN_STARTED,
                subject=self.unit,
                data={
                    "battle_turns": state.battle_turns,
                    "unit_turns": unit.turns,
                    "extra": self.extra,
                },
            )
        )
        return Applied(events=tuple(events), children=(CheckSkip(self.unit),))


@dataclass(frozen=True)
class CheckSkip:
    """The turn that has just begun is skipped if the unit has a status that says so.

    Attributes:
        unit: Id of the unit whose turn it is.
    """

    unit: str

    def apply(self, state: BattleState) -> Applied:
        """Marks the turn as skipped if a status of the unit makes it skip.

        This looks at the statuses before `TickStatuses` counts their turns, so
        that a status of 1 turn skips exactly one turn. Nothing happens if the
        unit no longer fights.

        Args:
            state: The battle, with the turn of the unit begun.

        Returns:
            The `turn_skipped` event if the unit has a status with `skips_turn`
            (the first one in the order they were applied is the one named, as
            `status`); the child is always the counting of the statuses.
        """
        unit = state.units[self.unit]
        children = (TickStatuses(self.unit),)
        if not unit.fighting:
            return Applied(children=children)
        statuses = state.catalog.statuses
        skipping = next(
            (s for s in unit.statuses if statuses[s.status].skips_turn), None
        )
        if skipping is None:
            return Applied(children=children)
        assert state.turn is not None, "CheckSkip needs the turn of the unit"
        state.turn.skipped = True
        event = Event(
            EventKind.TURN_SKIPPED,
            subject=self.unit,
            data={"status": skipping.status},
        )
        return Applied(events=(event,), children=children)


@dataclass(frozen=True)
class TickStatuses:
    """The statuses of the unit whose turn has begun count a turn.

    Attributes:
        unit: Id of the unit.
    """

    unit: str

    def apply(self, state: BattleState) -> Applied:
        """Lowers by 1 the turns left of every status that lasts.

        Those that reach 0 are removed. Nothing happens if the unit no longer
        fights.

        Args:
            state: The battle.

        Returns:
            A `status_removed` event (reason `expired`) for each status that
            ran out, in the order they were applied.
        """
        unit = state.units[self.unit]
        if not unit.fighting:
            return Applied()
        kept: list[StatusInstance] = []
        events = []
        for status in unit.statuses:
            if status.turns is not None:
                status.turns -= 1
            if status.turns == 0:
                events.append(
                    Event(
                        EventKind.STATUS_REMOVED,
                        subject=self.unit,
                        data={"status": status.status, "reason": "expired"},
                    )
                )
            else:
                kept.append(status)
        unit.statuses = kept
        return Applied(events=tuple(events))


@dataclass(frozen=True)
class CloseTurn:
    """The turn being played ends.

    Attributes:
        facing: Way the unit chose to turn at the end of its turn, if any.
    """

    facing: Facing | None = None

    def apply(self, state: BattleState) -> Applied:
        """Turns the unit and announces that its turn is closing.

        Both happen only if the unit fights: one that went KO or exited during
        its turn only ends it.

        Args:
            state: The battle, with a turn being played.

        Returns:
            The `unit_turned` event (reason `end_turn`) if the unit fights and
            the chosen facing is not the one it has; the `turn_closing` event
            with the cell of the unit (`None` without a grid) if it fights.
            The child is `FinishTurn`.
        """
        assert state.turn is not None, "there is no turn to close"
        unit = state.units[state.turn.unit]
        events = []
        if unit.fighting:
            if self.facing is not None and self.facing != unit.facing:
                events.append(
                    Event(
                        EventKind.UNIT_TURNED,
                        subject=unit.id,
                        data={
                            "before": unit.facing,
                            "after": self.facing,
                            "reason": "end_turn",
                        },
                    )
                )
                unit.facing = self.facing
            events.append(
                Event(
                    EventKind.TURN_CLOSING,
                    subject=unit.id,
                    data={"cell": unit.position},
                )
            )
        return Applied(events=tuple(events), children=(FinishTurn(unit.id),))


@dataclass(frozen=True)
class FinishTurn:
    """The turn of a unit is over.

    Attributes:
        unit: Id of the unit.
    """

    unit: str

    def apply(self, state: BattleState) -> Applied:
        """Closes the turn: nobody has the turn until the next one starts.

        Args:
            state: The battle.

        Returns:
            The `turn_ended` event.
        """
        state.turn = None
        return Applied(events=(Event(EventKind.TURN_ENDED, subject=self.unit),))


@dataclass(frozen=True)
class EndBattle:
    """The outcome of the battle, already set, is announced."""

    def apply(self, state: BattleState) -> Applied:
        """Announces the outcome, so that reactions can answer it.

        Args:
            state: The battle, whose outcome is set.

        Returns:
            The `battle_ended` event of the outcome.
        """
        assert state.outcome is not None, "the battle has no outcome to announce"
        return Applied(events=(state.outcome.to_event(),))
