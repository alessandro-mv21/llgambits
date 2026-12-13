"""Effects of the direction of the battle: talking, variables, who is on the
field, objectives and skills.

A unit is in one of four states (`UnitStatus`): on the field, KO, exited, or in
the reserve. `exit` and `enter` move a unit between them:

- `exit` takes a unit that is on the field or KO out of the battle, for a
  reason such as `spared` or `fled`. It leaves its cell (a KO unit keeps
  occupying its cell, an exited one frees it) and the timeline, loses all its
  statuses (reason `exited`) and has its charges canceled (reason `exited`),
  exactly as a KO does. A unit that exited is not on the field: it no longer
  listens to events, it counts for nothing in the conditions about units on
  the field, and nothing can target it. Zones it created stay. A unit that is
  already exited, or still in the reserve, cannot exit: nothing happens. If the
  unit exits in the middle of its own turn the turn ends at once, as it does
  for a KO (no `turn_closing`, no end-of-turn facing). A unit on the field
  with no hit points left, in the window before the `knocked_out` effect is
  applied, can exit: it is then never knocked out.
- `enter` brings a unit of the reserve onto the field, and does nothing for
  any other unit. With a grid, it takes the cell the effect names or, if
  something stands there (a unit on the field or KO) or it is an obstacle,
  the nearest cell that is neither, by distance, then row (y), then column
  (x). Example: asked for (3, 1) with (3, 1), (3, 0) and (2, 1) taken, the unit
  enters on (4, 1): the free cells at distance 1 are (4, 1) and (3, 2), and
  the one on the upper row comes first. If no cell of the grid is free, the
  unit stays in the reserve and the log says `entry_failed`. Without a grid
  there is no cell. The unit joins the timeline with the readiness of the
  effect, and, as a bearer created by this effect (`born`), it hears none of
  the events this effect emits, only the ones that follow. On a grid it is
  turned (`unit_turned`, reason `entered`): as the reserve wrote it, or else
  toward the nearest fighting enemy, one on the field with hit points left
  (the first of them in the order of the battle if several are as near), or else down. The event is emitted even
  when the facing does not change, which is the case for a facing the reserve
  wrote.

`set_objective` turns an objective on or off (the next check of the objectives
sees the change); `give_skill` and `take_skill` change the skills of a unit,
which are a list of its own that never changes the definitions. They act on
any unit, fighting or not.
"""

from src.engine.conditions import Context, event_context, who
from src.engine.defs.base import Cell, Facing, UnitStatus
from src.engine.defs.effects import (
    AddVariableEffect,
    DialogueEffect,
    EnterEffect,
    ExitEffect,
    GiveSkillEffect,
    SetObjectiveEffect,
    SetVariableEffect,
    TakeSkillEffect,
)
from src.engine.effects.base import Applied, Call, handles, recipient_unit
from src.engine.effects.movement import occupied
from src.engine.effects.statuses import drop_status
from src.engine.effects.time import cancel_charges
from src.engine.events import Event, EventKind
from src.engine.space import by_distance, facing_toward_nearest
from src.engine.state import BattleState, UnitState


def _speakers(call: Call) -> Context:
    """Gives the context in which the speakers of a dialogue are named."""
    if call.event is None:
        return Context(me=call.me)
    return event_context(call.me, call.event)


@handles("dialogue")
def dialogue(state: BattleState, effect: DialogueEffect, call: Call) -> Applied:
    """Says some lines, which only the event of the dialogue tells.

    A speaker that is `bearer`, `other`, `cause`, `subject` or the id of a unit
    of the battle is that unit: the line gets its name as `speaker` and its id
    as `unit`. Any other speaker is a name written in the file: `speaker` is
    that text and `unit` is `None`. A word such as `bearer` that stands for
    nobody in this call is also left as written.

    Args:
        state: The battle.
        effect: The dialogue.
        call: Who says it; `other`, `cause` and `subject` come from its event.

    Returns:
        The `dialogue` event.
    """
    context = _speakers(call)
    lines: list[dict[str, str | None]] = []
    for line in effect.lines:
        unit_id = who(context, line.speaker)
        if unit_id in state.units:
            lines.append(
                {
                    "speaker": state.units[unit_id].name,
                    "unit": unit_id,
                    "text": line.text,
                }
            )
        else:
            lines.append({"speaker": line.speaker, "unit": None, "text": line.text})
    return Applied(
        events=(Event(EventKind.DIALOGUE, data={"id": effect.id, "lines": lines}),)
    )


def _change_variable(state: BattleState, name: str, after: int) -> Applied:
    """Sets a variable and reports it, if its value changes."""
    before = state.variables[name]
    if after == before:
        return Applied()
    state.variables[name] = after
    return Applied(
        events=(
            Event(
                EventKind.VARIABLE_CHANGED,
                data={"variable": name, "before": before, "after": after},
            ),
        )
    )


@handles("set_variable")
def set_variable(state: BattleState, effect: SetVariableEffect, call: Call) -> Applied:
    """Gives a variable of the battle a value.

    Args:
        state: The battle.
        effect: The variable and its new value.
        call: Unused: the effect acts on no unit.

    Returns:
        The `variable_changed` event, or nothing if the value is the same.
    """
    return _change_variable(state, effect.variable, effect.value)


@handles("add_variable")
def add_variable(state: BattleState, effect: AddVariableEffect, call: Call) -> Applied:
    """Adds a number, possibly negative, to a variable of the battle.

    Args:
        state: The battle.
        effect: The variable and the number to add.
        call: Unused: the effect acts on no unit.

    Returns:
        The `variable_changed` event, or nothing if the amount is 0.
    """
    return _change_variable(
        state, effect.variable, state.variables[effect.variable] + effect.amount
    )


@handles("exit")
def exit_unit(state: BattleState, effect: ExitEffect, call: Call) -> Applied:
    """Takes the recipient out of the battle, alive.

    Args:
        state: The battle.
        effect: The reason it leaves.
        call: Who it acts for and on; `source` is the cause of the exit.

    Returns:
        Nothing if the recipient is neither on the field nor KO. Else, in this
        order, `unit_exited` (cause the source, data `reason`), a
        `status_removed` (reason `exited`) for each status in the order they
        were applied, and a `charge_canceled` (reason `exited`) for each charge
        in the order they were started.
    """
    unit = recipient_unit(state, call)
    if unit.unit_state not in (UnitStatus.ON_FIELD, UnitStatus.KO):
        return Applied()
    unit.unit_state = UnitStatus.EXITED
    unit.position = None
    state.timeline.readiness.pop(unit.id, None)
    events = [
        Event(
            EventKind.UNIT_EXITED,
            call.source,
            unit.id,
            {"reason": effect.reason},
        )
    ]
    for status in list(unit.statuses):
        events += drop_status(state, unit.id, status, "exited")
    events += cancel_charges(state, unit.id, "exited")
    return Applied(events=tuple(events))


def _free_cell(state: BattleState, wanted: Cell) -> Cell | None:
    """Finds the free cell nearest to a cell of the grid.

    A cell is free if no unit on the field or KO stands on it and it is not an
    obstacle.

    Args:
        state: The battle, with a grid.
        wanted: The cell asked for, which is the answer if it is free.

    Returns:
        The free cell at the least distance from `wanted` (the first by row and
        then by column among those at the same distance); None if the grid has
        none.
    """
    grid = state.grid
    assert grid is not None, "a battle with a grid"
    taken = occupied(state) | grid.obstacles
    cells = ((x, y) for y in range(grid.height) for x in range(grid.width))
    return next(
        (cell for cell in by_distance(wanted, cells) if cell not in taken), None
    )


def _facing_on_entry(state: BattleState, unit: UnitState) -> Facing:
    """Gives the way a unit that has just entered is turned.

    Returns:
        The facing the reserve wrote for the unit; else the one toward the
        nearest fighting enemy (on the field with hit points left), in the
        order of the battle for equal distances; else down.
    """
    if unit.facing is not None:
        return unit.facing
    assert unit.position is not None, "a unit that enters a grid has a cell"
    foes = [
        other.position
        for other in state.fighting_units()
        if other.team is not unit.team and other.position is not None
    ]
    return facing_toward_nearest(unit.position, foes, None)


@handles("enter")
def enter_unit(state: BattleState, effect: EnterEffect, call: Call) -> Applied:
    """Brings a unit of the reserve onto the field.

    Args:
        state: The battle.
        effect: The unit, the cell it should take and its readiness.
        call: Unused: the effect acts on no unit and no cell of the call.

    Returns:
        Nothing if the unit is not in the reserve. On a grid with no free cell,
        the `entry_failed` event (data `unit` and `why`, here `no_free_cell`),
        and the unit stays in the reserve. Else `unit_entered` (no cause; data
        `cell`, `None` without a grid) and, on a grid, `unit_turned` (reason
        `entered`).
    """
    unit = state.units[effect.unit]
    if unit.unit_state is not UnitStatus.RESERVE:
        return Applied()
    cell = None
    if state.grid is not None:
        assert effect.cell is not None, "a battle with a grid names the cell"
        cell = _free_cell(state, effect.cell)
        if cell is None:
            data = {"unit": unit.id, "why": "no_free_cell"}
            return Applied(events=(Event(EventKind.ENTRY_FAILED, data=data),))
    unit.unit_state = UnitStatus.ON_FIELD
    unit.position = cell
    unit.born = state.applied
    state.timeline.readiness[unit.id] = effect.readiness
    events = [Event(EventKind.UNIT_ENTERED, subject=unit.id, data={"cell": cell})]
    if state.grid is not None:
        before = unit.facing
        unit.facing = _facing_on_entry(state, unit)
        data = {"before": before, "after": unit.facing, "reason": "entered"}
        events.append(Event(EventKind.UNIT_TURNED, subject=unit.id, data=data))
    return Applied(events=tuple(events))


@handles("set_objective")
def set_objective(
    state: BattleState, effect: SetObjectiveEffect, call: Call
) -> Applied:
    """Turns an objective of the scenario on or off.

    Args:
        state: The battle.
        effect: The objective and whether it counts from now on.
        call: Unused: the effect acts on no unit.

    Returns:
        The `objective_changed` event (data `objective` and `active`), or
        nothing if the objective already is as the effect says.
    """
    if state.objectives[effect.objective] == effect.active:
        return Applied()
    state.objectives[effect.objective] = effect.active
    data = {"objective": effect.objective, "active": effect.active}
    return Applied(events=(Event(EventKind.OBJECTIVE_CHANGED, data=data),))


@handles("give_skill")
def give_skill(state: BattleState, effect: GiveSkillEffect, call: Call) -> Applied:
    """Teaches the recipient a skill, at the end of its list.

    Args:
        state: The battle.
        effect: The skill.
        call: Who it acts for and on; the recipient may be any unit.

    Returns:
        Nothing: no event reports it, and a unit that has the skill already
        keeps its list as it is.
    """
    skills = recipient_unit(state, call).skills
    if effect.skill not in skills:
        skills.append(effect.skill)
    return Applied()


@handles("take_skill")
def take_skill(state: BattleState, effect: TakeSkillEffect, call: Call) -> Applied:
    """Takes a skill away from the recipient, keeping the order of the others.

    Args:
        state: The battle.
        effect: The skill.
        call: Who it acts for and on; the recipient may be any unit.

    Returns:
        Nothing: no event reports it, and a unit without the skill is not
        changed. A charge of that skill already started still resolves.
    """
    skills = recipient_unit(state, call).skills
    if effect.skill in skills:
        skills.remove(effect.skill)
    return Applied()
