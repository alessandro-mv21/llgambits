from src.engine.defs.base import Direction
from src.engine.defs.reactions import TRIGGER_EVENTS
from src.engine.events import (
    LOG_ONLY,
    Event,
    EventKind,
    HitSnapshot,
    canonical_json,
    fingerprint,
)

STEP = Event(EventKind.STEP, subject="ramza", data={"from": (3, 4), "to": (3, 3)})
SAY = Event(
    EventKind.DIALOGUE,
    data={
        "id": "intro",
        "lines": [{"speaker": "Narratore", "unit": None, "text": "Città"}],
    },
)
HIT = HitSnapshot(
    7, "boss", "ultima", "slash", ("reaction",), Direction.SIDE, True, "fire"
)
DAMAGE = Event(
    EventKind.DAMAGE,
    cause="boss",
    subject="ultima",
    data={
        "amount": 12,
        "hp": 30,
        "element": "fire",
        "steps": (("attack", 20), ("marked", 40)),
        "immune": False,
    },
    hit=HIT,
)


def test_triggers_listen_to_every_event_but_the_log_only_ones():
    assert TRIGGER_EVENTS == {k.value for k in EventKind if k not in LOG_ONLY} | {
        "any",
        "hit_dealt",
        "hit_taken",
    }


def test_the_log_only_events_are_the_five_of_the_log():
    assert {k.value for k in LOG_ONLY} == {
        "reaction_fired",
        "reaction_blocked",
        "effect_skipped",
        "numeric_overflow",
        "entry_failed",
    }


def test_an_event_has_empty_defaults():
    event = Event(EventKind.BATTLE_STARTED)

    assert (event.cause, event.subject, event.data, event.hit) == (None, None, {}, None)


def test_events_serialize_canonically():
    assert canonical_json(STEP.to_json()) == (
        '{"cause":null,"data":{"from":[3,4],"to":[3,3]},"hit":null,"kind":"step","subject":"ramza"}'
    )
    hit = HitSnapshot(
        3, "boss", "ultima", "slash", ("reaction",), Direction.BACK, False, "physical"
    )
    assert canonical_json(hit.to_json()) == (
        '{"critical":false,"direction":"back","element":"physical","id":3,'
        '"skill":"slash","source":"boss","tags":["reaction"],"target":"ultima"}'
    )


def test_a_hit_snapshot_keeps_each_field_under_its_own_key():
    assert HIT.to_json() == {
        "id": 7,
        "source": "boss",
        "target": "ultima",
        "skill": "slash",
        "tags": ["reaction"],
        "direction": "side",
        "critical": True,
        "element": "fire",
    }


def test_an_event_keeps_each_field_under_its_own_key():
    assert DAMAGE.to_json() == {
        "kind": "damage",
        "cause": "boss",
        "subject": "ultima",
        "data": {
            "amount": 12,
            "hp": 30,
            "element": "fire",
            "steps": [["attack", 20], ["marked", 40]],
            "immune": False,
        },
        "hit": HIT.to_json(),
    }


def test_json_values_are_plain_lists_and_strings():
    hit = DAMAGE.to_json()["hit"]
    assert isinstance(hit, dict)
    assert type(hit["direction"]) is str
    assert type(hit["tags"]) is list
    assert type(DAMAGE.to_json()["kind"]) is str

    enums = Event(
        EventKind.UNIT_TURNED,
        data={
            "after": Direction.BACK,
            "nested": {"cells": [(1, 2)], "side": Direction.SIDE},
        },
    )
    data = enums.to_json()["data"]
    assert isinstance(data, dict)
    assert type(data["after"]) is str
    assert type(data["nested"]["side"]) is str
    assert type(data["nested"]["cells"]) is list
    assert type(data["nested"]["cells"][0]) is list


def test_canonical_json_sorts_keys_at_every_depth_and_has_no_spaces():
    assert (
        canonical_json({"b": [{"z": 1, "a": 2}], "a": None})
        == '{"a":null,"b":[{"a":2,"z":1}]}'
    )


def test_canonical_json_keeps_non_ascii_characters():
    assert canonical_json({"text": "Città è già"}) == '{"text":"Città è già"}'


def test_the_fingerprint_is_portable():
    assert fingerprint([STEP, SAY]) == "6a4ea9a34528"
    assert fingerprint([]) == "4f53cda18c2b"
    assert fingerprint([DAMAGE]) == "3e42183d8602"


def test_the_fingerprint_depends_on_the_order_of_the_events():
    assert fingerprint([SAY, STEP]) != fingerprint([STEP, SAY])
