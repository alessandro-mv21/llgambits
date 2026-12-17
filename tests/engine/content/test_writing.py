import json
from pathlib import Path

import pytest

from src.engine.catalog import KINDS, parse_content
from src.engine.content.loading import DEFAULT_ROOTS, read_documents
from src.engine.content.writing import content_hash, format_document

FIXTURES = Path(__file__).parents[1] / "fixtures" / "content"
DOCUMENTS = read_documents([*DEFAULT_ROOTS, FIXTURES])[0]
"""Every example and fixture file, which are all written by the writer."""


def test_every_example_and_fixture_file_is_in_the_written_form():
    assert DOCUMENTS
    for document in DOCUMENTS:
        text = Path(document.path).read_text(encoding="utf-8")
        assert format_document(document.kind, document.data) == text, document.path


def test_writing_then_loading_gives_the_same_definition():
    for document in DOCUMENTS:
        written = json.loads(format_document(document.kind, document.data))
        before = parse_content(document.kind, document.data)
        assert parse_content(document.kind, written) == before, document.path


def test_defaults_are_left_out_and_keys_follow_the_schema():
    text = format_document(
        "skills",
        {
            "name": "Hit",
            "id": "hit",
            "format": 2,
            "free": False,
            "max_distance": 1,
            "effects": [
                {"effect": {"type": "damage", "power": 100}, "sides": ["enemy"]}
            ],
        },
    )
    assert text == (
        '{\n  "format": 2,\n  "id": "hit",\n  "name": "Hit",\n  "max_distance": 1,\n'
        '  "effects": [{"effect": {"type": "damage", "power": 100}, "sides": ["enemy"]}]\n}\n'
    )


def test_type_comes_first_whatever_the_order_of_the_fields():
    text = format_document(
        "passives",
        {
            "format": 2,
            "id": "p",
            "name": "P",
            "reactions": [
                {
                    "trigger": {"event": "turn_started"},
                    "effects": [
                        {
                            "to": "bearer",
                            "effect": {
                                "amount": 1,
                                "resource": "ap",
                                "type": "gain_resource",
                            },
                        }
                    ],
                }
            ],
        },
    )
    assert '{"type": "gain_resource", "resource": "ap", "amount": 1}' in text


def test_what_a_union_needs_to_pick_its_member_is_kept():
    data = {
        "format": 2,
        "id": "hit",
        "name": "Hit",
        "max_distance": 1,
        "effects": [
            {
                "effect": {"type": "damage", "power": 100},
                "sides": ["enemy"],
                "if": {
                    "compare": {"quantity": "hp", "of": "other", "percent": False},
                    "op": "<",
                    "value": 5,
                },
            },
            {
                "effect": {"type": "damage", "power": 100},
                "sides": ["enemy"],
                "if": {"hit": {}},
            },
        ],
    }
    written = json.loads(format_document("skills", data))
    assert written["effects"][0]["if"]["compare"]["quantity"] == "hp"
    assert written["effects"][1]["if"] == {"hit": {}}
    assert parse_content("skills", written) == parse_content("skills", data)


def test_invalid_data_is_written_as_given():
    text = format_document("skills", {"id": "x", "max_distance": -1})
    assert json.loads(text) == {"id": "x", "max_distance": -1}
    assert text == '{\n  "id": "x",\n  "max_distance": -1\n}\n'


@pytest.mark.parametrize("data", [[], {}, [1, {"a": None}], "text", 3, None])
def test_any_json_value_can_be_written_for_every_kind(data):
    for kind in KINDS:
        assert json.loads(format_document(kind, data)) == data


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_numbers_are_refused(number):
    data = json.loads(f'{{"id": "x", "list": [{number}]}}')
    with pytest.raises(ValueError, match="not JSON"):
        format_document("skills", data)


def test_non_ascii_text_is_written_as_it_is():
    text = format_document("elements", {"format": 2, "id": "fire", "name": "Fuoco è"})
    assert '"name": "Fuoco è"' in text


def words(count: int, widen: int = 0) -> list[str]:
    """`count` strings of 4 letters, the first with `widen` more.

    Written on one line, `{"a": [...]}` at an indentation of 2 is `8 * count + 7`
    characters long (88 for 10 words), plus `widen`.
    """
    return ["a" * (4 + widen)] + ["abcd"] * (count - 1)


def test_a_container_stays_on_one_line_up_to_88_characters():
    fits = format_document("elements", {"a": words(10), "b": 1}).splitlines()
    assert len(fits[1]) == 88
    assert fits[1].startswith('  "a": ["aaaa", "abcd"')
    one_more = format_document("elements", {"a": words(11), "b": 1}).splitlines()
    assert one_more[1] == '  "a": ['
    assert one_more[2] == '    "aaaa",'


def test_the_comma_after_an_item_counts_in_the_width():
    # Without its comma the line is 88 characters long: 89 with it.
    last = format_document("elements", {"b": 1, "a": words(10, 1)}).splitlines()
    assert len(last[2]) == 88
    inner = format_document("elements", {"a": words(10, 1), "b": 1}).splitlines()
    assert inner[1] == '  "a": ['


def test_long_lines_break_one_item_per_line():
    short = {"id": "x", "nested": {"list": [{"key": "v" * 10}, {"key": "w" * 10}]}}
    assert format_document("elements", short) == (
        "{\n"
        '  "id": "x",\n'
        '  "nested": {"list": [{"key": "'
        + "v" * 10
        + '"}, {"key": "'
        + "w" * 10
        + '"}]}\n'
        "}\n"
    )
    long = {"id": "x", "nested": {"list": [{"key": "v" * 50}, {"key": "w" * 50}]}}
    assert format_document("elements", long) == (
        "{\n"
        '  "id": "x",\n'
        '  "nested": {\n'
        '    "list": [\n'
        '      {"key": "' + "v" * 50 + '"},\n'
        '      {"key": "' + "w" * 50 + '"}\n'
        "    ]\n"
        "  }\n"
        "}\n"
    )


def test_content_hash_is_stable():
    assert content_hash("") == "e3b0c44298fc1c14"
    assert content_hash("a\n") == content_hash("a\n")
    assert content_hash("a\n") != content_hash("b\n")
    assert len(content_hash("è")) == 16


def test_writing_twice_gives_the_same_text():
    for document in DOCUMENTS:
        once = format_document(document.kind, document.data)
        assert format_document(document.kind, json.loads(once)) == once
