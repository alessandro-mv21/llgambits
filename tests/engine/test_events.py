import copy
import dataclasses
from types import MappingProxyType

import pytest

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
    7,
    "boss",
    "ultima",
    "slash",
    ("reaction",),
    Direction.SIDE,
    True,
    "fire",
    crit_chance=100,
    dodge_chance=15,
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
    reaction=3,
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

    assert (
        event.cause,
        event.subject,
        event.data,
        event.hit,
        event.reaction,
    ) == (None, None, {}, None, None)


def test_events_serialize_canonically():
    assert canonical_json(STEP.to_json()) == (
        '{"cause":null,"data":{"from":[3,4],"to":[3,3]},"hit":null,"kind":"step","reaction":null,"subject":"ramza"}'
    )
    hit = HitSnapshot(
        3,
        "boss",
        "ultima",
        "slash",
        ("reaction",),
        Direction.BACK,
        False,
        "physical",
        crit_chance=10,
    )
    assert canonical_json(hit.to_json()) == (
        '{"crit_chance":10,"critical":false,"direction":"back",'
        '"dodge_chance":null,"element":"physical","id":3,'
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
        "crit_chance": 100,
        "dodge_chance": 15,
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
        "reaction": 3,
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
    assert data == {"after": "back", "nested": {"cells": [[1, 2]], "side": "side"}}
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
    assert fingerprint([STEP, SAY]) == "0f5ae3a25121"
    assert fingerprint([]) == "4f53cda18c2b"
    assert fingerprint([DAMAGE]) == "d9be8c157aa7"


def test_the_hit_of_an_event_lists_its_chances():
    assert canonical_json([DAMAGE.to_json()]) == (
        '[{"cause":"boss","data":{"amount":12,"element":"fire","hp":30,'
        '"immune":false,"steps":[["attack",20],["marked",40]]},'
        '"hit":{"crit_chance":100,"critical":true,"direction":"side",'
        '"dodge_chance":15,"element":"fire","id":7,"skill":"slash",'
        '"source":"boss","tags":["reaction"],"target":"ultima"},'
        '"kind":"damage","reaction":3,"subject":"ultima"}]'
    )


def test_the_fingerprint_depends_on_the_order_of_the_events():
    assert fingerprint([SAY, STEP]) != fingerprint([STEP, SAY])


def test_an_enum_in_the_data_is_fingerprinted_by_its_value():
    turned = Event(
        EventKind.UNIT_TURNED,
        subject="ramza",
        data={"before": None, "after": Direction.BACK, "reason": "step"},
    )

    assert fingerprint([turned]) == "0c9807e2a1d3"


def test_strings_are_escaped_the_way_json_does_and_nothing_more():
    text = 'It\'s "x" \\ a/b\n\t\x01 è <>&+\x0b\x1f\x7f\u2028'
    said = Event(
        EventKind.DIALOGUE,
        data={
            "id": "esc",
            "lines": [{"speaker": "Ramza", "unit": "ramza", "text": text}],
        },
    )

    assert canonical_json([said.to_json()]) == (
        r"""[{"cause":null,"data":{"id":"esc","lines":[{"speaker":"Ramza","""
        r""""text":"It's \"x\" \\ a/b\n\t\u0001 è <>&+\u000b\u001f"""
        "\x7f\u2028"
        r"""","unit":"ramza"}]},"""
        r""""hit":null,"kind":"dialogue","reaction":null,"subject":null}]"""
    )
    assert fingerprint([said]) == "90a3e7e3c255"


def test_an_event_does_not_follow_the_dictionary_it_was_built_from():
    data = {"from": (3, 4), "to": (3, 3)}
    event = Event(EventKind.STEP, subject="ramza", data=data)
    before = fingerprint([event])

    data["to"] = (9, 9)
    data["extra"] = 1

    assert event.data == {"from": (3, 4), "to": (3, 3)}
    assert fingerprint([event]) == before


def test_the_data_of_an_event_cannot_be_changed():
    event = Event(EventKind.STEP, subject="ramza", data={"from": (3, 4), "to": (3, 3)})

    with pytest.raises(TypeError):
        event.data["to"] = (0, 0)


def test_events_without_data_do_not_share_it():
    first, second = Event(EventKind.TURN_ENDED), Event(EventKind.TURN_ENDED)

    assert first.data is not second.data
    assert isinstance(first.data, MappingProxyType)
    assert first == second


def test_an_event_is_shared_by_deep_copies():
    event = Event(EventKind.STEP, subject="ramza", data={"from": (3, 4), "to": (3, 3)})
    battle_like = {"log": [event, DAMAGE]}

    assert copy.deepcopy(event) is event
    copied = copy.deepcopy(battle_like)
    assert copied == battle_like
    assert copied["log"][0] is event
    assert copied["log"][1] is DAMAGE


def test_an_event_can_still_be_copied_and_replaced():
    assert copy.copy(DAMAGE) == DAMAGE
    moved = dataclasses.replace(STEP, subject="ultima")

    assert (moved.subject, moved.data) == ("ultima", STEP.data)
    assert moved.to_json()["data"] == {"from": [3, 4], "to": [3, 3]}
    assert isinstance(moved.data, MappingProxyType)
