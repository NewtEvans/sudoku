"""Generates new puzzles, each with exactly one solution."""

from enum import Enum
from random import Random

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.rules import BOX
from sudoku.core.solver import count_solutions, solve


class Difficulty(Enum):
    """The value is the number of clues, only a rough measure of difficulty."""

    EASY = 40
    MEDIUM = 34
    HARD = 28


def generate(difficulty: Difficulty, rng: Random | None = None) -> Board:
    """Create a puzzle with exactly one solution.

    Pass a seeded Random to get the same puzzle again.
    """
    rng = rng or Random()
    while True:
        puzzle = _remove_clues(_full_grid(rng), difficulty.value, rng)
        if puzzle is not None:
            return puzzle


def _full_grid(rng: Random) -> Board:
    """Return a random solved board."""
    chars = ["0"] * CELLS
    # The boxes on the diagonal share no row or column, so any digits fit there
    # and the rest can always be solved.
    for start in range(0, SIZE, BOX):
        digits = rng.sample("123456789", SIZE)
        for i, digit in enumerate(digits):
            row, col = start + i // BOX, start + i % BOX
            chars[row * SIZE + col] = digit
    solution = solve(Board.from_string("".join(chars)))
    assert solution is not None
    return Board.from_string(solution.to_string())


def _remove_clues(solution: Board, clues: int, rng: Random) -> Board | None:
    """Empty random cells until only the given number of clues is left.

    Return None when that is not possible without a second solution.
    """
    chars = list(solution.to_string())
    left = CELLS
    for index in rng.sample(range(CELLS), CELLS):
        if left == clues:
            break
        digit, chars[index] = chars[index], "0"
        if count_solutions(Board.from_string("".join(chars))) == 1:
            left -= 1
        else:
            chars[index] = digit
    return Board.from_string("".join(chars)) if left == clues else None
