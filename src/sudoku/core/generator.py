"""Generates new puzzles, each with exactly one solution."""

from enum import Enum
from random import Random

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.rules import BOX
from sudoku.core.solver import solve
from sudoku.core.techniques import Technique, hardest_technique


class Difficulty(Enum):
    """The value is the highest number of clues. _NEEDS says what makes it difficult."""

    EASY = 40
    MEDIUM = 34
    HARD = 28


# The easiest and the hardest technique that a puzzle may need in the end.
_NEEDS = {
    Difficulty.EASY: (Technique.ONLY_PLACE, Technique.ONLY_PLACE),
    Difficulty.MEDIUM: (Technique.ONLY_DIGIT, Technique.ONLY_DIGIT),
    Difficulty.HARD: (Technique.LOCKED, Technique.PAIR),
}


def generate(difficulty: Difficulty, rng: Random | None = None) -> Board:
    """Create a puzzle with exactly one solution, which can be found without guessing.

    Pass a seeded Random to get the same puzzle again.
    """
    rng = rng or Random()
    while True:
        puzzle = _remove_clues(_full_grid(rng), difficulty, rng)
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


def _remove_clues(solution: Board, difficulty: Difficulty, rng: Random) -> Board | None:
    """Empty random cells until the puzzle is as difficult as it should be.

    Return None when no more cells can be emptied and it is still too easy.
    """
    easiest, hardest = _NEEDS[difficulty]
    chars = list(solution.to_string())
    left = CELLS
    for index in rng.sample(range(CELLS), CELLS):
        digit, chars[index] = chars[index], "0"
        # A puzzle that these techniques solve has one solution, so nothing else
        # has to check that.
        technique = hardest_technique(Board.from_string("".join(chars)))
        if technique is None or technique > hardest:
            chars[index] = digit
            continue
        left -= 1
        if left <= difficulty.value and technique >= easiest:
            return Board.from_string("".join(chars))
    return None
