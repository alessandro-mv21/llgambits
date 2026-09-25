"""Ready-made battle setups, used by the CLI and the GUI."""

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


def two_vs_two() -> Scenario:
    """Build Pippo & Pluto against Paperino & Paperina on a 5x4 board.

    The four units have identical stats (4 HP, move 2, attack range 1,
    speed 100) and start adjacent to an enemy, so two basic attacks knock a
    unit out. Every unit has the skills fireball and heal_half; the catalog
    is every skill in content/skills/.

    Returns:
        A scenario with new unit instances at full health; every call returns
        fresh objects and reads the skill files again.

    Raises:
        ExceptionGroup: If a skill file in content/skills/ is invalid.
    """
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
            skill_ids=("fireball", "heal_half"),
        )
        for unit_id, team, x, y in layout
    ]
    skills = load_catalog_or_raise([CONTENT_SKILLS_DIR])
    return Scenario(board=Board(5, 4), units=units, skills=skills)
