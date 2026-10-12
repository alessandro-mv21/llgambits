from dataclasses import replace

import pytest

from src.sim.battle import (
    apply_effects,
    begin_battle,
    execute_command,
    needs_source,
    new_battle_state,
)
from src.sim.board import Board, BoardPosition
from src.sim.commands import (
    EndTurnCommand,
    IllegalCommandError,
    MoveCommand,
    UseSkillCommand,
)
from src.sim.effects import CreateZoneEffect, ZoneStayEffect
from src.sim.events import (
    BattleEndedEvent,
    DamagedEvent,
    MovedEvent,
    StatusAppliedEvent,
    TurnStartedEvent,
    ZoneCreatedEvent,
    ZoneRemovedEvent,
)
from src.sim.skills import (
    ApplyStatusDef,
    Area,
    AreaShape,
    CellsInArea,
    CreateZoneDef,
    DamageDef,
    MaxHpDamageDef,
    Relation,
    SkillDef,
    SkillEffect,
    UnitsInArea,
)
from src.sim.state import BattleState
from src.sim.statuses import StatusDef
from src.sim.targeting import path_cost, reachable_destinations
from src.sim.testing import create_test_unit, effects_on
from src.sim.unit import Team
from src.sim.zones import ZoneDef, ZonePlacement

A_CELL = BoardPosition(0, 0)
B_CELL = BoardPosition(2, 0)

BURN = StatusDef(id="burn", name="Burn")
POISON = StatusDef(id="poison", name="Poison", periodic=(DamageDef(power=10),))
ECHO = StatusDef(
    id="echo", name="Echo", periodic=(ApplyStatusDef(status_id="echo", turns=None),)
)
FIRE = ZoneDef(
    id="fire",
    name="Fire",
    on_stay=(
        MaxHpDamageDef(max_hp_percent=10),
        ApplyStatusDef(status_id="burn", turns=2),
    ),
)
SPRING = ZoneDef(id="spring", name="Spring")
SPARKS = ZoneDef(id="sparks", name="Sparks", on_stay=(DamageDef(power=50),))
SICK = ZoneDef(
    id="sick", name="Sick", on_stay=(ApplyStatusDef(status_id="poison", turns=None),)
)
ZONES = [FIRE, SPRING, SPARKS, SICK]
ZONE_TURNS = {"fire": 3}


def placements(zones: dict[BoardPosition, str]) -> list[ZonePlacement]:
    # fire lasts 3 turns, the other zones have no limit
    return [
        ZonePlacement(position=cell, zone_id=zone_id, turns=ZONE_TURNS.get(zone_id))
        for cell, zone_id in zones.items()
    ]


def battle(zones: dict[BoardPosition, str], board: Board | None = None) -> BattleState:
    # "a" (30 HP) acts first, then "b"; turns alternate
    return new_battle_state(
        board or Board(3, 3),
        [
            create_test_unit(A_CELL, unit_id="a", max_hp=30, speed=110),
            create_test_unit(B_CELL, unit_id="b", team=Team.OPPONENT, max_hp=30),
        ],
        [],
        [BURN, POISON, ECHO],
        ZONES,
        placements(zones),
    )


def end_turn(state: BattleState) -> list:
    return execute_command(state, EndTurnCommand(actor_id=state.turn_state.unit_id))


def test_zone_acts_on_the_unit_ending_its_turn_there() -> None:
    state = battle({A_CELL: "fire"})
    begin_battle(state)

    events = end_turn(state)

    damaged = [e for e in events if isinstance(e, DamagedEvent)]
    assert len(damaged) == 1
    assert damaged[0].source_id is None
    assert damaged[0].target_id == "a"
    assert damaged[0].damage == 3
    assert StatusAppliedEvent(source_id=None, target_id="a", status_id="burn") in events
    # the zone acts before the turn passes to "b"
    kinds = [type(e).__name__ for e in events]
    assert kinds.index("DamagedEvent") < kinds.index("TurnEndedEvent")


def test_zone_does_not_act_at_the_start_of_a_turn() -> None:
    state = battle({A_CELL: "fire"})

    events = begin_battle(state)

    assert not any(isinstance(e, DamagedEvent) for e in events)


def test_leaving_the_zone_before_ending_the_turn_avoids_it() -> None:
    state = battle({A_CELL: "fire"})
    begin_battle(state)

    execute_command(state, MoveCommand(actor_id="a", path=(BoardPosition(0, 1),)))
    events = end_turn(state)

    assert not any(isinstance(e, DamagedEvent) for e in events)


def test_status_from_the_zone_counts_down_at_the_next_start() -> None:
    state = battle({A_CELL: "fire"})
    begin_battle(state)
    end_turn(state)
    assert state.unit("a").statuses["burn"].remaining_turns == 2

    end_turn(state)

    assert state.turn_state.unit_id == "a"
    assert state.unit("a").statuses["burn"].remaining_turns == 1


def test_knockout_by_the_zone_ends_the_battle_before_the_next_turn() -> None:
    state = battle({A_CELL: "fire"})
    begin_battle(state)
    state.unit("a").current_hp = 1

    events = end_turn(state)

    assert state.outcome is not None
    assert state.outcome.winner == Team.OPPONENT
    assert isinstance(events[-1], BattleEndedEvent)
    assert not any(isinstance(e, TurnStartedEvent) for e in events)


def test_zone_ignores_units_elsewhere() -> None:
    state = battle({BoardPosition(1, 1): "fire"})

    events = begin_battle(state)

    assert not any(isinstance(e, DamagedEvent) for e in events)


def test_zone_runs_out_after_its_turns_and_stops_acting() -> None:
    # placed before the first turn with 3 turns: it acts at the end of turns
    # 1 and 2 (a, then b) and is gone at the start of turn 3
    state = battle({A_CELL: "fire"})
    begin_battle(state)
    assert state.zones[A_CELL].remaining_turns == 2

    end_turn(state)
    assert state.zones[A_CELL].remaining_turns == 1

    events = end_turn(state)

    assert state.turns_passed == 3
    assert A_CELL not in state.zones
    assert ZoneRemovedEvent(cell=A_CELL, zone_id="fire") in events
    assert not any(isinstance(e, DamagedEvent) for e in events)


def test_zone_without_a_turn_limit_stays() -> None:
    state = battle({A_CELL: "spring"})
    begin_battle(state)

    for _ in range(5):
        end_turn(state)

    assert state.zones[A_CELL].remaining_turns is None


def test_zone_does_not_act_on_a_knocked_out_unit() -> None:
    state = battle({A_CELL: "fire"})
    state.unit("a").current_hp = 0

    assert apply_effects(state, [ZoneStayEffect(unit_id="a")]) == []


def test_zone_with_a_source_uses_its_attack() -> None:
    state = battle({})
    state.zones[B_CELL] = SPARKS.new_zone(source_id="a", turns=None)

    events = apply_effects(state, [ZoneStayEffect(unit_id="b")])

    damaged = events[0]
    assert isinstance(damaged, DamagedEvent)
    assert damaged.source_id == "a"
    # "a" has 100 attack: power 50 makes 50, with no defence as it is indirect
    assert damaged.result.final == 50


@pytest.mark.parametrize(
    ("zones", "message"),
    [
        ({BoardPosition(3, 0): "fire"}, "outside the board"),
        ({BoardPosition(1, 1): "fire"}, "on an obstacle"),
        ({A_CELL: "ghost"}, "Unknown zone ghost"),
        ({A_CELL: "sparks"}, "needs one"),
        ({A_CELL: "sick"}, "needs one"),
    ],
)
def test_invalid_starting_zones_are_rejected(
    zones: dict[BoardPosition, str], message: str
) -> None:
    board = Board(3, 3, obstacles=frozenset({BoardPosition(1, 1)}))

    with pytest.raises(ValueError, match=message):
        battle(zones, board)


def test_zone_naming_an_unknown_status_is_rejected() -> None:
    lost = ZoneDef(
        id="lost", name="Lost", on_stay=(ApplyStatusDef(status_id="x", turns=None),)
    )

    with pytest.raises(ValueError, match="Zone lost names unknown status x"):
        new_battle_state(
            Board(3, 3),
            [
                create_test_unit(A_CELL, unit_id="a"),
                create_test_unit(B_CELL, unit_id="b", team=Team.OPPONENT),
            ],
            zone_defs=[lost],
        )


def test_needs_source_follows_statuses_without_looping() -> None:
    statuses = {status.id: status for status in (BURN, POISON, ECHO)}

    assert needs_source(DamageDef(power=1), statuses)
    assert needs_source(ApplyStatusDef(status_id="poison", turns=None), statuses)
    assert not needs_source(ApplyStatusDef(status_id="burn", turns=None), statuses)
    assert not needs_source(ApplyStatusDef(status_id="echo", turns=None), statuses)
    assert not needs_source(MaxHpDamageDef(max_hp_percent=5), statuses)


def test_zone_move_cost_below_one_is_rejected() -> None:
    with pytest.raises(ValueError, match="move_cost"):
        ZoneDef(id="z", name="Z", move_cost=0)


def test_zone_turns_below_one_are_rejected() -> None:
    with pytest.raises(ValueError, match="turns"):
        SPRING.new_zone(source_id=None, turns=0)
    with pytest.raises(ValueError, match="turns"):
        ZonePlacement(position=A_CELL, zone_id="spring", turns=0)
    with pytest.raises(ValueError, match="turns"):
        CreateZoneDef(zone_id="spring", turns=0)


def test_two_starting_zones_on_one_cell_are_rejected() -> None:
    twice = [
        ZonePlacement(position=A_CELL, zone_id="spring"),
        ZonePlacement(position=A_CELL, zone_id="fire"),
    ]

    with pytest.raises(ValueError, match="on another zone"):
        new_battle_state(
            Board(3, 3),
            [
                create_test_unit(A_CELL, unit_id="a"),
                create_test_unit(B_CELL, unit_id="b", team=Team.OPPONENT),
            ],
            [],
            [BURN, POISON, ECHO],
            ZONES,
            twice,
        )


# Entering


EMBERS = ZoneDef(
    id="embers", name="Embers", on_enter=(MaxHpDamageDef(max_hp_percent=10),)
)


def walk_state(zones: dict[BoardPosition, str], hp: int = 30) -> BattleState:
    # "a" (range 3) walks along row 0 of a 4 x 2 board; "b" waits in row 1
    state = new_battle_state(
        Board(4, 2),
        [
            create_test_unit(
                A_CELL, unit_id="a", max_hp=30, speed=110, movement_range=3
            ),
            create_test_unit(
                BoardPosition(3, 1), unit_id="b", team=Team.OPPONENT, max_hp=30
            ),
            create_test_unit(BoardPosition(0, 1), unit_id="c"),
        ],
        zone_defs=[EMBERS],
        zones=placements(zones),
    )
    state.unit("a").current_hp = hp
    return state


def walk(state: BattleState) -> list:
    path = (BoardPosition(1, 0), BoardPosition(2, 0), BoardPosition(3, 0))
    return execute_command(state, MoveCommand(actor_id="a", path=path))


def test_every_step_into_a_zone_triggers_it() -> None:
    cells = [BoardPosition(1, 0), BoardPosition(2, 0), BoardPosition(3, 0)]
    state = walk_state(dict.fromkeys(cells, "embers"))

    events = walk(state)

    # each step is followed by its damage, before the next step
    kinds = [type(event).__name__ for event in events]
    assert kinds == ["MovedEvent", "DamagedEvent"] * 3
    assert state.unit("a").current_hp == 21


def test_leaving_a_zone_or_staying_out_does_not_trigger_it() -> None:
    state = walk_state({A_CELL: "embers"})

    events = walk(state)

    assert not any(isinstance(event, DamagedEvent) for event in events)


def test_knockout_on_the_way_stops_the_path_and_the_turn() -> None:
    state = walk_state({BoardPosition(1, 0): "embers"}, hp=3)

    events = walk(state)

    assert state.unit("a").position == BoardPosition(1, 0)
    assert not state.unit("a").is_alive
    assert [e for e in events if isinstance(e, MovedEvent)] == [
        MovedEvent(unit_id="a", origin=A_CELL, destination=BoardPosition(1, 0))
    ]
    assert state.turn_state.unit_id != "a"


def test_entering_uses_the_zone_source() -> None:
    state = walk_state({})
    state.zones[BoardPosition(1, 0)] = ZoneDef(
        id="sparks", name="Sparks", on_enter=(DamageDef(power=5),)
    ).new_zone(source_id="b", turns=None)

    events = walk(state)

    damaged = [e for e in events if isinstance(e, DamagedEvent)]
    assert [(e.source_id, e.target_id, e.damage) for e in damaged] == [("b", "a", 5)]


# Move cost


MUD = ZoneDef(id="mud", name="Mud", move_cost=3)


def mud_state(mud: list[BoardPosition]) -> BattleState:
    # "a" (range 3) on (0, 0) of a 4 x 2 board, "b" out of the way
    return new_battle_state(
        Board(4, 2),
        [
            create_test_unit(A_CELL, unit_id="a", speed=110, movement_range=3),
            create_test_unit(BoardPosition(3, 1), unit_id="b", team=Team.OPPONENT),
        ],
        zone_defs=[MUD],
        zones=placements(dict.fromkeys(mud, "mud")),
    )


def test_mud_shortens_the_reach_and_reports_the_cost() -> None:
    state = mud_state([BoardPosition(1, 0), BoardPosition(0, 1)])

    destinations = reachable_destinations(state, "a")

    assert destinations == {
        BoardPosition(1, 0): 3,
        BoardPosition(0, 1): 3,
    }


def test_cheapest_path_goes_around_mud() -> None:
    # to (1, 1): through the mud on (1, 0) costs 3 + 1, around it 1 + 1
    state = mud_state([BoardPosition(1, 0)])
    through = MoveCommand(actor_id="a", path=(BoardPosition(1, 0), BoardPosition(1, 1)))

    command = MoveCommand.to(state, "a", BoardPosition(1, 1))

    assert command.path == (BoardPosition(0, 1), BoardPosition(1, 1))
    assert path_cost(state, command.path) == 2
    with pytest.raises(IllegalCommandError, match="costs 4 movement, but a has 3"):
        execute_command(state, through)


# Creating


FIRE_WALL = SkillDef(
    id="fire_wall",
    name="Fire wall",
    max_distance=5,
    area=Area(shape=AreaShape.CROSS, radius=1),
    effects=(
        SkillEffect(on=UnitsInArea(side=Relation.ENEMY), effect=DamageDef(power=10)),
        SkillEffect(
            on=CellsInArea(), effect=CreateZoneDef(zone_id="embers", turns=None)
        ),
    ),
)


def creation_state() -> BattleState:
    # "a" on (0, 0) aims at CROSS_AIM (2, 2), below "b" on (2, 1); the cross
    # around it, center excluded, covers (2, 1), (1, 2) and (3, 2), and (1, 2)
    # is an obstacle
    return new_battle_state(
        Board(4, 3, obstacles=frozenset({BoardPosition(1, 2)})),
        [
            create_test_unit(A_CELL, unit_id="a", speed=110, skill_ids=("fire_wall",)),
            create_test_unit(
                BoardPosition(2, 1), unit_id="b", team=Team.OPPONENT, max_hp=100
            ),
        ],
        [FIRE_WALL],
        zone_defs=[EMBERS, MUD],
    )


CROSS_AIM = BoardPosition(2, 2)


def test_skill_creates_zones_on_its_area_but_not_on_obstacles() -> None:
    state = creation_state()

    events = execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="fire_wall", aim=CROSS_AIM)
    )

    assert set(state.zones) == {BoardPosition(2, 1), BoardPosition(3, 2)}
    assert all(zone.source_id == "a" for zone in state.zones.values())
    created = [e for e in events if isinstance(e, ZoneCreatedEvent)]
    assert created[0] == ZoneCreatedEvent(
        cell=BoardPosition(2, 1), zone_id="embers", source_id="a", replaced_id=None
    )


def test_unit_under_a_new_zone_is_affected_as_if_it_entered() -> None:
    state = creation_state()

    events = execute_command(
        state, UseSkillCommand(actor_id="a", skill_id="fire_wall", aim=CROSS_AIM)
    )

    # the skill's hit first, then the zone appears under "b" and burns it
    damaged = [e for e in events if isinstance(e, DamagedEvent)]
    assert [(e.source_id, e.damage) for e in damaged] == [("a", 10), ("a", 10)]
    kinds = [type(e).__name__ for e in events]
    assert kinds.index("ZoneCreatedEvent") < kinds.index("DamagedEvent", 1)


def test_new_zone_replaces_the_old_one() -> None:
    state = creation_state()
    state.zones[BoardPosition(2, 0)] = MUD.new_zone(source_id=None, turns=None)

    events = apply_effects(
        state,
        [
            CreateZoneEffect(
                source_id="a", cell=BoardPosition(2, 0), zone_id="embers", turns=None
            )
        ],
    )

    assert events == [
        ZoneCreatedEvent(
            cell=BoardPosition(2, 0),
            zone_id="embers",
            source_id="a",
            replaced_id="mud",
        )
    ]
    assert state.zones[BoardPosition(2, 0)].definition == EMBERS


SCORCH = SkillDef(
    id="scorch",
    name="Scorch",
    max_distance=5,
    effects=effects_on(CellsInArea(), CreateZoneDef(zone_id="embers", turns=None)),
)
SCORCH_AREA = SkillDef(
    id="scorch_area",
    name="Scorch area",
    max_distance=5,
    area=Area(shape=AreaShape.BALL, radius=1),
    effects=effects_on(CellsInArea(), CreateZoneDef(zone_id="embers", turns=None)),
)


def aim_state(*skills: SkillDef) -> BattleState:
    # "a" on (0, 0) of a 4 x 3 board with an obstacle on (1, 1) and the
    # obstacles around (3, 2): (2, 2) and (3, 1); "b" far away on (3, 0)
    obstacles = {BoardPosition(1, 1), BoardPosition(2, 2), BoardPosition(3, 1)}
    return new_battle_state(
        Board(4, 3, obstacles=frozenset(obstacles)),
        [
            create_test_unit(
                A_CELL,
                unit_id="a",
                speed=110,
                skill_ids=tuple(skill.id for skill in skills),
            ),
            create_test_unit(BoardPosition(3, 0), unit_id="b", team=Team.OPPONENT),
        ],
        list(skills),
        zone_defs=[EMBERS],
    )


def test_skill_creating_zones_can_aim_at_empty_cells_but_not_obstacles() -> None:
    state = aim_state(SCORCH, FIRE_WALL)

    aims = UseSkillCommand.valid_aims(state, "a", "scorch")

    assert BoardPosition(2, 0) in aims
    assert BoardPosition(1, 1) not in aims
    # the cross of fire_wall around (3, 2) holds only obstacles: its center
    # is not part of it
    fire_wall_aims = UseSkillCommand.valid_aims(state, "a", "fire_wall")
    assert BoardPosition(3, 2) not in fire_wall_aims
    execute_command(
        state,
        UseSkillCommand(actor_id="a", skill_id="scorch", aim=BoardPosition(2, 0)),
    )
    assert set(state.zones) == {BoardPosition(2, 0)}


def test_aim_on_an_obstacle_with_free_cells_around_is_valid_for_an_area() -> None:
    state = aim_state(SCORCH_AREA)

    command = UseSkillCommand(
        actor_id="a", skill_id="scorch_area", aim=BoardPosition(1, 1)
    )
    execute_command(state, command)

    assert BoardPosition(1, 1) not in state.zones
    assert {BoardPosition(1, 0), BoardPosition(0, 1), BoardPosition(1, 2)} <= set(
        state.zones
    )


def test_created_zone_lasts_the_turns_of_the_skill() -> None:
    timed = replace(
        SCORCH,
        effects=effects_on(CellsInArea(), CreateZoneDef(zone_id="embers", turns=2)),
    )
    state = aim_state(timed)

    execute_command(
        state,
        UseSkillCommand(actor_id="a", skill_id="scorch", aim=BoardPosition(2, 0)),
    )

    assert state.zones[BoardPosition(2, 0)].remaining_turns == 2


def test_skill_without_cell_effects_still_needs_a_unit() -> None:
    state = aim_state(
        replace(
            FIRE_WALL,
            effects=effects_on(UnitsInArea(side=Relation.ENEMY), DamageDef(power=1)),
        )
    )
    skill_id = FIRE_WALL.id

    with pytest.raises(IllegalCommandError, match="would reach nothing at"):
        execute_command(
            state,
            # the cross around (0, 2) holds no unit
            UseSkillCommand(actor_id="a", skill_id=skill_id, aim=BoardPosition(0, 2)),
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {
                "skills": [
                    replace(
                        SCORCH,
                        effects=effects_on(
                            CellsInArea(), CreateZoneDef(zone_id="lava", turns=None)
                        ),
                    )
                ]
            },
            "creates unknown zone lava",
        ),
        (
            {
                "statuses": [
                    StatusDef(
                        id="trail",
                        name="Trail",
                        periodic=(CreateZoneDef(zone_id="embers", turns=None),),
                    )
                ]
            },
            "Status trail has a cell effect",
        ),
        (
            {
                "zone_defs": [
                    EMBERS,
                    ZoneDef(
                        id="spread",
                        name="Spread",
                        on_enter=(CreateZoneDef(zone_id="embers", turns=None),),
                    ),
                ]
            },
            "Zone spread has a cell effect",
        ),
    ],
)
def test_cell_effects_are_checked_in_the_catalogs(changes: dict, message: str) -> None:
    arguments: dict = {"skills": [], "statuses": [], "zone_defs": [EMBERS]} | changes
    units = [
        create_test_unit(A_CELL, unit_id="a"),
        create_test_unit(B_CELL, unit_id="b", team=Team.OPPONENT),
    ]

    with pytest.raises(ValueError, match=message):
        new_battle_state(Board(3, 3), units, **arguments)
