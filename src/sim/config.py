"""Engine-wide constants."""

BASE_DELAY = 100_000
"""Timeline ticks between two turns of a unit with speed 1.

A unit waits BASE_DELAY // speed ticks after each of its turns.
"""

BASE_DAMAGE_MULTIPLIER = 100
"""Base value of the outgoing_damage and incoming_damage statistics: 100%."""

DEFAULT_MAX_AP = 10
"""Maximum action points of a unit whose statistics do not set them."""

DEFAULT_AP_PER_TURN = 1
"""Action points regained at the start of each turn by a unit whose statistics
do not set them."""
