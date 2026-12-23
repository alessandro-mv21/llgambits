"""Tests of the example project: its reference battles and its shipped replays.

The example project is a regression suite for the engine. Every replay in
`examples/sampler/replays/` is played again on the current contents, and each
reference battle has its own cases that check the mechanics it shows by the
events of its replay. A new reference battle adds its id to `REFERENCE` and
its own mechanics tests; the shared tests pick it up.
"""

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.battle import Battle
from src.engine.catalog import Catalog
from src.engine.commands import validate
from src.engine.content.loading import DEFAULT_ROOTS, ROOT, load_catalog
from src.engine.controller import play_out
from src.engine.defs.base import Cell, Result
from src.engine.defs.commands import EndTurnCommand, MoveCommand, SkillCommand
from src.engine.events import Event, EventKind
from src.engine.replay import check_replay, load_replay
from src.engine.state import BattleState
from tests.studio.helpers import (
    BASIC,
    batches,
    open_sampler,
    started,
    wait_finished,
)

REPLAYS = ROOT / "examples" / "sampler" / "replays"

REFERENCE = ["lampmaster", "e33_advanced", "fft_story", "undertale_froggit"]
"""The reference battles: each is a scenario of the example project with a
shipped replay of the same name."""


def catalog() -> Catalog:
    """The contents of the example project as they are now."""
    return load_catalog(DEFAULT_ROOTS)


def played(name: str) -> BattleState:
    """Plays the shipped replay of a reference battle on the current contents.

    Returns:
        The state of the battle after the last command of the replay.
    """
    replay = load_replay(REPLAYS / f"{name}.json")
    battle = Battle.create(catalog(), name, replay.seed)
    battle.start()
    for recorded in replay.commands:
        battle.execute(recorded.command)
    return battle.state


def events(
    state: BattleState,
    kind: EventKind,
    *,
    subject: str | None = None,
    cause: str | None = None,
    **data: object,
) -> list[Event]:
    """The events of a kind in the log that match the given subject, cause and data.

    A filter that is not given does not count; every `data` value has to match.
    """
    return [
        event
        for event in state.log
        if event.kind == kind
        and (subject is None or event.subject == subject)
        and (cause is None or event.cause == cause)
        and all(event.data.get(k) == v for k, v in data.items())
    ]


def dialogues(state: BattleState) -> list[object]:
    """The ids of the dialogues of the log, in order."""
    return [event.data["id"] for event in events(state, EventKind.DIALOGUE)]


@pytest.mark.parametrize("path", sorted(REPLAYS.glob("*.json")), ids=lambda p: p.stem)
def test_every_shipped_replay_plays_as_recorded(path: Path) -> None:
    replay = load_replay(path)
    assert check_replay(replay, catalog()) is None
    assert check_replay(replay) is None


@pytest.mark.parametrize("scenario", REFERENCE)
def test_reference_battle_is_a_scenario_with_a_replay(scenario: str) -> None:
    assert scenario in catalog().scenarios
    replay = load_replay(REPLAYS / f"{scenario}.json")
    assert replay.outcome is not None
    assert replay.outcome.result == Result.VICTORY


@pytest.mark.parametrize("scenario", REFERENCE)
def test_reference_battle_batch_of_20_finishes_clean(
    client: TestClient, scenario: str
) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, scenario=scenario, count=20)
    view = wait_finished(client, folder, batch)
    assert view["error"] is None
    assert view["cancelled"] is False
    assert (view["done"], view["total"]) == (20, 20)
    assert view["controllers"] == BASIC
    assert view["summary"]["results"]["interrupted"] == 0
    assert batches(client, folder, "GET", f"/{batch}").status_code == 200


def test_lampmaster_party_has_its_pictos() -> None:
    units = catalog().units
    assert units["cannone"].passives == [
        "glass_cannon",
        "immaculate",
        "augmented_attack",
    ]
    assert units["ultima_spiaggia"].passives == [
        "at_deaths_door",
        "energising_pain",
        "defensive_mode",
    ]
    assert units["incendiario"].passives == [
        "burning_mark",
        "healing_fire",
        "energising_turn",
    ]


def firings(state: BattleState, instance: str) -> list[tuple[Event, list[Event]]]:
    """Each time a reaction fired: the event it answered and the events it caused.

    Args:
        state: The battle.
        instance: The key of the reaction, as `reaction_fired` writes it
            (`cannone/passive/immaculate/0`).
    """
    result = []
    for report in events(state, EventKind.REACTION_FIRED, instance=instance):
        position = state.log.index(report)
        caused = [e for e in state.log if e.reaction == position]
        result.append((state.log[report.data["event"]], caused))
    return result


def test_lampmaster_the_pictos_that_react_each_fire_on_their_event() -> None:
    state = played("lampmaster")
    [(started, [applied])] = firings(state, "cannone/passive/immaculate/0")
    assert started.kind == EventKind.BATTLE_STARTED
    assert (applied.kind, applied.subject, applied.data["status"]) == (
        EventKind.STATUS_APPLIED,
        "cannone",
        "immaculate",
    )

    [(hit, [burn])] = firings(state, "incendiario/passive/burning_mark/0")
    assert (hit.kind, hit.subject, hit.cause) == (
        EventKind.DAMAGE,
        "lampmaster",
        "incendiario",
    )
    assert (burn.kind, burn.subject, burn.data["status"], burn.data["turns"]) == (
        EventKind.STATUS_APPLIED,
        "lampmaster",
        "burn",
        3,
    )

    [(hit, [heal])] = firings(state, "incendiario/passive/healing_fire/0")
    assert (hit.kind, hit.subject, hit.cause) == (
        EventKind.DAMAGE,
        "lampmaster",
        "incendiario",
    )
    assert state.log.index(hit) > state.log.index(burn)
    assert (heal.kind, heal.subject) == (EventKind.HEAL, "incendiario")
    assert (
        heal.data["amount"] == catalog().units["incendiario"].stats.max_hp * 25 // 100
    )

    turns = firings(state, "incendiario/passive/energising_turn/0")
    assert len(turns) == 3
    for turn, [gain] in turns:
        assert (turn.kind, turn.subject) == (EventKind.TURN_STARTED, "incendiario")
        assert (gain.data["resource"], gain.data["reason"]) == ("ap", "gain")
        assert gain.data["after"] - gain.data["before"] == 1


def test_lampmaster_cannone_damage_carries_his_pictos() -> None:
    # The multiplier step is the roll scaled by every modifier that applies,
    # by whole percentages: Glass Cannon 125, Immaculate 130 and, on the basic
    # attack only, Augmented Attack 150.
    state = played("lampmaster")
    cannone = [
        e for e in events(state, EventKind.DAMAGE, cause="cannone") if e.hit is not None
    ]
    assert {e.hit.skill for e in cannone} == {"attack", "free_aim"}
    for e in cannone:
        steps = dict(e.data["steps"])
        percent = 125 * 130 // 100
        if e.hit.skill == "attack":
            percent = 125 * 150 // 100 * 130 // 100
        assert steps["multiplier"] == steps["roll"] * percent // 100, e.hit.skill
    # Immaculate lasts until Cannone is hit, which never happens in the replay.
    assert not events(state, EventKind.STATUS_REMOVED, subject="cannone")


def test_lampmaster_is_won_in_thirteen_turns() -> None:
    state = played("lampmaster")
    assert state.outcome is not None
    assert state.outcome.result == Result.VICTORY
    assert state.outcome.objectives == ("opponents_out",)
    assert state.outcome.turns == 13
    assert [e.subject for e in events(state, EventKind.KNOCKED_OUT)][-1] == (
        "lampmaster"
    )


def test_lampmaster_defensive_mode_spends_ap_to_reduce_a_hit() -> None:
    state = played("lampmaster")
    [hit] = [
        event
        for event in events(state, EventKind.DAMAGE, amount=15)
        if event.subject == "ultima_spiaggia"
    ]
    # 28 attack, 22 after the defence of 6, then 30% less: 15.
    assert hit.data["steps"][-2:] == [("multiplier", 22), ("reduction", 15)]
    index = state.log.index(hit)
    before = [
        e
        for e in state.log[:index]
        if e.kind == EventKind.RESOURCE_CHANGED and e.subject == "ultima_spiaggia"
    ][-1]
    assert (before.data["resource"], before.data["reason"]) == ("ap", "loss")
    assert before.data["after"] == before.data["before"] - 1
    after = state.log[index + 1 :]
    pain = next(
        e
        for e in after
        if e.kind == EventKind.RESOURCE_CHANGED and e.subject == "ultima_spiaggia"
    )
    assert (pain.data["reason"], pain.data["after"]) == ("gain", before.data["before"])


def test_lampmaster_lamps_fall_by_free_aim_and_the_order_is_a_variable() -> None:
    state = played("lampmaster")
    aimed = events(state, EventKind.SKILL_USED, skill="free_aim")
    assert len(aimed) == 4
    fallen = [e.subject for e in events(state, EventKind.KNOCKED_OUT)][:-1]
    assert fallen == ["lamp_star", "lamp_sun", "lamp_moon", "lamp_star"]
    steps = [
        (e.data["before"], e.data["after"])
        for e in events(state, EventKind.VARIABLE_CHANGED, variable="lamps")
    ]
    assert steps == [(0, 1), (1, 2), (2, 3)]
    # The first lamp fell out of order: the lamps burn again.
    assert dialogues(state).count("wrong_lamp") == 1
    [relit] = events(state, EventKind.REVIVED)
    assert relit.subject == "lamp_star"


def test_lampmaster_sword_of_light_is_interrupted_by_the_lamps() -> None:
    state = played("lampmaster")
    [started] = events(state, EventKind.CHARGE_STARTED, skill="sword_of_light")
    [canceled] = events(state, EventKind.CHARGE_CANCELED, skill="sword_of_light")
    assert canceled.data["reason"] == "canceled"
    assert canceled.data["charge"] == started.data["charge"]
    assert state.log.index(canceled) > state.log.index(started)
    assert not events(state, EventKind.SKILL_USED, skill="sword_of_light")
    assert dialogues(state)[1:4] == ["blade_rises", "wrong_lamp", "blade_broken"]


def test_lampmaster_boss_changes_phase_under_half_of_its_hp() -> None:
    state = played("lampmaster")
    [phase] = [
        e
        for e in events(state, EventKind.DIALOGUE)
        if e.data["id"] == "lampmaster_phase_two"
    ]
    [fury] = events(state, EventKind.STATUS_APPLIED, status="fury")
    assert fury.subject == "lampmaster"
    assert state.log.index(phase) < state.log.index(fury)
    before = [
        e
        for e in state.log[: state.log.index(phase)]
        if e.kind == EventKind.DAMAGE and e.subject == "lampmaster"
    ]
    assert before[-1].data["hp"] < 150 // 2
    assert before[-2].data["hp"] >= 150 // 2


def resource_steps(
    state: BattleState, unit: str, resource: str
) -> list[tuple[object, object, object]]:
    """The `(before, after, reason)` of each change of a resource of a unit."""
    return [
        (e.data["before"], e.data["after"], e.data["reason"])
        for e in events(
            state, EventKind.RESOURCE_CHANGED, subject=unit, resource=resource
        )
    ]


def test_e33_advanced_is_won_by_a_counter_attack() -> None:
    state = played("e33_advanced")
    assert state.outcome is not None
    assert state.outcome.result == Result.VICTORY
    [fall] = events(state, EventKind.KNOCKED_OUT, subject="sentinel")
    assert fall.cause == "maelle"
    counter = events(state, EventKind.SKILL_USED, skill="counter")[-1]
    assert state.log.index(counter) < state.log.index(fall)


def test_e33_advanced_lune_gains_stains_and_spends_both_in_one_spell() -> None:
    state = played("e33_advanced")
    assert resource_steps(state, "lune", "ice_stain") == [
        (0, 1, "gain"),
        (1, 0, "cost"),
    ]
    assert resource_steps(state, "lune", "fire_stain") == [
        (0, 1, "gain"),
        (1, 0, "cost"),
        (0, 1, "gain"),
    ]
    [burst] = events(state, EventKind.SKILL_USED, skill="stain_burst")
    costs = [
        e
        for e in state.log[: state.log.index(burst)]
        if e.kind == EventKind.RESOURCE_CHANGED and e.data["reason"] == "cost"
    ]
    assert {e.data["resource"] for e in costs[-2:]} == {"fire_stain", "ice_stain"}


def test_e33_advanced_verso_rank_grows_with_hits_and_falls_with_one() -> None:
    state = played("e33_advanced")
    assert resource_steps(state, "verso", "rank") == [
        (0, 1, "gain"),
        (1, 2, "gain"),
        (2, 3, "gain"),
        (3, 2, "loss"),
    ]
    dealt = [e.data["amount"] for e in events(state, EventKind.DAMAGE, cause="verso")]
    assert dealt[0] < dealt[2]  # the same attack hits harder at rank 2


def test_e33_advanced_rank_three_gives_verso_an_extra_turn() -> None:
    state = played("e33_advanced")
    [gift] = events(state, EventKind.EXTRA_TURN, subject="verso")
    nexts = [
        e
        for e in state.log[state.log.index(gift) :]
        if e.kind == EventKind.TURN_STARTED
    ]
    assert (nexts[0].subject, nexts[0].data["extra"]) == ("verso", True)


def test_e33_advanced_rush_and_slow_move_the_turns_on_the_timeline() -> None:
    state = played("e33_advanced")
    [rush] = events(state, EventKind.STATUS_APPLIED, status="rush")
    [advance] = events(state, EventKind.READINESS_CHANGED, subject="maelle")
    assert (rush.subject, advance.data["after"] - advance.data["before"]) == (
        "maelle",
        300,
    )
    [slow] = events(state, EventKind.STATUS_APPLIED, status="slowed")
    [delay] = events(state, EventKind.READINESS_CHANGED, subject="sentinel")
    assert (slow.subject, delay.data["after"] - delay.data["before"]) == (
        "sentinel",
        -400,
    )
    [modifier] = catalog().statuses["slowed"].modifiers
    assert (modifier.stat, modifier.op, modifier.value) == ("speed", "mul", 70)
    # Rushed, Maelle plays again before Verso and Lune have played twice.
    starts = [e.subject for e in events(state, EventKind.TURN_STARTED)]
    assert starts[:6] == ["maelle", "verso", "lune", "maelle", "sentinel", "maelle"]


def test_e33_advanced_shield_takes_three_hits() -> None:
    state = played("e33_advanced")
    charges = [
        (e.data["before"], e.data["after"])
        for e in events(state, EventKind.CHARGES_CHANGED, subject="sentinel")
    ]
    assert charges == [(3, 2), (2, 1), (1, 0)]
    absorbed = events(state, EventKind.HIT_ABSORBED, subject="sentinel")
    assert [e.cause for e in absorbed] == ["maelle", "lune", "maelle"]
    [gone] = events(state, EventKind.STATUS_REMOVED, status="shield")
    assert gone.data["reason"] == "no_charges"
    [first_damage, *_] = events(state, EventKind.DAMAGE, subject="sentinel")
    assert state.log.index(first_damage) > state.log.index(gone)


def test_e33_advanced_the_break_bar_fills_only_once_the_shield_is_down() -> None:
    state = played("e33_advanced")
    [gone] = events(state, EventKind.STATUS_REMOVED, status="shield")
    blows = events(state, EventKind.SKILL_USED, skill="breaking_blow")
    # The first Breaking Blow is absorbed by the shield and fills nothing.
    assert state.log.index(blows[0]) < state.log.index(gone)
    gains = events(
        state,
        EventKind.RESOURCE_CHANGED,
        subject="sentinel",
        resource="break",
        reason="gain",
    )
    assert all(state.log.index(e) > state.log.index(gone) for e in gains)
    assert len(gains) == len(blows) - 1
    # Full, the bar stuns the Sentinel and empties.
    assert resource_steps(state, "sentinel", "break") == [
        (0, 5, "gain"),
        (5, 10, "gain"),
        (10, 0, "set"),
    ]
    [stunned] = events(state, EventKind.STATUS_APPLIED, status="stunned")
    assert stunned.subject == "sentinel"


def test_e33_advanced_a_blow_that_strips_the_last_charge_fills_nothing() -> None:
    # Maelle throws three Breaking Blows at the Shield of three charges, the
    # other units doing nothing. The break gain is read before the damage,
    # while the Shield is still up, so the blow that takes the last charge is
    # absorbed like the others and the bar stays empty.
    battle = Battle.create(catalog(), "e33_advanced", 9)
    battle.start()
    thrown = 0
    while thrown < 3:
        assert battle.state.turn is not None
        unit = battle.state.turn.unit
        if unit == "maelle":
            battle.execute(
                SkillCommand(unit="maelle", skill="breaking_blow", target="sentinel")
            )
            thrown += 1
        battle.execute(EndTurnCommand(unit=unit))
    state = battle.state
    assert [
        (e.data["before"], e.data["after"])
        for e in events(state, EventKind.CHARGES_CHANGED, subject="sentinel")
    ] == [(3, 2), (2, 1), (1, 0)]
    assert len(events(state, EventKind.HIT_ABSORBED, subject="sentinel")) == 3
    assert len(events(state, EventKind.STATUS_REMOVED, status="shield")) == 1
    assert resource_steps(state, "sentinel", "break") == []


def test_e33_advanced_the_stunned_sentinel_skips_its_turn() -> None:
    state = played("e33_advanced")
    [skipped] = events(state, EventKind.TURN_SKIPPED, subject="sentinel")
    assert skipped.data["status"] == "stunned"
    started = state.log[state.log.index(skipped) - 1]
    assert (started.kind, started.subject) == (EventKind.TURN_STARTED, "sentinel")
    assert started.data["unit_turns"] == 2
    [stunned] = events(state, EventKind.STATUS_APPLIED, status="stunned")
    assert state.log.index(stunned) < state.log.index(skipped)


def test_e33_advanced_a_dodge_is_answered_by_a_counter_attack() -> None:
    state = played("e33_advanced")
    dodges = events(state, EventKind.HIT_EVADED, subject="maelle")
    assert len(dodges) == 2
    for dodge in dodges:
        after = state.log[state.log.index(dodge) + 1 :]
        counter = next(e for e in after if e.kind == EventKind.SKILL_USED)
        assert (counter.cause, counter.data["skill"]) == ("maelle", "counter")
        assert counter.data["target"] == "sentinel"
        assert counter.data["from_reaction"] is True
    # The sweep that Maelle dodged still lands on the rest of the party.
    landed = events(state, EventKind.HIT_CONCLUDED, outcome="landed", cause="sentinel")
    assert {e.subject for e in landed} >= {"verso", "lune"}


def elevation(cell: object) -> int:
    """The elevation of a cell of the board of `fft_story`."""
    x, y = cell  # type: ignore[misc]
    board = catalog().scenarios["fft_story"].board
    assert board is not None and board.elevation is not None
    return board.elevation[y][x]


def hits_on(state: BattleState, source: str, target: str) -> list[Event]:
    """The hits of a unit on another that were rolled, landed or evaded, in order."""
    return [
        event
        for event in state.log
        if event.kind in (EventKind.DAMAGE, EventKind.HIT_EVADED)
        and event.hit is not None
        and (event.hit.source, event.hit.target) == (source, target)
    ]


def probe(
    units: list[tuple[str, Cell, int | None]],
    elevation: list[list[int]] | None = None,
    first: str | None = None,
) -> Battle:
    """A started battle of `fft_story` with some of its units set where we want.

    The direction and the reserve are left out, so nothing but the objectives
    answers the battle, and they name Ramza, Rafa and Wiegraf: all three have to
    be listed.

    Args:
        units: The scenario units to keep, in order, each with its cell and
            its starting HP (None for unhurt).
        elevation: Elevation of a board that is as wide and high as the grid
            of the list; None keeps the board of the scenario.
        first: The unit that has the turn when the battle is returned; the
            turns of the units before it are ended without doing anything.
    """
    real = catalog().scenarios["fft_story"]
    assert real.board is not None
    board = real.board
    if elevation is not None:
        board = board.model_copy(
            update={
                "width": len(elevation[0]),
                "height": len(elevation),
                "elevation": elevation,
            }
        )
    by_id = {unit.id: unit for unit in real.units}
    scenario = real.model_copy(
        update={
            "id": "probe",
            "board": board,
            "units": [
                by_id[unit].model_copy(update={"position": cell, "hp": hp})
                for unit, cell, hp in units
            ],
            "reserve": [],
            "direction": [],
        }
    )
    current = catalog()
    battle = Battle.create(
        replace(current, scenarios={**current.scenarios, "probe": scenario}), "probe", 1
    )
    battle.start()
    while first is not None and battle.state.turn is not None:
        if battle.state.turn.unit == first:
            break
        battle.execute(EndTurnCommand(unit=battle.state.turn.unit))
    return battle


def test_fft_story_is_won_by_defeating_wiegraf() -> None:
    state = played("fft_story")
    assert state.outcome is not None
    assert state.outcome.result == Result.VICTORY
    assert state.outcome.objectives == ("wiegraf_down",)
    assert state.outcome.turns == 17
    [fall] = events(state, EventKind.KNOCKED_OUT)
    assert (fall.subject, fall.cause) == ("wiegraf", "ramza")


def test_fft_story_the_party_loses_when_ramza_falls() -> None:
    # The replay never loses a member; the same scenario played by the basic
    # controller does in some seeds, and then the objective that holds is
    # the one that protects them.
    battle = Battle.create(catalog(), "fft_story", 20)
    battle.start()
    outcome = play_out(battle)
    assert outcome.result == Result.DEFEAT
    assert outcome.objectives == ("protect",)
    fallen = {e.subject for e in events(battle.state, EventKind.KNOCKED_OUT)}
    assert fallen == {"ramza"}


def test_fft_story_the_party_loses_when_rafa_falls() -> None:
    battle = probe(
        [("wiegraf", (0, 2), None), ("rafa", (0, 3), 1), ("ramza", (7, 4), None)]
    )
    battle.execute(SkillCommand(unit="wiegraf", skill="slash", aim=(0, 3)))
    assert battle.state.outcome is not None
    assert battle.state.outcome.result == Result.DEFEAT
    assert battle.state.outcome.objectives == ("protect",)
    [fall] = events(battle.state, EventKind.KNOCKED_OUT)
    assert fall.subject == "rafa"


def test_fft_story_jump_decides_who_can_climb_the_plateau() -> None:
    # (3, 2) is on the slope at level 2, (4, 2) is the plateau at level 4.
    assert elevation((4, 2)) - elevation((3, 2)) == 2
    climb = MoveCommand(unit="rafa", path=[(4, 2)])
    rafa = probe(
        [("rafa", (3, 2), None), ("wiegraf", (7, 4), None), ("ramza", (7, 3), None)],
        first="rafa",
    )
    assert catalog().units["rafa"].stats.jump == 1
    problem = validate(rafa.state, climb)
    assert problem is not None and "jump" in problem
    ramza = probe(
        [("ramza", (3, 2), None), ("wiegraf", (7, 4), None), ("rafa", (7, 3), None)],
        first="ramza",
    )
    assert catalog().units["ramza"].stats.jump == 2
    assert validate(ramza.state, climb.model_copy(update={"unit": "ramza"})) is None


def test_fft_story_slash_does_not_reach_three_levels_up() -> None:
    # A strip of three cells, the middle one at level `rise`: Ramza on the left,
    # Wiegraf in the middle, Rafa on the right.
    def slash(rise: int) -> str | None:
        battle = probe(
            [
                ("ramza", (0, 0), None),
                ("wiegraf", (1, 0), None),
                ("rafa", (2, 0), None),
            ],
            elevation=[[0, rise, 0]],
        )
        return validate(
            battle.state, SkillCommand(unit="ramza", skill="slash", aim=(1, 0))
        )

    assert catalog().skills["slash"].vertical_range == 2
    assert slash(2) is None
    problem = slash(3)
    assert problem is not None and "out of reach" in problem


def test_fft_story_ramza_climbs_two_levels_and_wiegraf_hits_from_above() -> None:
    state = played("fft_story")
    climbs = [
        (e.data["from"], e.data["to"])
        for e in events(state, EventKind.STEP, subject="ramza")
        if elevation(e.data["to"]) - elevation(e.data["from"]) == 2
    ]
    assert climbs == [((3, 1), (4, 1))]
    # Wiegraf steps onto the ledge (4, 2) and hits Ramza on (3, 2), 2 levels
    # below: High Ground adds 25%.
    [blow] = [
        e for e in events(state, EventKind.SKILL_USED, skill="slash", cause="wiegraf")
    ]
    assert blow.data["aim"] == (3, 2)
    [ledge] = events(state, EventKind.STEP, subject="wiegraf")
    assert ledge.data["to"] == (4, 2)
    assert state.log.index(ledge) < state.log.index(blow)
    assert elevation((4, 2)) - elevation((3, 2)) == 2
    [from_above] = [
        e
        for e in hits_on(state, "wiegraf", "ramza")
        if e.kind == EventKind.DAMAGE and e.hit.skill == "slash"
    ]
    steps = dict(from_above.data["steps"])
    assert steps["multiplier"] == steps["roll"] * 125 // 100
    # Ramza, once on the plateau, hits at the same level: no bonus.
    for hit in hits_on(state, "ramza", "wiegraf"):
        if hit.kind == EventKind.DAMAGE:
            steps = dict(hit.data["steps"])
            assert steps["multiplier"] == steps["roll"]


def test_fft_story_facing_decides_how_much_wiegraf_can_dodge() -> None:
    state = played("fft_story")
    seen = [
        (hit.hit.direction.value, hit.hit.dodge_chance, hit.kind.value)
        for hit in hits_on(state, "ramza", "wiegraf")
    ]
    assert seen == [
        ("front", 40, "hit_evaded"),
        ("side", 20, "damage"),
        ("back", 0, "damage"),
        ("back", 0, "damage"),
    ]


def test_fft_story_thunder_charges_and_spares_wiegraf_a_level_too_high() -> None:
    state = played("fft_story")
    [cast] = events(state, EventKind.CHARGE_STARTED, skill="thunder")
    [strike] = events(state, EventKind.SKILL_USED, skill="thunder")
    assert (cast.cause, cast.data["aim"]) == ("rafa", (4, 3))
    assert strike.data["from_charge"] is True
    between = [
        e.subject
        for e in state.log[state.log.index(cast) : state.log.index(strike)]
        if e.kind == EventKind.TURN_STARTED
    ]
    assert set(between) - {"rafa"}, "other units play while it charges"
    # Wiegraf stood next to the aimed cell, 2 levels above it, and was spared.
    wiegraf = state.units["wiegraf"]
    assert wiegraf.position == (4, 2)
    assert elevation(wiegraf.position) - elevation(cast.data["aim"]) == 2
    assert strike.data["recipients"] == ["bors"]


def test_fft_story_dialogues_come_from_the_direction() -> None:
    state = played("fft_story")
    assert dialogues(state) == ["wiegraf_intro", "squires_arrive", "wiegraf_phase_two"]
    [intro] = events(state, EventKind.DIALOGUE, id="wiegraf_intro")
    assert [line["unit"] for line in intro.data["lines"]] == ["wiegraf", "ramza"]


def test_fft_story_squires_enter_from_the_reserve_on_turn_four() -> None:
    state = played("fft_story")
    assert state.catalog.scenarios["fft_story"].reserve[0].id == "alois"
    entered = events(state, EventKind.UNIT_ENTERED)
    assert [(e.subject, e.data["cell"]) for e in entered] == [
        ("alois", (7, 1)),
        ("bors", (7, 3)),
    ]
    [fourth] = events(state, EventKind.TURN_STARTED, battle_turns=4)
    [call] = events(state, EventKind.DIALOGUE, id="squires_arrive")
    indexes = [state.log.index(e) for e in (fourth, call, *entered)]
    assert indexes == sorted(indexes)
    starts = [e.subject for e in events(state, EventKind.TURN_STARTED)]
    assert starts[:4] == ["ramza", "wiegraf", "rafa", "ramza"]
    assert "alois" not in starts[:4] and "bors" not in starts[:4]


def test_fft_story_wiegraf_changes_phase_under_half_of_his_hp() -> None:
    state = played("fft_story")
    [phase] = events(state, EventKind.DIALOGUE, id="wiegraf_phase_two")
    [fury] = events(state, EventKind.STATUS_APPLIED, status="fury")
    assert fury.subject == "wiegraf"
    assert state.log.index(phase) < state.log.index(fury)
    damage = [
        e
        for e in state.log[: state.log.index(phase)]
        if e.kind == EventKind.DAMAGE and e.subject == "wiegraf"
    ]
    assert damage[-1].data["hp"] < 60 // 2 <= damage[-2].data["hp"]
    # The Holy Sword is given by the phase and used after it, with Fury's 30%
    # on the attack: 24 -> 31, times 150%.
    assert "holy_sword" not in catalog().units["wiegraf"].skills
    assert "holy_sword" in state.units["wiegraf"].skills
    [sword] = events(state, EventKind.SKILL_USED, skill="holy_sword")
    assert state.log.index(sword) > state.log.index(phase)
    [blow] = [e for e in events(state, EventKind.DAMAGE) if e.hit.skill == "holy_sword"]
    assert blow.data["steps"][0] == ("base", 31 * 150 // 100)


def spoken(state: BattleState) -> list[tuple[object, str]]:
    """The dialogues of the log in order, each as its id and its first line."""
    return [
        (event.data["id"], event.data["lines"][0]["text"])
        for event in events(state, EventKind.DIALOGUE)
    ]


def test_undertale_froggit_is_won_without_a_ko() -> None:
    state = played("undertale_froggit")
    assert state.outcome is not None
    assert state.outcome.result == Result.VICTORY
    assert state.outcome.objectives == ("no_enemies",)
    assert not events(state, EventKind.KNOCKED_OUT)
    [exit_] = events(state, EventKind.UNIT_EXITED)
    assert (exit_.subject, exit_.cause, exit_.data["reason"]) == (
        "froggit",
        "frisk",
        "spared",
    )
    assert state.units["froggit"].hp > 0


def test_undertale_froggit_compliment_raises_mood_and_deals_no_damage() -> None:
    state = played("undertale_froggit")
    [compliment] = events(state, EventKind.SKILL_USED, skill="compliment")
    [mood] = events(state, EventKind.RESOURCE_CHANGED, resource="mood")
    assert (mood.subject, mood.cause) == ("froggit", "frisk")
    assert (mood.data["before"], mood.data["after"]) == (0, 1)
    assert state.log.index(compliment) < state.log.index(mood)
    assert not [e for e in events(state, EventKind.DAMAGE, subject="froggit")], (
        "Frisk never hurts Froggit"
    )


def test_undertale_froggit_the_replies_come_in_the_order_of_the_table() -> None:
    state = played("undertale_froggit")
    assert spoken(state) == [
        ("froggit_stays", "Froggit doesn't seem to want to leave."),
        (
            "froggit_compliment",
            "Froggit didn't understand what you said, but was flattered anyway.",
        ),
        ("froggit_reluctant", "Froggit seems reluctant to fight you."),
    ]
    refused, flattered, reluctant = events(state, EventKind.DIALOGUE)
    # The refusal comes with Spare skipping its exit, while the mood is 0.
    [skipped] = events(state, EventKind.EFFECT_SKIPPED, effect="exit")
    assert state.log.index(refused) < state.log.index(skipped)
    # The compliment is answered before the mood changes.
    [mood] = events(state, EventKind.RESOURCE_CHANGED, resource="mood")
    assert state.log.index(flattered) < state.log.index(mood)
    # The reluctance is said when Frisk's third turn starts, with the mood at
    # 1; Frisk's second turn started with the mood at 0 and said nothing.
    starts = events(state, EventKind.TURN_STARTED, subject="frisk")
    assert len(starts) == 3
    assert state.log.index(starts[1]) < state.log.index(flattered)
    assert state.log.index(starts[2]) < state.log.index(reluctant)
    assert state.log.index(flattered) < state.log.index(starts[2])


def test_undertale_froggit_two_froggits_answer_each_for_itself() -> None:
    real = catalog().scenarios["undertale_froggit"]
    [twin] = [unit for unit in real.units if unit.id == "froggit"]
    both = real.model_copy(
        update={"units": [*real.units, twin.model_copy(update={"id": "froggit_2"})]}
    )
    current = catalog()
    battle = Battle.create(
        replace(current, scenarios={**current.scenarios, "undertale_froggit": both}),
        "undertale_froggit",
        1,
    )
    battle.start()
    state = battle.state

    def answered(unit: str, reply: int) -> list[Event]:
        """The events the reply of a unit's passive (0 compliment, 1 spare) answered."""
        instance = f"{unit}/passive/froggit_replies/{reply}"
        return [event for event, _ in firings(state, instance)]

    def mood(unit: str) -> int:
        return state.units[unit].resources["mood"].value

    # Both are at mood 0, so the condition of the refusal holds for both: only
    # the recipient tells which of them answers.
    battle.execute(SkillCommand(unit="frisk", skill="spare", target="froggit"))
    assert dialogues(state) == ["froggit_stays"]
    [spare] = events(state, EventKind.SKILL_USED, skill="spare")
    assert answered("froggit", 1) == [spare]
    assert answered("froggit_2", 1) == []
    battle.execute(EndTurnCommand(unit="frisk"))
    for unit in ("froggit", "froggit_2"):
        battle.execute(SkillCommand(unit=unit, skill="attack", target="frisk"))
        battle.execute(EndTurnCommand(unit=unit))
    battle.execute(SkillCommand(unit="frisk", skill="compliment", target="froggit_2"))
    assert dialogues(state) == ["froggit_stays", "froggit_compliment"]
    [compliment] = events(state, EventKind.SKILL_USED, skill="compliment")
    assert answered("froggit_2", 0) == [compliment]
    assert answered("froggit", 0) == []
    assert (mood("froggit"), mood("froggit_2")) == (0, 1)
    assert state.units["froggit"].on_field and state.units["froggit_2"].on_field


def test_undertale_froggit_spare_with_the_mood_at_zero_changes_nothing() -> None:
    battle = Battle.create(catalog(), "undertale_froggit", 1)
    battle.start()
    battle.execute(SkillCommand(unit="frisk", skill="spare", target="froggit"))
    assert battle.state.units["froggit"].on_field
    assert battle.state.outcome is None
    assert dialogues(battle.state) == ["froggit_stays"]


def test_undertale_froggit_the_defeat_holds_when_frisk_falls() -> None:
    # The replay never lets Frisk fall: with 1 HP, the first hit of Froggit does.
    real = catalog().scenarios["undertale_froggit"]
    hurt = real.model_copy(
        update={
            "units": [
                unit.model_copy(update={"hp": 1}) if unit.id == "frisk" else unit
                for unit in real.units
            ]
        }
    )
    current = catalog()
    battle = Battle.create(
        replace(current, scenarios={**current.scenarios, "undertale_froggit": hurt}),
        "undertale_froggit",
        1,
    )
    battle.start()
    battle.execute(EndTurnCommand(unit="frisk"))
    battle.execute(SkillCommand(unit="froggit", skill="attack", target="frisk"))
    assert battle.state.outcome is not None
    assert battle.state.outcome.result == Result.DEFEAT
    assert battle.state.outcome.objectives == ("frisk_down",)
