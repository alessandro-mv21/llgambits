"""Builders of content as plain dictionaries, laid out like the files.

Each builder returns what a JSON file would hold, with the fields tests rarely
change already filled in, so a test shows only what matters to it. `make_catalog`
loads them through `build_catalog`, the way files are loaded.
"""

from collections import deque
from collections.abc import Sequence
from typing import Any

from pydantic import TypeAdapter

from src.engine.battle import Battle
from src.engine.catalog import Catalog
from src.engine.constants import FORMAT_VERSION
from src.engine.content.loading import KINDS, Document, build_catalog
from src.engine.defs.effects import EffectDef
from src.engine.effects.base import Applied, Call, Effect
from src.engine.effects.do import Do
from src.engine.effects.life import KnockOut
from src.engine.events import LOG_ONLY, Event, EventKind
from src.engine.setup import new_state
from src.engine.state import BattleState

Data = dict[str, Any]


def stats(**fields: object) -> Data:
    """Statistics of a unit: 100 HP, 10 attack, no defence, 100 speed, 3 moves."""
    return {
        "max_hp": 100,
        "attack": 10,
        "defence": 0,
        "speed": 100,
        "movement_range": 3,
    } | fields


def unit(
    id: str,
    team: str = "player",
    at: tuple[int, int] | None = (0, 0),
    **fields: Any,
) -> Data:
    """A unit of a scenario written in full, standing on `at` (none if None).

    `stats` is given as the fields to change from `stats()`; any other field
    replaces the one of the same name.
    """
    data: Data = {
        "id": id,
        "name": id.capitalize(),
        "team": team,
        "stats": stats(**fields.pop("stats", {})),
    }
    return data | ({"position": list(at)} if at is not None else {}) | fields


def skill(id: str, *entries: Data, **fields: Any) -> Data:
    """A skill that reaches adjacent cells and does `entries` in order."""
    return {
        "id": id,
        "name": id.capitalize(),
        "max_distance": 1,
        "effects": list(entries),
    } | fields


def enemies(effect: Data, **fields: Any) -> Data:
    """An effect entry of a skill, acting on the enemies in its area."""
    return {"to": "units", "sides": ["enemy"], "effect": effect} | fields


def to(who: str | None, effect: Data, **fields: Any) -> Data:
    """An effect entry of a reaction, acting on `who` (no recipient if None)."""
    return ({"to": who} if who is not None else {}) | {"effect": effect} | fields


def say(text: str) -> Data:
    """A dialogue effect where the narrator says `text`."""
    return {"type": "dialogue", "lines": [{"speaker": "Narrator", "text": text}]}


def reaction(trigger: str | Data, *entries: Data, **fields: Any) -> Data:
    """A reaction to an event, given by name or as a full trigger."""
    return {
        "trigger": {"event": trigger} if isinstance(trigger, str) else trigger,
        "effects": list(entries),
    } | fields


def grid(width: int = 5, height: int = 5, **fields: Any) -> Data:
    """A board of `width` by `height` cells."""
    return {"width": width, "height": height} | fields


def scenario(
    *units: Data, board: Data | None = None, gridless: bool = False, **fields: Any
) -> Data:
    """The scenario `test`, on a 5 by 5 board unless `board` or `gridless`."""
    data: Data = {"id": "test", "name": "Test", "units": list(units)}
    if not gridless:
        data["board"] = board if board is not None else grid()
    return data | fields


def make_catalog(scenario: Data | None = None, **content: list[Data]) -> Catalog:
    """Loads contents given as dictionaries, through `build_catalog`.

    Args:
        scenario: The one scenario, if any; an alternative to
            `scenarios=[...]`, not to be combined with it.
        **content: Lists of contents by kind (`skills=[...]`, `units=[...]`).

    Returns:
        The catalog; each content has the path `<kind>/<id>.json`.

    Raises:
        TypeError: If a keyword is not a kind of content, or `scenario` comes
            together with `scenarios`.
        ContentErrors: If a content is not valid.
    """
    unknown = sorted(set(content) - set(KINDS))
    if unknown:
        raise TypeError(f"unknown kind of content: {', '.join(unknown)}")
    contents = dict(content)
    if scenario is not None:
        if "scenarios" in contents:
            raise TypeError("give either scenario or scenarios, not both")
        contents["scenarios"] = [scenario]
    documents = [
        Document(kind, f"{kind}/{data['id']}.json", {"format": FORMAT_VERSION} | data)
        for kind in KINDS
        for data in contents.get(kind, [])
    ]
    return build_catalog(documents)


def make_state(catalog: Catalog, seed: int = 1) -> BattleState:
    """The state a battle on the scenario `test` of `catalog` starts from."""
    return new_state(catalog, "test", seed)


def make_battle(catalog: Catalog, seed: int = 1) -> Battle:
    """A battle on the scenario `test` of `catalog`, not started."""
    return Battle.create(catalog, "test", seed)


def seen(fight: Battle, start: int = 0) -> list[tuple[str, str | None]]:
    """Kind and subject of the events of the log from index `start`, leaving
    out those that are only for the log."""
    return [
        (e.kind.value, e.subject)
        for e in fight.state.log[start:]
        if e.kind not in LOG_ONLY
    ]


def knock_out(fight: Battle, *units: str) -> None:
    """Takes the units to 0 hit points, knocks them out and lets the battle go on."""
    for unit_id in units:
        fight.state.units[unit_id].hp = 0
    fight.drain([KnockOut(unit_id, None) for unit_id in units])
    fight.consequences()


_EFFECT = TypeAdapter(EffectDef)


def do(
    fight: Battle,
    data: Data,
    recipient: str = "b",
    source: str | None = "a",
    me: str = "a",
) -> None:
    """Applies the effect written as `data` to `recipient`, for `source`, and
    lets its consequences settle. The effect is "I" for unit `me`."""
    call = Call(me=me, source=source, recipient=recipient)
    fight.drain([Do(_EFFECT.validate_python(data), call)])


def events_of(fight: Battle, kind: EventKind) -> list[Event]:
    """The events of the log of one kind, in order."""
    return [event for event in fight.state.log if event.kind == kind]


class Emit:
    """An effect that emits the events it is given and has the given children."""

    def __init__(self, events: Sequence[Event], children: Sequence[Effect] = ()):
        self.events = tuple(events)
        self.children = tuple(children)

    def apply(self, state: BattleState) -> Applied:
        return Applied(self.events, self.children)


class ScriptedDice:
    """Dice that give the numbers they are told to, in order.

    Asking for more numbers than were given is an `AssertionError`, so a test
    also checks how many rolls the engine makes.
    """

    def __init__(self, percents: Sequence[int], rolls: Sequence[int] = ()):
        self._percents = deque(percents)
        self._rolls = deque(rolls)

    def percent(self) -> int:
        assert self._percents, "more percent rolls than the test scripted"
        return self._percents.popleft()

    def damage_roll(self) -> int:
        assert self._rolls, "more damage rolls than the test scripted"
        return self._rolls.popleft()

    def left(self) -> tuple[int, int]:
        """How many percent rolls and damage rolls are still to be given."""
        return len(self._percents), len(self._rolls)
