from src.cli.cli import print_event, read_human_action
from src.sim.battle import Battle
from src.sim.board import Board, BoardPosition
from src.sim.controller import HumanController
from src.sim.unit import BattleUnit, UnitStats

base_stats = UnitStats(
    max_hp=10,
    movement_range=2,
    attack=1,
    attack_range=1,
    speed=100,
)

unit_pippo = BattleUnit(
    id="pippo",
    position=BoardPosition(0, 0),
    team="team1",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)
unit_paperino = BattleUnit(
    id="paperino",
    position=BoardPosition(3, 3),
    team="team2",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)

battle = Battle(
    board=Board(6, 6),
    units=[unit_pippo, unit_paperino],
    controllers={
        "pippo": HumanController(read_human_action),
        "paperino": HumanController(read_human_action),
    },
)

print(battle.state)

try:
    while (defeated := battle.state.defeated_team()) is None:
        for event in battle.step():
            print_event(event)
        print(battle.state)
    print(f"\nLa squadra {defeated} è stata sconfitta.")
except EOFError, KeyboardInterrupt:
    print("\nBattaglia interrotta.")
