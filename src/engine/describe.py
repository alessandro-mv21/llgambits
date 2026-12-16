"""Events told as one line of English each.

`TEMPLATES` holds one function per kind of event, which reads the cause, the
subject, the data and the hit of the event, as `EventKind` documents them, and
writes a short sentence. `describe` picks the function of an event.

Conventions of the lines:

- Units are written with their display name, `names[id]`; an id that is not in
  `names` stands for itself. Ids of skills, statuses, zones, resources and
  objectives are written as they are: the events do not know their names.
- A cell is `(x, y)`.
- What an event may lack is left out of the line, not written as `None`: the
  cause ("from Boss"), the cell without a grid, the aim of a skill, and the
  duration of a status or a zone, which is then permanent.
- `reaction_fired` and the other kinds that only the log keeps are told too,
  for the one who reads the whole log.

Examples, with `names = {"ramza": "Ramza", "boss": "Boss"}`:

    Ramza steps from (3, 4) to (3, 3)
    Boss takes 17 physical damage from Ramza (23 HP left)
    Battle over: victory (objective: win)
"""

from collections.abc import Callable, Mapping

from src.engine.events import Event, EventKind

Namer = Callable[[str | None], str]
"""Gives the name of a unit from its id; `None` is nobody in particular."""

Template = Callable[[Event, Namer], str]
"""Writes the line of an event, given the way to name the units."""

TEMPLATES: dict[EventKind, Template] = {}
"""The line of each kind of event: one entry for every `EventKind`."""


def _template(kind: EventKind) -> Callable[[Template], Template]:
    """Registers a function as the line of a kind of event."""

    def register(function: Template) -> Template:
        TEMPLATES[kind] = function
        return function

    return register


def cell_text(cell: object) -> str:
    """Writes a cell as `(x, y)`."""
    assert isinstance(cell, tuple), "a cell is a pair of coordinates"
    return f"({', '.join(str(part) for part in cell)})"


def _where(value: object, name: Namer) -> str:
    """Writes what an effect acts on: a cell, or a unit by its name."""
    if isinstance(value, tuple):
        return cell_text(value)
    assert isinstance(value, str), "an effect acts on a cell or on a unit"
    return name(value)


def _from(event: Event, name: Namer, word: str = "from") -> str:
    """Writes ` from <cause>` (or with another word), nothing if no one caused it."""
    return "" if event.cause is None else f" {word} {name(event.cause)}"


def plural(count: object, noun: str) -> str:
    """Writes a count and its noun: `1 turn`, `3 turns`."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def duration(turns: object) -> str:
    """Writes how long a status or a zone lasts, or that it stays."""
    return " permanently" if turns is None else f" for {plural(turns, 'turn')}"


def _aim(data: Mapping[str, object], name: Namer) -> str:
    """Writes where a skill goes: ` at <cell>`, ` on <unit>` or nothing."""
    if data["aim"] is not None:
        return f" at {cell_text(data['aim'])}"
    if data["target"] is not None:
        assert isinstance(data["target"], str), "a target is a unit id"
        return f" on {name(data['target'])}"
    return ""


def _hit_skill(event: Event) -> str:
    """Gives the skill of the hit an event is about."""
    assert event.hit is not None, f"{event.kind} belongs to a hit"
    return event.hit.skill


@_template(EventKind.BATTLE_STARTED)
def _battle_started(event: Event, name: Namer) -> str:
    return "Battle started"


@_template(EventKind.TURN_STARTED)
def _turn_started(event: Event, name: Namer) -> str:
    data = event.data
    kind = "extra turn" if data["extra"] else "turn"
    return (
        f"{name(event.subject)} starts {kind} {data['unit_turns']} "
        f"(battle turn {data['battle_turns']})"
    )


@_template(EventKind.TURN_SKIPPED)
def _turn_skipped(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} skips the turn ({event.data['status']})"


@_template(EventKind.TURN_CLOSING)
def _turn_closing(event: Event, name: Namer) -> str:
    cell = event.data["cell"]
    where = "" if cell is None else f" at {cell_text(cell)}"
    return f"{name(event.subject)} is about to end the turn{where}"


@_template(EventKind.TURN_ENDED)
def _turn_ended(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} ends the turn"


@_template(EventKind.BATTLE_ENDED)
def _battle_ended(event: Event, name: Namer) -> str:
    data = event.data
    objectives = data["objectives"]
    assert isinstance(objectives, list), "the objectives are a list of ids"
    why = f"{data['reason']}: {', '.join(objectives)}" if objectives else data["reason"]
    return f"Battle over: {data['result']} ({why})"


@_template(EventKind.SKILL_USED)
def _skill_used(event: Event, name: Namer) -> str:
    data = event.data
    how = [
        label
        for label, flag in (
            ("reaction", data["from_reaction"]),
            ("charged", data["from_charge"]),
        )
        if flag
    ]
    suffix = f" ({', '.join(how)})" if how else ""
    return f"{name(event.cause)} uses {data['skill']}{_aim(data, name)}{suffix}"


@_template(EventKind.CHARGE_STARTED)
def _charge_started(event: Event, name: Namer) -> str:
    data = event.data
    return f"{name(event.cause)} starts charging {data['skill']}{_aim(data, name)}"


@_template(EventKind.CHARGE_CANCELED)
def _charge_canceled(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.cause)}'s charge of {data['skill']} is canceled "
        f"({data['reason']})"
    )


@_template(EventKind.UNIT_TURNED)
def _unit_turned(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} turns {event.data['after']}"


@_template(EventKind.STEP)
def _step(event: Event, name: Namer) -> str:
    data = event.data
    return f"{name(event.subject)} steps from {cell_text(data['from'])} to {cell_text(data['to'])}"


@_template(EventKind.HIT_EVADED)
def _hit_evaded(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} evades {_hit_skill(event)} from {name(event.cause)}"


@_template(EventKind.HIT_INCOMING)
def _hit_incoming(event: Event, name: Namer) -> str:
    return (
        f"{name(event.cause)}'s {_hit_skill(event)} is about to hit "
        f"{name(event.subject)}"
    )


@_template(EventKind.HIT_ABSORBED)
def _hit_absorbed(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} absorbs {_hit_skill(event)} from {name(event.cause)}"


@_template(EventKind.HIT_CONCLUDED)
def _hit_concluded(event: Event, name: Namer) -> str:
    return (
        f"{name(event.cause)}'s {_hit_skill(event)} on {name(event.subject)}: "
        f"{event.data['outcome']}"
    )


@_template(EventKind.DAMAGE)
def _damage(event: Event, name: Namer) -> str:
    data = event.data
    left = f"{data['hp']} HP left"
    if event.hit is not None and event.hit.critical:
        left += ", critical hit"
    if data["immune"]:
        what = f"is immune to {data['element']} damage"
    else:
        what = f"takes {data['amount']} {data['element']} damage"
    return f"{name(event.subject)} {what}{_from(event, name)} ({left})"


@_template(EventKind.HEAL)
def _heal(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.subject)} heals {data['amount']} HP{_from(event, name)} "
        f"(now {data['hp']} HP)"
    )


@_template(EventKind.HP_LOST)
def _hp_lost(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.subject)} loses {data['amount']} HP{_from(event, name)} "
        f"({data['hp']} HP left)"
    )


@_template(EventKind.HP_CAPPED)
def _hp_capped(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.subject)}'s HP is capped at {data['hp']} (lost {data['amount']})"
    )


@_template(EventKind.KNOCKED_OUT)
def _knocked_out(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} is knocked out{_from(event, name, 'by')}"


@_template(EventKind.REVIVED)
def _revived(event: Event, name: Namer) -> str:
    return (
        f"{name(event.subject)} is revived{_from(event, name, 'by')} "
        f"({event.data['hp']} HP)"
    )


@_template(EventKind.STATUS_APPLIED)
def _status_applied(event: Event, name: Namer) -> str:
    data = event.data
    charges = data["charges"]
    suffix = "" if charges is None else f" ({plural(charges, 'charge')})"
    return (
        f"{name(event.subject)} gets {data['status']}{_from(event, name)}"
        f"{duration(data['turns'])}{suffix}"
    )


@_template(EventKind.STATUS_REMOVED)
def _status_removed(event: Event, name: Namer) -> str:
    data = event.data
    return f"{name(event.subject)} loses {data['status']} ({data['reason']})"


@_template(EventKind.CHARGES_CHANGED)
def _charges_changed(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.subject)}'s {data['status']} charges: "
        f"{data['before']} -> {data['after']}"
    )


@_template(EventKind.ZONE_CREATED)
def _zone_created(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{data['zone']} appears at {cell_text(data['cell'])}"
        f"{_from(event, name, 'by')}{duration(data['turns'])}"
    )


@_template(EventKind.ZONE_REMOVED)
def _zone_removed(event: Event, name: Namer) -> str:
    data = event.data
    return f"{data['zone']} at {cell_text(data['cell'])} disappears ({data['reason']})"


@_template(EventKind.RESOURCE_CHANGED)
def _resource_changed(event: Event, name: Namer) -> str:
    data = event.data
    return (
        f"{name(event.subject)}'s {data['resource']}: "
        f"{data['before']} -> {data['after']} ({data['reason']})"
    )


@_template(EventKind.READINESS_CHANGED)
def _readiness_changed(event: Event, name: Namer) -> str:
    data = event.data
    return f"{name(event.subject)}'s readiness: {data['before']} -> {data['after']}"


@_template(EventKind.EXTRA_TURN)
def _extra_turn(event: Event, name: Namer) -> str:
    return f"{name(event.subject)} gets an extra turn"


@_template(EventKind.DIALOGUE)
def _dialogue(event: Event, name: Namer) -> str:
    lines = event.data["lines"]
    assert isinstance(lines, list), "a dialogue has a list of lines"
    return " / ".join(f"{line['speaker']}: {line['text']}" for line in lines)


@_template(EventKind.VARIABLE_CHANGED)
def _variable_changed(event: Event, name: Namer) -> str:
    data = event.data
    return f"Variable {data['variable']}: {data['before']} -> {data['after']}"


@_template(EventKind.OBJECTIVE_CHANGED)
def _objective_changed(event: Event, name: Namer) -> str:
    data = event.data
    state = "active" if data["active"] else "inactive"
    return f"Objective {data['objective']} becomes {state}"


@_template(EventKind.UNIT_ENTERED)
def _unit_entered(event: Event, name: Namer) -> str:
    cell = event.data["cell"]
    where = "the battle" if cell is None else f"at {cell_text(cell)}"
    return f"{name(event.subject)} enters {where}"


@_template(EventKind.UNIT_EXITED)
def _unit_exited(event: Event, name: Namer) -> str:
    return (
        f"{name(event.subject)} leaves the battle{_from(event, name, 'by')} "
        f"({event.data['reason']})"
    )


@_template(EventKind.REACTION_FIRED)
def _reaction_fired(event: Event, name: Namer) -> str:
    data = event.data
    return f"Reaction {data['instance']} fires on event {data['event']}"


@_template(EventKind.REACTION_BLOCKED)
def _reaction_blocked(event: Event, name: Namer) -> str:
    data = event.data
    return f"Reaction {data['instance']} is blocked on event {data['event']}"


@_template(EventKind.EFFECT_SKIPPED)
def _effect_skipped(event: Event, name: Namer) -> str:
    data = event.data
    recipient = data["recipient"]
    where = "" if recipient is None else f" on {_where(recipient, name)}"
    return f"Effect {data['effect']}{where} skipped: {data['why']}"


@_template(EventKind.NUMERIC_OVERFLOW)
def _numeric_overflow(event: Event, name: Namer) -> str:
    return f"Number beyond 64 bits in {event.data['where']}"


@_template(EventKind.ENTRY_FAILED)
def _entry_failed(event: Event, name: Namer) -> str:
    data = event.data
    assert isinstance(data["unit"], str), "the unit that fails to enter is an id"
    return f"{name(data['unit'])} cannot enter: {data['why']}"


def describe(event: Event, names: Mapping[str, str]) -> str:
    """Tells an event in one line.

    Args:
        event: The event.
        names: Display names of the units, by id. A unit that is not in it is
            written with its id.

    Returns:
        The line, without a line break; see the module docstring for the
        conventions.
    """

    def name(unit: str | None) -> str:
        if unit is None:
            return "someone"
        return names.get(unit, unit)

    return TEMPLATES[event.kind](event, name)
