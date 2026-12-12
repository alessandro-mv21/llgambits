"""Effects of the direction of the battle that talk and keep its variables."""

from src.engine.conditions import Context, event_context, who
from src.engine.defs.effects import AddVariableEffect, DialogueEffect, SetVariableEffect
from src.engine.effects.base import Applied, Call, handles
from src.engine.events import Event, EventKind
from src.engine.state import BattleState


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
