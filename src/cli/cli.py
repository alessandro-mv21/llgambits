from src.sim.state import BattleState


def print_current_battle_state(state: BattleState) -> None:
    print("Current Battle State:")
    print(f"Board size: {state.board.width}x{state.board.height}")
    print("Units:")
    for unit_id, unit in state.units.items():
        print(f"  ID: {unit_id}, Team: {unit.team}, Position: ({unit.position.x}, {unit.position.y}), HP: {unit.current_hp}/{unit.stats.max_hp if unit.stats else 'N/A'}")