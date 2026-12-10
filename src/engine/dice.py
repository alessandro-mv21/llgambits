"""Random numbers of a battle.

Every random number of a battle comes from its dice, so that the same content,
seed and commands always produce the same battle. The generator is PCG32
(XSH-RR variant: 64 bits of state, 32 bits of output) rather than the one of
the standard library, so that another implementation of the rules can draw
exactly the same numbers.
"""

from typing import Protocol

from src.engine.constants import ROLL_MAX, ROLL_MIN

_MASK_32 = 2**32 - 1
_MASK_64 = 2**64 - 1
_MULTIPLIER = 6364136223846793005


class Pcg32:
    """PCG32 pseudorandom generator, XSH-RR variant.

    The sequence of outputs depends only on the seed and the stream. For
    instance, seed 42 on stream 54 starts with `0xa15c02b7`, `0x7b47f409`,
    `0xba1d3330`.
    """

    def __init__(self, seed: int, stream: int = 0) -> None:
        """Starts a generator.

        Args:
            seed: Starting point of the sequence. Only its lowest 64 bits
                matter.
            stream: Selects one of the independent sequences available for
                the same seed.
        """
        self._increment = ((stream << 1) | 1) & _MASK_64
        self._state = 0
        self.next_u32()
        self._state = (self._state + seed) & _MASK_64
        self.next_u32()

    def next_u32(self) -> int:
        """Advances the generator by one step.

        Returns:
            An integer from 0 to 2**32 - 1.
        """
        old = self._state
        self._state = (old * _MULTIPLIER + self._increment) & _MASK_64
        shifted = (((old >> 18) ^ old) >> 27) & _MASK_32
        rotation = old >> 59
        return ((shifted >> rotation) | (shifted << (32 - rotation))) & _MASK_32

    def below(self, n: int) -> int:
        """Draws an integer from 0 to `n - 1`, all equally likely.

        Outputs smaller than `(2**32 - n) % n` are discarded, which leaves a
        number of outputs that is a multiple of `n`; the result is the
        remainder of the first accepted output divided by `n`. A draw can
        therefore advance the generator by more than one step.

        Args:
            n: Number of possible results, from 1 to 2**32.

        Returns:
            An integer from 0 to `n - 1`.

        Raises:
            ValueError: If `n` is smaller than 1.
        """
        if n < 1:
            raise ValueError(f"cannot draw a number below {n}")
        rejected = (2**32 - n) % n
        while True:
            output = self.next_u32()
            if output >= rejected:
                return output % n


class Dice(Protocol):
    """Source of the random numbers the rules ask for."""

    def percent(self) -> int:
        """Rolls against a probability.

        Returns:
            An integer from 0 to 99. An outcome with a chance of `c` percent
            happens when the roll is smaller than `c`.
        """
        ...

    def damage_roll(self) -> int:
        """Rolls the variation of a hit's damage.

        Returns:
            A percentage from `ROLL_MIN` to `ROLL_MAX`.
        """
        ...


class BattleDice:
    """Dice of a real battle, reproducible from their seed.

    A copy of the dice carries the state of the generator: it draws the same
    numbers as the original, and advancing one does not affect the other.
    """

    def __init__(self, seed: int) -> None:
        """Creates the dice of a battle.

        Args:
            seed: Seed of the generator, on stream 0.
        """
        self._rng = Pcg32(seed)

    def percent(self) -> int:
        """Rolls against a probability.

        Returns:
            An integer from 0 to 99, all equally likely.
        """
        return self._rng.below(100)

    def damage_roll(self) -> int:
        """Rolls the variation of a hit's damage.

        Returns:
            A percentage from `ROLL_MIN` to `ROLL_MAX`, all equally likely.
        """
        return ROLL_MIN + self._rng.below(ROLL_MAX - ROLL_MIN + 1)


class NeutralDice:
    """Dice without chance, for simulating what a command would do.

    Whoever is choosing a command must not learn how the battle's dice will
    fall. With these dice only certain outcomes happen: a chance below 100
    percent always fails, a chance of 100 always succeeds, and damage is
    exactly the computed one.
    """

    def percent(self) -> int:
        """Rolls against a probability.

        Returns:
            Always 99, so only a chance of 100 percent succeeds.
        """
        return 99

    def damage_roll(self) -> int:
        """Rolls the variation of a hit's damage.

        Returns:
            Always 100, which leaves the damage unchanged.
        """
        return 100
