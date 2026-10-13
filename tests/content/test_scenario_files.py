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
from src.sim.config import DEFAULT_AP_PER_TURN, DEFAULT_MAX_AP, DEFAULT_STARTING_AP
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.passives import PassiveDef
from src.sim.skills import DamageDef, MaxHpDamageDef
from src.sim.zones import ZoneDef, ZonePlacement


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
            "fire_resistance": 50,
            "ice_resistance": -50,
            "lightning_resistance": 0,
            "wind_resistance": 100,
            "crit_chance": 25,
        },
        "current_hp": 10,
        "current_ap": 5,
        "boss": False,
        "skills": [],
        "passives": [],
    }
    return data | changes


def valid_data(scenario_id: str = "duel") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": scenario_id,
        "name": "Duello",
        "description": "Uno contro uno.",
        "board": {"width": 4, "height": 2, "obstacles": []},
        "units": [unit("red", "player", 0), unit("blue", "opponent", 3)],
        "zones": [],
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


def test_max_ap_and_ap_per_turn_default(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["stats"]["max_ap"]
    del data["units"][0]["stats"]["ap_per_turn"]

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.units[0].base_stats.max_ap == DEFAULT_MAX_AP
    assert scenario.units[0].base_stats.ap_per_turn == DEFAULT_AP_PER_TURN


def test_units_start_with_their_current_ap(tmp_path: Path) -> None:
    scenario = load_scenario(write(tmp_path, "duel.json", valid_data()))

    assert scenario.units[0].new_unit().current_ap == 5


def test_current_ap_defaults_to_the_starting_ap(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["current_ap"]

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.units[0].current_ap == DEFAULT_STARTING_AP


def test_current_ap_default_does_not_exceed_max_ap(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["current_ap"]
    data["units"][0]["stats"]["max_ap"] = DEFAULT_STARTING_AP - 1

    scenario = load_scenario(write(tmp_path, "duel.json", data))

    assert scenario.units[0].current_ap == DEFAULT_STARTING_AP - 1


def zone(
    x: int, y: int, zone_id: str = "fire", turns: int | None = None
) -> dict[str, Any]:
    return {"position": {"x": x, "y": y}, "zone": zone_id, "turns": turns}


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
        (changed(lambda d: d["units"][0].update(current_ap=11)), "units[0].current_ap"),
        (changed(lambda d: d["units"][0].update(current_ap=-1)), "units[0].current_ap"),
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
        (changed(lambda d: d.update(zones=[zone(4, 0)])), "zones[0].position"),
        (
            changed(
                lambda d: (
                    d.update(zones=[zone(1, 1)])
                    or d["board"].update(obstacles=[{"x": 1, "y": 1}])
                )
            ),
            "zones[0].position",
        ),
        (
            changed(lambda d: d.update(zones=[zone(1, 1), zone(1, 1)])),
            "zones[1].position",
        ),
        (changed(lambda d: d.update(zones=[zone(1, 1, "Fire")])), "zones[0].zone"),
        (changed(lambda d: d.update(zones=[zone(1, 1, turns=0)])), "zones[0].turns"),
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


def test_zones_are_loaded_and_saved(tmp_path: Path) -> None:
    data = changed(lambda d: d.update(zones=[zone(0, 0, turns=3), zone(2, 1, "mud")]))
    scenario = load_scenario(write(tmp_path, "duel.json", data))

    path = save_scenario(scenario, tmp_path / "out")

    assert scenario.zones == (
        ZonePlacement(position=BoardPosition(0, 0), zone_id="fire", turns=3),
        ZonePlacement(position=BoardPosition(2, 1), zone_id="mud"),
    )
    assert json.loads(path.read_text()) == data


def test_zones_default_to_none(tmp_path: Path) -> None:
    data = valid_data()
    del data["zones"]

    assert load_scenario(write(tmp_path, "duel.json", data)).zones == ()


def test_unknown_zones_are_errors_only_when_the_zones_are_known(
    tmp_path: Path,
) -> None:
    path = write(tmp_path, "duel.json", changed(lambda d: d.update(zones=[zone(1, 1)])))

    load_scenario(path)
    with pytest.raises(ContentFileError) as caught:
        load_scenario(path, zone_ids={"mud"})

    assert caught.value.field == "zones[0].zone"


def test_scenario_zones_start_without_a_source(tmp_path: Path) -> None:
    data = changed(lambda d: d.update(zones=[zone(1, 1, turns=2)]))
    scenario = load_scenario(write(tmp_path, "duel.json", data))
    fire = ZoneDef(id="fire", name="Fire", on_stay=(MaxHpDamageDef(max_hp_percent=10),))

    state = start_battle(scenario, {}, {}, {"fire": fire})

    assert state.zones == {BoardPosition(1, 1): fire.new_zone(source_id=None, turns=2)}


def test_scenario_zone_that_needs_a_source_is_rejected(tmp_path: Path) -> None:
    scenario = load_scenario(
        write(tmp_path, "duel.json", changed(lambda d: d.update(zones=[zone(1, 1)])))
    )
    fire = ZoneDef(id="fire", name="Fire", on_stay=(DamageDef(power=10),))

    with pytest.raises(ScenarioError) as caught:
        start_battle(scenario, {}, {}, {"fire": fire})

    assert caught.value.field == "zones[0].zone"


FRAIL = PassiveDef(
    id="frail",
    name="Frail",
    modifiers=(StatModifier(stat=Stat.MAX_HP, op=ModifierOp.ADD, value=-4),),
)


def test_passives_are_loaded_saved_and_given_to_the_units(tmp_path: Path) -> None:
    data = changed(lambda d: d["units"][0].update(passives=["frail"]))
    scenario = load_scenario(write(tmp_path, "duel.json", data), passive_ids={"frail"})

    assert scenario.units[0].passive_ids == ("frail",)
    assert load_scenario(save_scenario(scenario, tmp_path / "saved")) == scenario
    state = start_battle(scenario, {}, passives={"frail": FRAIL})
    assert state.unit("red").passives == (FRAIL,)
    assert state.unit("blue").passives == ()


def test_starting_hp_is_capped_by_a_passive_lowering_max_hp(tmp_path: Path) -> None:
    data = changed(lambda d: d["units"][0].update(passives=["frail"]))
    scenario = load_scenario(write(tmp_path, "duel.json", data))

    state = start_battle(scenario, {}, passives={"frail": FRAIL})

    assert state.unit("red").current_hp == 6


def test_passives_default_to_none(tmp_path: Path) -> None:
    data = valid_data()
    del data["units"][0]["passives"]

    assert load_scenario(write(tmp_path, "duel.json", data)).units[0].passive_ids == ()


def test_unknown_passives_are_errors_only_when_the_passives_are_known(
    tmp_path: Path,
) -> None:
    path = write(
        tmp_path,
        "duel.json",
        changed(lambda d: d["units"][1].update(passives=["frail", "lucky"])),
    )

    load_scenario(path)
    with pytest.raises(ContentFileError) as caught:
        load_scenario(path, passive_ids={"frail"})

    assert caught.value.field == "units[1].passives[1]"


def test_repeated_passive_is_an_error(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "duel.json",
        changed(lambda d: d["units"][0].update(passives=["frail", "frail"])),
    )

    with pytest.raises(ContentFileError) as caught:
        load_scenario(path)

    assert caught.value.field == "units[0].passives"


def test_starting_a_scenario_with_a_missing_passive_fails(tmp_path: Path) -> None:
    data = changed(lambda d: d["units"][0].update(passives=["frail"]))
    scenario = load_scenario(write(tmp_path, "duel.json", data))

    with pytest.raises(ScenarioError) as caught:
        start_battle(scenario, {})

    assert caught.value.field == "units[0].passives[0]"
