import pytest
from pydantic import ValidationError

from src.engine.defs.base import Facing
from src.engine.defs.commands import (
    COMMAND,
    EndTurnCommand,
    MoveCommand,
    SkillCommand,
)


def test_the_command_drafts_parse():
    move = COMMAND.validate_python(
        {"type": "move", "unit": "ramza", "path": [[1, 1], [2, 1]]}
    )
    assert isinstance(move, MoveCommand) and move.path == [(1, 1), (2, 1)]
    spare = COMMAND.validate_python(
        {"type": "skill", "unit": "frisk", "skill": "spare", "target": "froggit"}
    )
    assert isinstance(spare, SkillCommand) and spare.aim is None
    end = COMMAND.validate_python(
        {"type": "end_turn", "unit": "ramza", "facing": "right"}
    )
    assert end.facing is Facing.RIGHT


def test_a_skill_aims_at_a_cell_or_a_unit_not_both():
    with pytest.raises(ValidationError):
        COMMAND.validate_python(
            {"type": "skill", "unit": "a", "skill": "s", "aim": [1, 1], "target": "b"}
        )


@pytest.mark.parametrize(
    "command",
    [
        MoveCommand(unit="a", path=[(1, 0)]),
        SkillCommand(unit="a", skill="s"),
        EndTurnCommand(unit="a"),
    ],
)
def test_a_command_built_in_code_reads_back(command):
    assert COMMAND.validate_json(COMMAND.dump_json(command)) == command


def test_a_move_has_at_least_one_step():
    with pytest.raises(ValidationError) as error:
        COMMAND.validate_python({"type": "move", "unit": "a", "path": []})
    assert "path" in str(error.value)


@pytest.mark.parametrize("data", [{"unit": "a"}, {"type": "wait", "unit": "a"}])
def test_an_unknown_command_is_refused(data):
    with pytest.raises(ValidationError) as error:
        COMMAND.validate_python(data)
    assert "unknown command" in str(error.value)
