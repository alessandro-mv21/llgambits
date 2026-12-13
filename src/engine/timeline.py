"""The timeline in the abstract: readiness, waits, tie-breaks and the preview.

Every entry of the timeline (the turn of a unit, or a charged action) has a
readiness that grows with its speed; the first entry to reach the threshold
acts. The first functions know nothing of units, skills or battles: they only
decide who goes next among a list of `Racer` and how much time passes. Whoever
calls them advances the entries by `speed * delta`, applies the start of a turn
(readiness drops by the threshold) or resolves a charge (the entry leaves the
timeline). `racers`, `next_entry` and `turn_order` (the preview of the turn bar)
read the entries off the state of a battle.

Everything is integer arithmetic: the wait is a ceiling division, readiness
grows by multiplication, and no real time or tick-by-tick loop is involved.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from src.engine.constants import THRESHOLD
from src.engine.state import BattleState
from src.engine.stats import stat

CHARGE_PREFIX = "charge:"
"""Start of the key of a charge on the timeline, followed by its number; the id
of a unit never has a colon in it."""


@dataclass(frozen=True)
class Racer:
    """One entry of the timeline.

    Attributes:
        key: Id of the unit for a turn, `charge:<number>` for a charged
            action.
        readiness: Current readiness. It may be negative (a delayed turn) or
            above the threshold (an advanced turn or an overshoot).
        speed: Readiness gained per unit of time, 0 or more.
        is_charge: True for a charged action, False for the turn of a unit.
        order: Position of the unit in the scenario for a turn, creation
            number of the instance for a charge; the last tie-break.
    """

    key: str
    readiness: int
    speed: int
    is_charge: bool
    order: int


def wait(readiness: int, speed: int) -> int | None:
    """Computes how much time an entry needs to reach the threshold.

    Args:
        readiness: Current readiness of the entry.
        speed: Readiness gained per unit of time.

    Returns:
        0 if the entry is already ready (readiness at or above the threshold,
        whatever its speed), `None` (an infinite wait) if it is not ready and
        its speed is 0, otherwise `ceil((THRESHOLD - readiness) / speed)`.
        For example `wait(0, 80)` is 13 and `wait(-500, 100)` is 15.
    """
    missing = THRESHOLD - readiness
    if missing <= 0:
        return 0
    if speed == 0:
        return None
    return (missing + speed - 1) // speed


def _advanced(racer: Racer, delta: int) -> Racer:
    """Returns the entry after `delta` units of time have passed."""
    return replace(racer, readiness=racer.readiness + racer.speed * delta)


def _ready_order(racer: Racer) -> tuple[bool, int, int, int]:
    """Sort key of the ready entries: the first in sorted order acts.

    Charges come before turns, then higher readiness, then higher speed, then
    the lower `order`.
    """
    return (not racer.is_charge, -racer.readiness, -racer.speed, racer.order)


def next_racer(racers: Sequence[Racer]) -> tuple[int, str] | None:
    """Finds the entry that acts next and how much time passes before.

    The smallest wait is the time `delta` that passes; the entries that are
    ready after advancing everyone by `speed * delta` are sorted by: charges
    first, then higher readiness, then higher speed, then lower `order`.

    This function changes nothing: the caller advances every entry by
    `speed * delta`.

    Args:
        racers: The entries of the timeline.

    Returns:
        `(delta, key)` with the time that passes and the key of the entry that
        acts, or `None` if every wait is infinite (nobody can act again) or
        there are no entries.
    """
    waits = [
        w for racer in racers if (w := wait(racer.readiness, racer.speed)) is not None
    ]
    if not waits:
        return None
    delta = min(waits)
    ready = [
        advanced
        for racer in racers
        if (advanced := _advanced(racer, delta)).readiness >= THRESHOLD
    ]
    return delta, min(ready, key=_ready_order).key


def forecast(racers: Sequence[Racer], extra: Sequence[str], count: int) -> list[str]:
    """Previews the next entries of the timeline, assuming nothing changes.

    Simulates the passing of time on a copy of the entries with their current
    speeds. The pending extra turns come first, in the given order; they do not
    change any readiness. Then entries follow in the order of `next_racer`: a
    turn that starts loses the threshold from its readiness (the excess
    stays), a charge that resolves leaves the timeline.

    Args:
        racers: The entries of the timeline.
        extra: Keys of the pending extra turns, in the order they were
            granted.
        count: Maximum number of keys to return.

    Returns:
        At most `count` keys; fewer if nobody can act any more.
    """
    result = list(extra[:count])
    pending = list(racers)
    while len(result) < count:
        found = next_racer(pending)
        if found is None:
            break
        delta, key = found
        pending = [_advanced(racer, delta) for racer in pending]
        index = next(i for i, racer in enumerate(pending) if racer.key == key)
        if pending[index].is_charge:
            del pending[index]
        else:
            pending[index] = replace(
                pending[index], readiness=pending[index].readiness - THRESHOLD
            )
        result.append(key)
    return result


def racers(state: BattleState) -> list[Racer]:
    """Lists the entries of the timeline of a battle.

    Args:
        state: The battle.

    Returns:
        The turn of every unit of the timeline that is on the field with hit
        points left, with its readiness and its effective speed read now,
        then every charge, with the speed it was started with. Charges are
        keyed `charge:<number>` and ordered by their number.
    """
    turns = [
        Racer(
            unit_id,
            readiness,
            stat(state, unit_id, "speed"),
            False,
            state.units[unit_id].order,
        )
        for unit_id, readiness in state.timeline.readiness.items()
        if state.units[unit_id].fighting
    ]
    charges = [
        Racer(f"{CHARGE_PREFIX}{c.number}", c.readiness, c.speed, True, c.number)
        for c in state.timeline.charges
    ]
    return turns + charges


def next_entry(state: BattleState) -> tuple[int, str] | None:
    """Finds what comes next on the timeline of a battle, changing nothing.

    Args:
        state: The battle.

    Returns:
        `(delta, key)` as `next_racer` gives them, except that the first
        pending extra turn of a unit that still fights comes before every
        other entry: it is `(0, unit id)` and time does not pass. `None` if
        there is no such turn and nobody can act again.
    """
    for unit_id in state.timeline.extra:
        if state.units[unit_id].fighting:
            return 0, unit_id
    return next_racer(racers(state))


def turn_order(state: BattleState, count: int) -> list[str]:
    """Previews the next entries of the timeline of a battle: the turn bar.

    This is `forecast` over the entries of `racers`, with the pending extra
    turns of the units that still fight first, as `next_entry` plays them. The
    battle is not changed, and the dice are not used.

    Args:
        state: The battle.
        count: Maximum number of keys to return.

    Returns:
        At most `count` keys, each the id of a unit (its turn, extra or not)
        or `charge:<number>`; fewer if nobody can act any more.
    """
    extra = [unit for unit in state.timeline.extra if state.units[unit].fighting]
    return forecast(racers(state), extra, count)
