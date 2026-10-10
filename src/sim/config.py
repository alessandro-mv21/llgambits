"""Engine-wide constants."""

BASE_DELAY = 100_000
"""Timeline ticks between two turns of a unit with speed 1.

A unit waits BASE_DELAY // speed ticks after each of its turns.
"""

BASE_DAMAGE_MULTIPLIER = 100
"""Base value of the outgoing_damage and incoming_damage statistics: 100%."""

DEFAULT_MAX_AP = 10
"""Maximum action points of a unit whose statistics do not set them."""

DEFAULT_STARTING_AP = 3
"""Action points at the start of the battle of a unit whose scenario does not
set them, or its max_ap if lower."""

DEFAULT_AP_PER_TURN = 1
"""Action points regained at the start of each turn by a unit whose statistics
do not set them."""

DEFAULT_SEED = 42
"""Seed of the random draws of a battle started without one."""

ROLL_MIN = 95
"""Lowest damage roll of a direct hit, as a percentage of its damage."""

ROLL_MAX = 105
"""Highest damage roll of a direct hit, as a percentage of its damage."""

DEFAULT_CRIT_CHANCE = 10
"""Percentage chance of a critical direct hit of a unit whose statistics do
not set it."""

CRIT_MULTIPLIER = 250
"""Percentage applied to the damage of a critical direct hit."""
