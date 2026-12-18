import json

import pytest
from pydantic import ValidationError

from src.engine.catalog import KINDS
from src.engine.commands import IllegalCommand
from src.engine.content.errors import ContentError, ContentErrors
from src.engine.controller import choose, play_out
from src.engine.defs.base import Facing
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.events import fingerprint
from src.engine.replay import (
    Divergence,
    Recorder,
    ReplayOutcome,
    catalog_of,
    check_replay,
    content_of,
    load_replay,
    replay_scenario,
    save_replay,
)
from tests.engine.helpers import (
    enemies,
    make_catalog,
    reaction,
    say,
    scenario,
    skill,
    stats,
    to,
    unit,
)


def recorded():
    catalog = make_catalog(
        skills=[
            skill("attack", enemies({"type": "damage", "power": 100})),
            skill("unused", enemies({"type": "heal", "amount": 1})),
        ],
        scenario=scenario(
            unit("frisk", at=None, skills=["attack"]),
            unit("froggit", team="opponent", at=None, skills=["attack"]),
            gridless=True,
        ),
    )
    recorder = Recorder(catalog, "test", seed=5)
    play_out(recorder)
    return recorder.replay()


def duel(seed=5):
    """A recorder on a duel where frisk is faster and the two use different skills.

    Frisk hits with `attack` (power 100), Froggit with `strike` (power 130), so
    changing `strike` first matters at the third command: frisk's attack and
    the end of his turn come before.
    """
    catalog = make_catalog(
        skills=[
            skill("attack", enemies({"type": "damage", "power": 100})),
            skill("strike", enemies({"type": "damage", "power": 130})),
        ],
        scenario=scenario(
            unit("frisk", at=None, skills=["attack"], stats={"speed": 120}),
            unit("froggit", team="opponent", at=None, skills=["strike"]),
            gridless=True,
        ),
    )
    return Recorder(catalog, "test", seed=seed)


def test_a_replay_round_trips_and_plays_back(tmp_path):
    replay = recorded()
    save_replay(replay, tmp_path / "replay.json")
    loaded = load_replay(tmp_path / "replay.json")
    assert loaded == replay and check_replay(loaded) is None
    assert replay.content["scenario"]["id"] == "test"
    assert [s["id"] for s in replay.content["skills"]] == ["attack"]
    assert replay.outcome is not None and replay.outcome.reason == "objective"


def test_a_changed_rule_names_the_first_diverging_command():
    replay = recorded()
    replay.content["skills"][0]["effects"][0]["effect"]["power"] = 150
    divergence = check_replay(replay)
    assert isinstance(divergence, Divergence) and divergence.index == 0
    assert divergence.expected == replay.commands[0].fingerprint != divergence.actual


def test_a_rule_that_matters_later_is_found_at_its_command():
    recorder = duel()
    play_out(recorder)
    replay = recorder.replay()
    assert check_replay(replay) is None
    assert [c.command.type for c in replay.commands[:3]] == [
        "skill",
        "end_turn",
        "skill",
    ]
    strike = next(s for s in replay.content["skills"] if s["id"] == "strike")
    strike["effects"][0]["effect"]["power"] = 300
    divergence = check_replay(replay)
    assert divergence is not None and divergence.index == 2
    assert divergence.expected == replay.commands[2].fingerprint != divergence.actual


def test_check_on_own_content_unchanged():
    replay = recorded()
    assert check_replay(replay) is None
    assert check_replay(replay, None) is None
    replay.content["skills"][0]["effects"][0]["effect"]["power"] = 150
    assert check_replay(replay) is not None


def test_catalog_of_public():
    replay = recorded()
    catalog = catalog_of(replay.content)
    assert set(catalog.scenarios) == {"test"}
    assert set(catalog.skills) == {"attack"}
    assert replay_scenario(replay) == "test"


def test_check_on_same_catalog():
    recorder = duel()
    play_out(recorder)
    replay = recorder.replay()
    assert check_replay(replay, catalog_of(replay.content)) is None


def test_check_on_changed_catalog():
    recorder = duel()
    play_out(recorder)
    replay = recorder.replay()
    content = content_of(catalog_of(replay.content), "test")
    strike = next(s for s in content["skills"] if s["id"] == "strike")
    strike["effects"][0]["effect"]["power"] = 300
    divergence = check_replay(replay, catalog_of(content))
    assert divergence is not None and divergence.index == 2
    assert divergence.expected == replay.commands[2].fingerprint != divergence.actual
    assert check_replay(replay) is None


def test_check_on_a_catalog_ignores_the_content_of_the_replay():
    replay = recorded()
    other = catalog_of(recorded().content)
    replay.content["skills"][0]["effects"][0]["effect"]["power"] = 150
    assert check_replay(replay, other) is None


def test_check_unknown_scenario():
    replay = recorded()
    content = content_of(catalog_of(replay.content), "test")
    content["scenario"]["id"] = "other"
    with pytest.raises(KeyError, match="unknown scenario: test"):
        check_replay(replay, catalog_of(content))


def test_a_change_at_the_start_has_no_command_index():
    recorder = duel()
    play_out(recorder)
    replay = recorder.replay()
    froggit = next(
        u for u in replay.content["scenario"]["units"] if u["id"] == "froggit"
    )
    froggit["stats"]["speed"] = 300
    divergence = check_replay(replay)
    assert divergence is not None and divergence.index is None
    assert divergence.expected == replay.start_fingerprint != divergence.actual


def test_a_command_the_changed_rules_refuse_diverges_at_its_index():
    recorder = duel()
    play_out(recorder)
    replay = recorder.replay()
    froggit = next(
        u for u in replay.content["scenario"]["units"] if u["id"] == "froggit"
    )
    froggit["skills"] = []
    divergence = check_replay(replay)
    assert divergence is not None and divergence.index == 2
    assert divergence.expected == replay.commands[2].fingerprint
    assert divergence.actual.startswith("illegal")


def test_the_seed_is_kept_and_decides_the_dice():
    first, second = duel(seed=5), duel(seed=6)
    play_out(first)
    play_out(second)
    replay, other = first.replay(), second.replay()
    assert (replay.seed, other.seed) == (5, 6)
    assert replay.start_fingerprint == other.start_fingerprint
    assert [c.fingerprint for c in replay.commands] != [
        c.fingerprint for c in other.commands
    ]
    replay.seed = 6
    divergence = check_replay(replay)
    assert divergence is not None and divergence.index is not None


def test_the_content_has_every_kind_and_only_what_is_used():
    replay = recorded()
    assert set(replay.content) == {"scenario"} | (set(KINDS) - {"scenarios"})
    assert replay.content["skills"] != [] and len(replay.content["skills"]) == 1
    for kind in set(KINDS) - {"scenarios", "skills"}:
        assert replay.content[kind] == []
    assert replay.content["scenario"]["format"] == 2


def test_the_content_is_dumped_as_a_file_is_written():
    catalog = make_catalog(
        skills=[
            skill(
                "attack",
                enemies(
                    {"type": "damage", "power": 100},
                    **{"if": {"not": {"unit_state": "ko", "of": "other"}}},
                ),
            )
        ],
        scenario=scenario(
            unit("frisk", at=None, skills=["attack"]),
            unit("froggit", team="opponent", at=None),
            gridless=True,
        ),
    )
    replay = Recorder(catalog, "test", seed=1).replay()
    entry = replay.content["skills"][0]["effects"][0]
    assert entry["if"] == {"not": {"unit_state": "ko", "of": "other"}}
    assert "if_" not in entry
    assert "turn_limit" not in replay.content["scenario"]
    assert "jump" not in replay.content["scenario"]["units"][0]["stats"]


def test_a_command_keeps_its_defaulted_fields_in_the_file(tmp_path):
    recorder = duel()
    recorder.execute(SkillCommand(unit="frisk", skill="attack", target="froggit"))
    recorder.execute(EndTurnCommand(unit="frisk"))
    replay = recorder.replay()
    assert replay.commands[1].command == EndTurnCommand(unit="frisk", facing=None)
    save_replay(replay, tmp_path / "replay.json")
    saved = json.loads((tmp_path / "replay.json").read_text(encoding="utf-8"))
    assert saved["commands"][0]["command"] == {
        "type": "skill",
        "unit": "frisk",
        "skill": "attack",
        "aim": None,
        "target": "froggit",
    }
    assert saved["commands"][1]["command"] == {
        "type": "end_turn",
        "unit": "frisk",
        "facing": None,
    }
    assert load_replay(tmp_path / "replay.json") == replay


def test_an_unfinished_recording_has_no_outcome_and_plays_back():
    recorder = duel()
    assert recorder.replay().commands == []
    recorder.execute(choose(recorder.state))
    replay = recorder.replay()
    assert replay.outcome is None and len(replay.commands) == 1
    assert check_replay(replay) is None
    attack = next(s for s in replay.content["skills"] if s["id"] == "attack")
    attack["effects"][0]["effect"]["power"] = 300
    divergence = check_replay(replay)
    assert divergence is not None and divergence.index == 0
    assert divergence.expected == replay.commands[0].fingerprint != divergence.actual


def test_the_outcome_is_the_one_of_the_battle():
    recorder = duel()
    outcome = play_out(recorder)
    assert recorder.replay().outcome == ReplayOutcome(
        result=outcome.result,
        reason=outcome.reason,
        turns=outcome.turns,
        objectives=list(outcome.objectives),
    )
    assert outcome.turns > 1


def test_the_fingerprints_are_those_of_the_events_each_command_produced():
    recorder = duel()
    assert recorder.replay().start_fingerprint == fingerprint(recorder.state.log)
    known = len(recorder.state.log)
    recorder.execute(choose(recorder.state))
    replay = recorder.replay()
    assert replay.commands[0].fingerprint == fingerprint(recorder.state.log[known:])
    assert replay.commands[0].fingerprint != replay.start_fingerprint


def test_a_refused_command_raises_and_is_not_recorded():
    recorder = duel()
    recorder.execute(choose(recorder.state))
    before = recorder.replay()
    events = len(recorder.state.log)
    with pytest.raises(IllegalCommand):
        recorder.execute(SkillCommand(unit="froggit", skill="strike", target="frisk"))
    assert recorder.replay() == before
    assert len(recorder.state.log) == events


def test_a_replay_already_taken_does_not_follow_the_recording():
    recorder = duel()
    recorder.execute(choose(recorder.state))
    taken = recorder.replay()
    recorder.execute(choose(recorder.state))
    assert len(taken.commands) == 1 and len(recorder.replay().commands) == 2


def test_a_replay_of_another_format_is_not_loaded(tmp_path):
    path = tmp_path / "replay.json"
    save_replay(recorded(), path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["format"] = 1
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_replay(path)


def test_every_kind_of_content_is_copied_in_catalog_order_and_plays_back(tmp_path):
    """Contents are declared out of alphabetical order, with unused ones among
    them, so that neither sorting nor reversing nor copying everything passes."""
    catalog = make_catalog(
        elements=[
            {"id": "ice", "name": "Ice"},
            {"id": "fire", "name": "Fire"},
        ],
        resources=[
            {"id": "gold", "name": "Gold", "max": 9, "start": 1, "per_turn": 0},
            {
                "id": "mp",
                "name": "MP",
                "max": 5,
                "start": 5,
                "per_turn": 1,
                "all_units": True,
            },
            {
                "id": "ap",
                "name": "AP",
                "max": 4,
                "start": 2,
                "per_turn": 2,
                "all_units": True,
            },
        ],
        statuses=[
            {"id": "frozen", "name": "Frozen"},
            {
                "id": "burning",
                "name": "Burning",
                "modifiers": [{"stat": "attack", "op": "add", "value": -1}],
            },
        ],
        passives=[
            {"id": "frail", "name": "Frail"},
            {
                "id": "sturdy",
                "name": "Sturdy",
                "modifiers": [{"stat": "defence", "op": "add", "value": 2}],
            },
        ],
        zones=[
            {"id": "mud", "name": "Mud"},
            {"id": "ember", "name": "Ember"},
        ],
        units=[
            {"id": "orc", "name": "Orc", "stats": stats()},
            {"id": "goblin", "name": "Goblin", "stats": stats(), "skills": ["slash"]},
            {"id": "archer", "name": "Archer", "stats": stats()},
        ],
        skills=[
            skill("slash", enemies({"type": "damage", "power": 100})),
            skill("rest", enemies({"type": "heal", "amount": 1})),
            skill(
                "fireball",
                enemies({"type": "damage", "power": 120, "element": "fire"}),
                enemies({"type": "apply_status", "status": "burning", "turns": 2}),
                {
                    "to": "cells",
                    "effect": {"type": "create_zone", "zone": "ember", "turns": 2},
                },
                max_distance=4,
            ),
        ],
        scenario=scenario(
            unit(
                "hero",
                at=(0, 0),
                skills=["slash", "fireball"],
                passives=["sturdy"],
                stats={"speed": 200},
            ),
            {"id": "gob", "unit": "goblin", "team": "opponent", "position": [3, 0]},
            {"id": "arc", "unit": "archer", "team": "opponent", "position": [5, 0]},
            board={"width": 6, "height": 1},
        ),
    )
    recorder = Recorder(catalog, "test", seed=11)
    move = MoveCommand(unit="hero", path=[(1, 0), (2, 0)])
    fireball = SkillCommand(unit="hero", skill="fireball", aim=(4, 0))
    recorder.execute(move)
    recorder.execute(fireball)
    recorder.execute(EndTurnCommand(unit="hero", facing=Facing.RIGHT))
    play_out(recorder)
    replay = recorder.replay()
    ids = {
        kind: [d["id"] for d in documents]
        for kind, documents in replay.content.items()
        if kind != "scenario"
    }
    assert ids == {
        "elements": ["fire"],
        "resources": ["mp", "ap"],
        "statuses": ["burning"],
        "passives": ["sturdy"],
        "skills": ["slash", "fireball"],
        "zones": ["ember"],
        "units": ["goblin", "archer"],
    }
    assert replay.commands[0].command == move
    assert replay.commands[1].command == fireball
    assert check_replay(replay) is None
    save_replay(replay, tmp_path / "replay.json")
    saved = json.loads((tmp_path / "replay.json").read_text(encoding="utf-8"))
    assert saved["commands"][0]["command"]["path"] == [[1, 0], [2, 0]]
    assert saved["commands"][1]["command"]["aim"] == [4, 0]
    loaded = load_replay(tmp_path / "replay.json")
    assert loaded == replay
    assert loaded.commands[0].command == move and loaded.commands[1].command == fireball
    assert check_replay(loaded) is None


def assert_plays_back(catalog, tmp_path, held: dict[str, list[str]]) -> None:
    """Records a battle on `catalog`, saves it and checks it, and that the
    replay holds the ids of `held`."""
    recorder = Recorder(catalog, "test", seed=5)
    play_out(recorder)
    save_replay(recorder.replay(), tmp_path / "replay.json")
    loaded = load_replay(tmp_path / "replay.json")
    assert check_replay(loaded) is None
    assert {kind: [d["id"] for d in loaded.content[kind]] for kind in held} == held


# A skill nobody has, with references of its own.
METEOR = skill(
    "meteor",
    enemies({"type": "apply_status", "status": "scorched", "turns": 2}),
    enemies({"type": "damage", "power": 100, "element": "fire"}),
    costs=[{"resource": "mana", "amount": 1}],
)
METEOR_NEEDS = {
    "skills": ["attack", "meteor"],
    "statuses": ["scorched"],
    "resources": ["mana"],
    "elements": ["fire"],
}
NAMED_ONLY = {
    "trigger filter": {
        "passives": [
            {
                "id": "wary",
                "name": "Wary",
                "reactions": [
                    reaction(
                        {"event": "skill_used", "skill": "meteor"}, to(None, say("!"))
                    )
                ],
            }
        ]
    },
    "hit condition": {
        "passives": [
            {
                "id": "wary",
                "name": "Wary",
                "modifiers": [
                    {
                        "stat": "defence",
                        "op": "add",
                        "value": 5,
                        "if": {"hit": {"skill": "meteor"}},
                    }
                ],
            }
        ]
    },
    "skill taken away": {
        "passives": [{"id": "wary", "name": "Wary"}],
        "direction": [
            reaction(
                "battle_started",
                to("frisk", {"type": "take_skill", "skill": "meteor"}),
            )
        ],
    },
}


@pytest.mark.parametrize("case", NAMED_ONLY.values(), ids=NAMED_ONLY)
def test_a_replay_holds_what_is_only_named_and_what_that_names(case, tmp_path):
    catalog = make_catalog(
        elements=[{"id": "fire", "name": "Fire"}],
        resources=[{"id": "mana", "name": "Mana", "max": 3, "start": 3, "per_turn": 0}],
        statuses=[{"id": "scorched", "name": "Scorched"}],
        passives=case["passives"],
        skills=[skill("attack", enemies({"type": "damage", "power": 100})), METEOR],
        scenario=scenario(
            unit("frisk", at=None, skills=["attack"], passives=["wary"]),
            unit("froggit", team="opponent", at=None, skills=["attack"]),
            gridless=True,
            direction=case.get("direction", []),
        ),
    )
    assert_plays_back(catalog, tmp_path, METEOR_NEEDS)


def test_a_replay_holds_the_lists_of_a_model_the_scenario_replaces(tmp_path):
    model = {
        "id": "frog",
        "name": "Frog",
        "stats": stats(resistances={"fire": 50}),
        "skills": ["croak"],
        "passives": ["slimy"],
        "resources": {"mana": {}},
    }
    catalog = make_catalog(
        elements=[{"id": "fire", "name": "Fire"}],
        resources=[{"id": "mana", "name": "Mana", "max": 3, "start": 3, "per_turn": 0}],
        passives=[{"id": "slimy", "name": "Slimy"}],
        skills=[
            skill("attack", enemies({"type": "damage", "power": 100})),
            skill("croak", enemies({"type": "heal", "amount": 1})),
        ],
        units=[model],
        scenario=scenario(
            unit("frisk", at=None, skills=["attack"]),
            {
                "id": "froggit",
                "unit": "frog",
                "team": "opponent",
                "skills": ["attack"],
                "passives": [],
            },
            gridless=True,
        ),
    )
    assert_plays_back(
        catalog,
        tmp_path,
        {
            "skills": ["attack", "croak"],
            "passives": ["slimy"],
            "resources": ["mana"],
            "elements": ["fire"],
        },
    )


def _without_the_id_of_a_skill(content):
    del content["skills"][0]["id"]


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (
            dict.clear,
            [
                ContentError("content", key, "missing")
                for key in (*[k for k in KINDS if k != "scenarios"], "scenario")
            ],
        ),
        (
            lambda content: content.pop("zones"),
            [ContentError("content", "zones", "missing")],
        ),
        (
            lambda content: content.update(skills={"a": 1}),
            [ContentError("content", "skills", "expected a list")],
        ),
        (
            _without_the_id_of_a_skill,
            [
                ContentError("content.skills[0]", "id", "Field required"),
                ContentError(
                    "scenarios/test.json",
                    "units[0].skills[0]",
                    'unknown skill "attack"',
                ),
                ContentError(
                    "scenarios/test.json",
                    "units[1].skills[0]",
                    'unknown skill "attack"',
                ),
            ],
        ),
        (
            lambda content: content.update(scenario=7),
            [ContentError("content.scenario", "", "expected a JSON object")],
        ),
    ],
    ids=["empty", "a kind missing", "not a list", "no id", "scenario not an object"],
)
def test_contents_edited_by_hand_are_content_errors(edit, expected):
    replay = recorded()
    edit(replay.content)
    with pytest.raises(ContentErrors) as raised:
        check_replay(replay)
    assert list(raised.value.errors) == expected


def test_recorder_simulate_leaves_battle():
    recorder = duel()
    command = choose(recorder.state)
    log = len(recorder.state.log)
    before = fingerprint(recorder.state.log)
    simulation = recorder.simulate(command)
    assert simulation.events
    assert len(recorder.state.log) == log
    assert fingerprint(recorder.state.log) == before
    assert recorder.commands == []
    assert recorder.replay().commands == []


def test_recorder_simulate_refuses_what_execute_refuses():
    recorder = duel()
    with pytest.raises(IllegalCommand):
        recorder.simulate(SkillCommand(unit="froggit", skill="strike", target="frisk"))


def test_recorder_commands():
    recorder = duel()
    assert recorder.commands == []
    first = choose(recorder.state)
    recorder.execute(first)
    with pytest.raises(IllegalCommand):
        recorder.execute(SkillCommand(unit="froggit", skill="strike", target="frisk"))
    second = choose(recorder.state)
    recorder.execute(second)
    assert recorder.commands == [first, second]
    taken = recorder.commands
    taken.clear()
    assert len(recorder.commands) == 2


def test_the_content_of_a_battle_is_what_a_replay_holds():
    recorder = duel()
    assert content_of(recorder.state.catalog, "test") == recorder.replay().content
