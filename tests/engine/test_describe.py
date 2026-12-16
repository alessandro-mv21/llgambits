import json
from pathlib import Path

import pytest

from src.engine.catalog import KINDS
from src.engine.content.loading import load_catalog
from src.engine.content.schema import SCHEMA_KINDS, all_schemas, schema_for
from src.engine.controller import play_out
from src.engine.defs.base import Direction, Facing, Result
from src.engine.describe import TEMPLATES, describe
from src.engine.events import LOG_ONLY, Event, EventKind, HitSnapshot
from src.engine.replay import Recorder
from tests.engine.test_gridless import froggit
from tests.engine.test_simulate import BOLT, GADGET_COMMAND, rich

NAMES = {"ramza": "Ramza", "boss": "Boss", "ultima": "Ultima"}
CONTENT = Path(__file__).parent / "fixtures" / "content"


def hit(critical=False):
    """The hit of the events about a hit: Boss hits Ultima with meteor."""
    return HitSnapshot(
        id=7,
        source="boss",
        target="ultima",
        skill="meteor",
        tags=(),
        direction=Direction.BACK,
        critical=critical,
        element="fire",
    )


def test_every_event_kind_has_a_line():
    assert set(TEMPLATES) == set(EventKind)


LINES = [
    # Battle and turns.
    (Event(EventKind.BATTLE_STARTED), "Battle started"),
    (
        Event(
            EventKind.TURN_STARTED,
            subject="ramza",
            data={"battle_turns": 5, "unit_turns": 2, "extra": False},
        ),
        "Ramza starts turn 2 (battle turn 5)",
    ),
    (
        Event(
            EventKind.TURN_STARTED,
            subject="boss",
            data={"battle_turns": 9, "unit_turns": 4, "extra": True},
        ),
        "Boss starts extra turn 4 (battle turn 9)",
    ),
    (
        Event(EventKind.TURN_SKIPPED, subject="boss", data={"status": "stun"}),
        "Boss skips the turn (stun)",
    ),
    (
        Event(EventKind.TURN_CLOSING, subject="ramza", data={"cell": (3, 4)}),
        "Ramza is about to end the turn at (3, 4)",
    ),
    (
        Event(EventKind.TURN_CLOSING, subject="ramza", data={"cell": None}),
        "Ramza is about to end the turn",
    ),
    (Event(EventKind.TURN_ENDED, subject="ultima"), "Ultima ends the turn"),
    (
        Event(
            EventKind.BATTLE_ENDED,
            data={"result": "victory", "reason": "objective", "objectives": ["win"]},
        ),
        "Battle over: victory (objective: win)",
    ),
    (
        Event(
            EventKind.BATTLE_ENDED,
            data={
                "result": Result.DRAW,
                "reason": "objective",
                "objectives": ["spare", "win"],
            },
        ),
        "Battle over: draw (objective: spare, win)",
    ),
    (
        Event(
            EventKind.BATTLE_ENDED,
            data={"result": Result.DEFEAT, "reason": "turn_limit", "objectives": []},
        ),
        "Battle over: defeat (turn_limit)",
    ),
    # Skills and charges.
    (
        Event(
            EventKind.SKILL_USED,
            cause="ramza",
            data={
                "skill": "fireball",
                "aim": (2, 3),
                "target": None,
                "recipients": ["boss"],
                "from_reaction": False,
                "from_charge": False,
            },
        ),
        "Ramza uses fireball at (2, 3)",
    ),
    (
        Event(
            EventKind.SKILL_USED,
            cause="boss",
            data={
                "skill": "slap",
                "aim": None,
                "target": "ultima",
                "recipients": ["ultima"],
                "from_reaction": True,
                "from_charge": False,
            },
        ),
        "Boss uses slap on Ultima (reaction)",
    ),
    (
        Event(
            EventKind.SKILL_USED,
            cause="ultima",
            data={
                "skill": "storm",
                "aim": None,
                "target": None,
                "recipients": [],
                "from_reaction": False,
                "from_charge": True,
            },
        ),
        "Ultima uses storm (charged)",
    ),
    (
        Event(
            EventKind.SKILL_USED,
            cause="ultima",
            data={
                "skill": "echo",
                "aim": (0, 1),
                "target": None,
                "recipients": [],
                "from_reaction": True,
                "from_charge": True,
            },
        ),
        "Ultima uses echo at (0, 1) (reaction, charged)",
    ),
    (
        Event(
            EventKind.CHARGE_STARTED,
            cause="ramza",
            data={
                "charge": 4,
                "skill": "bolt",
                "aim": (1, 0),
                "target": None,
                "wait": 250,
            },
        ),
        "Ramza starts charging bolt at (1, 0)",
    ),
    (
        Event(
            EventKind.CHARGE_STARTED,
            cause="boss",
            data={
                "charge": 5,
                "skill": "doom",
                "aim": None,
                "target": "ramza",
                "wait": 0,
            },
        ),
        "Boss starts charging doom on Ramza",
    ),
    (
        Event(
            EventKind.CHARGE_STARTED,
            cause="boss",
            data={"charge": 6, "skill": "wail", "aim": None, "target": None, "wait": 0},
        ),
        "Boss starts charging wail",
    ),
    (
        Event(
            EventKind.CHARGE_CANCELED,
            cause="ramza",
            data={"charge": 4, "skill": "bolt", "reason": "ko"},
        ),
        "Ramza's charge of bolt is canceled (ko)",
    ),
    # Facing and movement.
    (
        Event(
            EventKind.UNIT_TURNED,
            subject="ramza",
            data={"before": None, "after": Facing.LEFT, "reason": "entered"},
        ),
        "Ramza turns left",
    ),
    (
        Event(
            EventKind.UNIT_TURNED,
            subject="boss",
            data={"before": "up", "after": "down", "reason": "step"},
        ),
        "Boss turns down",
    ),
    (
        Event(EventKind.STEP, subject="ramza", data={"from": (3, 4), "to": (3, 3)}),
        "Ramza steps from (3, 4) to (3, 3)",
    ),
    # Hits.
    (
        Event(EventKind.HIT_EVADED, cause="boss", subject="ultima", hit=hit()),
        "Ultima evades meteor from Boss",
    ),
    (
        Event(EventKind.HIT_INCOMING, cause="boss", subject="ultima", hit=hit()),
        "Boss's meteor is about to hit Ultima",
    ),
    (
        Event(EventKind.HIT_ABSORBED, cause="boss", subject="ultima", hit=hit()),
        "Ultima absorbs meteor from Boss",
    ),
    (
        Event(
            EventKind.HIT_CONCLUDED,
            cause="boss",
            subject="ultima",
            data={"outcome": "missed"},
            hit=hit(),
        ),
        "Boss's meteor on Ultima: missed",
    ),
    # Hit points.
    (
        Event(
            EventKind.DAMAGE,
            cause="boss",
            subject="ultima",
            data={
                "amount": 17,
                "hp": 23,
                "element": "physical",
                "steps": [],
                "immune": False,
            },
        ),
        "Ultima takes 17 physical damage from Boss (23 HP left)",
    ),
    (
        Event(
            EventKind.DAMAGE,
            cause="boss",
            subject="ultima",
            data={
                "amount": 31,
                "hp": 9,
                "element": "fire",
                "steps": [["base", 31]],
                "immune": False,
            },
            hit=hit(critical=True),
        ),
        "Ultima takes 31 fire damage from Boss (9 HP left, critical hit)",
    ),
    (
        Event(
            EventKind.DAMAGE,
            cause="boss",
            subject="ultima",
            data={
                "amount": 8,
                "hp": 12,
                "element": "fire",
                "steps": [],
                "immune": False,
            },
            hit=hit(),
        ),
        "Ultima takes 8 fire damage from Boss (12 HP left)",
    ),
    (
        Event(
            EventKind.DAMAGE,
            subject="ramza",
            data={
                "amount": 5,
                "hp": 44,
                "element": "poison",
                "steps": [],
                "immune": False,
            },
        ),
        "Ramza takes 5 poison damage (44 HP left)",
    ),
    (
        Event(
            EventKind.DAMAGE,
            cause="boss",
            subject="ultima",
            data={
                "amount": 0,
                "hp": 12,
                "element": "holy",
                "steps": [],
                "immune": True,
            },
        ),
        "Ultima is immune to holy damage from Boss (12 HP left)",
    ),
    (
        Event(
            EventKind.DAMAGE,
            subject="ultima",
            data={"amount": 0, "hp": 13, "element": "ice", "steps": [], "immune": True},
        ),
        "Ultima is immune to ice damage (13 HP left)",
    ),
    (
        Event(
            EventKind.HEAL,
            cause="ramza",
            subject="ultima",
            data={"amount": 12, "hp": 40},
        ),
        "Ultima heals 12 HP from Ramza (now 40 HP)",
    ),
    (
        Event(EventKind.HEAL, subject="boss", data={"amount": 3, "hp": 77}),
        "Boss heals 3 HP (now 77 HP)",
    ),
    (
        Event(
            EventKind.HP_LOST,
            cause="boss",
            subject="ultima",
            data={"amount": 9, "hp": 31},
        ),
        "Ultima loses 9 HP from Boss (31 HP left)",
    ),
    (
        Event(EventKind.HP_LOST, subject="ramza", data={"amount": 4, "hp": 66}),
        "Ramza loses 4 HP (66 HP left)",
    ),
    (
        Event(EventKind.HP_CAPPED, subject="ultima", data={"amount": 12, "hp": 30}),
        "Ultima's HP is capped at 30 (lost 12)",
    ),
    (Event(EventKind.KNOCKED_OUT, subject="ultima"), "Ultima is knocked out"),
    (
        Event(EventKind.KNOCKED_OUT, cause="boss", subject="ramza"),
        "Ramza is knocked out by Boss",
    ),
    (
        Event(
            EventKind.REVIVED,
            cause="ramza",
            subject="ultima",
            data={"amount": 30, "hp": 30},
        ),
        "Ultima is revived by Ramza (30 HP)",
    ),
    (
        Event(EventKind.REVIVED, subject="boss", data={"amount": 30, "hp": 30}),
        "Boss is revived (30 HP)",
    ),
    # Statuses.
    (
        Event(
            EventKind.STATUS_APPLIED,
            cause="ramza",
            subject="boss",
            data={"status": "burn", "turns": 3, "charges": 2},
        ),
        "Boss gets burn from Ramza for 3 turns (2 charges)",
    ),
    (
        Event(
            EventKind.STATUS_APPLIED,
            subject="ultima",
            data={"status": "fury", "turns": 1, "charges": 1},
        ),
        "Ultima gets fury for 1 turn (1 charge)",
    ),
    (
        Event(
            EventKind.STATUS_APPLIED,
            subject="ramza",
            data={"status": "mark", "turns": None, "charges": None},
        ),
        "Ramza gets mark permanently",
    ),
    (
        Event(
            EventKind.STATUS_REMOVED,
            subject="boss",
            data={"status": "burn", "reason": "consumed"},
        ),
        "Boss loses burn (consumed)",
    ),
    (
        Event(
            EventKind.CHARGES_CHANGED,
            subject="boss",
            data={"status": "shield", "before": 3, "after": 1},
        ),
        "Boss's shield charges: 3 -> 1",
    ),
    # Zones.
    (
        Event(
            EventKind.ZONE_CREATED,
            cause="ramza",
            data={"zone": "mist", "cell": (1, 2), "turns": 3},
        ),
        "mist appears at (1, 2) by Ramza for 3 turns",
    ),
    (
        Event(
            EventKind.ZONE_CREATED,
            data={"zone": "lava", "cell": (4, 0), "turns": None},
        ),
        "lava appears at (4, 0) permanently",
    ),
    (
        Event(
            EventKind.ZONE_REMOVED,
            data={"zone": "mist", "cell": (1, 2), "reason": "replaced"},
        ),
        "mist at (1, 2) disappears (replaced)",
    ),
    # Resources and readiness.
    (
        Event(
            EventKind.RESOURCE_CHANGED,
            subject="ramza",
            data={"resource": "ap", "before": 3, "after": 2, "reason": "cost"},
        ),
        "Ramza's ap: 3 -> 2 (cost)",
    ),
    (
        Event(
            EventKind.READINESS_CHANGED,
            cause="boss",
            subject="ramza",
            data={"before": 400, "after": 900},
        ),
        "Ramza's readiness: 400 -> 900",
    ),
    (Event(EventKind.EXTRA_TURN, subject="boss"), "Boss gets an extra turn"),
    # Script and objectives.
    (
        Event(
            EventKind.DIALOGUE,
            data={
                "id": "intro",
                "lines": [
                    {"speaker": "Boss", "unit": "boss", "text": "Fools!"},
                    {"speaker": "Narrator", "unit": None, "text": "Silence."},
                ],
            },
        ),
        "Boss: Fools! / Narrator: Silence.",
    ),
    (
        Event(
            EventKind.DIALOGUE,
            data={
                "id": None,
                "lines": [{"speaker": "Ramza", "unit": "ramza", "text": "Now."}],
            },
        ),
        "Ramza: Now.",
    ),
    (
        Event(
            EventKind.VARIABLE_CHANGED,
            data={"variable": "mark", "before": 0, "after": 5},
        ),
        "Variable mark: 0 -> 5",
    ),
    (
        Event(EventKind.OBJECTIVE_CHANGED, data={"objective": "bonus", "active": True}),
        "Objective bonus becomes active",
    ),
    (
        Event(EventKind.OBJECTIVE_CHANGED, data={"objective": "side", "active": False}),
        "Objective side becomes inactive",
    ),
    # Units entering and leaving.
    (
        Event(EventKind.UNIT_ENTERED, subject="ultima", data={"cell": (1, 2)}),
        "Ultima enters at (1, 2)",
    ),
    (
        Event(EventKind.UNIT_ENTERED, subject="boss", data={"cell": None}),
        "Boss enters the battle",
    ),
    (
        Event(
            EventKind.UNIT_EXITED,
            cause="ramza",
            subject="boss",
            data={"reason": "spared"},
        ),
        "Boss leaves the battle by Ramza (spared)",
    ),
    (
        Event(EventKind.UNIT_EXITED, subject="ultima", data={"reason": "fled"}),
        "Ultima leaves the battle (fled)",
    ),
    # Only in the log.
    (
        Event(
            EventKind.REACTION_FIRED,
            data={"instance": "boss/passive/retort/0", "event": 12},
        ),
        "Reaction boss/passive/retort/0 fires on event 12",
    ),
    (
        Event(
            EventKind.REACTION_BLOCKED,
            data={"instance": "zone/3/1", "event": 40},
        ),
        "Reaction zone/3/1 is blocked on event 40",
    ),
    (
        Event(
            EventKind.EFFECT_SKIPPED,
            data={"effect": "damage", "recipient": "ultima", "why": "occupied"},
        ),
        "Effect damage on Ultima skipped: occupied",
    ),
    (
        Event(
            EventKind.EFFECT_SKIPPED,
            data={"effect": "create_zone", "recipient": (2, 1), "why": "condition"},
        ),
        "Effect create_zone on (2, 1) skipped: condition",
    ),
    (
        Event(
            EventKind.EFFECT_SKIPPED,
            data={"effect": "set_variable", "recipient": None, "why": "chance"},
        ),
        "Effect set_variable skipped: chance",
    ),
    (
        Event(EventKind.NUMERIC_OVERFLOW, data={"where": "hit points of boss"}),
        "Number beyond 64 bits in hit points of boss",
    ),
    (
        Event(EventKind.ENTRY_FAILED, data={"unit": "ultima", "why": "no_free_cell"}),
        "Ultima cannot enter: no_free_cell",
    ),
]


@pytest.mark.parametrize(("event", "line"), LINES)
def test_lines(event, line):
    assert describe(event, NAMES) == line


def test_the_lines_cover_every_kind_of_event():
    assert {event.kind for event, _ in LINES} == set(EventKind)


def test_unit_ids_that_are_not_in_the_names_stand_for_themselves():
    event = Event(
        EventKind.DAMAGE,
        cause="goblin",
        subject="ultima",
        data={"amount": 1, "hp": 2, "element": "fire", "steps": [], "immune": False},
    )
    assert describe(event, {"ultima": "The Ultima"}) == (
        "The Ultima takes 1 fire damage from goblin (2 HP left)"
    )
    assert describe(event, {}) == "ultima takes 1 fire damage from goblin (2 HP left)"


def test_an_event_without_the_unit_it_needs_names_someone():
    assert describe(Event(EventKind.TURN_ENDED), NAMES) == "someone ends the turn"


def test_the_names_of_other_units_are_used_for_every_unit_a_line_mentions():
    event = Event(
        EventKind.HIT_CONCLUDED,
        cause="boss",
        subject="ultima",
        hit=hit(),
        data={"outcome": "landed"},
    )
    assert describe(event, {"boss": "B", "ultima": "U"}) == "B's meteor on U: landed"
    skill = Event(
        EventKind.SKILL_USED,
        cause="boss",
        data={
            "skill": "slap",
            "aim": None,
            "target": "ramza",
            "recipients": ["ramza"],
            "from_reaction": False,
            "from_charge": False,
        },
    )
    assert describe(skill, {"boss": "B", "ramza": "R"}) == "B uses slap on R"
    skipped = Event(
        EventKind.EFFECT_SKIPPED,
        data={"effect": "heal", "recipient": "ramza", "why": "chance"},
    )
    assert describe(skipped, {"ramza": "R"}) == "Effect heal on R skipped: chance"


def battles():
    """Finished battles of the fixtures, a battle without a grid and the rich duel.

    Yields:
        The name and the battle (or recorder), over, with its log.
    """
    catalog = load_catalog([CONTENT])
    for scenario in catalog.scenarios:
        for seed in (1, 2, 3):
            recorder = Recorder(catalog, scenario, seed)
            play_out(recorder)
            yield f"{scenario}-{seed}", recorder
    grid = froggit()
    play_out(grid)
    yield "gridless", grid
    plain = rich()
    play_out(plain)
    yield "rich", plain
    zoned = rich()
    zoned.execute(GADGET_COMMAND)
    play_out(zoned)
    yield "rich-zone", zoned
    charging = rich()
    charging.execute(BOLT)
    play_out(charging)
    yield "rich-charge", charging


def test_every_event_of_real_battles_is_described_in_one_line():
    seen = set()
    for name, fight in battles():
        names = {u.id: u.name for u in fight.state.units.values()}
        for event in fight.state.log:
            line = describe(event, names)
            assert line and "\n" not in line, (name, event)
            seen.add(event.kind)
    # The battles are rich enough to mean something: they have the events of a
    # fight, of the ones that only the log keeps, of the ones without a cell
    # and of those about a hit, charges and zones.
    assert LOG_ONLY & seen
    assert {
        EventKind.STEP,
        EventKind.HIT_EVADED,
        EventKind.DAMAGE,
        EventKind.UNIT_ENTERED,
        EventKind.ZONE_CREATED,
        EventKind.CHARGE_STARTED,
        EventKind.DIALOGUE,
        EventKind.VARIABLE_CHANGED,
        EventKind.EFFECT_SKIPPED,
    } <= seen


def test_the_lines_of_a_real_battle_name_units_by_their_names():
    fight = Recorder(load_catalog([CONTENT]), "incendiario", 1)
    play_out(fight)
    names = {u.id: u.name for u in fight.state.units.values()}
    assert names == {"incendiario": "Incendiario", "boss": "Boss"}
    lines = [describe(e, names) for e in fight.state.log if e.kind not in LOG_ONLY]
    assert lines[0] == "Battle started"
    assert lines[3] == "Incendiario starts turn 1 (battle turn 1)"
    assert lines[4] == "Incendiario uses attack at (1, 0)"
    assert lines[6] == (
        "Boss takes 95 physical damage from Incendiario (0 HP left, critical hit)"
    )
    assert lines[-1] == "Battle over: victory (objective: opponents_out)"


def test_schemas_describe_the_file_format():
    skills = schema_for("skills")
    assert skills["title"] == "SkillDef" and "effects" in skills["properties"]
    assert '"if"' in json.dumps(skills)
    assert set(all_schemas()) == set(KINDS) | {"commands", "replays"}


def test_each_schema_is_the_one_of_its_model():
    schemas = all_schemas()
    assert tuple(schemas) == SCHEMA_KINDS == (*KINDS, "commands", "replays")
    for kind, model in KINDS.items():
        assert schemas[kind] == model.model_json_schema(by_alias=True)
        assert schemas[kind] == schema_for(kind)
    assert schemas["replays"]["title"] == "Replay"
    assert set(schemas["replays"]["required"]) == {
        "format",
        "seed",
        "content",
        "start_fingerprint",
        "commands",
        "outcome",
    }
    commands = schemas["commands"]
    assert [option["$ref"] for option in commands["oneOf"]] == [
        "#/$defs/MoveCommand",
        "#/$defs/SkillCommand",
        "#/$defs/EndTurnCommand",
    ]
    assert "properties" not in commands


def test_a_schema_of_an_unknown_kind_is_an_error():
    with pytest.raises(KeyError):
        schema_for("spells")
