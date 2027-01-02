"""Generates new puzzles, each with exactly one solution."""

from dataclasses import dataclass
from enum import Enum
from math import inf
from random import Random

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.expert import PUZZLES
from sudoku.core.rating import Rating, rate
from sudoku.core.rules import BOX
from sudoku.core.solver import solve
from sudoku.core.techniques import Technique, hardest_technique


class Difficulty(Enum):
    """From the easiest to the hardest. _TARGETS says what each one means."""

    EASY = 1
    MEDIUM = 2
    HARD = 3
    EXPERT = 4


@dataclass(frozen=True)
class _Target:
    """What a puzzle of one difficulty must be like."""

    clues: int  # At most.
    easiest: Technique  # The hardest technique that the puzzle needs is one from
    hardest: Technique  # easiest to hardest.
    hard_steps: int = 0  # At least. A single hard step in an easy puzzle is no fun.
    min_ways: float = 0
    max_ways: float = inf

    def fits(self, rating: Rating) -> bool:
        return (
            self.easiest <= rating.hardest <= self.hardest
            and rating.hard_steps >= self.hard_steps
            and self.min_ways <= rating.ways <= self.max_ways
        )


_TARGETS = {
    Difficulty.EASY: _Target(32, Technique.BOX_PLACE, Technique.LINE_PLACE, min_ways=10),
    Difficulty.MEDIUM: _Target(32, Technique.ONLY_DIGIT, Technique.ONLY_DIGIT, max_ways=8),
    Difficulty.HARD: _Target(30, Technique.LOCKED, Technique.PAIR, hard_steps=2),
    Difficulty.EXPERT: _Target(30, Technique.TRIPLE, Technique.X_WING, hard_steps=3),
}


def generate(difficulty: Difficulty, rng: Random | None = None) -> Board:
    """Create a puzzle with exactly one solution, which can be found without guessing.

    Pass a seeded Random to get the same puzzle again.
    """
    rng = rng or Random()
    if difficulty is Difficulty.EXPERT:
        # Searching for one takes too long, so these were found in advance.
        while True:
            puzzle = _vary(rng.choice(PUZZLES), rng)
            # In another order, a few of them take fewer hard steps.
            rating = rate(puzzle)
            if rating is not None and _TARGETS[difficulty].fits(rating):
                return puzzle
    return search(difficulty, rng)


def search(difficulty: Difficulty, rng: Random) -> Board:
    """Try random grids until one leads to a puzzle of this difficulty."""
    while True:
        puzzle = _remove_clues(_full_grid(rng), difficulty, rng)
        if puzzle is not None:
            return puzzle


def _vary(puzzle: str, rng: Random) -> Board:
    """Make a puzzle look different, but be solved by the same steps."""
    digits = str.maketrans("123456789", "".join(rng.sample("123456789", SIZE)))
    rows, cols = _shuffled_lines(rng), _shuffled_lines(rng)
    cells = [(row, col) for row in rows for col in cols]
    if rng.random() < 0.5:
        cells = [(col, row) for row, col in cells]
    return Board.from_string("".join(puzzle[r * SIZE + c] for r, c in cells).translate(digits))


def _shuffled_lines(rng: Random) -> list[int]:
    """Return a new order of the rows or columns that keeps boxes and symmetry.

    Opposite lines stay opposite: the end is always the beginning mirrored.
    """
    start = rng.sample(range(BOX), BOX)
    if rng.random() < 0.5:
        start = [SIZE - 1 - line for line in start]
    middle = [3, 4, 5] if rng.random() < 0.5 else [5, 4, 3]
    return [*start, *middle, *(SIZE - 1 - line for line in reversed(start))]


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

    Each cell is emptied together with the opposite one, so that the clues are
    symmetric around the center. Return None when that leads to no such puzzle.
    """
    target = _TARGETS[difficulty]
    chars = list(solution.to_string())
    left = CELLS
    for index in rng.sample(range(CELLS // 2 + 1), CELLS // 2 + 1):
        before = chars.copy()
        pair = {index, CELLS - 1 - index}  # Only one cell in the center.
        for cell in pair:
            chars[cell] = "0"
        board = Board.from_string("".join(chars))
        # A puzzle that these techniques solve has one solution, so nothing else
        # has to check that.
        technique = hardest_technique(board, target.hardest)
        if technique is None:
            chars = before
            continue
        left -= len(pair)
        if left <= target.clues and technique >= target.easiest:
            rating = rate(board)
            if rating is not None and target.fits(rating):
                return board
    return None
