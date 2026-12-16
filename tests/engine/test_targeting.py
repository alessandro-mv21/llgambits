import pytest

from src.engine.defs.base import UnitStatus
from src.engine.state import BattleState
from src.engine.targeting import (
    Targets,
    area_cells,
    candidate_aims,
    in_reach,
    on_the_board,
    reaches_something,
    recipients_of,
    skill_targets,
    valid_aims,
)
from tests.engine.helpers import (
    enemies,
    grid,
    make_catalog,
    make_state,
    scenario,
    skill,
    unit,
)

HIT = {"type": "damage", "power": 100}
HEAL = {"type": "heal", "amount": 5}
TOWER = grid(
    width=5, height=3, elevation=[[0, 1, 2, 5, 5], [0, 1, 2, 4, 4], [0, 0, 0, 0, 0]]
)
FIRE = {"id": "fire", "name": "Fire"}
ZONE = {"type": "create_zone", "zone": "fire", "turns": 2}


def test_the_archer_tower():
    state = make_state(
        make_catalog(
            skills=[
                skill("attack", enemies(HIT), vertical_range=2),
                skill(
                    "fire",
                    enemies(HIT),
                    max_distance=3,
                    area={"shape": "ball", "radius": 1, "vertical": 1},
                ),
            ],
            scenario=scenario(
                unit("ramza", skills=["attack", "fire"]),
                unit("archer", team="opponent", at=(3, 0)),
                board=TOWER,
            ),
        )
    )
    assert valid_aims(state, "ramza", "attack", at=(2, 0)) == []
    assert valid_aims(state, "ramza", "attack", at=(3, 1)) == [(3, 0)]
    assert in_reach(state, "ramza", "attack", (3, 0), at=(3, 1)) and not in_reach(
        state, "ramza", "attack", (3, 0)
    )
    assert area_cells(state, "fire", (2, 1)) == [(2, 1), (2, 0), (1, 1)]


def test_aims_must_reach_someone():
    state = make_state(
        make_catalog(
            skills=[
                skill("attack", enemies(HIT)),
                skill("fire", enemies(HIT), max_distance=3),
            ],
            scenario=scenario(
                unit("ramza", at=(0, 1), skills=["attack", "fire"]),
                unit("goblin", team="opponent", at=(3, 1)),
                board=grid(width=4, height=3),
            ),
        )
    )
    assert valid_aims(state, "ramza", "attack") == []
    assert valid_aims(state, "ramza", "attack", at=(2, 1)) == [(3, 1)]
    assert valid_aims(state, "ramza", "fire") == [(3, 1)]


def test_recipients_follow_the_area_and_the_filters():
    blast = skill(
        "blast",
        enemies(HIT),
        {"sides": ["ally"], "effect": HEAL},
        {
            "to": "user",
            "effect": {"type": "gain_resource", "resource": "ap", "amount": 1},
        },
        enemies(HIT, alive=False),
        max_distance=3,
        area={"shape": "ball", "radius": 1},
    )
    state = make_state(
        make_catalog(
            skills=[blast],
            resources=[
                {
                    "id": "ap",
                    "name": "AP",
                    "max": 3,
                    "start": 0,
                    "per_turn": 1,
                    "all_units": True,
                }
            ],
            scenario=scenario(
                unit("mage", at=(0, 2), skills=["blast"]),
                unit("rafa", at=(2, 1)),
                unit("g1", team="opponent", at=(3, 2)),
                unit("g2", team="opponent", at=(2, 3)),
                unit("g3", team="opponent", at=(2, 2)),
            ),
        )
    )
    state.units["g3"].unit_state, state.units["g3"].hp = UnitStatus.KO, 0
    targets = skill_targets(state, "mage", "blast", (2, 2))
    assert targets == [
        Targets(units=("g1", "g2")),
        Targets(units=("rafa",)),
        Targets(units=("mage",)),
        Targets(units=("g3", "g1", "g2")),
    ]
    assert recipients_of(targets) == ["g1", "g2", "rafa", "mage", "g3"]


def test_without_a_grid_aims_are_units():
    rally = skill(
        "rally", {"sides": ["self", "ally"], "effect": HEAL}, area={"shape": "all"}
    )
    state = make_state(
        make_catalog(
            skills=[skill("attack", enemies(HIT)), rally],
            scenario=scenario(
                unit("frisk", at=None, skills=["attack", "rally"]),
                unit("froggit", team="opponent", at=None),
                unit("whimsun", team="opponent", at=None),
                gridless=True,
            ),
        )
    )
    assert valid_aims(state, "frisk", "attack") == ["froggit", "whimsun"]
    assert valid_aims(state, "frisk", "rally") == [None]
    state.units["froggit"].unit_state = UnitStatus.EXITED
    assert valid_aims(state, "frisk", "attack") == ["whimsun"]


def battle(*skills, units=(), board=None, **content) -> BattleState:
    """A battle where `ramza`, in the middle of a 5 by 5 board, has all the skills."""
    ramza = unit("ramza", at=(2, 2), skills=[entry["id"] for entry in skills])
    return make_state(
        make_catalog(
            skills=list(skills),
            scenario=scenario(ramza, *units, board=board),
            **content,
        )
    )


def gridless(*skills, units=()) -> BattleState:
    """A battle without a grid where `frisk` has all the skills."""
    frisk = unit("frisk", at=None, skills=[entry["id"] for entry in skills])
    return make_state(
        make_catalog(
            skills=list(skills), scenario=scenario(frisk, *units, gridless=True)
        )
    )


def foe(id, at=None, **fields):
    return unit(id, team="opponent", at=at, **fields)


def friend(id, at=None, **fields):
    return unit(id, at=at, **fields)


def sides(*names, **fields):
    """A heal entry on the units on `names` (self, ally, enemy) relative to the user."""
    return {"sides": list(names), "effect": HEAL} | fields


# --- in_reach and candidate_aims ----------------------------------------------------


def test_reach_stops_at_the_maximum_distance():
    state = battle(skill("bow", enemies(HIT), max_distance=2))
    assert in_reach(state, "ramza", "bow", (2, 0))
    assert in_reach(state, "ramza", "bow", (3, 3))
    assert not in_reach(state, "ramza", "bow", (4, 3))
    assert not in_reach(state, "ramza", "bow", (0, 0))


def test_a_skill_can_be_aimed_at_its_users_cell_and_at_obstacles():
    state = battle(skill("bow", enemies(HIT)), board=grid(obstacles=[[2, 1]]))
    assert in_reach(state, "ramza", "bow", (2, 2))
    assert in_reach(state, "ramza", "bow", (2, 1))


def test_a_cell_outside_the_board_is_out_of_reach():
    state = battle(skill("bow", enemies(HIT), max_distance=9))
    assert not in_reach(state, "ramza", "bow", (5, 2))
    assert not in_reach(state, "ramza", "bow", (-1, 2))
    assert not in_reach(state, "ramza", "bow", (2, 5))
    assert not in_reach(state, "ramza", "bow", (2, -1))


@pytest.mark.parametrize(
    ("user", "aim", "reached"),
    [
        ((2, 1), (3, 1), True),  # climb of 2: heights 2 to 4
        ((2, 0), (3, 0), False),  # climb of 3: heights 2 to 5
        ((3, 1), (2, 1), True),  # drop of 2: heights 4 to 2
        ((3, 1), (1, 1), False),  # drop of 3: heights 4 to 1
        ((3, 1), (3, 0), True),  # climb of 1
    ],
)
def test_vertical_range_limits_climbs_and_drops_alike(user, aim, reached):
    state = battle(
        skill("spear", enemies(HIT), max_distance=4, vertical_range=2), board=TOWER
    )
    state.units["ramza"].position = user
    assert in_reach(state, "ramza", "spear", aim) is reached


def test_a_vertical_range_of_zero_keeps_the_aim_at_the_height_of_the_user():
    state = battle(
        skill("spear", enemies(HIT), max_distance=4, vertical_range=0), board=TOWER
    )
    state.units["ramza"].position = (2, 1)
    assert in_reach(state, "ramza", "spear", (2, 0))
    assert not in_reach(state, "ramza", "spear", (1, 1))


def test_without_vertical_range_height_does_not_matter():
    state = battle(skill("spear", enemies(HIT), max_distance=4), board=TOWER)
    state.units["ramza"].position = (0, 0)
    assert in_reach(state, "ramza", "spear", (3, 0))  # 5 higher


def test_at_replaces_the_cell_of_the_user_for_distance_and_height():
    state = battle(skill("spear", enemies(HIT), vertical_range=1), board=TOWER)
    state.units["ramza"].position = (0, 2)
    assert not in_reach(state, "ramza", "spear", (3, 1))  # 4 steps away
    assert not in_reach(state, "ramza", "spear", (3, 1), at=(3, 2))  # 1 step, 4 lower
    assert in_reach(state, "ramza", "spear", (3, 1), at=(4, 1))  # 1 step, same height
    assert not in_reach(state, "ramza", "spear", (0, 2), at=(4, 1))  # its real cell


def test_a_unit_without_a_cell_has_no_reach_on_a_grid():
    state = battle(skill("bow", enemies(HIT)))
    state.units["ramza"].position = None
    with pytest.raises(ValueError, match="ramza has no cell"):
        in_reach(state, "ramza", "bow", (2, 2))
    assert in_reach(state, "ramza", "bow", (2, 2), at=(2, 2))


def test_a_skill_with_the_all_area_is_aimed_at_the_cell_of_its_user():
    state = battle(skill("roar", enemies(HIT), max_distance=3, area={"shape": "all"}))
    assert in_reach(state, "ramza", "roar", (2, 2))
    assert not in_reach(state, "ramza", "roar", (2, 1))
    assert in_reach(state, "ramza", "roar", (3, 3), at=(3, 3))
    assert not in_reach(state, "ramza", "roar", (2, 2), at=(3, 3))
    assert candidate_aims(state, "ramza", "roar") == [(2, 2)]
    assert candidate_aims(state, "ramza", "roar", at=(0, 4)) == [(0, 4)]


def test_an_aim_of_the_wrong_kind_is_out_of_reach():
    state = battle(skill("bow", enemies(HIT)), units=[foe("goblin", (2, 1))])
    assert not in_reach(state, "ramza", "bow", "goblin")
    assert not in_reach(state, "ramza", "bow", None)
    bare = gridless(
        skill("attack", enemies(HIT)),
        skill("rally", sides("ally"), area={"shape": "all"}),
        units=[foe("froggit")],
    )
    assert not in_reach(bare, "frisk", "attack", (0, 0))
    assert not in_reach(bare, "frisk", "attack", None)
    assert not in_reach(bare, "frisk", "attack", "nobody")
    assert not in_reach(bare, "frisk", "rally", "froggit")
    assert in_reach(bare, "frisk", "rally", None)


def test_without_a_grid_any_unit_on_the_field_or_knocked_out_can_be_aimed_at():
    # Neither distance nor height count, even at 0.
    bare = gridless(
        skill("attack", enemies(HIT), max_distance=0, vertical_range=0),
        units=[foe("froggit"), foe("whimsun"), foe("moldsmal"), foe("loox")],
    )
    assert in_reach(bare, "frisk", "attack", "froggit")
    assert in_reach(bare, "frisk", "attack", "frisk")
    bare.units["whimsun"].unit_state = UnitStatus.KO
    bare.units["moldsmal"].unit_state = UnitStatus.EXITED
    bare.units["loox"].hp = 0
    assert in_reach(bare, "frisk", "attack", "whimsun")
    assert not in_reach(bare, "frisk", "attack", "moldsmal")
    assert in_reach(bare, "frisk", "attack", "loox")
    assert candidate_aims(bare, "frisk", "attack") == [
        "frisk",
        "froggit",
        "whimsun",
        "loox",
    ]
    bare.units["froggit"].unit_state = UnitStatus.RESERVE
    assert not in_reach(bare, "frisk", "attack", "froggit")
    assert on_the_board(bare.units["whimsun"]) and not on_the_board(
        bare.units["froggit"]
    )


def test_candidate_aims_go_from_the_nearest_cell_then_y_then_x():
    # The obstacle on (2, 1) and the cell of the user are candidates too.
    state = battle(
        skill("bow", enemies(HIT), max_distance=2), board=grid(obstacles=[[2, 1]])
    )
    assert candidate_aims(state, "ramza", "bow") == [
        (2, 2),
        (2, 1), (1, 2), (3, 2), (2, 3),
        (2, 0), (1, 1), (3, 1), (0, 2), (4, 2), (1, 3), (3, 3), (2, 4),
    ]  # fmt: skip


def test_candidate_aims_are_ordered_from_the_cell_the_user_is_taken_to_stand_on():
    state = battle(skill("bow", enemies(HIT)))
    assert candidate_aims(state, "ramza", "bow", at=(4, 4)) == [(4, 4), (4, 3), (3, 4)]


def test_candidate_aims_keep_only_those_within_vertical_range():
    state = battle(skill("spear", enemies(HIT), vertical_range=1), board=TOWER)
    state.units["ramza"].position = (2, 1)  # height 2; (3, 1) is 4 and (2, 2) is 0
    assert candidate_aims(state, "ramza", "spear") == [(2, 1), (2, 0), (1, 1)]


# --- area_cells ---------------------------------------------------------------------


@pytest.fixture
def areas() -> BattleState:
    """A flat 5 by 5 board with an obstacle on (2, 3) and a skill of each shape."""
    return battle(
        skill("point", enemies(HIT)),
        skill("ball", enemies(HIT), area={"shape": "ball", "radius": 2}),
        skill("cross", enemies(HIT), area={"shape": "cross", "radius": 2}),
        skill("all", enemies(HIT), area={"shape": "all"}),
        board=grid(obstacles=[[2, 3]]),
    )


def test_a_point_area_is_the_aimed_cell(areas):
    assert area_cells(areas, "point", (2, 3)) == [(2, 3)]


def test_a_ball_area_reaches_its_radius_and_stops_at_the_board(areas):
    assert area_cells(areas, "ball", (0, 0)) == [
        (0, 0),
        (1, 0),
        (0, 1),
        (2, 0),
        (1, 1),
        (0, 2),
    ]
    assert area_cells(areas, "ball", (2, 2)) == [
        (2, 2),
        (2, 1), (1, 2), (3, 2), (2, 3),
        (2, 0), (1, 1), (3, 1), (0, 2), (4, 2), (1, 3), (3, 3), (2, 4),
    ]  # fmt: skip


def test_a_cross_area_is_straight_and_leaves_out_its_center(areas):
    assert area_cells(areas, "cross", (2, 2)) == [
        (2, 1),
        (1, 2),
        (3, 2),
        (2, 3),
        (2, 0),
        (0, 2),
        (4, 2),
        (2, 4),
    ]
    assert area_cells(areas, "cross", (0, 0)) == [(1, 0), (0, 1), (2, 0), (0, 2)]


def test_an_all_area_is_the_whole_board_from_the_nearest_to_the_aim(areas):
    cells = area_cells(areas, "all", (1, 1))
    assert cells[:9] == [
        (1, 1),
        (1, 0),
        (0, 1),
        (2, 1),
        (1, 2),
        (0, 0),
        (2, 0),
        (3, 1),
        (0, 2),
    ]
    assert len(cells) == 25
    assert cells[-1] == (4, 4)


def test_vertical_drops_the_cells_that_differ_in_height_from_the_aim_by_more_than_the_limit():
    # Heights: y=0 is 0 1 2 5 5, y=1 is 0 1 2 4 4, y=2 is 0 everywhere.
    state = battle(
        skill("fire", enemies(HIT), area={"shape": "ball", "radius": 2, "vertical": 1}),
        skill("flat", enemies(HIT), area={"shape": "ball", "radius": 2, "vertical": 0}),
        skill(
            "line", enemies(HIT), area={"shape": "cross", "radius": 2, "vertical": 1}
        ),
        skill("wide", enemies(HIT), area={"shape": "all", "vertical": 1}),
        skill("any", enemies(HIT), area={"shape": "ball", "radius": 1}),
        board=TOWER,
    )
    # From (2, 2), height 0: (2, 1) and (2, 0) are 2 higher and drop out, (1, 1) is 1 higher and stays.
    assert area_cells(state, "fire", (2, 2)) == [
        (2, 2),
        (1, 2),
        (3, 2),
        (1, 1),
        (0, 2),
        (4, 2),
    ]
    # From (3, 1), height 4: (2, 1) is 2 lower and drops out, (3, 0) is 1 higher and stays.
    assert area_cells(state, "fire", (3, 1)) == [(3, 1), (3, 0), (4, 1), (4, 0)]
    # From (1, 1), height 1: heights 0 and 2 stay, 4 does not.
    assert area_cells(state, "fire", (1, 1)) == [
        (1, 1), (1, 0), (0, 1), (2, 1), (1, 2), (0, 0), (2, 0), (0, 2), (2, 2),
    ]  # fmt: skip
    # A limit of 0 keeps only the cells at the height of the aim.
    assert area_cells(state, "flat", (2, 1)) == [(2, 1), (2, 0)]
    assert area_cells(state, "line", (2, 2)) == [(1, 2), (3, 2), (0, 2), (4, 2)]
    assert area_cells(state, "wide", (3, 1)) == [(3, 1), (3, 0), (4, 1), (4, 0)]
    assert area_cells(state, "any", (3, 0)) == [(3, 0), (2, 0), (4, 0), (3, 1)]


def test_a_battle_without_a_grid_has_no_cells():
    bare = gridless(skill("attack", enemies(HIT)))
    with pytest.raises(ValueError, match="without a grid"):
        area_cells(bare, "attack", (0, 0))
    with pytest.raises(ValueError, match="without a grid"):
        skill_targets(bare, "frisk", "attack", (0, 0))


# --- skill_targets ------------------------------------------------------------------


def test_sides_are_what_the_recipients_are_to_the_user():
    pulse = skill(
        "pulse",
        sides("self"),
        sides("ally"),
        sides("enemy"),
        sides("ally", "enemy"),
        sides("self", "ally", "enemy"),
        max_distance=0,
        area={"shape": "ball", "radius": 1},
    )
    state = battle(
        pulse,
        units=[
            foe("g1", (3, 2), skills=["pulse"]),
            friend("rafa", (2, 1)),
            friend("bo", (2, 3)),
            foe("g2", (1, 2)),
        ],
    )
    assert skill_targets(state, "ramza", "pulse", (2, 2)) == [
        Targets(units=("ramza",)),
        Targets(units=("rafa", "bo")),
        Targets(units=("g2", "g1")),
        Targets(units=("rafa", "g2", "g1", "bo")),
        Targets(units=("ramza", "rafa", "g2", "g1", "bo")),
    ]
    # Around g1 the others are seen from the other side: ramza is its enemy and rafa is out of the area.
    assert skill_targets(state, "g1", "pulse", (3, 2)) == [
        Targets(units=("g1",)),
        Targets(),
        Targets(units=("ramza",)),
        Targets(units=("ramza",)),
        Targets(units=("g1", "ramza")),
    ]


def test_units_that_are_not_alive_are_recipients_only_if_the_entry_says_so():
    state = battle(
        skill(
            "sweep",
            enemies(HIT),
            enemies(HIT, alive=False),
            area={"shape": "ball", "radius": 1},
        ),
        units=[
            foe("g1", (3, 2)),
            foe("g2", (1, 2)),
            foe("g3", (2, 1)),
            foe("g4", (2, 3)),
        ],
    )
    state.units["g1"].unit_state, state.units["g1"].hp = UnitStatus.KO, 0
    state.units["g2"].unit_state = UnitStatus.EXITED  # it still has its cell here
    state.units["g4"].unit_state = UnitStatus.RESERVE
    assert skill_targets(state, "ramza", "sweep", (2, 2)) == [
        Targets(units=("g3",)),
        Targets(units=("g3", "g1")),
    ]


def test_a_unit_on_the_field_with_no_hit_points_left_is_a_recipient_only_if_the_entry_says_so():
    # A lethal hit leaves its target on the field at 0 HP while reactions run, before it is KO.
    state = battle(
        skill(
            "sweep",
            enemies(HIT),
            enemies(HIT, alive=False),
            area={"shape": "ball", "radius": 1},
        ),
        units=[foe("dying", (2, 1))],
    )
    state.units["dying"].hp = 0
    assert state.units["dying"].unit_state is UnitStatus.ON_FIELD
    assert skill_targets(state, "ramza", "sweep", (2, 2)) == [
        Targets(),
        Targets(units=("dying",)),
    ]


def test_an_entry_on_cells_has_no_unit_recipients_even_with_sides():
    state = battle(
        skill(
            "scorch",
            {"to": "cells", "sides": ["enemy"], "effect": ZONE},
            area={"shape": "ball", "radius": 1},
        ),
        units=[foe("goblin", (2, 1))],
        zones=[FIRE],
    )
    assert skill_targets(state, "ramza", "scorch", (2, 2)) == [
        Targets(cells=((2, 2), (2, 1), (1, 2), (3, 2), (2, 3)))
    ]


def test_entries_on_cells_take_the_cells_of_the_area_that_are_not_obstacles():
    state = battle(
        skill(
            "scorch",
            {"to": "cells", "effect": ZONE},
            max_distance=3,
            area={"shape": "ball", "radius": 1},
        ),
        board=grid(obstacles=[[3, 2]]),
        zones=[FIRE],
    )
    assert skill_targets(state, "ramza", "scorch", (2, 2)) == [
        Targets(cells=((2, 2), (2, 1), (1, 2), (2, 3)))
    ]


def test_the_vertical_limit_of_the_area_applies_to_the_recipients():
    state = battle(
        skill(
            "fire",
            enemies(HIT),
            {"to": "cells", "effect": ZONE},
            max_distance=3,
            area={"shape": "ball", "radius": 1, "vertical": 1},
        ),
        units=[foe("high", (3, 1)), foe("low", (1, 1)), foe("flat", (2, 0))],
        board=TOWER,
        zones=[FIRE],
    )
    # From (2, 1), height 2: (3, 1) is 4 and (2, 2) is 0, so they are out; (1, 1) is 1.
    assert skill_targets(state, "ramza", "fire", (2, 1)) == [
        Targets(units=("flat", "low")),
        Targets(cells=((2, 1), (2, 0), (1, 1))),
    ]


def test_an_entry_on_the_user_names_the_user_whatever_the_area():
    state = battle(
        skill("focus", {"to": "user", "effect": HEAL}, enemies(HIT), max_distance=3),
        units=[foe("goblin", (2, 0))],
    )
    assert skill_targets(state, "ramza", "focus", (2, 0)) == [
        Targets(units=("ramza",)),
        Targets(units=("goblin",)),
    ]
    assert skill_targets(state, "ramza", "focus", (0, 0)) == [
        Targets(units=("ramza",)),
        Targets(),
    ]


def test_at_moves_the_user_in_the_area_too():
    state = battle(
        skill(
            "nova",
            sides("self"),
            sides("ally"),
            max_distance=4,
            area={"shape": "ball", "radius": 1},
        ),
        units=[friend("rafa", (3, 4))],
    )
    # With at=(4, 3) the user stands in the area aimed at (4, 4) (and rafa too)...
    assert skill_targets(state, "ramza", "nova", (4, 4), at=(4, 3)) == [
        Targets(units=("ramza",)),
        Targets(units=("rafa",)),
    ]
    assert skill_targets(state, "ramza", "nova", (4, 4)) == [
        Targets(),
        Targets(units=("rafa",)),
    ]
    # ... and no longer stands on its real cell, which the area includes.
    assert skill_targets(state, "ramza", "nova", (2, 2), at=(4, 3)) == [
        Targets(),
        Targets(),
    ]
    assert skill_targets(state, "ramza", "nova", (2, 2)) == [
        Targets(units=("ramza",)),
        Targets(),
    ]


def test_a_cross_leaves_out_the_diagonals_and_its_center():
    state = battle(
        skill(
            "slash",
            sides("self", "enemy"),
            max_distance=0,
            area={"shape": "cross", "radius": 2},
        ),
        units=[foe("a", (2, 0)), foe("b", (1, 2)), foe("c", (3, 3)), foe("d", (4, 2))],
    )
    assert skill_targets(state, "ramza", "slash", (2, 2)) == [
        Targets(units=("b", "a", "d"))
    ]


def test_with_the_all_area_the_recipients_go_from_the_nearest_to_the_user():
    state = battle(
        skill("roar", enemies(HIT), area={"shape": "all"}),
        units=[
            foe("g4", (0, 0)),
            foe("g2", (4, 2)),
            foe("g1", (2, 0)),
            foe("g3", (2, 3)),
        ],
    )
    assert skill_targets(state, "ramza", "roar", (2, 2)) == [
        Targets(units=("g3", "g1", "g2", "g4"))
    ]


def test_without_a_grid_a_point_area_is_the_aimed_unit_if_it_passes_the_filters():
    bare = gridless(
        skill("attack", enemies(HIT), enemies(HIT, alive=False)),
        units=[foe("froggit"), foe("whimsun")],
    )
    assert skill_targets(bare, "frisk", "attack", "whimsun") == [
        Targets(units=("whimsun",)),
        Targets(units=("whimsun",)),
    ]
    assert skill_targets(bare, "frisk", "attack", "frisk") == [Targets(), Targets()]
    bare.units["whimsun"].unit_state = UnitStatus.KO
    assert skill_targets(bare, "frisk", "attack", "whimsun") == [
        Targets(),
        Targets(units=("whimsun",)),
    ]
    assert skill_targets(bare, "frisk", "attack", None) == [Targets(), Targets()]


def test_without_a_grid_the_all_area_is_every_unit_that_passes_the_filters_in_scenario_order():
    bare = gridless(
        skill("rally", sides("self", "ally")),
        skill(
            "scare",
            enemies(HIT),
            enemies(HIT, alive=False),
            {"to": "user", "effect": HEAL},
            area={"shape": "all"},
        ),
        units=[foe("whimsun"), friend("toriel"), foe("froggit"), foe("loox")],
    )
    bare.units["whimsun"].unit_state = UnitStatus.KO
    bare.units["loox"].unit_state = UnitStatus.EXITED
    assert skill_targets(bare, "frisk", "scare", None) == [
        Targets(units=("froggit",)),
        Targets(units=("whimsun", "froggit")),
        Targets(units=("frisk",)),
    ]
    assert skill_targets(bare, "frisk", "rally", "toriel") == [
        Targets(units=("toriel",))
    ]


# --- reaches_something and recipients_of --------------------------------------------


def test_an_aim_reaches_something_if_an_entry_on_units_or_cells_has_recipients():
    state = battle(
        skill("hit", enemies(HIT)),
        skill("mend", {"to": "user", "effect": HEAL}),
        skill("mix", {"to": "user", "effect": HEAL}, enemies(HIT)),
        skill("burn", {"to": "cells", "effect": ZONE}, {"to": "user", "effect": HEAL}),
        skill("wide", enemies(HIT), {"to": "cells", "effect": ZONE}),
        zones=[FIRE],
    )
    skills = state.catalog.skills
    someone, you = Targets(units=("goblin",)), Targets(units=("ramza",))
    assert reaches_something(skills["hit"], [someone])
    assert not reaches_something(skills["hit"], [Targets()])
    assert reaches_something(skills["mend"], [you])
    assert reaches_something(skills["mix"], [you, someone])
    assert not reaches_something(skills["mix"], [you, Targets()])
    assert reaches_something(skills["burn"], [Targets(cells=((0, 0),)), you])
    assert not reaches_something(skills["burn"], [Targets(), you])
    assert reaches_something(skills["wide"], [someone, Targets()])
    assert reaches_something(skills["wide"], [Targets(), Targets(cells=((0, 0),))])
    assert not reaches_something(skills["wide"], [Targets(), Targets()])


def test_recipients_are_listed_once_in_order_of_first_appearance():
    targets = [
        Targets(units=("b", "a")),
        Targets(cells=((0, 0),)),
        Targets(units=("c", "a", "b")),
    ]
    assert recipients_of(targets) == ["b", "a", "c"]
    assert recipients_of([]) == []


def test_targets_are_frozen():
    assert hash(Targets(units=("a",), cells=((1, 2),))) == hash(
        Targets(units=("a",), cells=((1, 2),))
    )


# --- valid_aims ---------------------------------------------------------------------


def test_valid_aims_are_those_with_recipients_from_the_nearest():
    state = battle(
        skill("bolt", enemies(HIT), max_distance=2),
        units=[
            foe("far", (0, 0)),
            foe("e", (2, 4)),
            foe("d", (4, 2)),
            foe("b", (3, 2)),
            foe("a", (2, 1)),
            friend("rafa", (1, 2)),
        ],
    )
    assert valid_aims(state, "ramza", "bolt") == [(2, 1), (3, 2), (4, 2), (2, 4)]


def test_valid_aims_count_the_user_in_at_for_the_area():
    state = battle(skill("sear", sides("self"), area={"shape": "ball", "radius": 1}))
    # Taken to stand on (0, 0), the user is in the area of every aim next to it, not of the others.
    assert valid_aims(state, "ramza", "sear", at=(0, 0)) == [(0, 0), (1, 0), (0, 1)]
    assert valid_aims(state, "ramza", "sear") == [
        (2, 2),
        (2, 1),
        (1, 2),
        (3, 2),
        (2, 3),
    ]


def test_an_aim_is_valid_if_the_area_around_it_reaches_someone():
    state = battle(
        skill("fire", enemies(HIT), area={"shape": "ball", "radius": 1}),
        units=[foe("goblin", (2, 0))],
    )
    assert valid_aims(state, "ramza", "fire") == [(2, 1)]


def test_every_aim_in_reach_is_valid_for_a_skill_that_only_acts_on_its_user():
    state = battle(
        skill("mend", {"to": "user", "effect": HEAL}), board=grid(obstacles=[[2, 1]])
    )
    assert valid_aims(state, "ramza", "mend") == [
        (2, 2),
        (2, 1),
        (1, 2),
        (3, 2),
        (2, 3),
    ]


def test_an_aim_on_an_obstacle_has_no_cell_to_act_on():
    state = battle(
        skill("scorch", {"to": "cells", "effect": ZONE}),
        board=grid(obstacles=[[2, 1]]),
        zones=[FIRE],
    )
    assert valid_aims(state, "ramza", "scorch") == [(2, 2), (1, 2), (3, 2), (2, 3)]


def test_a_ko_unit_is_an_aim_only_for_a_skill_that_reaches_the_dead():
    state = battle(
        skill("hit", enemies(HIT)),
        skill("rob", enemies(HIT, alive=False)),
        units=[foe("goblin", (2, 1))],
    )
    state.units["goblin"].unit_state, state.units["goblin"].hp = UnitStatus.KO, 0
    assert valid_aims(state, "ramza", "hit") == []
    assert valid_aims(state, "ramza", "rob") == [(2, 1)]
