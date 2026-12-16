"""Sudoku rules: pure functions that read a Board and never change it."""

from functools import cache

from sudoku.core.board import EMPTY, SIZE, Board

BOX = 3

type Cell = tuple[int, int]


@cache
def peers(row: int, col: int) -> frozenset[Cell]:
    """Return the 20 other cells that share a row, column or box with this one."""
    if not 0 <= row < SIZE:
        raise ValueError(f"row must be 0-{SIZE - 1}, got {row}")
    if not 0 <= col < SIZE:
        raise ValueError(f"col must be 0-{SIZE - 1}, got {col}")
    top, left = row - row % BOX, col - col % BOX
    cells = {(row, c) for c in range(SIZE)}
    cells |= {(r, col) for r in range(SIZE)}
    cells |= {(r, c) for r in range(top, top + BOX) for c in range(left, left + BOX)}
    return frozenset(cells - {(row, col)})


def is_valid_move(board: Board, row: int, col: int, value: int) -> bool:
    """Tell whether the player can put value 1-9 here without breaking a rule.

    The cell's own current value is ignored, so it can be overwritten.
    """
    if not 1 <= value <= SIZE:
        raise ValueError(f"value must be 1-{SIZE}, got {value}")
    return not board.is_given(row, col) and not _clashes(board, row, col, value)


def find_conflicts(board: Board) -> frozenset[Cell]:
    """Return every filled cell, givens included, that repeats a peer's value."""
    return frozenset(
        (row, col)
        for row in range(SIZE)
        for col in range(SIZE)
        if (value := board.get(row, col)) != EMPTY and _clashes(board, row, col, value)
    )


def is_solved(board: Board) -> bool:
    """Tell whether every cell is filled and no rule is broken."""
    return EMPTY not in _values(board) and not find_conflicts(board)


def _clashes(board: Board, row: int, col: int, value: int) -> bool:
    return any(board.get(r, c) == value for r, c in peers(row, col))


def _values(board: Board) -> list[int]:
    return [board.get(row, col) for row in range(SIZE) for col in range(SIZE)]
