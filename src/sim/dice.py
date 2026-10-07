"""Random draws of a battle, reproducible from a seed."""

from random import Random

from src.sim.config import ROLL_MAX, ROLL_MIN


class Dice:
    """Source of every random draw of a battle.

    Two battles started with the same seed, given the same commands, draw the
    same values. Copying a battle state copies its dice too, so draws made on
    the copy leave the sequence of the original unchanged.
    """

    def __init__(self, seed: int) -> None:
        """Start the sequence of draws of a seed.

        Args:
            seed: Any integer; the same seed gives the same draws.
        """
        self._random = Random(seed)

    def damage_roll(self) -> int:
        """Draw the roll of a direct hit.

        Returns:
            A percentage between ROLL_MIN and ROLL_MAX, both included.
        """
        return self._random.randint(ROLL_MIN, ROLL_MAX)

    def critical(self, chance: int) -> bool:
        """Draw whether a direct hit is critical.

        A value is drawn even when chance is 0 or 100, so the draws that
        follow do not depend on the chance.

        Args:
            chance: Percentage chance of a critical hit, between 0 and 100.

        Returns:
            True for a critical hit.
        """
        return self._random.randrange(100) < chance
