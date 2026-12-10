"""Numbers fixed by the rules of the engine.

They are the same for every battle: no content file can change them.
"""

THRESHOLD = 1000
"""Timeline value a unit has to reach in order to take a turn."""

ROLL_MIN = 95
"""Lowest damage roll, as a percentage of the computed damage."""

ROLL_MAX = 105
"""Highest damage roll, as a percentage of the computed damage."""

CRIT_MULTIPLIER = 250
"""Damage of a critical hit, as a percentage of the normal damage."""

EFFECT_CAP = 1000
"""Maximum number of effects a single command can resolve."""

COMMAND_CAP = 100
"""Maximum number of commands a unit can issue in a single turn."""

DEFAULT_TURN_LIMIT = 1000
"""Turn limit of a battle whose scenario does not set one."""

FORMAT_VERSION = 2
"""Version of the file format of contents and replays."""
