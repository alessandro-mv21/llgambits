import json
from pathlib import Path
from typing import Any, get_args

import pytest

from src.content.files import CONTENT_ROOT, ContentFileError
from src.content.scenario_files import CONTENT_SCENARIOS_DIR
from src.content.scenarios import ScenarioError
from src.content.skill_files import EffectFile
from src.gui.presentation import EFFECT_FORMS
from src.gui.session import DamagePreview, DebugSession
from src.gui.view import _json_default, _state_data
from src.sim.board import BoardPosition
from src.sim.config import ROLL_MAX, ROLL_MIN
from src.sim.events import DamagedEvent


def skill_draft(skill_id: str = "spark", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "id": skill_id,
        "name": "Scintilla",
        "description": "",
        "targeting": {
            "type": "cell",
            "side": ["enemy"],
            "max_distance": 3,
            "requires_alive": True,
        },
        "effects": [{"type": "damage", "power": 1}],
    }
    return data | changes


def scenario_draft(scenario_id: str = "duel", **changes: Any) -> dict[str, Any]:
    def unit(unit_id: str, team: str, x: int, skills: list[str]) -> dict[str, Any]:
        return {
            "id": unit_id,
            "team": team,
            "position": {"x": x, "y": 0},
            "stats": {
                "max_hp": 10,
                "movement_range": 3,
                "attack": 2,
                "defence": 0,
                "speed": 100,
                "max_ap": 10,
                "ap_per_turn": 1,
                "fire_resistance": 0,
                "ice_resistance": 0,
                "lightning_resistance": 0,
                "wind_resistance": 0,
                "crit_chance": 5,
            },
            "current_hp": 10,
            "boss": False,
            "skills": skills,
        }

    data: dict[str, Any] = {
        "schema": 1,
        "id": scenario_id,
        "name": "Duello",
        "description": "",
        "board": {"width": 4, "height": 1, "obstacles": []},
        "units": [
            unit("red", "player", 0, ["fireball"]),
            unit("blue", "opponent", 3, []),
        ],
        "zones": [],
    }
    return data | changes


@pytest.fixture
def session(tmp_path: Path) -> DebugSession:
    return DebugSession(content_root=CONTENT_ROOT, user_root=tmp_path)


def test_session_starts_the_default_scenario(session: DebugSession) -> None:
    assert session.scenario.id == "two_vs_two"
    assert list(session.state.units) == ["pippo", "pluto", "paperino", "paperina"]
    assert {"attack", "fireball", "heal_half", "poison_dart"} <= set(session.skills)
    assert set(session.statuses) == {"poison", "guard", "mark", "focus"}


# Skills


def test_saved_skill_is_in_the_catalog_and_used_by_a_scenario(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_skill_draft(skill_draft(), is_new=True)

    assert (tmp_path / "skills" / "spark.json").is_file()
    assert session.is_user_file("skills", "spark")
    assert "spark" not in session.state.skills  # the running battle is unchanged

    draft = scenario_draft()
    draft["units"][1]["skills"] = ["spark"]  # blue acts first: same speed, smaller id
    session.start_scenario(session.scenario_from_draft(draft))

    assert session.skill_targets() == {"spark": [session.state.unit("red").position]}


def test_invalid_skill_draft_is_not_saved(
    session: DebugSession, tmp_path: Path
) -> None:
    bad = skill_draft(effects=[{"type": "heal", "max_hp_percent": 150}])

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(bad, is_new=True)

    assert caught.value.field == "effects[0]"
    assert not (tmp_path / "skills").exists()


def test_new_skill_cannot_reuse_a_project_id(session: DebugSession) -> None:
    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(skill_draft("fireball"), is_new=True)

    assert caught.value.field == "id"


def test_project_skills_cannot_be_changed_or_deleted(session: DebugSession) -> None:
    with pytest.raises(ContentFileError):
        session.save_skill_draft(skill_draft("fireball"), is_new=False)
    with pytest.raises(ValueError):
        session.delete_skill("fireball")


def test_user_skill_can_be_changed_and_deleted(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_skill_draft(skill_draft(), is_new=True)
    session.save_skill_draft(skill_draft(name="Scintilla forte"), is_new=False)
    assert session.skills["spark"].name == "Scintilla forte"

    session.delete_skill("spark")

    assert not (tmp_path / "skills" / "spark.json").exists()
    assert "spark" not in session.skills


def test_restart_fails_and_keeps_the_battle_when_a_skill_is_gone(
    session: DebugSession,
) -> None:
    session.save_skill_draft(skill_draft(), is_new=True)
    draft = scenario_draft()
    draft["units"][0]["skills"] = ["spark"]
    session.start_scenario(session.scenario_from_draft(draft))
    state = session.state
    session.delete_skill("spark")

    with pytest.raises(ScenarioError) as caught:
        session.reset()

    assert caught.value.field == "units[0].skills[0]"
    assert session.state is state


def test_invalid_user_files_are_reported_without_blocking_the_battle(
    tmp_path: Path,
) -> None:
    (tmp_path / "skills").mkdir()
    (tmp_path / "skills" / "broken.json").write_text("{", encoding="utf-8")
    (tmp_path / "scenarios").mkdir()
    (tmp_path / "scenarios" / "empty.json").write_text("{}", encoding="utf-8")

    session = DebugSession(content_root=CONTENT_ROOT, user_root=tmp_path)

    assert [error.path.name for error in session.skill_errors] == ["broken.json"]
    assert [error.path.name for error in session.scenario_errors] == ["empty.json"]
    assert session.scenario.id == "two_vs_two"


def test_editor_forms_cover_every_effect_type_of_the_format() -> None:
    union = get_args(EffectFile)[0]
    models = {model.model_fields["type"].default: model for model in get_args(union)}

    assert set(EFFECT_FORMS) == set(models)
    for effect_type, (_, params) in EFFECT_FORMS.items():
        # the recipient has its own choice in every row, not a form parameter
        assert set(params) == set(models[effect_type].model_fields) - {
            "type",
            "recipient",
        }


# Scenarios


def test_unsaved_draft_can_be_played(session: DebugSession, tmp_path: Path) -> None:
    session.start_scenario(session.scenario_from_draft(scenario_draft()))

    assert session.scenario.id == "duel"
    assert list(session.state.units) == ["red", "blue"]
    assert session.history == []
    assert not (tmp_path / "scenarios").exists()


def test_restart_replays_the_same_scenario(session: DebugSession) -> None:
    session.start_scenario(session.scenario_from_draft(scenario_draft()))
    session.state.unit("blue").current_hp = 1

    session.reset()

    assert session.scenario.id == "duel"
    assert session.state.unit("blue").current_hp == 10


def test_invalid_scenario_draft_reports_the_field(session: DebugSession) -> None:
    draft = scenario_draft()
    draft["units"][1]["position"] = {"x": 0, "y": 0}

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(draft)

    assert caught.value.field == "units[1].position"


def test_scenario_draft_with_unknown_skill_is_rejected(session: DebugSession) -> None:
    draft = scenario_draft()
    draft["units"][1]["skills"] = ["meteor"]

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(draft)

    assert caught.value.field == "units[1].skills[0]"


def test_saved_scenario_is_in_the_catalog(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_scenario_draft(scenario_draft(), is_new=True)

    saved = json.loads((tmp_path / "scenarios" / "duel.json").read_text())
    assert saved == scenario_draft()
    assert "duel" in session.scenarios
    assert session.is_user_file("scenarios", "duel")


def test_project_scenarios_cannot_be_changed_or_deleted(
    session: DebugSession,
) -> None:
    project = json.loads((CONTENT_SCENARIOS_DIR / "two_vs_two.json").read_text())

    with pytest.raises(ContentFileError):
        session.save_scenario_draft(project, is_new=True)
    with pytest.raises(ContentFileError):
        session.save_scenario_draft(project, is_new=False)
    with pytest.raises(ValueError):
        session.delete_scenario("two_vs_two")


def test_deleting_the_played_scenario_keeps_the_battle(
    session: DebugSession,
) -> None:
    session.save_scenario_draft(scenario_draft(), is_new=True)
    session.start_scenario(session.scenarios["duel"])

    session.delete_scenario("duel")
    session.reset()

    assert "duel" not in session.scenarios
    assert session.scenario.id == "duel"


# Statuses


def status_draft(status_id: str = "burn", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "id": status_id,
        "name": "Burn",
        "description": "",
        "modifiers": [],
        "periodic": [{"type": "max_hp_damage", "max_hp_percent": 5}],
        "turns": 2,
        "consumed_by": None,
    }
    return data | changes


def test_saved_status_can_be_applied_by_a_saved_skill(session: DebugSession) -> None:
    session.save_status_draft(status_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(effects=[{"type": "apply_status", "status_id": "burn"}]),
        is_new=True,
    )

    assert "burn" in session.statuses
    assert "spark" in session.skills


@pytest.mark.parametrize("effect_type", ["apply_status", "remove_status"])
def test_skill_naming_an_unknown_status_is_rejected(
    session: DebugSession, effect_type: str
) -> None:
    draft = skill_draft(effects=[{"type": effect_type, "status_id": "ghost"}])

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(draft, is_new=True)

    assert caught.value.field == "effects[0].status_id"
    assert "spark" not in session.skills


def test_deleting_a_status_leaves_out_the_skills_applying_it(
    session: DebugSession,
) -> None:
    session.save_status_draft(status_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(effects=[{"type": "apply_status", "status_id": "burn"}]),
        is_new=True,
    )

    session.delete_status("burn")

    assert "spark" not in session.skills
    [error] = session.skill_errors
    assert error.field == "effects[0].status_id"


def test_project_statuses_cannot_be_changed_or_deleted(
    session: DebugSession,
) -> None:
    with pytest.raises(ContentFileError):
        session.save_status_draft(status_draft("poison"), is_new=False)
    with pytest.raises(ValueError):
        session.delete_status("poison")


def test_damage_preview_matches_the_hit(session: DebugSession) -> None:
    # paperina (ATTACK 20) on pippo (DEFENCE 5): attack 20 - 5 = 15; fireball
    # is fire, so DEFENCE does not apply and pippo has no fire resistance: 50.
    # Each value applies a roll, rounded down: the central one, ROLL_MIN, ROLL_MAX
    def rolled(damage: int) -> DamagePreview:
        central = (ROLL_MIN + ROLL_MAX) // 2
        return DamagePreview(
            central=max(1, damage * central // 100),
            low=max(1, damage * ROLL_MIN // 100),
            high=max(1, damage * ROLL_MAX // 100),
        )

    assert session.damage_preview("attack", "pippo") == rolled(15)
    assert session.damage_preview("fireball", "pippo") == rolled(50)
    assert session.damage_preview("mark", "pippo") is None


# Zones


def zone_draft(zone_id: str = "fire", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "id": zone_id,
        "name": "Fire",
        "description": "",
        "on_enter": [],
        "on_stay": [{"type": "max_hp_damage", "max_hp_percent": 10}],
        "turns": 3,
        "move_cost": 1,
    }
    return data | changes


def zone_at(x: int, zone_id: str = "fire") -> dict[str, Any]:
    return {"position": {"x": x, "y": 0}, "zone": zone_id}


def test_saved_zone_placed_by_a_scenario_acts_in_battle(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    assert (tmp_path / "zones" / "fire.json").is_file()

    # blue acts first: same speed, smaller id
    session.start_scenario(
        session.scenario_from_draft(scenario_draft(zones=[zone_at(3)]))
    )

    damaged = [e for e in session.start_events if isinstance(e, DamagedEvent)]
    assert [(e.source_id, e.target_id, e.damage) for e in damaged] == [
        (None, "blue", 1)
    ]
    assert session.state.zones[BoardPosition(3, 0)].remaining_turns == 2


def test_zone_naming_an_unknown_status_is_rejected(session: DebugSession) -> None:
    draft = zone_draft(on_stay=[{"type": "apply_status", "status_id": "ghost"}])

    with pytest.raises(ContentFileError) as caught:
        session.save_zone_draft(draft, is_new=True)

    assert caught.value.field == "on_stay[0].status_id"
    assert "fire" not in session.zones


def test_scenario_zone_that_needs_a_source_is_rejected(session: DebugSession) -> None:
    session.save_zone_draft(
        zone_draft(on_stay=[{"type": "damage", "power": 50}]), is_new=True
    )

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(scenario_draft(zones=[zone_at(1)]))

    assert caught.value.field == "zones[0].zone"


def test_deleting_a_zone_leaves_out_the_scenarios_placing_it(
    session: DebugSession,
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    session.save_scenario_draft(scenario_draft(zones=[zone_at(1)]), is_new=True)

    session.delete_zone("fire")

    assert "duel" not in session.scenarios
    assert [error.field for error in session.scenario_errors] == ["zones[0].zone"]


def test_state_with_zones_is_shown_as_json(session: DebugSession) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    session.start_scenario(
        session.scenario_from_draft(scenario_draft(zones=[zone_at(1)]))
    )

    data = json.loads(json.dumps(_state_data(session.state), default=_json_default))

    assert data["zones"][0]["cell"] == {"x": 1, "y": 0}
    assert data["zones"][0]["definition"]["id"] == "fire"


def test_skill_creating_an_unknown_zone_is_rejected(session: DebugSession) -> None:
    draft = skill_draft(effects=[{"type": "create_zone", "zone_id": "lava"}])

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(draft, is_new=True)

    assert caught.value.field == "effects[0].zone_id"


def test_deleting_a_zone_leaves_out_the_skills_creating_it(
    session: DebugSession,
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(effects=[{"type": "create_zone", "zone_id": "fire"}]),
        is_new=True,
    )
    assert "spark" in session.skills

    session.delete_zone("fire")

    assert "spark" not in session.skills
    assert [error.field for error in session.skill_errors] == ["effects[0].zone_id"]
