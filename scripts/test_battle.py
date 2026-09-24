from src.cli.cli import print_event, read_human_action
from src.sim.battle import Battle
from src.sim.board import Board, BoardPosition
from src.sim.controller import HumanController
from src.sim.unit import BattleUnit, UnitStats

base_stats = UnitStats(
    max_hp=4,
    movement_range=2,
    attack=2,
    attack_range=1,
    speed=100,
)

unit_pippo = BattleUnit(
    id="pippo",
    position=BoardPosition(1, 1),
    team="pippo_pluto",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)
unit_paperino = BattleUnit(
    id="paperino",
    position=BoardPosition(2, 2),
    team="paperino_paperina",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)

unit_pluto = BattleUnit(
    id="pluto",
    position=BoardPosition(1, 2),
    team="pippo_pluto",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)
unit_paperina = BattleUnit(
    id="paperina",
    position=BoardPosition(2, 1),
    team="paperino_paperina",
    stats=base_stats,
    current_hp=base_stats.max_hp,
)

units = [unit_pippo, unit_pluto, unit_paperino, unit_paperina]

battle = Battle(
    board=Board(5, 4),
    units=units,
    controllers={unit.id: HumanController(read_human_action) for unit in units},
)

print("Prova manuale 2 contro 2: Pippo e Pluto contro Paperino e Paperina.")
print("Tutti hanno 4 HP; ogni attacco infligge 2 danni: bastano due colpi per un KO.")
print("A pari velocità, l'ordine iniziale è: paperina, paperino, pippo, pluto.")
print("Usa 'end' per passare il turno, anche dopo aver attaccato.")
print("Dopo il primo KO, prova a muoverti sulla sua casella: resta occupata.")
print("La battaglia finisce quando entrambi i membri di una squadra sono KO.\n")
print(battle.state)

try:
    for events in battle.run():
        for event in events:
            print_event(event)
        print(battle.state)
    print(f"\nLa squadra {battle.state.defeated_team()} è stata sconfitta.")
except EOFError, KeyboardInterrupt:
    print("\nBattaglia interrotta.")
