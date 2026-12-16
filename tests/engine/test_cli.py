import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.engine import cli
from src.engine.cli import DEFAULT_SEED, main
from src.engine.content.loading import load_catalog
from src.engine.content.schema import SCHEMA_KINDS, schema_for
from src.engine.controller import play_out
from src.engine.describe import describe
from src.engine.events import LOG_ONLY
from src.engine.replay import Recorder, load_replay, save_replay

CONTENT = Path(__file__).parent / "fixtures" / "content"
FIXTURES = str(CONTENT)
ROOT = Path(__file__).parents[2]


def fixtures():
    """The catalog of the fixtures."""
    return load_catalog([CONTENT])


def run(capsys, *argv):
    """Runs the CLI; returns its exit code, standard output and standard error."""
    code = main([str(a) for a in argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def play(capsys, scenario, *argv):
    """Plays a fixture scenario; returns the lines of its story."""
    code, out, err = run(capsys, "play", scenario, "--content", FIXTURES, *argv)
    assert (code, err) == (0, "")
    return out.splitlines()


def test_play_record_and_replay(tmp_path, capsys):
    record = tmp_path / "wiegraf.json"
    assert (
        main(
            [
                "play",
                "wiegraf",
                "--seed",
                "3",
                "--content",
                FIXTURES,
                "--record",
                str(record),
            ]
        )
        == 0
    )
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "Battle started" and lines[-1].startswith("Result: ")
    assert main(["replay", str(record)]) == 0
    assert capsys.readouterr().out.startswith("Replay OK: ")


def test_content_errors_go_to_stderr(tmp_path, capsys):
    (tmp_path / "elements").mkdir()
    (tmp_path / "elements" / "fire.json").write_text(
        '{"format": 1, "id": "fire", "name": "Fire"}'
    )
    assert main(["play", "wiegraf", "--content", str(tmp_path)]) == 2
    assert "elements/fire.json: format: format 1, expected 2" in capsys.readouterr().err


def test_schema_prints_one_kind(capsys):
    assert main(["schema", "skills"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "SkillDef"


def test_play_tells_the_battle_one_line_for_each_event_and_the_result(capsys):
    lines = play(capsys, "incendiario", "--seed", "1")
    fight = Recorder(fixtures(), "incendiario", 1)
    play_out(fight)
    names = {u.id: u.name for u in fight.state.units.values()}
    story = [describe(e, names) for e in fight.state.log if e.kind not in LOG_ONLY]
    assert any(e.kind in LOG_ONLY for e in fight.state.log)
    assert lines[:-1] == story
    assert lines[0] == "Battle started"
    assert lines[3] == "Incendiario starts turn 1 (battle turn 1)"
    assert lines[-2] == "Battle over: victory (objective: opponents_out)"
    assert lines[-1] == "Result: victory (objective) after 1 turns"
    assert not any(line.startswith("Reaction ") for line in lines)


def test_the_result_line_has_what_the_battle_was(capsys):
    lines = play(capsys, "break_bar", "--seed", "1")
    fight = Recorder(fixtures(), "break_bar", 1)
    outcome = play_out(fight)
    assert outcome.turns == 28
    assert lines[-1] == "Result: victory (objective) after 28 turns"


def test_the_seed_changes_the_battle_and_defaults_to_the_documented_one(capsys):
    assert DEFAULT_SEED == 1
    by_default = play(capsys, "wiegraf")
    assert play(capsys, "wiegraf", "--seed", "1") == by_default
    assert play(capsys, "wiegraf", "--seed", "3") == play(
        capsys, "wiegraf", "--seed", "3"
    )
    stories = {
        seed: play(capsys, "wiegraf", "--seed", str(seed)) for seed in range(1, 8)
    }
    assert any(story != by_default for story in stories.values())
    assert len({tuple(story) for story in stories.values()}) > 1


def test_record_writes_the_replay_of_the_battle_played(tmp_path, capsys):
    record = tmp_path / "out" / "wiegraf.json"
    record.parent.mkdir()
    lines = play(capsys, "wiegraf", "--seed", "5", "--record", str(record))
    saved = load_replay(record)
    fight = Recorder(fixtures(), "wiegraf", 5)
    outcome = play_out(fight)
    assert saved == fight.replay()
    assert saved.seed == 5 and saved.content["scenario"]["id"] == "wiegraf"
    assert saved.outcome is not None and len(saved.commands) > 5
    assert lines[-1] == (
        f"Result: {outcome.result} ({outcome.reason}) after {outcome.turns} turns"
    )


def test_a_replay_that_cannot_be_written_is_an_error(tmp_path, capsys):
    target = tmp_path / "missing" / "wiegraf.json"
    code, _, err = run(
        capsys, "play", "wiegraf", "--content", FIXTURES, "--record", target
    )
    assert code == 2
    assert err.startswith(f"{target}: ") and len(err.splitlines()) == 1
    assert "Traceback" not in err


def test_without_record_no_file_is_written(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    play(capsys, "incendiario")
    assert list(tmp_path.iterdir()) == []


def record(tmp_path, capsys, scenario="wiegraf", seed=3):
    path = tmp_path / f"{scenario}.json"
    play(capsys, scenario, "--seed", str(seed), "--record", str(path))
    return path


def test_replay_says_how_many_commands_it_checked(tmp_path, capsys):
    path = record(tmp_path, capsys)
    count = len(load_replay(path).commands)
    assert count > 1
    assert run(capsys, "replay", path) == (0, f"Replay OK: {count} commands\n", "")


def test_replay_says_where_a_command_diverges(tmp_path, capsys):
    path = record(tmp_path, capsys)
    replay = load_replay(path)
    real = replay.commands[4].fingerprint
    replay.commands[4].fingerprint = "000000000000"
    save_replay(replay, path)
    assert run(capsys, "replay", path) == (
        1,
        f"Diverges at command 4: expected 000000000000, got {real}\n",
        "",
    )


def test_replay_says_where_the_start_diverges(tmp_path, capsys):
    path = record(tmp_path, capsys)
    replay = load_replay(path)
    real = replay.start_fingerprint
    replay.start_fingerprint = "ffffffffffff"
    save_replay(replay, path)
    assert run(capsys, "replay", path) == (
        1,
        f"Diverges at start: expected ffffffffffff, got {real}\n",
        "",
    )


def test_replay_of_the_first_command_is_command_zero(tmp_path, capsys):
    path = record(tmp_path, capsys)
    replay = load_replay(path)
    real = replay.commands[0].fingerprint
    replay.commands[0].fingerprint = "abcdefabcdef"
    save_replay(replay, path)
    assert run(capsys, "replay", path) == (
        1,
        f"Diverges at command 0: expected abcdefabcdef, got {real}\n",
        "",
    )


def test_a_replay_that_cannot_be_read_is_an_error(tmp_path, capsys):
    missing = tmp_path / "nothing.json"
    code, out, err = run(capsys, "replay", missing)
    assert (code, out) == (2, "")
    assert err.startswith(f"{missing}: ") and "Traceback" not in err
    assert len(err.splitlines()) == 1


def test_a_replay_that_is_not_json_is_an_error(tmp_path, capsys):
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    code, out, err = run(capsys, "replay", path)
    assert (code, out) == (2, "")
    assert err.startswith(f"{path}: ") and "Traceback" not in err
    assert "valid JSON" in err


def test_a_replay_of_another_format_is_an_error_with_a_line_for_each_problem(
    tmp_path, capsys
):
    path = record(tmp_path, capsys)
    data = json.loads(path.read_text())
    data["format"] = 1
    del data["seed"]
    path.write_text(json.dumps(data))
    code, out, err = run(capsys, "replay", path)
    lines = err.splitlines()
    assert (code, out) == (2, "")
    assert len(lines) == 2
    assert lines[0].startswith(f"{path}: format: ")
    assert lines[1].startswith(f"{path}: seed: ")


def test_a_replay_with_invalid_contents_lists_the_errors(tmp_path, capsys):
    path = record(tmp_path, capsys)
    data = json.loads(path.read_text())
    data["content"]["skills"][0]["format"] = 1
    path.write_text(json.dumps(data))
    code, out, err = run(capsys, "replay", path)
    assert (code, out) == (2, "")
    assert err.splitlines() == [
        "skills/attack.json: format: format 1, expected 2",
        'scenarios/wiegraf.json: units[0].skills[0]: unknown skill "attack"',
        'scenarios/wiegraf.json: units[1].skills[0]: unknown skill "attack"',
    ]


def test_content_errors_are_one_line_each_on_stderr_and_nothing_on_stdout(
    tmp_path, capsys
):
    for name in ("fire", "ice"):
        (tmp_path / "elements").mkdir(exist_ok=True)
        (tmp_path / "elements" / f"{name}.json").write_text(
            json.dumps({"format": 1, "id": name, "name": name})
        )
    code, out, err = run(capsys, "play", "wiegraf", "--content", tmp_path)
    assert (code, out) == (2, "")
    assert err.splitlines() == [
        f"{tmp_path}/elements/fire.json: format: format 1, expected 2",
        f"{tmp_path}/elements/ice.json: format: format 1, expected 2",
    ]


def test_an_unknown_scenario_is_an_error(capsys):
    code, out, err = run(capsys, "play", "nowhere", "--content", FIXTURES)
    assert (code, out) == (2, "")
    assert err == (
        'Unknown scenario "nowhere"; the contents have: break_bar, incendiario, wiegraf\n'
    )


def test_several_content_folders_are_read_together(tmp_path, capsys):
    scenarios, rest = tmp_path / "a", tmp_path / "b"
    shutil.copytree(CONTENT, rest)
    (scenarios / "scenarios").mkdir(parents=True)
    for file in (rest / "scenarios").iterdir():
        shutil.move(file, scenarios / "scenarios" / file.name)
    (rest / "scenarios").rmdir()
    whole = play(capsys, "wiegraf", "--seed", "2")
    code, out, err = run(
        capsys,
        "play",
        "wiegraf",
        "--seed",
        "2",
        "--content",
        scenarios,
        "--content",
        rest,
    )
    assert (code, err) == (0, "")
    assert out.splitlines() == whole
    # Either folder alone lacks something the scenario needs.
    assert run(capsys, "play", "wiegraf", "--content", scenarios)[0] == 2
    assert run(capsys, "play", "wiegraf", "--content", rest)[0] == 2


def test_without_content_the_default_folders_are_read(capsys, monkeypatch):
    monkeypatch.setattr(cli, "DEFAULT_ROOTS", (CONTENT,))
    code, out, err = run(capsys, "play", "incendiario")
    assert (code, err) == (0, "")
    assert out.splitlines()[0] == "Battle started"


def test_schema_aliases_are_the_ones_of_the_files(capsys):
    code, out, err = run(capsys, "schema", "skills")
    assert (code, err) == (0, "")
    assert json.loads(out) == schema_for("skills")
    assert '"if"' in out


def test_schema_of_every_kind_goes_to_stdout_without_a_kind(capsys):
    code, out, err = run(capsys, "schema")
    assert (code, err) == (0, "")
    assert list(json.loads(out)) == list(SCHEMA_KINDS)


def test_schema_out_writes_a_file_for_each_kind(tmp_path, capsys):
    target = tmp_path / "deep" / "schemas"
    code, out, err = run(capsys, "schema", "--out", target)
    assert (code, err) == (0, "")
    assert sorted(p.name for p in target.iterdir()) == sorted(
        f"{kind}.schema.json" for kind in SCHEMA_KINDS
    )
    for kind in SCHEMA_KINDS:
        file = target / f"{kind}.schema.json"
        assert json.loads(file.read_text()) == schema_for(kind)
    assert out.splitlines() == [
        f"Wrote {target / f'{kind}.schema.json'}" for kind in SCHEMA_KINDS
    ]


def test_schema_out_with_a_kind_writes_that_kind_only(tmp_path, capsys):
    code, out, err = run(capsys, "schema", "units", "--out", tmp_path)
    assert (code, err) == (0, "")
    assert [p.name for p in tmp_path.iterdir()] == ["units.schema.json"]
    assert out == f"Wrote {tmp_path / 'units.schema.json'}\n"


def test_an_unknown_schema_kind_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as stop:
        main(["schema", "spells"])
    assert stop.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "usage:" in captured.err
    assert "spells" in captured.err


def test_the_cli_describes_a_content(capsys):
    code, out, err = run(capsys, "describe", "skills", "fireball")
    assert (code, err) == (0, "")
    assert out.splitlines() == [
        "Deals Fire damage at 250% of attack to an enemy within 10 cells.",
        "effects[0]: Deals Fire damage at 250% of attack to an enemy.",
    ]


def test_the_cli_describes_a_scenario_with_the_names_of_its_units(capsys):
    code, out, err = run(capsys, "describe", "scenarios", "incendiario")
    assert (code, err) == (0, "")
    lines = out.splitlines()
    assert lines[0].startswith("A battle on a 2 by 1 board with 2 units")
    assert (
        "direction[0]: When the battle starts, applies Mark to Boss permanently."
        in lines
    )
    assert any(line.startswith("units[0]: Incendiario is a unit") for line in lines)


def test_the_cli_refuses_a_content_that_does_not_exist(capsys):
    code, out, err = run(capsys, "describe", "skills", "nope")
    assert (code, out) == (2, "")
    assert err.startswith('Unknown content "skills/nope"; skills has: attack, ')


def test_a_command_is_required(capsys):
    with pytest.raises(SystemExit) as stop:
        main([])
    assert stop.value.code == 2
    assert "usage:" in capsys.readouterr().err


def test_the_module_runs_as_a_program():
    done = subprocess.run(
        [sys.executable, "-m", "src.engine.cli", "schema", "elements"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0 and done.stderr == ""
    assert json.loads(done.stdout) == schema_for("elements")


def test_schemas_that_cannot_be_written_are_an_error(tmp_path, capsys):
    target = tmp_path / "plain_file"
    target.write_text("")
    code, out, err = run(capsys, "schema", "skills", "--out", target)
    assert (code, out) == (2, "")
    assert err.startswith(f"{target}: ") and len(err.splitlines()) == 1


def test_a_content_folder_that_does_not_exist_is_an_error(tmp_path, capsys):
    missing = tmp_path / "nothing"
    code, out, err = run(
        capsys, "play", "wiegraf", "--content", FIXTURES, "--content", missing
    )
    assert (code, out) == (2, "")
    assert err == f"{missing}: the directory does not exist\n"


def test_a_replay_with_a_command_that_breaks_a_rule_says_the_rule(tmp_path, capsys):
    path = record(tmp_path, capsys)
    data = json.loads(path.read_text())
    data["commands"][0]["command"] = {
        "type": "skill",
        "unit": "ramza",
        "skill": "attack",
        "aim": [0, 0],
        "target": "wiegraf",
    }
    path.write_text(json.dumps(data))
    code, out, err = run(capsys, "replay", path)
    assert (code, out) == (2, "")
    assert err == (
        f"{path}: commands[0].command: "
        "a skill takes aim (a cell) or target (a unit), not both\n"
    )


def test_a_replay_with_a_kind_of_content_missing_is_an_error(tmp_path, capsys):
    path = record(tmp_path, capsys)
    data = json.loads(path.read_text())
    del data["content"]["zones"]
    path.write_text(json.dumps(data))
    assert run(capsys, "replay", path) == (2, "", "content: zones: missing\n")
