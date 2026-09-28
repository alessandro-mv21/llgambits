"""Manual battle of the default scenario on the terminal.

Run with: uv run python -m scripts.test_battle
"""

from src.cli.cli import read_human_command, render_intro, render_state
from src.content.scenario_files import (
    CONTENT_SCENARIOS_DIR,
    DEFAULT_SCENARIO_ID,
    load_scenario,
)
from src.content.skill_files import CONTENT_SKILLS_DIR, load_skill_catalog_or_raise
from src.content.status_files import (
    CONTENT_STATUSES_DIR,
    load_status_catalog_or_raise,
)
from src.describe import describe_event
from src.sim.battle import Battle
from src.sim.controller import HumanController

statuses = load_status_catalog_or_raise([CONTENT_STATUSES_DIR])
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
    statuses=statuses,
)

print(render_intro(battle.state, scenario.name))
print()
print(render_state(battle.state))

try:
    for events in battle.run():
        for event in events:
            print(describe_event(event))
        print(render_state(battle.state))
except EOFError, KeyboardInterrupt:
    print("\nBattle interrupted.")
