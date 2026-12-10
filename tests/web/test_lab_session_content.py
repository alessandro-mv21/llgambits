import json
from pathlib import Path
from typing import Any

import pytest

from src.content.files import CONTENT_ROOT, ContentFileError
from src.content.scenario_files import CONTENT_SCENARIOS_DIR
from src.content.scenarios import ScenarioError
from src.sim.board import BoardPosition
from src.sim.commands import EndTurnCommand
from src.sim.config import ROLL_MAX, ROLL_MIN
from src.sim.events import DamagedEvent
from src.sim.modifiers import Stat
from src.web.lab_session import DamagePreview, LabSession


def skill_draft(
    skill_id: str = "spark",
    effects: list[dict[str, Any]] | None = None,
    **changes: Any,
) -> dict[str, Any]:
    # each effect goes to the enemies in the area, or to its cells if it
    # creates a zone
    def on(effect: dict[str, Any]) -> dict[str, Any]:
        if effect["type"] == "create_zone":
            return {"type": "cells"}
        return {"type": "units", "side": ["enemy"], "requires_alive": True}

    effects = effects or [{"type": "damage", "power": 1}]
    data: dict[str, Any] = {
        "schema": 1,
        "id": skill_id,
        "name": "Scintilla",
        "description": "",
        "max_distance": 3,
        "effects": [{"on": on(effect), "effect": effect} for effect in effects],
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
            "current_ap": 3,
            "boss": False,
            "skills": skills,
            "passives": [],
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
def session(tmp_path: Path) -> LabSession:
    return LabSession(content_root=CONTENT_ROOT, user_root=tmp_path)


def test_session_starts_the_default_scenario(session: LabSession) -> None:
    assert session.scenario.id == "two_vs_two"
    assert list(session.state.units) == ["pippo", "pluto", "paperino", "paperina"]
    assert {"attack", "fireball", "heal_half", "poison_dart"} <= set(session.skills)
    assert {"poison", "guard", "mark", "focus"} <= set(session.statuses)


# Skills


def test_saved_skill_is_in_the_catalog_and_used_by_a_scenario(
    session: LabSession, tmp_path: Path
) -> None:
    session.save_skill_draft(skill_draft(), is_new=True)

    assert (tmp_path / "skills" / "spark.json").is_file()
    assert session.is_user_file("skills", "spark")
    assert "spark" not in session.state.skills  # the running battle is unchanged

    draft = scenario_draft()
    draft["units"][1]["skills"] = ["spark"]  # blue acts first: same speed, smaller id
    session.start_scenario(session.scenario_from_draft(draft))

    assert session.skill_aims() == {"spark": [session.state.unit("red").position]}


def test_invalid_skill_draft_is_not_saved(session: LabSession, tmp_path: Path) -> None:
    bad = skill_draft(effects=[{"type": "heal", "max_hp_percent": 150}])

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(bad, is_new=True)

    assert caught.value.field == "effects[0].effect"
    assert not (tmp_path / "skills").exists()


def test_new_skill_cannot_reuse_a_project_id(session: LabSession) -> None:
    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(skill_draft("fireball"), is_new=True)

    assert caught.value.field == "id"


def test_project_skills_cannot_be_changed_or_deleted(session: LabSession) -> None:
    with pytest.raises(ContentFileError):
        session.save_skill_draft(skill_draft("fireball"), is_new=False)
    with pytest.raises(ValueError):
        session.delete_skill("fireball")


def test_user_skill_can_be_changed_and_deleted(
    session: LabSession, tmp_path: Path
) -> None:
    session.save_skill_draft(skill_draft(), is_new=True)
    session.save_skill_draft(skill_draft(name="Scintilla forte"), is_new=False)
    assert session.skills["spark"].name == "Scintilla forte"

    session.delete_skill("spark")

    assert not (tmp_path / "skills" / "spark.json").exists()
    assert "spark" not in session.skills


def test_restart_fails_and_keeps_the_battle_when_a_skill_is_gone(
    session: LabSession,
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

    session = LabSession(content_root=CONTENT_ROOT, user_root=tmp_path)

    assert [error.path.name for error in session.skill_errors] == ["broken.json"]
    assert [error.path.name for error in session.scenario_errors] == ["empty.json"]
    assert session.scenario.id == "two_vs_two"


# Scenarios


def test_unsaved_draft_can_be_played(session: LabSession, tmp_path: Path) -> None:
    session.start_scenario(session.scenario_from_draft(scenario_draft()))

    assert session.scenario.id == "duel"
    assert list(session.state.units) == ["red", "blue"]
    assert session.history == []
    assert not (tmp_path / "scenarios").exists()


def test_restart_replays_the_same_scenario(session: LabSession) -> None:
    session.start_scenario(session.scenario_from_draft(scenario_draft()))
    session.state.unit("blue").current_hp = 1

    session.reset()

    assert session.scenario.id == "duel"
    assert session.state.unit("blue").current_hp == 10


def test_invalid_scenario_draft_reports_the_field(session: LabSession) -> None:
    draft = scenario_draft()
    draft["units"][1]["position"] = {"x": 0, "y": 0}

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(draft)

    assert caught.value.field == "units[1].position"


def test_scenario_draft_with_unknown_skill_is_rejected(session: LabSession) -> None:
    draft = scenario_draft()
    draft["units"][1]["skills"] = ["meteor"]

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(draft)

    assert caught.value.field == "units[1].skills[0]"


def test_saved_scenario_is_in_the_catalog(session: LabSession, tmp_path: Path) -> None:
    session.save_scenario_draft(scenario_draft(), is_new=True)

    saved = json.loads((tmp_path / "scenarios" / "duel.json").read_text())
    assert saved == scenario_draft()
    assert "duel" in session.scenarios
    assert session.is_user_file("scenarios", "duel")


def test_project_scenarios_cannot_be_changed_or_deleted(
    session: LabSession,
) -> None:
    project = json.loads((CONTENT_SCENARIOS_DIR / "two_vs_two.json").read_text())

    with pytest.raises(ContentFileError):
        session.save_scenario_draft(project, is_new=True)
    with pytest.raises(ContentFileError):
        session.save_scenario_draft(project, is_new=False)
    with pytest.raises(ValueError):
        session.delete_scenario("two_vs_two")


def test_deleting_the_played_scenario_keeps_the_battle(
    session: LabSession,
) -> None:
    session.save_scenario_draft(scenario_draft(), is_new=True)
    session.start_scenario(session.scenarios["duel"])

    session.delete_scenario("duel")
    session.reset()

    assert "duel" not in session.scenarios
    assert session.scenario.id == "duel"


# Statuses


def status_draft(status_id: str = "scorch", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "id": status_id,
        "name": "Scorch",
        "description": "",
        "modifiers": [],
        "periodic": [{"type": "max_hp_damage", "max_hp_percent": 5}],
        "consumed_by": None,
    }
    return data | changes


def test_saved_status_can_be_applied_by_a_saved_skill(session: LabSession) -> None:
    session.save_status_draft(status_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(
            effects=[{"type": "apply_status", "status_id": "scorch", "turns": 2}]
        ),
        is_new=True,
    )

    assert "scorch" in session.statuses
    assert "spark" in session.skills


@pytest.mark.parametrize("effect_type", ["apply_status", "remove_status"])
def test_skill_naming_an_unknown_status_is_rejected(
    session: LabSession, effect_type: str
) -> None:
    effect: dict[str, Any] = {"type": effect_type, "status_id": "ghost"}
    if effect_type == "apply_status":
        effect["turns"] = 2
    draft = skill_draft(effects=[effect])

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(draft, is_new=True)

    assert caught.value.field == "effects[0].effect.status_id"
    assert "spark" not in session.skills


def test_deleting_a_status_leaves_out_the_skills_applying_it(
    session: LabSession,
) -> None:
    session.save_status_draft(status_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(
            effects=[{"type": "apply_status", "status_id": "scorch", "turns": 2}]
        ),
        is_new=True,
    )

    session.delete_status("scorch")

    assert "spark" not in session.skills
    [error] = session.skill_errors
    assert error.field == "effects[0].effect.status_id"


def test_project_statuses_cannot_be_changed_or_deleted(
    session: LabSession,
) -> None:
    with pytest.raises(ContentFileError):
        session.save_status_draft(status_draft("poison"), is_new=False)
    with pytest.raises(ValueError):
        session.delete_status("poison")


def test_damage_preview_matches_the_hit(session: LabSession) -> None:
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
        "move_cost": 1,
    }
    return data | changes


def zone_at(x: int, zone_id: str = "fire") -> dict[str, Any]:
    return {"position": {"x": x, "y": 0}, "zone": zone_id, "turns": 3}


def test_saved_zone_placed_by_a_scenario_acts_in_battle(
    session: LabSession, tmp_path: Path
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    assert (tmp_path / "zones" / "fire.json").is_file()

    # blue acts first: same speed, smaller id
    session.start_scenario(
        session.scenario_from_draft(scenario_draft(zones=[zone_at(3)]))
    )

    assert session.state.zones[BoardPosition(3, 0)].remaining_turns == 2
    assert not any(isinstance(e, DamagedEvent) for e in session.start_events)

    events = session.execute(EndTurnCommand(actor_id="blue"), revision=session.revision)

    damaged = [e for e in events if isinstance(e, DamagedEvent)]
    assert [(e.source_id, e.target_id, e.damage) for e in damaged] == [
        (None, "blue", 1)
    ]


def test_zone_naming_an_unknown_status_is_rejected(session: LabSession) -> None:
    draft = zone_draft(
        on_stay=[{"type": "apply_status", "status_id": "ghost", "turns": 2}]
    )

    with pytest.raises(ContentFileError) as caught:
        session.save_zone_draft(draft, is_new=True)

    assert caught.value.field == "on_stay[0].status_id"
    assert "fire" not in session.zones


def test_scenario_zone_that_needs_a_source_is_rejected(session: LabSession) -> None:
    session.save_zone_draft(
        zone_draft(on_stay=[{"type": "damage", "power": 50}]), is_new=True
    )

    with pytest.raises(ContentFileError) as caught:
        session.scenario_from_draft(scenario_draft(zones=[zone_at(1)]))

    assert caught.value.field == "zones[0].zone"


def test_deleting_a_zone_leaves_out_the_scenarios_placing_it(
    session: LabSession,
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    session.save_scenario_draft(scenario_draft(zones=[zone_at(1)]), is_new=True)

    session.delete_zone("fire")

    assert "duel" not in session.scenarios
    assert [error.field for error in session.scenario_errors] == ["zones[0].zone"]


def test_skill_creating_an_unknown_zone_is_rejected(session: LabSession) -> None:
    draft = skill_draft(
        effects=[{"type": "create_zone", "zone_id": "lava", "turns": 2}]
    )

    with pytest.raises(ContentFileError) as caught:
        session.save_skill_draft(draft, is_new=True)

    assert caught.value.field == "effects[0].effect.zone_id"


def test_deleting_a_zone_leaves_out_the_skills_creating_it(
    session: LabSession,
) -> None:
    session.save_zone_draft(zone_draft(), is_new=True)
    session.save_skill_draft(
        skill_draft(effects=[{"type": "create_zone", "zone_id": "fire", "turns": 2}]),
        is_new=True,
    )
    assert "spark" in session.skills

    session.delete_zone("fire")

    assert "spark" not in session.skills
    assert [error.field for error in session.skill_errors] == [
        "effects[0].effect.zone_id"
    ]


def passive_draft(passive_id: str = "sturdy") -> dict[str, Any]:
    return {
        "schema": 1,
        "id": passive_id,
        "name": "Sturdy",
        "description": "",
        "modifiers": [{"stat": "defence", "op": "add", "value": 3}],
    }


def test_saved_passive_is_given_to_the_units_of_a_scenario(
    session: LabSession,
) -> None:
    session.save_passive_draft(passive_draft(), is_new=True)
    draft = scenario_draft()
    draft["units"][0]["passives"] = ["sturdy"]

    session.start_scenario(session.scenario_from_draft(draft))

    assert session.state.unit("red").stat(Stat.DEFENCE) == 3


def test_deleting_a_passive_leaves_out_the_scenarios_using_it(
    session: LabSession,
) -> None:
    session.save_passive_draft(passive_draft(), is_new=True)
    draft = scenario_draft()
    draft["units"][1]["passives"] = ["sturdy"]
    session.save_scenario_draft(draft, is_new=True)

    session.delete_passive("sturdy")

    assert "duel" not in session.scenarios
    assert [error.field for error in session.scenario_errors] == [
        "units[1].passives[0]"
    ]


def test_passive_naming_an_unknown_status_is_left_out(session: LabSession) -> None:
    draft = passive_draft()
    draft["reactions"] = [
        {
            "trigger": "hit_received",
            "effects": [
                {
                    "to": "bearer",
                    "effect": {"type": "apply_status", "status_id": "rage", "turns": 1},
                }
            ],
        }
    ]

    with pytest.raises(ContentFileError) as caught:
        session.save_passive_draft(draft, is_new=True)

    assert caught.value.field == "reactions[0].effects[0].effect.status_id"
    assert "sturdy" not in session.passives
