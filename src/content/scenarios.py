"""Ready-made battle setups, used by the CLI and the GUI."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from src.content.skill_files import CONTENT_SKILLS_DIR, load_catalog_or_raise
from src.sim.board import Board, BoardPosition
from src.sim.skills import SkillDef
from src.sim.unit import BattleUnit, UnitStats


@dataclass
class Scenario:
    """Everything needed to start a battle.

    Attributes:
        board: The grid of the battle.
        units: The units taking part; they are mutable, so a scenario should
            start a single battle.
        skills: The skill catalog, containing every skill the units have.
    """

    board: Board
    units: list[BattleUnit]
    skills: list[SkillDef]


DEFAULT_SKILL_IDS = ("fireball", "heal_half")
"""Skills every unit of two_vs_two has when no assignment is given."""


def two_vs_two(
    skills: list[SkillDef] | None = None,
    assignment: Mapping[str, Sequence[str]] | None = None,
) -> Scenario:
    """Build Pippo & Pluto against Paperino & Paperina on a 5x4 board.

    The four units have identical stats (4 HP, move 2, attack range 1,
    speed 100) and start adjacent to an enemy, so two basic attacks knock a
    unit out.

    Args:
        skills: The skill catalog; by default every skill in content/skills/.
        assignment: The skill IDs of each unit, by unit ID. Without it, every
            unit gets those of DEFAULT_SKILL_IDS that are in the catalog.

    Returns:
        A scenario with new unit instances at full health; every call returns
        fresh objects.

    Raises:
        ExceptionGroup: If skills is not given and a skill file in
            content/skills/ is invalid.
    """
    if skills is None:
        skills = load_catalog_or_raise([CONTENT_SKILLS_DIR])
    catalog_ids = {skill.id for skill in skills}
    default = tuple(
        skill_id for skill_id in DEFAULT_SKILL_IDS if skill_id in catalog_ids
    )
    stats = UnitStats(max_hp=4, movement_range=2, attack=2, attack_range=1, speed=100)
    layout = [
        ("pippo", "pippo_pluto", 1, 1),
        ("pluto", "pippo_pluto", 1, 2),
        ("paperino", "paperino_paperina", 2, 2),
        ("paperina", "paperino_paperina", 2, 1),
    ]
    units = [
        BattleUnit(
            id=unit_id,
            team=team,
            position=BoardPosition(x, y),
            stats=stats,
            current_hp=stats.max_hp,
            skill_ids=tuple(
                default if assignment is None else assignment.get(unit_id, ())
            ),
        )
        for unit_id, team, x, y in layout
    ]
    return Scenario(board=Board(5, 4), units=units, skills=skills)
