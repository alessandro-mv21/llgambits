from pathlib import Path
from typing import Any, get_args

import pytest

from src.content.skill_files import CONTENT_SKILLS_DIR, EffectFile, SkillFileError
from src.gui.presentation import EFFECT_FORMS
from src.gui.session import DebugSession


def draft(skill_id: str = "spark", **changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema": 1,
        "id": skill_id,
        "name": "Scintilla",
        "targeting": {
            "type": "unit",
            "side": "enemy",
            "max_distance": 3,
            "requires_alive": True,
        },
        "effects": [{"type": "damage", "amount": 1}],
    }
    return data | changes


@pytest.fixture
def session(tmp_path: Path) -> DebugSession:
    return DebugSession(content_dir=CONTENT_SKILLS_DIR, user_dir=tmp_path)


def test_saved_skill_is_in_the_catalog_and_used_after_reset(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_skill_draft(draft(), is_new=True)

    assert (tmp_path / "spark.json").is_file()
    assert "spark" in session.catalog
    assert session.is_user_skill("spark")
    assert "spark" not in session.state.skills  # the running battle is unchanged

    session.set_assignment("paperina", ("spark",))
    session.reset()

    assert session.state.unit("paperina").skill_ids == ("spark",)
    assert session.skill_targets() == {"spark": ["pippo", "pluto"]}


def test_invalid_draft_is_not_saved(session: DebugSession, tmp_path: Path) -> None:
    bad = draft(effects=[{"type": "heal", "max_hp_percent": 150}])

    with pytest.raises(SkillFileError) as caught:
        session.save_skill_draft(bad, is_new=True)

    assert caught.value.field == "effects[0]"
    assert list(tmp_path.iterdir()) == []


def test_new_skill_cannot_reuse_a_project_id(
    session: DebugSession, tmp_path: Path
) -> None:
    with pytest.raises(SkillFileError) as caught:
        session.save_skill_draft(draft("fireball"), is_new=True)

    assert caught.value.field == "id"
    assert list(tmp_path.iterdir()) == []


def test_project_skills_cannot_be_changed(session: DebugSession) -> None:
    with pytest.raises(SkillFileError):
        session.save_skill_draft(draft("fireball"), is_new=False)


def test_user_skill_can_be_changed(session: DebugSession) -> None:
    session.save_skill_draft(draft(), is_new=True)

    session.save_skill_draft(draft(name="Scintilla forte"), is_new=False)

    assert session.catalog["spark"].name == "Scintilla forte"


def test_delete_removes_file_catalog_entry_and_assignment(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_skill_draft(draft(), is_new=True)
    session.set_assignment("pippo", ("fireball", "spark"))

    session.delete_skill("spark")

    assert not (tmp_path / "spark.json").exists()
    assert "spark" not in session.catalog
    assert session.assignment["pippo"] == ("fireball",)


def test_project_skills_cannot_be_deleted(session: DebugSession) -> None:
    with pytest.raises(ValueError):
        session.delete_skill("fireball")


def test_reset_drops_assigned_skills_whose_file_is_gone(
    session: DebugSession, tmp_path: Path
) -> None:
    session.save_skill_draft(draft(), is_new=True)
    session.set_assignment("pippo", ("spark",))
    (tmp_path / "spark.json").unlink()

    session.reset()

    assert session.assignment["pippo"] == ()
    assert session.state.unit("pippo").skill_ids == ()


def test_invalid_user_files_are_reported_without_blocking_the_battle(
    tmp_path: Path,
) -> None:
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")

    session = DebugSession(content_dir=CONTENT_SKILLS_DIR, user_dir=tmp_path)

    assert [error.path.name for error in session.catalog_errors] == ["broken.json"]
    assert set(session.catalog) == {"fireball", "heal_half"}


def test_editor_forms_cover_every_effect_type_of_the_format() -> None:
    union = get_args(EffectFile)[0]
    models = {model.model_fields["type"].default: model for model in get_args(union)}

    assert set(EFFECT_FORMS) == set(models)
    for effect_type, (_, params) in EFFECT_FORMS.items():
        assert set(params) == set(models[effect_type].model_fields) - {"type"}
