from src.sim.battle import execute_command, new_battle_state
from src.sim.board import Board, BoardPosition
from src.sim.commands import EndTurnCommand
from src.sim.modifiers import ModifierOp, Stat, StatModifier
from src.sim.passives import PassiveDef
from src.sim.statuses import StatusDef
from src.sim.testing import create_test_unit
from src.sim.unit import Team

GLASS_CANNON = PassiveDef(
    id="glass_cannon",
    name="Glass Cannon",
    modifiers=(
        StatModifier(stat=Stat.OUTGOING_DAMAGE, op=ModifierOp.MULTIPLY, value=125),
        StatModifier(stat=Stat.INCOMING_DAMAGE, op=ModifierOp.MULTIPLY, value=125),
    ),
)
ENERGISING_TURN = PassiveDef(
    id="energising_turn",
    name="Energising Turn",
    modifiers=(StatModifier(stat=Stat.AP_PER_TURN, op=ModifierOp.ADD, value=1),),
)
IMMACULATE = StatusDef(
    id="immaculate",
    name="Immaculate",
    modifiers=(
        StatModifier(stat=Stat.OUTGOING_DAMAGE, op=ModifierOp.MULTIPLY, value=130),
    ),
)


def test_passive_modifiers_apply_without_statuses() -> None:
    unit = create_test_unit(BoardPosition(0, 0))
    unit.passives = (GLASS_CANNON,)

    assert unit.stat(Stat.OUTGOING_DAMAGE) == 125
    assert unit.stat(Stat.INCOMING_DAMAGE) == 125


def test_passive_and_status_multipliers_multiply() -> None:
    unit = create_test_unit(BoardPosition(0, 0))
    unit.passives = (GLASS_CANNON,)
    unit.add_status(IMMACULATE.new_status(None, turns=None))

    # 100 × 125% × 130% = 162.5, rounded down once at the end
    assert unit.stat(Stat.OUTGOING_DAMAGE) == 162


def test_passives_survive_clearing_the_statuses() -> None:
    unit = create_test_unit(BoardPosition(0, 0))
    unit.passives = (GLASS_CANNON,)
    unit.add_status(IMMACULATE.new_status(None, turns=None))

    unit.clear_statuses()

    assert unit.stat(Stat.OUTGOING_DAMAGE) == 125


def test_passive_changes_the_ap_regained_at_turn_start() -> None:
    first = create_test_unit(BoardPosition(0, 0), unit_id="first", speed=120)
    second = create_test_unit(
        BoardPosition(1, 0), unit_id="second", team=Team.OPPONENT, ap_per_turn=1
    )
    second.passives = (ENERGISING_TURN,)
    second.current_ap = 0
    state = new_battle_state(Board(3, 1), [first, second], [])

    execute_command(state, EndTurnCommand(actor_id="first"))

    assert state.unit("second").current_ap == 2
