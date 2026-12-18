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

import uuid
from typing import Literal

from src.engine.catalog import Catalog
from src.engine.commands import IllegalCommand
from src.engine.constants import COMMAND_CAP
from src.engine.controller import CONTROLLERS, controller_named
from src.engine.defs.base import Team
from src.engine.defs.commands import Command
from src.engine.replay import Recorder
from src.engine.state import BattleState
from src.studio.errors import StudioError

MANUAL = "manual"
"""The controller of a team whose commands the user gives."""

Due = Literal["manual", "controller", "over"]
"""Who gives the next command: the user, a controller, or no one (battle over)."""


class BattleSession:
    """A battle being played, with its history.

    Attributes:
        id: Identifier of the session, unique in the studio.
        scenario: Id of the scenario being fought.
        seed: Seed of the dice.
        controllers: The controller of each team: `MANUAL` or a name of
            `CONTROLLERS`.
    """

    def __init__(
        self,
        catalog: Catalog,
        scenario: str,
        seed: int,
        controllers: dict[Team, str],
    ) -> None:
        """Starts the battle.

        Args:
            catalog: Definitions the battle uses; the session keeps it, so a
                later change of the project's files does not reach the battle.
            scenario: Id of a scenario of the catalog that can be played.
            seed: Seed of the dice.
            controllers: The controller of every team.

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
        self._catalog = catalog
        self._recorder = Recorder(catalog, scenario, seed)
        self._commands: list[Command] = []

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
            self._recorder.execute(command)
        except IllegalCommand as refused:
            raise StudioError(refused.reason, status=422) from refused
        self._commands = self._recorder.commands

    def step(self) -> None:
        """Carries out one command: the next of the history, or a controller's.

        Raises:
            StudioError: If the battle is over, or the team in turn is manual
                and the history has no command left (status 409); if the
                controller fails (status 500, naming it) the session stays
                as it was.
        """
        if self.due == "over":
            raise StudioError("The battle is over", status=409)
        if self.cursor < self.total:
            self._recorder.execute(self._commands[self.cursor])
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
            StudioError: If the index is outside the history (status 422).
        """
        if not 0 <= index <= self.total:
            raise StudioError(
                f"There is no point {index} in a history of {self.total} commands",
                status=422,
                field="index",
            )
        recorder = Recorder(self._catalog, self.scenario, self.seed)
        for command in self._commands[:index]:
            recorder.execute(command)
        self._recorder = recorder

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
            self._recorder.execute(command)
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
