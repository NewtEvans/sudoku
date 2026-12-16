"""Backtracking solver: finds and counts the solutions of a board."""

from collections.abc import Iterator
from functools import cache
from itertools import islice

from sudoku.core.board import EMPTY, SIZE, Board
from sudoku.core.rules import BOX, Cell, find_conflicts

type Move = tuple[Cell, int]

_DIGITS = range(1, SIZE + 1)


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

    # Digits already placed in each row, column and box, see _units(). Each set is
    # stored as an int to keep the search fast: bit n is on when it holds digit n.
    used = [0] * (3 * SIZE)
    empty: set[Cell] = set()
    for row in range(SIZE):
        for col in range(SIZE):
            value = board.get(row, col)
            if value == EMPTY:
                empty.add((row, col))
            else:
                for unit in _units(row, col):
                    used[unit] |= 1 << value
    filled: dict[Cell, int] = {}

    def search() -> Iterator[dict[Cell, int]]:
        if not empty:
            yield filled.copy()
            return
        for cell, digit in _next_moves(empty, used):
            bit = 1 << digit
            empty.remove(cell)
            filled[cell] = digit
            for unit in _units(*cell):
                used[unit] |= bit
            yield from search()
            for unit in _units(*cell):
                used[unit] ^= bit
            del filled[cell]
            empty.add(cell)

    yield from search()


def _next_moves(empty: set[Cell], used: list[int]) -> list[Move]:
    """Return the shortest list of moves of which exactly one must be right.

    Such a list answers "which digit goes in this cell?" or "where in this row,
    column or box does this digit go?". Asking both keeps the search small: with
    cells alone, some boards without a solution take minutes. An empty list is a
    dead end, so the search has to go back.
    """
    places: dict[tuple[int, int], list[Move]] = {
        (unit, digit): []
        for unit, digits in enumerate(used)
        for digit in _DIGITS
        if not digits >> digit & 1
    }
    choices: list[list[Move]] = []
    for cell in empty:
        units = _units(*cell)
        taken = used[units[0]] | used[units[1]] | used[units[2]]
        moves = [(cell, digit) for digit in _DIGITS if not taken >> digit & 1]
        if len(moves) <= 1:
            return moves  # A forced move or a dead end: no need to look further.
        choices.append(moves)
        for move in moves:
            for unit in units:
                places[unit, move[1]].append(move)
    return min([*choices, *places.values()], key=len)


@cache
def _units(row: int, col: int) -> tuple[int, int, int]:
    """Number the row (0-8), column (9-17) and box (18-26) of a cell."""
    box = row // BOX * BOX + col // BOX
    return row, SIZE + col, 2 * SIZE + box
