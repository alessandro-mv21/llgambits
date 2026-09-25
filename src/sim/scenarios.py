"""Ready-made battle setups, used by the CLI and the GUI."""

from dataclasses import dataclass

from src.sim.board import Board, BoardPosition
from src.sim.skills import DamageDef, HealDef, SkillDef, TargetSide, UnitTargeting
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


FIREBALL = SkillDef(
    id="fireball",
    name="Fireball",
    targeting=UnitTargeting(
        side=TargetSide.ENEMY, max_distance=10, requires_alive=True
    ),
    effects=(DamageDef(amount=100),),
)
"""Damage 100 to a living enemy within 10 cells."""

HEAL_HALF = SkillDef(
    id="heal_half",
    name="Heal",
    targeting=UnitTargeting(side=TargetSide.ANY, max_distance=10, requires_alive=True),
    effects=(HealDef(max_hp_percent=50),),
)
"""Restore half of the maximum HP of any living unit within 10 cells."""


def two_vs_two() -> Scenario:
    """Build Pippo & Pluto against Paperino & Paperina on a 5x4 board.

    The four units have identical stats (4 HP, move 2, attack range 1,
    speed 100) and start adjacent to an enemy, so two basic attacks knock a
    unit out. Every unit has FIREBALL and HEAL_HALF.

    Returns:
        A scenario with new unit instances at full health; every call returns
        fresh objects.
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
            skill_ids=(FIREBALL.id, HEAL_HALF.id),
        )
        for unit_id, team, x, y in layout
    ]
    return Scenario(board=Board(5, 4), units=units, skills=[FIREBALL, HEAL_HALF])
