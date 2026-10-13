"""Reading and writing scenarios as JSON files, one file per scenario.

The format is described in docs/scenarios.md (schema 1). Units reference
skills and passives by id; those live in their own files. The pydantic
models check the shape of a file; obstacles are checked while building the
board; the other rules between fields (units on the board, distinct cells,
known skills and passives, zones...) are those of scenarios.scenario_problems.
"""

import json
from collections.abc import Collection, Iterable
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.content.files import (
    CONTENT_ROOT,
    ID_PATTERN,
    USER_ROOT,
    ContentFileError,
    check_id_matches_file,
    load_catalog,
    read_text,
    validation_error,
    write_text,
)
from src.content.scenarios import ScenarioDef, UnitSetup, scenario_problems
from src.sim.board import Board, BoardPosition
from src.sim.config import (
    DEFAULT_AP_PER_TURN,
    DEFAULT_CRIT_CHANCE,
    DEFAULT_MAX_AP,
    DEFAULT_STARTING_AP,
)
from src.sim.unit import Team, UnitStats
from src.sim.zones import ZonePlacement

SCHEMA_VERSION = 1
"""Version of the scenario file format written and accepted by this module."""

CONTENT_SCENARIOS_DIR = CONTENT_ROOT / "scenarios"
"""Curated scenarios of the project, under version control."""

USER_SCENARIOS_DIR = USER_ROOT / "scenarios"
"""Scenarios created or modified by the editor, not under version control."""

DEFAULT_SCENARIO_ID = "two_vs_two"
"""The scenario the CLI and the lab start with."""


class _FileModel(BaseModel):
    """Base of the file models: unknown fields and type conversions are errors."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class PositionFile(_FileModel):
    """A "position" object: a cell of the grid."""

    x: int
    y: int


class BoardFile(_FileModel):
    """The "board" object: the size of the grid and its obstacles.

    obstacles may be absent, and then is empty.
    """

    width: int
    height: int
    obstacles: list[PositionFile] = []


class StatsFile(_FileModel):
    """A "stats" object; see UnitStats.

    max_ap may be absent, and then equals DEFAULT_MAX_AP; ap_per_turn may be
    absent, and then equals DEFAULT_AP_PER_TURN; each resistance may be
    absent, and then is 0; crit_chance may be absent, and then equals
    DEFAULT_CRIT_CHANCE.
    """

    max_hp: int
    movement_range: int
    attack: int
    defence: int
    speed: int
    max_ap: int = DEFAULT_MAX_AP
    ap_per_turn: int = DEFAULT_AP_PER_TURN
    fire_resistance: int = 0
    ice_resistance: int = 0
    lightning_resistance: int = 0
    wind_resistance: int = 0
    crit_chance: int = DEFAULT_CRIT_CHANCE


class UnitFile(_FileModel):
    """An object of the "units" list; see UnitSetup.

    current_hp may be absent, and then equals stats.max_hp; current_ap may be
    absent, and then equals DEFAULT_STARTING_AP, or stats.max_ap if lower;
    boss may be absent, and then is false; skills and passives may be absent,
    and then are empty.
    """

    id: str = Field(pattern=ID_PATTERN)
    team: Team
    position: PositionFile
    stats: StatsFile
    current_hp: int | None = None
    current_ap: int | None = None
    boss: bool = False
    skills: list[str] = []
    passives: list[str] = []

    @classmethod
    def from_setup(cls, unit: UnitSetup) -> Self:
        """Describe a unit setup, with every field."""
        stats = unit.base_stats
        return cls(
            id=unit.id,
            team=unit.team,
            position=PositionFile(x=unit.position.x, y=unit.position.y),
            stats=StatsFile(
                max_hp=stats.max_hp,
                movement_range=stats.movement_range,
                attack=stats.attack,
                defence=stats.defence,
                speed=stats.speed,
                max_ap=stats.max_ap,
                ap_per_turn=stats.ap_per_turn,
                fire_resistance=stats.fire_resistance,
                ice_resistance=stats.ice_resistance,
                lightning_resistance=stats.lightning_resistance,
                wind_resistance=stats.wind_resistance,
                crit_chance=stats.crit_chance,
            ),
            current_hp=unit.current_hp,
            current_ap=unit.current_ap,
            boss=unit.boss,
            skills=list(unit.skill_ids),
            passives=list(unit.passive_ids),
        )


class ZonePlacementFile(_FileModel):
    """An object of the "zones" list; see ZonePlacement.

    turns may be absent, and then the zone has no turn limit.
    """

    position: PositionFile
    zone: str = Field(pattern=ID_PATTERN)
    turns: int | None = Field(default=None, ge=1)


class ScenarioFile(_FileModel):
    """The content of a scenario file; see ScenarioDef.

    zones may be absent, and then is empty.
    """

    schema_version: Literal[1] = Field(alias="schema")
    id: str = Field(pattern=ID_PATTERN)
    name: str = Field(min_length=1)
    description: str = ""
    board: BoardFile
    units: list[UnitFile] = Field(min_length=1)
    zones: list[ZonePlacementFile] = []

    @classmethod
    def from_def(cls, scenario: ScenarioDef) -> Self:
        """Describe a scenario definition, with every field.

        Raises:
            ValidationError: If an id is not allowed in the format.
        """
        return cls(
            schema=SCHEMA_VERSION,
            id=scenario.id,
            name=scenario.name,
            description=scenario.description,
            board=BoardFile(
                width=scenario.board.width,
                height=scenario.board.height,
                obstacles=[
                    PositionFile(x=p.x, y=p.y)
                    for p in sorted(scenario.board.obstacles, key=lambda p: (p.y, p.x))
                ],
            ),
            units=[UnitFile.from_setup(unit) for unit in scenario.units],
            zones=[
                ZonePlacementFile(
                    position=PositionFile(x=zone.position.x, y=zone.position.y),
                    zone=zone.zone_id,
                    turns=zone.turns,
                )
                for zone in scenario.zones
            ],
        )


def load_scenario(
    path: Path,
    skill_ids: Collection[str] | None = None,
    zone_ids: Collection[str] | None = None,
    passive_ids: Collection[str] | None = None,
) -> ScenarioDef:
    """Read a scenario definition from a file.

    Args:
        path: A .json file in the scenario format; its name without extension
            must be the scenario's id.
        skill_ids: IDs of the available skills; when given, unknown skills
            are errors.
        zone_ids: IDs of the available zones; when given, unknown zones are
            errors.
        passive_ids: IDs of the available passives; when given, unknown
            passives are errors.

    Returns:
        The scenario definition.

    Raises:
        ContentFileError: If the file cannot be read, does not follow the
            format or breaks a scenario rule; the message gives the file,
            the field and the reason.
    """
    return _scenario_from_text(read_text(path), path, skill_ids, zone_ids, passive_ids)


def scenario_from_data(
    data: Any,
    path: Path,
    skill_ids: Collection[str] | None = None,
    zone_ids: Collection[str] | None = None,
    passive_ids: Collection[str] | None = None,
) -> ScenarioDef:
    """Build a scenario definition from decoded file content, such as a draft.

    The checks and messages are the same as for a file read from disk.

    Args:
        data: JSON-compatible content in the scenario format.
        path: The file the content is meant for; its name must match the id.
        skill_ids: IDs of the available skills; when given, unknown skills
            are errors.
        zone_ids: IDs of the available zones; when given, unknown zones are
            errors.
        passive_ids: IDs of the available passives; when given, unknown
            passives are errors.

    Returns:
        The scenario definition.

    Raises:
        ContentFileError: If the content breaks the format or a rule.
    """
    return _scenario_from_text(json.dumps(data), path, skill_ids, zone_ids, passive_ids)


def _scenario_from_text(
    text: str,
    path: Path,
    skill_ids: Collection[str] | None,
    zone_ids: Collection[str] | None,
    passive_ids: Collection[str] | None,
) -> ScenarioDef:
    """Parse and check the text of a scenario file; see load_scenario."""
    try:
        file = ScenarioFile.model_validate_json(text)
    except ValidationError as error:
        raise validation_error(path, error) from error
    check_id_matches_file(path, file.id)

    units = []
    for index, unit in enumerate(file.units):
        try:
            stats = UnitStats(**unit.stats.model_dump())
        except ValueError as error:
            raise ContentFileError(path, f"units[{index}].stats", str(error)) from error
        units.append(
            UnitSetup(
                id=unit.id,
                team=unit.team,
                position=BoardPosition(unit.position.x, unit.position.y),
                base_stats=stats,
                current_hp=stats.max_hp if unit.current_hp is None else unit.current_hp,
                current_ap=(
                    min(DEFAULT_STARTING_AP, stats.max_ap)
                    if unit.current_ap is None
                    else unit.current_ap
                ),
                boss=unit.boss,
                skill_ids=tuple(unit.skills),
                passive_ids=tuple(unit.passives),
            )
        )
    scenario = ScenarioDef(
        id=file.id,
        name=file.name,
        description=file.description,
        board=_board_from_file(file.board, path),
        units=tuple(units),
        zones=tuple(
            ZonePlacement(
                position=BoardPosition(zone.position.x, zone.position.y),
                zone_id=zone.zone,
                turns=zone.turns,
            )
            for zone in file.zones
        ),
    )
    if problems := scenario_problems(scenario, skill_ids, zone_ids, passive_ids):
        raise ContentFileError(path, problems[0].field, problems[0].reason)
    return scenario


def _board_from_file(board: BoardFile, path: Path) -> Board:
    """Build the board of a scenario file, checking its obstacles.

    Args:
        board: The "board" object of the file.
        path: The file, for the error messages.

    Returns:
        The board.

    Raises:
        ContentFileError: If an obstacle lies outside the board or repeats
            an earlier one.
    """
    first_at: dict[BoardPosition, int] = {}
    for index, obstacle in enumerate(board.obstacles):
        field = f"board.obstacles[{index}]"
        position = BoardPosition(obstacle.x, obstacle.y)
        if not (0 <= position.x < board.width and 0 <= position.y < board.height):
            raise ContentFileError(
                path,
                field,
                f"({position.x}, {position.y}) is outside the "
                f"{board.width} x {board.height} board",
            )
        if position in first_at:
            raise ContentFileError(
                path, field, f"same cell as board.obstacles[{first_at[position]}]"
            )
        first_at[position] = index
    return Board(board.width, board.height, frozenset(first_at))


def scenario_to_data(scenario: ScenarioDef) -> dict[str, Any]:
    """Describe a scenario definition as file content, with every field.

    Raises:
        ValidationError: If an id is not allowed in the format.
    """
    return ScenarioFile.from_def(scenario).model_dump(mode="json", by_alias=True)


def save_scenario(scenario: ScenarioDef, directory: Path) -> Path:
    """Write a scenario definition to <directory>/<id>.json, replacing any file.

    Args:
        scenario: The scenario definition.
        directory: Where to write the file; created if missing.

    Returns:
        The path of the written file.

    Raises:
        ContentFileError: If the scenario cannot be described in the format,
            for instance because an id cannot be used as a file name.
    """
    path = directory / f"{scenario.id}.json"
    try:
        file = ScenarioFile.from_def(scenario)
    except ValidationError as error:
        raise validation_error(path, error) from error
    write_text(path, file.model_dump_json(by_alias=True, indent=2))
    return path


def load_scenario_catalog(
    directories: Iterable[Path],
    skill_ids: Collection[str] | None = None,
    zone_ids: Collection[str] | None = None,
    passive_ids: Collection[str] | None = None,
) -> tuple[list[ScenarioDef], list[ContentFileError]]:
    """Read every scenario file in some directories, collecting errors.

    See files.load_catalog for the order and the handling of duplicate ids.

    Args:
        directories: The directories to read.
        skill_ids: IDs of the available skills; when given, scenarios with
            unknown skills are errors.
        zone_ids: IDs of the available zones; when given, scenarios with
            unknown zones are errors.
        passive_ids: IDs of the available passives; when given, scenarios
            with unknown passives are errors.

    Returns:
        The valid scenarios and the errors of the other files.
    """
    return load_catalog(
        directories,
        lambda path: load_scenario(path, skill_ids, zone_ids, passive_ids),
    )
