"""Battle sessions: battles played step by step, forwards and backwards.

A session holds a battle of the open project being played from the studio. The
battle is a `Recorder` that stands at the *cursor*, the number of commands
carried out. Beyond the cursor the session may keep commands that were carried
out before the user went back in time: stepping forward carries them out again,
and a new command in the middle of the history replaces them. Going to any
point of the history builds a new battle from the seed and carries out the
first commands again, which gives the same state every time because a battle is
determined by its contents, its seed and its commands.

Every team has a *controller*: `MANUAL`, whose commands come from the user, or
the name of a controller of `src.engine.controller.CONTROLLERS`, which decides
for the unit in turn each time it is asked.
"""

import threading
import uuid
from dataclasses import dataclass
from typing import Literal

from src.engine.battle import Simulation
from src.engine.catalog import Catalog
from src.engine.commands import IllegalCommand
from src.engine.constants import COMMAND_CAP
from src.engine.controller import CONTROLLERS, controller_named
from src.engine.defs.base import Team
from src.engine.defs.commands import Command
from src.engine.events import Event
from src.engine.replay import Recorder, Replay, content_of
from src.engine.state import BattleState
from src.studio.errors import StudioError
from src.studio.project import ProjectState

MANUAL = "manual"
"""The controller of a team whose commands the user gives."""

Due = Literal["manual", "controller", "over"]
"""Who gives the next command: the user, a controller, or no one (battle over)."""


@dataclass(frozen=True)
class LoggedCommand:
    """The events that one command of the history added to the battle's log.

    Attributes:
        command: The command; None for the start of the battle.
        first: Index in the log of the first of `events`.
        events: The events, in order; the start of the battle holds the ones
            before the first command.
    """

    command: Command | None
    first: int
    events: list[Event]


def _refused_by_history(refused: IllegalCommand) -> StudioError:
    """Builds the error for a command of a history that the rules now refuse.

    That happens to a history recorded under other rules or contents, such as
    the one of a replay; the session is left as it was.
    """
    return StudioError(
        f"A command of the history is refused: {refused.reason}", status=422
    )


class BattleSession:
    """A battle being played, with its history.

    Attributes:
        id: Identifier of the session, unique in the studio.
        scenario: Id of the scenario being fought.
        seed: Seed of the dice.
        controllers: The controller of each team: `MANUAL` or a name of
            `CONTROLLERS`.
        origin: Where the battle comes from, as a label for the user; None for
            a battle started from the setup.
        lock: Held by whoever reads or changes the session, so that requests
            handled at the same time do not meet it half changed.
    """

    def __init__(
        self,
        catalog: Catalog,
        scenario: str,
        seed: int,
        controllers: dict[Team, str],
        commands: list[Command] | None = None,
        origin: str | None = None,
    ) -> None:
        """Starts the battle.

        Args:
            catalog: Definitions the battle uses; the session keeps it, so a
                later change of the project's files does not reach the battle.
            scenario: Id of a scenario of the catalog that can be played.
            seed: Seed of the dice.
            controllers: The controller of every team.
            commands: The history the session starts with, which the cursor
                (at 0) has not carried out yet; None for an empty one.
            origin: Where the battle comes from, if not from the setup.

        Raises:
            StudioError: If a controller is neither `MANUAL` nor registered
                (status 422, field `controllers.<team>`).
        """
        for team, name in controllers.items():
            if name != MANUAL and name not in CONTROLLERS:
                raise StudioError(
                    f'No controller named "{name}"',
                    status=422,
                    field=f"controllers.{team.value}",
                )
        self.id = uuid.uuid4().hex
        self.scenario = scenario
        self.seed = seed
        self.controllers = controllers
        self.origin = origin
        self.lock = threading.Lock()
        self._catalog = catalog
        self._content = content_of(catalog, scenario)
        self._commands: list[Command] = list(commands or [])
        self._rebuild(0)

    @property
    def state(self) -> BattleState:
        """The state of the battle at the cursor."""
        return self._recorder.state

    @property
    def cursor(self) -> int:
        """Number of commands carried out."""
        return len(self._recorder.commands)

    @property
    def total(self) -> int:
        """Number of commands of the history, those after the cursor included."""
        return len(self._commands)

    @property
    def due(self) -> Due:
        """Who gives the next command."""
        turn = self.state.turn
        if self.state.outcome is not None or turn is None:
            return "over"
        team = self.state.units[turn.unit].team
        return "manual" if self.controllers[team] == MANUAL else "controller"

    def is_stale(self, project: ProjectState) -> bool:
        """Tells whether the project no longer holds what the battle is made of.

        Args:
            project: The state of the open project.

        Returns:
            True if the scenario can no longer be played, or if it or anything
            it refers to differs from what the battle started with. The battle
            itself keeps its own contents and goes on.
        """
        entry = project.entry("scenarios", self.scenario)
        if entry is None or not entry.playable:
            return True
        return content_of(project.catalog, self.scenario) != self._content

    def replay(self) -> Replay:
        """Takes the replay of the battle up to the cursor.

        Returns:
            The replay of the commands carried out, which are the ones before
            the cursor; the ones after it are not in it.
        """
        return self._recorder.replay()

    def log(self) -> list[LoggedCommand]:
        """Splits the log of the battle at the cursor by the command that wrote it.

        Returns:
            The start of the battle, then each command carried out, with its
            events.
        """
        log = self.state.log
        groups = [LoggedCommand(None, 0, log[: self._marks[0]])]
        for index, command in enumerate(self._recorder.commands):
            first, last = self._marks[index], self._marks[index + 1]
            groups.append(LoggedCommand(command, first, log[first:last]))
        return groups

    def simulate(self, command: Command) -> Simulation:
        """Plays a command on a copy of the battle, which stays as it was.

        Args:
            command: The command of the unit in turn.

        Returns:
            The copy after the command, played with neutral dice, and the
            events the command added to its log.

        Raises:
            StudioError: If the rules refuse it (status 422, the reason as the
                message).
        """
        try:
            return self._recorder.simulate(command)
        except IllegalCommand as refused:
            raise StudioError(refused.reason, status=422) from refused

    def execute(self, command: Command) -> None:
        """Carries out a command given by the user; it becomes the end of the history.

        Whoever is due, a manual team or not, the user may give the command.
        The commands that came after the cursor are discarded, but only once
        the rules have accepted the new one.

        Args:
            command: The command of the unit in turn.

        Raises:
            StudioError: If the rules refuse it (status 422, the reason as the
                message); the session is left as it was.
        """
        try:
            self._carry_out(command)
        except IllegalCommand as refused:
            raise StudioError(refused.reason, status=422) from refused
        self._commands = self._recorder.commands

    def step(self) -> None:
        """Carries out one command: the next of the history, or a controller's.

        Raises:
            StudioError: If the battle is over, or the team in turn is manual
                and the history has no command left (status 409); if the rules
                refuse the next command of the history (status 422); if the
                controller fails (status 500, naming it) the session stays
                as it was.
        """
        if self.due == "over":
            raise StudioError("The battle is over", status=409)
        if self.cursor < self.total:
            try:
                self._carry_out(self._commands[self.cursor])
            except IllegalCommand as refused:
                raise _refused_by_history(refused) from refused
        elif self.due == "manual":
            raise StudioError("It is a manual team's turn", status=409)
        else:
            self._control()

    def run(self) -> None:
        """Steps until the battle is over or the user has to give a command.

        The commands of the history after the cursor are carried out whatever
        the team in turn, then the controllers play. The loop is bounded by the
        most commands a battle can take (as `play_out` does), which the
        engine's own limits guarantee is never reached.

        Raises:
            StudioError: If a controller fails (status 500, naming it); the
                session stays at the last command carried out. Also if the
                battle is not over after that many commands (status 500).
        """
        limit = self.state.scenario.turn_limit * (COMMAND_CAP + 1)
        for _ in range(limit):
            if self._waits_for_the_user():
                return
            self.step()
        if not self._waits_for_the_user():
            raise StudioError(
                f"The battle did not end after {limit} commands", status=500
            )

    def goto(self, index: int) -> None:
        """Moves the cursor to a point of the history, keeping the commands after it.

        Args:
            index: Number of commands to have carried out, from 0 to `total`.

        Raises:
            StudioError: If the index is outside the history, or the rules
                refuse a command of it on the way (status 422); the session
                stays where it was.
        """
        if not 0 <= index <= self.total:
            raise StudioError(
                f"There is no point {index} in a history of {self.total} commands",
                status=422,
                field="index",
            )
        try:
            self._rebuild(index)
        except IllegalCommand as refused:
            raise _refused_by_history(refused) from refused

    def _rebuild(self, index: int) -> None:
        """Builds the battle again from the seed up to a point of the history."""
        recorder = Recorder(self._catalog, self.scenario, self.seed)
        marks = [len(recorder.state.log)]
        for command in self._commands[:index]:
            recorder.execute(command)
            marks.append(len(recorder.state.log))
        self._recorder = recorder
        self._marks = marks

    def _carry_out(self, command: Command) -> None:
        """Carries out a command at the cursor and marks where its events end.

        The rules refuse a command before changing anything, but an unexpected
        error can come after the battle has changed, and then the battle is
        built again at the cursor so that the session is as it was.

        Raises:
            IllegalCommand: If the rules refuse the command.
        """
        cursor = self.cursor
        try:
            self._recorder.execute(command)
        except IllegalCommand:
            raise
        except Exception:
            self._rebuild(cursor)
            raise
        self._marks.append(len(self.state.log))

    def _waits_for_the_user(self) -> bool:
        """Tells whether `run` has nothing to do: over, or a manual team to command."""
        return self.due == "over" or (
            self.cursor == self.total and self.due == "manual"
        )

    def _control(self) -> None:
        """Carries out the command that the controller of the unit in turn gives."""
        turn = self.state.turn
        assert turn is not None, "a controller is due only during a turn"
        name = self.controllers[self.state.units[turn.unit].team]
        try:
            command = controller_named(name)(self.state)
            self._carry_out(command)
        except Exception as error:
            raise StudioError(
                f'Something went wrong: the controller "{name}" failed',
                status=500,
                details=str(error) or repr(error),
            ) from error
        self._commands = self._recorder.commands


class BattleSessions:
    """The sessions of the open project, by id."""

    def __init__(self) -> None:
        self._sessions: dict[str, BattleSession] = {}

    def add(self, session: BattleSession) -> None:
        """Keeps a session."""
        self._sessions[session.id] = session

    def get(self, session_id: str) -> BattleSession:
        """Finds a session.

        Raises:
            StudioError: If there is none with that id (status 404).
        """
        session = self._sessions.get(session_id)
        if session is None:
            raise StudioError("No such battle", status=404)
        return session

    def drop(self, session_id: str) -> None:
        """Forgets a session, which must exist (see `get`)."""
        self.get(session_id)
        del self._sessions[session_id]

    def clear(self) -> None:
        """Forgets every session."""
        self._sessions.clear()
