"""Backtracking solver: finds and counts the solutions of a board."""

from collections.abc import Iterator
from itertools import islice

from sudoku.core.board import EMPTY, SIZE, Board
from sudoku.core.rules import BOX, Cell, find_conflicts

# A set of digits is stored as an int: bit n is on when digit n is in the set.
# This keeps the search fast, because it tests candidates many thousands of times.
_ALL_DIGITS = sum(1 << digit for digit in range(1, SIZE + 1))


def solve(board: Board) -> Board | None:
    """Return a solved copy of the board, or None when it has no solution.

    All current values count, player entries included: a wrong entry can make
    the board unsolvable. The copy has the same givens as the input.
    """
    solution = next(_solutions(board), None)
    if solution is None:
        return None
    solved = board.copy()
    for (row, col), digit in solution.items():
        solved.set(row, col, digit)
    return solved


def count_solutions(board: Board, limit: int = 2) -> int:
    """Count the solutions, but stop at limit.

    The default is enough to tell a unique puzzle (1) from an ambiguous one (2).
    """
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")
    return sum(1 for _ in islice(_solutions(board), limit))


def _solutions(board: Board) -> Iterator[dict[Cell, int]]:
    """Yield each solution as the digits that belong in the empty cells."""
    if find_conflicts(board):
        return

    rows, cols, boxes = [0] * SIZE, [0] * SIZE, [0] * SIZE  # Digits already used.
    empty: set[Cell] = set()
    for row in range(SIZE):
        for col in range(SIZE):
            value = board.get(row, col)
            if value == EMPTY:
                empty.add((row, col))
            else:
                bit = 1 << value
                rows[row] |= bit
                cols[col] |= bit
                boxes[_box(row, col)] |= bit
    filled: dict[Cell, int] = {}

    def candidates(cell: Cell) -> int:
        row, col = cell
        return _ALL_DIGITS & ~(rows[row] | cols[col] | boxes[_box(row, col)])

    def search() -> Iterator[dict[Cell, int]]:
        if not empty:
            yield filled.copy()
            return
        # The cell with the fewest candidates gives the fewest branches to try.
        cell = min(empty, key=lambda c: candidates(c).bit_count())
        options = candidates(cell)
        row, col = cell
        box = _box(row, col)
        empty.remove(cell)
        for digit in range(1, SIZE + 1):
            bit = 1 << digit
            if not options & bit:
                continue
            filled[cell] = digit
            rows[row] ^= bit
            cols[col] ^= bit
            boxes[box] ^= bit
            yield from search()
            rows[row] ^= bit
            cols[col] ^= bit
            boxes[box] ^= bit
        filled.pop(cell, None)
        empty.add(cell)

    yield from search()


def _box(row: int, col: int) -> int:
    return row // BOX * BOX + col // BOX
