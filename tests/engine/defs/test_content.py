import pytest
from pydantic import ValidationError

from src.engine.defs.content import (
    AreaDef,
    ElementDef,
    PassiveDef,
    ResourceDef,
    ResourcePatch,
    SkillDef,
    StatusDef,
    UnitDef,
    ZoneDef,
)
from src.engine.defs.scenario import ScenarioDef

HIT = {"sides": ["enemy"], "effect": {"type": "damage", "power": 100}}


def test_the_format_drafts_parse():
    goblin = UnitDef.model_validate(
        {
            "format": 2,
            "id": "goblin",
            "name": "Goblin",
            "stats": {
                "max_hp": 60,
                "attack": 12,
                "defence": 3,
                "speed": 90,
                "movement_range": 4,
            },
            "skills": ["attack"],
            "passives": [],
        }
    )
    assert goblin.stats.movement_range == 4 and goblin.resources == {}
    scenario = ScenarioDef.model_validate(
        {
            "format": 2,
            "id": "tower",
            "name": "Tower",
            "board": {
                "width": 5,
                "height": 3,
                "elevation": [[0, 1, 2, 5, 5], [0, 1, 2, 4, 4], [0, 0, 0, 0, 0]],
            },
            "units": [
                {
                    "id": "goblin_2",
                    "unit": "goblin",
                    "team": "opponent",
                    "position": [3, 1],
                    "stats": {"max_hp": 80},
                    "resources": {"ap": {"max": 6, "start": 2}, "break": {}},
                }
            ],
            "turn_limit": 300,
        }
    )
    assert (
        scenario.units[0].stats.max_hp == 80 and scenario.units[0].stats.attack is None
    )
    assert scenario.board.elevation[0][3] == 5 and scenario.objectives == []


@pytest.mark.parametrize(
    ("model", "data", "fragment"),
    [
        (
            SkillDef,
            {
                "id": "fireball",
                "name": "F",
                "max_distance": 3,
                "area": {"shape": "ball", "radius": 0},
                "effects": [HIT],
            },
            "a ball area needs radius >= 1",
        ),
        (SkillDef, {"id": "aim", "name": "A", "free": True, "effects": [HIT]}, "cost"),
        (
            SkillDef,
            {"id": "meteor", "name": "M", "charge_speed": 0, "effects": [HIT]},
            "charge_speed",
        ),
        (
            ResourceDef,
            {"id": "ap", "name": "AP", "max": 10, "start": 11, "per_turn": 1},
            "start",
        ),
        (StatusDef, {"id": "shield", "name": "S", "charges": 0}, "charges"),
        (ZoneDef, {"id": "mud", "name": "M", "move_cost": 0}, "move_cost"),
        (ElementDef, {"id": "physical", "name": "P"}, "physical"),
        (
            ScenarioDef,
            {"id": "s", "name": "S", "units": [{"id": "bearer", "team": "player"}]},
            "bearer",
        ),
        (
            ScenarioDef,
            {
                "id": "s",
                "name": "S",
                "board": {"width": 2, "height": 3, "elevation": [[0, 0], [0, 0]]},
                "units": [{"id": "a", "team": "player"}],
            },
            "elevation",
        ),
        (
            ScenarioDef,
            {
                "id": "s",
                "name": "S",
                "board": {"width": 2, "height": 2, "obstacles": [[2, 0]]},
                "units": [{"id": "a", "team": "player"}],
            },
            "obstacles",
        ),
    ],
)
def test_rules_of_a_single_element(model, data, fragment):
    with pytest.raises(ValidationError) as error:
        model.model_validate({"format": 2} | data)
    assert fragment in str(error.value)


def test_an_old_format_is_refused():
    with pytest.raises(ValidationError) as error:
        ElementDef.model_validate({"format": 1, "id": "fire", "name": "Fire"})
    assert "format" in str(error.value)


def refused_fields(model, data):
    """Paths of the fields a model refuses, such as `area.radius`."""
    with pytest.raises(ValidationError) as error:
        model.model_validate(data)
    return [".".join(str(part) for part in e["loc"]) for e in error.value.errors()]


def skill(**fields):
    head = {"format": 2, "id": "s", "name": "S", "max_distance": 1, "effects": [HIT]}
    return head | fields


def scenario(**fields):
    head = {"format": 2, "id": "s", "name": "S"}
    return head | {"units": [{"id": "a", "team": "player"}]} | fields


def board(**fields):
    return scenario(board={"width": 3, "height": 2} | fields)


def unit_with(**fields):
    return scenario(units=[{"id": "a", "team": "player"} | fields])


GOAL = {"id": "win", "result": "victory", "text": "Win", "condition": {"all": []}}


@pytest.mark.parametrize(
    "area",
    [
        {"shape": "point"},
        {"shape": "all"},
        {"shape": "ball", "radius": 1},
        {"shape": "cross", "radius": 2, "vertical": 0},
    ],
)
def test_areas_with_the_radius_their_shape_wants(area):
    assert AreaDef.model_validate(area).shape == area["shape"]


@pytest.mark.parametrize(
    "area",
    [
        {"shape": "ball"},
        {"shape": "cross"},
        {"shape": "cross", "radius": 0},
        {"radius": 1},
        {"shape": "all", "radius": 1},
    ],
)
def test_a_wrong_radius_is_reported_on_the_radius(area):
    assert refused_fields(SkillDef, skill(area=area)) == ["area.radius"]


@pytest.mark.parametrize(
    ("model", "data", "field"),
    [
        (SkillDef, skill(free=True), "free"),
        (SkillDef, skill(free=True, costs=[]), "free"),
        (SkillDef, skill(costs=[{"resource": "ap", "amount": 0}]), "costs.0.amount"),
        (SkillDef, skill(max_distance=-1), "max_distance"),
        (SkillDef, skill(vertical_range=-1), "vertical_range"),
        (SkillDef, skill(area={"vertical": -1}), "area.vertical"),
        (SkillDef, skill(effects=[]), "effects"),
        (SkillDef, skill(charge_speed=0), "charge_speed"),
        (
            ResourceDef,
            {"format": 2, "id": "r", "name": "R", "max": -1, "start": 0, "per_turn": 0},
            "max",
        ),
        (
            ResourceDef,
            {"format": 2, "id": "r", "name": "R", "max": 1, "start": -1, "per_turn": 0},
            "start",
        ),
        (
            ResourceDef,
            {"format": 2, "id": "r", "name": "R", "max": 1, "start": 0, "per_turn": -1},
            "per_turn",
        ),
        (ResourcePatch, {"max": -1}, "max"),
        (ResourcePatch, {"start": -1}, "start"),
        (ResourcePatch, {"per_turn": -1}, "per_turn"),
        (ScenarioDef, scenario(units=[]), "units"),
        (ScenarioDef, scenario(turn_limit=0), "turn_limit"),
        (ScenarioDef, scenario(objectives=[GOAL, GOAL]), "objectives"),
        (
            ScenarioDef,
            scenario(objectives=[GOAL | {"result": "interrupted"}]),
            "objectives.0.result",
        ),
        (
            ScenarioDef,
            scenario(reserve=[{"id": "cause", "team": "player"}]),
            "reserve.0.id",
        ),
        (ScenarioDef, unit_with(hp=0), "units.0.hp"),
        (ScenarioDef, board(width=0), "board.width"),
        (ScenarioDef, board(height=0), "board.height"),
        (ScenarioDef, board(obstacles=[[0, 2]]), "board.obstacles"),
        (ScenarioDef, board(obstacles=[[-1, 0]]), "board.obstacles"),
        (ScenarioDef, board(elevation=[[0, 0, 0], [0, 0]]), "board.elevation"),
        (ScenarioDef, board(elevation=[[0, 0, 0], [0, -1, 0]]), "board.elevation.1.1"),
        (
            ScenarioDef,
            board(zones=[{"zone": "fire", "cell": [0, 0], "turns": 0}]),
            "board.zones.0.turns",
        ),
    ],
)
def test_each_rule_is_reported_on_its_field(model, data, field):
    assert refused_fields(model, data) == [field]


def test_a_free_skill_with_a_cost_is_accepted():
    cost = {"resource": "ap", "amount": 1}
    assert SkillDef.model_validate(skill(free=True, costs=[cost])).free


@pytest.mark.parametrize("missing", ["format", "id", "name"])
def test_format_id_and_name_are_always_written(missing):
    data = {"format": 2, "id": "fire", "name": "Fire"}
    del data[missing]
    assert refused_fields(ElementDef, data) == [missing]


@pytest.mark.parametrize(
    ("model", "data"),
    [
        (ElementDef, {"id": "fire"}),
        (ResourceDef, {"id": "ap", "max": 10, "start": 3, "per_turn": 1}),
        (
            StatusDef,
            {"id": "shield", "charges": 3, "group": "stance", "skips_turn": True},
        ),
        (
            PassiveDef,
            {
                "id": "high_ground",
                "modifiers": [{"stat": "attack", "op": "add", "value": 1}],
            },
        ),
        (
            SkillDef,
            {
                "id": "fireball",
                "max_distance": 3,
                "area": {"shape": "ball", "radius": 1},
                "effects": [HIT],
            },
        ),
        (ZoneDef, {"id": "mud", "move_cost": 2}),
        (
            UnitDef,
            {
                "id": "goblin",
                "stats": {"max_hp": 60, "attack": 12, "defence": 3, "speed": 90},
            },
        ),
        (
            ScenarioDef,
            {
                "id": "froggit",
                "board": {
                    "width": 2,
                    "height": 1,
                    "zones": [{"zone": "mud", "cell": [1, 0], "turns": None}],
                },
                "units": [
                    {
                        "id": "frisk",
                        "team": "player",
                        "position": [0, 0],
                        "facing": "right",
                    }
                ],
                "variables": {"phase": 1},
                "objectives": [GOAL],
                "direction": [
                    {
                        "trigger": {"event": "battle_started"},
                        "effects": [
                            {
                                "effect": {
                                    "type": "set_variable",
                                    "variable": "phase",
                                    "value": 2,
                                }
                            }
                        ],
                    }
                ],
            },
        ),
    ],
)
def test_a_content_rebuilds_from_its_dump_without_defaults(model, data):
    content = model.model_validate({"format": 2, "name": "Name"} | data)
    dumped = content.model_dump(mode="json", by_alias=True, exclude_defaults=True)
    assert model.model_validate(dumped) == content


def zone(x, y):
    return {"zone": "fire", "cell": [x, y], "turns": None}


@pytest.mark.parametrize(
    ("zones", "message"),
    [
        ([zone(3, 0)], "cell (3, 0) is outside the 3x2 board"),
        ([zone(0, 2)], "cell (0, 2) is outside the 3x2 board"),
        ([zone(-1, 0)], "cell (-1, 0) is outside the 3x2 board"),
        ([zone(1, 1), zone(0, 0), zone(1, 1)], "cell (1, 1) already has a zone"),
    ],
)
def test_zones_lie_on_the_board_one_for_each_cell(zones, message):
    with pytest.raises(ValidationError) as error:
        ScenarioDef.model_validate(board(zones=zones))
    [found] = error.value.errors()
    assert found["loc"] == ("board", "zones")
    assert found["msg"] == f"Value error, {message}"


def test_zones_on_different_cells_of_the_board_are_accepted():
    scenario_def = ScenarioDef.model_validate(board(zones=[zone(0, 0), zone(2, 1)]))
    assert scenario_def.board is not None
    assert [z.cell for z in scenario_def.board.zones] == [(0, 0), (2, 1)]
