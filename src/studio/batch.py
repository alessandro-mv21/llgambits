"""Batches: the same scenario played many times, in worker processes.

A batch plays a scenario once for each seed of a range, both teams driven by
registered controllers (`src.engine.controller.CONTROLLERS`), and adds up what
the engine's logs say: results, turns, damage and knock-outs. The studio decides
nothing: every figure is counted from the events of the battles.

Battles run in a pool of worker processes (the `spawn` context, so a worker
starts clean whatever threads the server has), one task per battle. A task takes
and returns plain data, `run_battle`'s arguments and `BattleResult`, so the
pool needs nothing of the server. A background thread of the batch submits the
tasks and the batch collects their results as they finish; requests only read
what has been collected, and `events` lets a request wait for news.
"""

import os
import threading
import uuid
from collections import Counter
from collections.abc import Iterator
from concurrent.futures import Future, ProcessPoolExecutor
from multiprocessing import get_context
from typing import Any, cast

from pydantic import BaseModel

from src.engine.controller import controller_named, play_out
from src.engine.defs.base import Result, Team
from src.engine.defs.commands import Command
from src.engine.events import EventKind
from src.engine.replay import Recorder, catalog_of
from src.engine.state import BattleState
from src.studio.errors import StudioError


class BattleResult(BaseModel):
    """What one battle of a batch came to.

    The keys of the damage and knock-out maps are unit ids; a unit that did
    not deal, take or suffer anything is not in them.

    Attributes:
        seed: Seed of the dice of the battle.
        result: Result, from the point of view of the player.
        reason: Why the battle ended.
        turns: Turns started in the battle.
        objectives: Ids of the objectives that held.
        damage_dealt: Damage amounts by the unit that caused them.
        damage_taken: Damage amounts by the unit that took them.
        damage_by_skill: Damage amounts by the skill of the hit; damage that
            belongs to no hit counts under `other`.
        kos: Times each unit was knocked out.
        replay: The replay of the battle, as the JSON data of a `Replay`.
    """

    seed: int
    result: Result
    reason: str
    turns: int
    objectives: list[str]
    damage_dealt: dict[str, int]
    damage_taken: dict[str, int]
    damage_by_skill: dict[str, int]
    kos: dict[str, int]
    replay: dict[str, Any]


def run_battle(
    content: dict[str, Any], scenario: str, seed: int, controllers: dict[str, str]
) -> BattleResult:
    """Plays one battle to its end and counts its events.

    This is the task of the worker processes, so it takes and returns only
    plain data.

    Args:
        content: The `content` of a replay: the scenario and what it refers to.
        scenario: Id of the scenario in `content`.
        seed: Seed of the dice.
        controllers: The controller name of each team, by `Team` value.

    Returns:
        The result of the battle and the statistics of its log.

    Raises:
        KeyError: If a controller name is not registered.
    """
    decide = {Team(team): controller_named(name) for team, name in controllers.items()}

    def controller(state: BattleState) -> Command:
        assert state.turn is not None, "a command is asked for during a turn"
        return decide[state.units[state.turn.unit].team](state)

    battle = Recorder(catalog_of(content), scenario, seed)
    play_out(battle, controller)
    dealt: Counter[str] = Counter()
    taken: Counter[str] = Counter()
    by_skill: Counter[str] = Counter()
    knocked_out: Counter[str] = Counter()
    for event in battle.state.log:
        if event.kind == EventKind.DAMAGE:
            amount = cast("int", event.data["amount"])
            assert event.subject is not None
            taken[event.subject] += amount
            if event.cause is not None:
                dealt[event.cause] += amount
            by_skill[event.hit.skill if event.hit else "other"] += amount
        elif event.kind == EventKind.KNOCKED_OUT:
            assert event.subject is not None
            knocked_out[event.subject] += 1
    replay = battle.replay()
    outcome = replay.outcome
    assert outcome is not None, "play_out ends the battle"
    return BattleResult(
        seed=seed,
        result=outcome.result,
        reason=outcome.reason,
        turns=outcome.turns,
        objectives=outcome.objectives,
        damage_dealt=dict(dealt),
        damage_taken=dict(taken),
        damage_by_skill=dict(by_skill),
        kos=dict(knocked_out),
        replay=replay.model_dump(mode="json"),
    )


class Results(BaseModel):
    """How the battles of a batch ended, in percent of the battles.

    Attributes:
        victory: Percent of victories, to one decimal.
        draw: Percent of draws.
        defeat: Percent of defeats.
        interrupted: Percent of battles interrupted by a cap.
    """

    victory: float
    draw: float
    defeat: float
    interrupted: float


class Turns(BaseModel):
    """How long the battles of a batch lasted.

    Attributes:
        mean: Mean number of turns per battle.
        counts: How many battles lasted each number of turns, by turns.
    """

    mean: float
    counts: dict[int, int]


class Summary(BaseModel):
    """The statistics of the battles of a batch that have finished.

    Means are per battle over all of them, so a unit that took no damage in a
    battle counts 0 there; they are rounded to two decimals.

    Attributes:
        names: The name of every unit, by id.
        results: How the battles ended.
        turns: How long they lasted.
        damage_dealt: Mean damage dealt, by unit id.
        damage_taken: Mean damage taken, by unit id.
        damage_by_skill: Mean damage, by skill id (`other` for damage that
            belongs to no hit).
        kos: Mean times knocked out, by unit id.
        objectives: In how many battles each objective held, by objective id.
    """

    names: dict[str, str]
    results: Results
    turns: Turns
    damage_dealt: dict[str, float]
    damage_taken: dict[str, float]
    damage_by_skill: dict[str, float]
    kos: dict[str, float]
    objectives: dict[str, int]


def _mean(total: float, battles: int) -> float:
    return round(total / battles, 2) if battles else 0.0


def _means(maps: list[dict[str, int]]) -> dict[str, float]:
    """Gives the mean of each key over all the maps, a missing key counting 0."""
    totals: Counter[str] = Counter()
    for amounts in maps:
        totals.update(amounts)
    return {key: _mean(total, len(maps)) for key, total in sorted(totals.items())}


def summarise(results: list[BattleResult], names: dict[str, str]) -> Summary:
    """Adds up the results of the battles of a batch.

    Args:
        results: The finished battles.
        names: The name of every unit, by id.

    Returns:
        The summary; with no battles, every figure is empty or 0.
    """
    count = len(results)
    ended = Counter(result.result for result in results)
    percent = {
        result: round(100 * ended[result] / count, 1) if count else 0.0
        for result in Result
    }
    durations = Counter(result.turns for result in results)
    objectives: Counter[str] = Counter()
    for result in results:
        objectives.update(set(result.objectives))
    return Summary(
        names=names,
        results=Results(
            victory=percent[Result.VICTORY],
            draw=percent[Result.DRAW],
            defeat=percent[Result.DEFEAT],
            interrupted=percent[Result.INTERRUPTED],
        ),
        turns=Turns(
            mean=_mean(sum(result.turns for result in results), count),
            counts=dict(sorted(durations.items())),
        ),
        damage_dealt=_means([result.damage_dealt for result in results]),
        damage_taken=_means([result.damage_taken for result in results]),
        damage_by_skill=_means([result.damage_by_skill for result in results]),
        kos=_means([result.kos for result in results]),
        objectives=dict(sorted(objectives.items())),
    )


class Batch:
    """A scenario being played once for each seed of a range.

    Attributes:
        id: Identifier of the batch, unique in the studio.
        scenario: Id of the scenario.
        first: First seed.
        count: Number of battles; the seeds are `first` to `first + count - 1`.
        controllers: The controller name of each team, by `Team` value.
        names: The name of every unit of the scenario, by id.
        error: Why the batch stopped by itself, in words; None if it did not.
    """

    def __init__(
        self,
        content: dict[str, Any],
        scenario: str,
        first: int,
        count: int,
        controllers: dict[str, str],
        names: dict[str, str],
    ) -> None:
        """Creates the batch; `start` sets it going.

        Args:
            content: The `content` of a replay: the scenario and what it refers
                to, which the batch keeps whatever happens to the project.
            scenario: Id of the scenario.
            first: First seed.
            count: Number of battles.
            controllers: The controller name of each team, by `Team` value.
            names: The name of every unit of the scenario, by id.
        """
        self.id = uuid.uuid4().hex
        self.scenario = scenario
        self.first = first
        self.count = count
        self.controllers = controllers
        self.names = names
        self.error: str | None = None
        self._content = content
        self._changed = threading.Condition()
        self._results: dict[int, BattleResult] = {}
        self._settled = 0
        self._running = True
        self._cancelled = False
        self._pool: ProcessPoolExecutor | None = None

    def start(self) -> None:
        """Sets the battles going in the background."""
        threading.Thread(target=self._run, daemon=True).start()

    @property
    def done(self) -> int:
        """Number of battles finished and kept."""
        with self._changed:
            return len(self._results)

    @property
    def running(self) -> bool:
        """Whether the batch is still playing battles."""
        with self._changed:
            return self._running

    @property
    def cancelled(self) -> bool:
        """Whether the batch stopped before playing every battle."""
        with self._changed:
            return self._cancelled

    def results(self) -> list[BattleResult]:
        """Gives the battles finished so far, in seed order."""
        with self._changed:
            return [self._results[seed] for seed in sorted(self._results)]

    def result(self, seed: int) -> BattleResult:
        """Gives the finished battle of a seed.

        Raises:
            StudioError: If the batch has no finished battle with that seed
                (status 404).
        """
        with self._changed:
            found = self._results.get(seed)
        if found is None:
            raise StudioError(f"No finished battle with seed {seed}", status=404)
        return found

    def cancel(self) -> None:
        """Stops the batch: the battles not yet started are not played.

        The battles being played when it is called are given up on, not waited
        for; what had finished is kept. Does nothing if the batch is over.
        """
        pool = self._stop()
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)

    def events(self) -> Iterator[tuple[str, dict[str, Any]]]:
        """Follows the batch until it is over.

        Yields:
            `("progress", {"done", "total"})` each time the number of finished
            battles changes (first of all, with the current one), then
            `("finished", {"cancelled"})` once the batch is over.
        """
        last = -1
        while True:
            with self._changed:
                while len(self._results) == last and self._running:
                    self._changed.wait()
                done, running = len(self._results), self._running
                cancelled = self._cancelled
            if done != last:
                last = done
                yield "progress", {"done": done, "total": self.count}
            if not running:
                yield "finished", {"cancelled": cancelled}
                return

    def _stop(self, error: str | None = None) -> ProcessPoolExecutor | None:
        """Marks the batch cancelled; gives its pool, None if it was over already."""
        with self._changed:
            return self._stop_locked(error)

    def _stop_locked(self, error: str | None) -> ProcessPoolExecutor | None:
        """Does what `_stop` says; the caller holds the lock of `_changed`."""
        if not self._running:
            return None
        self._running = False
        self._cancelled = True
        if error is not None:
            self.error = error
        self._changed.notify_all()
        return self._pool

    def _run(self) -> None:
        """Submits a task per seed, then waits until all are settled.

        Whatever goes wrong, the batch ends up not running, so that whoever
        follows it is not left waiting.
        """
        pool = None
        try:
            workers = min(max(1, (os.cpu_count() or 2) - 1), self.count)
            pool = ProcessPoolExecutor(workers, mp_context=get_context("spawn"))
            with self._changed:
                self._pool = pool
            for seed in range(self.first, self.first + self.count):
                if not self.running:
                    break
                future = pool.submit(
                    run_battle, self._content, self.scenario, seed, self.controllers
                )
                future.add_done_callback(lambda f, seed=seed: self._collect(seed, f))
            with self._changed:
                self._changed.wait_for(
                    lambda: not self._running or self._settled == self.count
                )
                if self._running:
                    self._running = False
                    self._changed.notify_all()
        except Exception as error:  # noqa: BLE001 - any failure must end the stream
            # Nothing is recorded if the batch was stopped already: a pool shut
            # down by `cancel` refuses the next task.
            self._stop(f"The batch could not run: {error!r}")
        finally:
            if pool is not None:
                pool.shutdown(wait=True, cancel_futures=True)

    def _collect(self, seed: int, future: Future[BattleResult]) -> None:
        """Keeps the result of a battle that has settled, if the batch still wants it."""
        failure = None
        result = None
        if not future.cancelled():
            if (error := future.exception()) is not None:
                failure = f"The battle of seed {seed} failed: {error!r}"
            else:
                result = future.result()
        with self._changed:
            self._settled += 1
            if result is not None and self._running:
                self._results[seed] = result
            # The failure is recorded together with the settling: `_run` waits
            # for the batch to be settled, and must find it stopped by then.
            if failure is not None:
                self._stop_locked(failure)
            self._changed.notify_all()


class Batches:
    """The batches of the open project, by id; one per scenario."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._batches: dict[str, Batch] = {}

    def start(self, batch: Batch) -> None:
        """Keeps a batch and sets it going, replacing the one of its scenario."""
        with self._lock:
            old = [b for b in self._batches.values() if b.scenario == batch.scenario]
            for replaced in old:
                del self._batches[replaced.id]
            self._batches[batch.id] = batch
        for replaced in old:
            replaced.cancel()
        batch.start()

    def get(self, batch_id: str) -> Batch:
        """Finds a batch.

        Raises:
            StudioError: If there is none with that id (status 404).
        """
        with self._lock:
            batch = self._batches.get(batch_id)
        if batch is None:
            raise StudioError("No such batch", status=404)
        return batch

    def drop(self, batch_id: str) -> None:
        """Cancels a batch and forgets it, which must exist (see `get`)."""
        with self._lock:
            batch = self._batches.pop(batch_id, None)
        if batch is None:
            raise StudioError("No such batch", status=404)
        batch.cancel()

    def clear(self) -> None:
        """Cancels and forgets every batch."""
        with self._lock:
            batches = list(self._batches.values())
            self._batches.clear()
        for batch in batches:
            batch.cancel()
