import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import ContentFileError
from src.content.scenario_files import (
    CONTENT_SCENARIOS_DIR,
    load_scenario,
    load_scenario_catalog,
    save_scenario,
)
from src.content.scenarios import ScenarioError, start_battle
from src.content.skill_files import CONTENT_SKILLS_DIR, load_skill_catalog_or_raise
from src.content.status_files import (
    CONTENT_STATUSES_DIR,
    load_status_catalog_or_raise,
)
from src.sim.board import BoardPosition
from src.sim.config import DEFAULT_AP_PER_TURN, DEFAULT_MAX_AP


def unit(unit_id: str, team: str, x: int, y: int = 0, **changes: Any) -> dict:
    data = {
        "id": unit_id,
        "team": team,
        "position": {"x": x, "y": y},
        "stats": {
            "max_hp": 10,
            "movement_range": 3,
            "attack": 2,
            "defence": 0,
            "speed": 100,
            "max_ap": 10,
            "ap_per_turn": 1,
        },
        "current_hp": 10,
        "boss": False,
        "skills": [],
    }
    return data | changes


def valid_data(scenario_id: str = "duel") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": scenario_id,
        "name": "Duello",
        "board": {"width": 4, "height": 2, "obstacles": []},
        "units": [unit("red", "player", 0), unit("blue", "opponent", 3)],
    }


def project_statuses() -> dict:
    statuses = load_status_catalog_or_raise([CONTENT_STATUSES_DIR])
    return {status.id: status for status in statuses}


def write(directory: Path, name: str, data: Any) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


def test_project_scenario_starts_the_2v2_battle() -> None:
    skills = {
        skill.id: skill for skill in load_skill_catalog_or_raise([CONTENT_SKILLS_DIR])
    }
    scenarios, errors = load_scenario_catalog([CONTENT_SCENARIOS_DIR], skills.keys())

    assert errors == []
    [scenario] = scenarios
    state = start_battle(scenario, skills, project_statuses())
    assert state.turn_state.unit_id == "paperina"
    assert state.unit("pippo").position == BoardPosition(1, 1)
    assert state.unit("pippo").skill_ids == (
        "attack",
        "poison_dart",
        "guard",
        "heal_half",
    )


def test_every_battle_gets_fresh_units() -> None:
    skills = {
        skill.id: skill for skill in load_skill_catalog_or_raise([CONTENT_SKILLS_DIR])
    }
    scenario = load_scenario(CONTENT_SCENARIOS_DIR / "two_vs_two.json")

    first = start_battle(scenario, skills, project_statuses())
    first.unit("pippo").current_hp = 1

    assert (
        start_battle(scenario, skills, project_statuses()).unit("pippo").current_hp
        == 100
    )


def test_saved_scenario_loads_back_unchanged(tmp_path: Path) -> None:
    scenario = load_scenario(write(tmp_path, "duel.json", valid_data()))

    path = save_scenario(scenario, tmp_path / "out")

    assert load_scenario(path) == scenario
    assert json.loads(path.read_text()) == valid_data()


def test_obstacles_are_loaded_and_saved(tmp_path: Path) -> None:
    data = changed(lambda d: d["board"].update(obstacles=[{"x": 1, "y": 1}]))
    scenario = load_scenario(write(tmp_path, "duel.json", data))

    path = save_scenario(scenario, tmp_path / "out")

    assert scenario.board.obstacles == {BoardPosition(1, 1)}
    assert json.loads(path.read_text()) == data


def test_obstacles_default_to_none(tmp_path: Path) -> None:
    data = valid_data()
    del data["board"]["obstacles"]

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.board.obstacles == frozenset()


def test_current_hp_defaults_to_max_hp(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["current_hp"]

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.units[0].current_hp == 10


def test_max_ap_defaults_and_fills_the_units(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["stats"]["max_ap"]
    del data["units"][0]["stats"]["ap_per_turn"]
    data["units"][1]["stats"]["max_ap"] = 4

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.units[0].base_stats.max_ap == DEFAULT_MAX_AP
    assert scenario.units[0].base_stats.ap_per_turn == DEFAULT_AP_PER_TURN
    assert scenario.units[1].new_unit().current_ap == 4


def changed(change) -> dict[str, Any]:
    data = valid_data()
    change(data)
    return data


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ("{", ""),
        (changed(lambda d: d.pop("board")), "board"),
        (changed(lambda d: d["board"].update(width=0)), "board"),
        (
            changed(lambda d: d["board"].update(obstacles=[{"x": 4, "y": 0}])),
            "board.obstacles[0]",
        ),
        (
            changed(
                lambda d: d["board"].update(
                    obstacles=[{"x": 1, "y": 1}, {"x": 1, "y": 1}]
                )
            ),
            "board.obstacles[1]",
        ),
        (
            changed(lambda d: d["board"].update(obstacles=[{"x": 3, "y": 0}])),
            "units[1].position",
        ),
        (changed(lambda d: d.update(units=[])), "units"),
        (changed(lambda d: d["units"][1].update(team="player")), "units"),
        (changed(lambda d: d["units"][1].update(id="red")), "units[1].id"),
        (changed(lambda d: d["units"][1].update(id="Blue")), "units[1].id"),
        (changed(lambda d: d["units"][1]["position"].update(x=4)), "units[1].position"),
        (changed(lambda d: d["units"][1]["position"].update(x=0)), "units[1].position"),
        (changed(lambda d: d["units"][0].update(current_hp=11)), "units[0].current_hp"),
        (changed(lambda d: d["units"][0].update(current_hp=0)), "units[0].current_hp"),
        (changed(lambda d: d["units"][0]["stats"].update(speed=0)), "units[0].stats"),
        (
            changed(lambda d: d["units"][0]["stats"].update(speed="fast")),
            "units[0].stats.speed",
        ),
        (changed(lambda d: d["units"][0]["stats"].update(max_ap=-1)), "units[0].stats"),
        (
            changed(lambda d: d["units"][0]["stats"].update(ap_per_turn=-1)),
            "units[0].stats",
        ),
        (changed(lambda d: d["units"][0].update(skills=["x", "x"])), "units[0].skills"),
        (changed(lambda d: d["units"][0].update(hp=3)), "units[0].hp"),
    ],
)
def test_invalid_files_report_the_field(tmp_path: Path, data: Any, field: str) -> None:
    path = write(tmp_path, "duel.json", data)

    with pytest.raises(ContentFileError) as caught:
        load_scenario(path)

    assert caught.value.field == field


def test_unknown_skills_are_errors_only_when_the_skills_are_known(
    tmp_path: Path,
) -> None:
    path = write(
        tmp_path,
        "duel.json",
        changed(lambda d: d["units"][1].update(skills=["meteor"])),
    )

    load_scenario(path)  # without a skill list the reference is not checked
    with pytest.raises(ContentFileError) as caught:
        load_scenario(path, {"fireball"})

    assert caught.value.field == "units[1].skills[0]"


def test_starting_a_scenario_with_a_missing_skill_fails(tmp_path: Path) -> None:
    scenario = load_scenario(
        write(
            tmp_path,
            "duel.json",
            changed(lambda d: d["units"][0].update(skills=["meteor"])),
        )
    )

    with pytest.raises(ScenarioError) as caught:
        start_battle(scenario, {})

    assert caught.value.field == "units[0].skills[0]"
