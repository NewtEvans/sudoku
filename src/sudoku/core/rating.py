"""Rates how hard a puzzle is for a person, from every step of its solution."""

from dataclasses import dataclass

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.techniques import PLACING, Grid, Technique

# What one step costs. The costs of the harder techniques are those of HoDoKu, between
# its values for the two kinds of a pair and of a triple. It finds a cell with one digit
# left easier than the one place of a digit, but that order suits a player who notes all
# candidates. Here it is the order of Sudoku Explainer.
_COSTS = {
    Technique.BOX_PLACE: 4,
    Technique.LINE_PLACE: 8,
    Technique.ONLY_DIGIT: 14,
    Technique.LOCKED: 50,
    Technique.PAIR: 65,
    Technique.TRIPLE: 90,
    Technique.X_WING: 140,
}

# Later there are many ways to go on in every puzzle. In the study by Radek Pelanek
# (arxiv.org/abs/1403.7373), the first 20 to 30 steps said the most about the difficulty.
_FIRST_STEPS = 25


@dataclass(frozen=True)
class Rating:
    hardest: Technique  # The hardest technique that the puzzle needs.
    hard_steps: int  # How many steps rule digits out instead of filling a cell.
    score: float  # The cost of all steps. A step costs more with more candidates left.
    ways: float  # How many cells can be filled at once, on average in the first steps.


def rate(board: Board) -> Rating | None:
    """Solve the board step by step, always with the easiest technique that helps.

    None means that the techniques are not enough, or that there is no solution.
    """
    grid = Grid(board)
    if grid.is_broken:
        return None
    used: list[Technique] = []
    ways: list[int] = []
    score = 0.0
    while grid.left:
        candidates = sum(options.bit_count() for options in grid.options)
        if len(ways) < _FIRST_STEPS:
            ways.append(len({index for each in PLACING for (index,), *_ in grid.steps(each)}))
        for technique in Technique:
            step = next(grid.steps(technique), None)
            if step is not None:
                break
        else:
            return None
        grid.take(technique, step)
        used.append(technique)
        score += _COSTS[technique] * candidates / (CELLS * SIZE)
    return Rating(
        hardest=max(used, default=Technique.BOX_PLACE),
        hard_steps=sum(technique not in PLACING for technique in used),
        score=score,
        ways=sum(ways) / len(ways) if ways else 0.0,
    )
