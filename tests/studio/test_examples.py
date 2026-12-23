"""Tests of the example project: its reference battles and its shipped replays.

The example project is a regression suite for the engine. Every replay in
`examples/sampler/replays/` is played again on the current contents, and each
reference battle has its own cases that check the mechanics it shows by the
events of its replay. A new reference battle adds its id to `REFERENCE` and
its own mechanics tests; the shared tests pick it up.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.engine.battle import Battle
from src.engine.catalog import Catalog
from src.engine.content.loading import DEFAULT_ROOTS, ROOT, load_catalog
from src.engine.defs.base import Result
from src.engine.events import Event, EventKind
from src.engine.replay import check_replay, load_replay
from src.engine.state import BattleState
from tests.studio.helpers import BASIC, open_sampler
from tests.studio.test_batches import batches, started, wait_finished

REPLAYS = ROOT / "examples" / "sampler" / "replays"

REFERENCE = ["lampmaster"]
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


def events(state: BattleState, kind: EventKind, **data: object) -> list[Event]:
    """The events of a kind in the log whose data has all of the given values."""
    return [
        event
        for event in state.log
        if event.kind == kind and all(event.data.get(k) == v for k, v in data.items())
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
