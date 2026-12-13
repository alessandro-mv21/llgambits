"""Zones: what lies on a cell and reacts to the units that stand on it.

A cell holds at most one zone. A zone comes from the scenario, placed on the
board when the battle starts with no creator, or from the effect `create_zone`,
whose creator is the unit the effect comes from. It has reactions like a
passive or a status; the differences are:

- "I" of a zone is its creator, and the source of its effects is the creator
  too. A zone of the board has neither: no "I", no source (what it creates has
  no source either).
- A zone is not about its creator but about its cell. A role in a trigger
  (`cause`, `subject`) is played by the unit that stands on the cell, so a zone
  that heals its subject heals whoever stands there, its creator included. The
  cell of a `step` is the one the unit arrives on. A unit knocked out keeps its
  cell and the zone keeps hearing the events about it (its own `knocked_out`,
  say), but the effects that need a unit that fights do nothing to it
  (`effect_skipped`, `not_fighting`).
- A zone is heard after all the units and before the direction of the battle,
  by row (y) and then by column (x), whatever order the zones were created in.
- A zone created by an effect does not hear the events of that effect (its
  `born` is the number of effects applied so far, which is that effect), but it
  hears every event after. A zone that creates zones when it hears a
  `zone_created` therefore does not answer its own creation, and does answer
  the creation of the zones made after it.

`create_zone` has a cell as recipient. In a skill the cells are those of the
area that are not obstacles. In a reaction the recipient is a unit and the zone
goes on the cell it stands on, where a unit knocked out lies too; a unit with no
cell (in the reserve or gone) gives `effect_skipped` with `no_recipient`. Zones
need a grid, so content that creates them is refused for a battle without one.

Creating a zone on a cell that has one removes the old zone first, with
`zone_removed` (reason `replaced`), and then puts the new one there, with
`zone_created`. The new zone is a new instance: a new number, its own creator,
the turns of the effect (`null` for a zone that stays) and the limits of its
reactions at their start. Nothing is merged with the old one, and the old zone
does not hear the events of its replacement.

Zones count turns at every start of a turn, whoever's it is (`StartTurn`): the
count drops by 1 and a zone that reaches 0 is removed (`zone_removed`, reason
`expired`), by row and then by column, before the turn starts. A zone created
with `turns: 2` is there for the next start of a turn and removed at the one
after; with `turns: 1` it is removed at the next one.

Example: on a 5 by 5 board, Ramza (on (1, 1)) uses *Blaze*, a cross of radius 1
that creates *fire* with `turns: 2`, aimed at (3, 1). The log has `zone_created`
(cause Ramza, `fire`, `turns` 2) for (3, 0), (2, 1), (4, 1) and (3, 2), in that
order: all are 1 away from the aim, so the row decides, then the column. At the
start of the next turn each zone drops to 1 turn and nothing is logged. At the
start of the turn after, they reach 0 and `zone_removed` (reason `expired`)
comes for the same four cells, in the same order, before `turn_started`. Had
*Mud* (`turns: null`) been created on (4, 1) in between, the log would have
`zone_removed` (`fire`, (4, 1), `replaced`) and then `zone_created` (`mud`,
(4, 1)); only three zones would expire then, and the mud would stay.
"""

from src.engine.defs.base import Cell
from src.engine.defs.effects import CreateZoneEffect
from src.engine.effects.base import Applied, Call, handles, skipped
from src.engine.events import Event, EventKind
from src.engine.state import BattleState, ZoneInstance


def drop_zone(state: BattleState, cell: Cell, reason: str) -> list[Event]:
    """Takes the zone on a cell away.

    Args:
        state: The battle.
        cell: A cell that has a zone.
        reason: Why it goes: `expired` or `replaced`.

    Returns:
        The `zone_removed` event.
    """
    zone = state.zones.pop(cell)
    data = {"zone": zone.zone, "cell": cell, "reason": reason}
    return [Event(EventKind.ZONE_REMOVED, data=data)]


def _cell_of(state: BattleState, call: Call) -> Cell | None:
    """Tells the cell a `create_zone` call is about.

    Args:
        state: The battle.
        call: A call whose recipient is a cell or a unit.

    Returns:
        The recipient if it is a cell; else the cell of the unit, None if it
        has none.
    """
    if isinstance(call.recipient, tuple):
        return call.recipient
    assert isinstance(call.recipient, str), "the effect acts on a cell or a unit"
    return state.units[call.recipient].position


@handles("create_zone")
def create_zone(state: BattleState, effect: CreateZoneEffect, call: Call) -> Applied:
    """Puts a zone on the cell of the recipient, in place of the one that is there.

    The zone is born in this effect, so that its own reactions do not hear the
    events of the effect that creates it (`born`). Its source is the source of
    the call, and it is "I" of its reactions.

    Args:
        state: The battle.
        effect: The zone and the turns it lasts.
        call: Who it acts for and on; the recipient is a cell, or a unit whose
            cell is used.

    Returns:
        The `effect_skipped` event (`no_recipient`) if the recipient is a unit
        with no cell. Else the `zone_removed` event (reason `replaced`) if the
        cell had a zone, and `zone_created`, whose cause is the source of the
        call and whose data are `zone`, `cell` and `turns`.
    """
    cell = _cell_of(state, call)
    if cell is None:
        return skipped(effect, call, "no_recipient")
    events = drop_zone(state, cell, "replaced") if cell in state.zones else []
    state.zones[cell] = ZoneInstance(
        effect.zone,
        cell,
        call.source,
        effect.turns,
        state.new_number(),
        state.applied,
    )
    data = {"zone": effect.zone, "cell": cell, "turns": effect.turns}
    events.append(Event(EventKind.ZONE_CREATED, call.source, data=data))
    return Applied(events=tuple(events))
