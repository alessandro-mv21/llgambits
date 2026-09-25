"""Manual 2v2 battle on the terminal: uv run python -m scripts.test_battle."""

from src.cli.cli import print_event, read_human_command, render_state
from src.content.scenario_files import (
    CONTENT_SCENARIOS_DIR,
    DEFAULT_SCENARIO_ID,
    load_scenario,
)
from src.content.skill_files import CONTENT_SKILLS_DIR, load_skill_catalog_or_raise
from src.sim.battle import Battle
from src.sim.controller import HumanController

skills = load_skill_catalog_or_raise([CONTENT_SKILLS_DIR])
scenario = load_scenario(
    CONTENT_SCENARIOS_DIR / f"{DEFAULT_SCENARIO_ID}.json",
    {skill.id for skill in skills},
)
units = [unit.new_unit() for unit in scenario.units]
battle = Battle(
    board=scenario.board,
    units=units,
    controllers={unit.id: HumanController(read_human_command) for unit in units},
    skills=skills,
)

print("Prova manuale 2 contro 2: Pippo e Pluto contro Paperino e Paperina.")
print("Tutti hanno 4 HP; ogni attacco infligge 2 danni: bastano due colpi per un KO.")
print("A pari velocità, l'ordine iniziale è: paperina, paperino, pippo, pluto.")
print("Usa 'end' per passare il turno, anche dopo aver attaccato.")
print(
    "Abilità: 'skill fireball ID' infligge 100 danni, 'skill heal_half ID' cura metà degli HP."
)
print("Dopo il primo KO, prova a muoverti sulla sua casella: resta occupata.")
print("La battaglia finisce quando entrambi i membri di una squadra sono KO.\n")
print(render_state(battle.state))

try:
    for events in battle.run():
        for event in events:
            print_event(event)
        print(render_state(battle.state))
    print(f"\nLa squadra {battle.state.defeated_team()} è stata sconfitta.")
except EOFError, KeyboardInterrupt:
    print("\nBattaglia interrotta.")
