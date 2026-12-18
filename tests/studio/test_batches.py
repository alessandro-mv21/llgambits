"""Tests of batches: battles played in worker processes, their statistics and routes."""

import json
import multiprocessing
import threading
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from src.engine.content.loading import DEFAULT_ROOTS, load_catalog
from src.engine.controller import controller_named, play_out
from src.engine.events import EventKind
from src.engine.replay import Recorder, content_of
from src.studio import batch as batch_module
from src.studio.app import create_app
from src.studio.batch import Batch, run_battle
from src.studio.config import Settings
from tests.studio.helpers import BASIC, MANUAL, local_client, open_sampler

SCENARIO = "two_vs_two"


def batches(client: TestClient, folder: Path, method: str, path: str = "", **kwargs):
    return client.request(
        method, f"/api/batches{path}", params={"project": str(folder)}, **kwargs
    )


def body(count: int = 10, scenario: str = SCENARIO, first: int = 1, **extra) -> dict:
    return {
        "scenario": scenario,
        "seeds": {"first": first, "count": count},
        "controllers": BASIC,
    } | extra


def started(client: TestClient, folder: Path, **kwargs) -> str:
    response = batches(client, folder, "POST", json=body(**kwargs))
    assert response.status_code == 200, response.text
    return response.json()["id"]


def wait_finished(client: TestClient, folder: Path, batch: str) -> dict:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        view = batches(client, folder, "GET", f"/{batch}").json()
        if not view["running"]:
            return view
        time.sleep(0.05)
    raise AssertionError("the batch did not finish")


def test_run_battle_deterministic_and_counted() -> None:
    content = content_of(load_catalog(DEFAULT_ROOTS), SCENARIO)
    first = run_battle(content, SCENARIO, 3, BASIC)
    assert first == run_battle(content, SCENARIO, 3, BASIC)
    assert first.seed == 3

    # The same battle played here, its log counted by hand.
    battle = Recorder(load_catalog(DEFAULT_ROOTS), SCENARIO, 3)
    outcome = play_out(battle, controller_named("basic"))
    assert (first.result, first.reason, first.turns) == (
        outcome.result,
        outcome.reason,
        outcome.turns,
    )
    assert first.objectives == list(outcome.objectives)
    dealt: Counter[str] = Counter()
    taken: Counter[str] = Counter()
    by_skill: Counter[str] = Counter()
    knocked_out: Counter[str] = Counter()
    for event in battle.state.log:
        if event.kind == EventKind.DAMAGE:
            amount = event.data["amount"]
            taken[event.subject] += amount
            if event.cause is not None:
                dealt[event.cause] += amount
            by_skill[event.hit.skill if event.hit else "other"] += amount
        elif event.kind == EventKind.KNOCKED_OUT:
            knocked_out[event.subject] += 1
    assert sum(taken.values()) > 0
    assert first.damage_taken == dict(taken)
    assert first.damage_dealt == dict(dealt)
    assert first.damage_by_skill == dict(by_skill)
    assert first.kos == dict(knocked_out)
    assert first.replay == battle.replay().model_dump(mode="json")


def test_batch_runs_and_summarises(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=10)
    view = wait_finished(client, folder, batch)
    assert view["id"] == batch
    assert view["scenario"] == SCENARIO
    assert view["seeds"] == {"first": 1, "count": 10}
    assert view["controllers"] == BASIC
    assert (view["done"], view["total"]) == (10, 10)
    assert view["cancelled"] is False
    assert [b["seed"] for b in view["battles"]] == list(range(1, 11))
    assert all(set(b) == {"seed", "result", "reason", "turns"} for b in view["battles"])
    summary = view["summary"]
    assert sum(summary["results"].values()) == 100
    assert set(summary["results"]) == {"victory", "draw", "defeat", "interrupted"}
    wins = sum(b["result"] == "victory" for b in view["battles"])
    assert summary["results"]["victory"] == wins * 10.0
    turns = [b["turns"] for b in view["battles"]]
    assert summary["turns"]["mean"] == sum(turns) / 10
    assert sum(summary["turns"]["counts"].values()) == 10
    assert summary["names"]["pippo"] == "Pippo"
    assert sum(summary["damage_taken"].values()) > 0
    assert set(summary["damage_dealt"]) <= set(summary["names"])


def test_events_stream(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=6)
    with client.stream(
        "GET", f"/api/batches/{batch}/events", params={"project": str(folder)}
    ) as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())
    events = [
        (block.splitlines()[0], json.loads(block.splitlines()[1][len("data: ") :]))
        for block in text.strip().split("\n\n")
    ]
    names = [name for name, _ in events]
    assert names[-1] == "event: finished"
    assert set(names[:-1]) == {"event: progress"}
    assert events[-1][1] == {"cancelled": False}
    assert events[-2][1] == {"done": 6, "total": 6}
    done = [data["done"] for name, data in events[:-1]]
    assert done == sorted(done)


def test_manual_controller_422(client: TestClient) -> None:
    folder = open_sampler(client)
    response = batches(client, folder, "POST", json=body(controllers=MANUAL))
    assert response.status_code == 422
    assert response.json()["error"]["field"] == "controllers.player"
    unknown = {"player": "basic", "opponent": "nobody"}
    response = batches(client, folder, "POST", json=body(controllers=unknown))
    assert response.json()["error"]["field"] == "controllers.opponent"
    assert batches(client, folder, "POST", json=body(count=0)).status_code == 422
    assert batches(client, folder, "POST", json=body(count=1001)).status_code == 422
    missing = batches(client, folder, "POST", json=body(scenario="nope"))
    assert missing.status_code == 404


def test_other_project_409(client: TestClient) -> None:
    folder = open_sampler(client)
    response = client.post(
        "/api/batches", params={"project": str(folder / "x")}, json=body()
    )
    assert response.status_code == 409


def test_cancel_then_restart(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=1000)
    cancelled = batches(client, folder, "DELETE", f"/{batch}")
    assert cancelled.status_code == 200
    view = cancelled.json()
    assert view["cancelled"] is True
    assert view["running"] is False
    assert view["done"] < 1000
    assert len(view["battles"]) == view["done"]
    # The pool shuts down without leaving processes behind.
    deadline = time.monotonic() + 30
    while multiprocessing.active_children() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert multiprocessing.active_children() == []
    assert batches(client, folder, "GET", f"/{batch}").json()["done"] == view["done"]

    again = started(client, folder, count=3)
    assert again != batch
    assert wait_finished(client, folder, again)["done"] == 3


def test_same_scenario_replaces(client: TestClient) -> None:
    folder = open_sampler(client)
    first = started(client, folder, count=5)
    second = started(client, folder, count=5, first=100)
    assert batches(client, folder, "GET", f"/{first}").status_code == 404
    assert wait_finished(client, folder, second)["seeds"]["first"] == 100
    other = started(client, folder, count=2, scenario="duel")
    assert wait_finished(client, folder, other)["done"] == 2
    assert batches(client, folder, "GET", f"/{second}").status_code == 200


def test_export(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=3)
    view = wait_finished(client, folder, batch)
    response = batches(client, folder, "GET", f"/{batch}/export")
    assert response.status_code == 200
    assert response.headers["content-disposition"] == (
        f'attachment; filename="batch-{SCENARIO}.json"'
    )
    assert response.json() == view


def test_open_battle_of_batch(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=3)
    view = wait_finished(client, folder, batch)
    seed = 2
    opened = batches(client, folder, "POST", f"/{batch}/battles/{seed}/open")
    assert opened.status_code == 200, opened.text
    battle = opened.json()
    assert battle["origin"] == f"Batch {SCENARIO}, seed {seed}"
    assert battle["seed"] == seed
    assert battle["controllers"] == MANUAL
    assert battle["cursor"] == 0
    assert battle["total"] > 0
    row = next(b for b in view["battles"] if b["seed"] == seed)
    assert battle["total"] >= row["turns"]
    got = client.get(f"/api/battles/{battle['id']}", params={"project": str(folder)})
    assert got.status_code == 200
    missing = batches(client, folder, "POST", f"/{batch}/battles/99/open")
    assert missing.status_code == 404


def test_batch_dropped_on_close(client: TestClient) -> None:
    folder = open_sampler(client)
    batch = started(client, folder, count=5)
    response = client.post("/api/projects/example", json={"name": "Other"})
    other = Path(response.json()["path"])
    assert batches(client, other, "GET", f"/{batch}").status_code == 404
    deadline = time.monotonic() + 30
    while multiprocessing.active_children() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert multiprocessing.active_children() == []


def new_batch(count: int = 3, controllers: dict[str, str] = BASIC) -> Batch:
    catalog = load_catalog(DEFAULT_ROOTS)
    return Batch(
        content_of(catalog, SCENARIO), SCENARIO, 1, count, controllers, {"a": "A"}
    )


def follow(batch: Batch) -> list[tuple[str, dict]]:
    """Reads the events of a batch to the end, from a thread that cannot hang the test."""
    events: list[tuple[str, dict]] = []
    thread = threading.Thread(target=lambda: events.extend(batch.events()), daemon=True)
    thread.start()
    thread.join(30)
    assert not thread.is_alive(), "the stream of events did not end"
    return events


def test_failing_battle_stops_the_batch() -> None:
    batch = new_batch(controllers={"player": "nobody", "opponent": "basic"})
    batch.start()
    events = follow(batch)
    assert events[-1] == ("finished", {"cancelled": True})
    assert batch.error is not None
    assert "failed" in batch.error
    assert batch.done == 0
    assert not batch.running


def test_pool_that_cannot_start_ends_the_stream(monkeypatch) -> None:
    def broken(*args, **kwargs):
        raise OSError("no processes")

    monkeypatch.setattr(batch_module, "ProcessPoolExecutor", broken)
    batch = new_batch()
    batch.start()
    assert follow(batch)[-1] == ("finished", {"cancelled": True})
    assert batch.error is not None
    assert "no processes" in batch.error


def test_cancel_while_submitting(monkeypatch) -> None:
    batch = new_batch()

    class CancellingPool(ProcessPoolExecutor):
        def submit(self, *args, **kwargs):
            batch.cancel()
            return super().submit(*args, **kwargs)

    monkeypatch.setattr(batch_module, "ProcessPoolExecutor", CancellingPool)
    batch.start()
    assert follow(batch)[-1] == ("finished", {"cancelled": True})
    assert batch.error is None
    assert batch.done == 0


def test_batches_cancelled_when_the_server_stops(settings: Settings) -> None:
    app = create_app(settings)
    with local_client(app) as client:
        folder = open_sampler(client)
        batch_id = started(client, folder, count=1000)
        batch = app.state.workspace.batches.get(batch_id)
        assert batch.running
    assert batch.cancelled
    assert not batch.running
