"""The state of one game in progress. The UI draws it and passes taps to it."""

from __future__ import annotations

from random import Random

from sudoku.core.board import EMPTY, SIZE, Board
from sudoku.core.generator import Difficulty, generate
from sudoku.core.rules import Cell, find_conflicts, is_solved


class Game:
    """A puzzle being played: the selected cell, the player's digits and undo."""

    def __init__(self, board: Board) -> None:
        self._board = board.copy()
        self._selected: Cell | None = None
        self._history: list[tuple[Cell, int]] = []  # Changed cell and its old value.

    @classmethod
    def new(cls, difficulty: Difficulty, rng: Random | None = None) -> Game:
        """Start a game with a freshly generated puzzle."""
        return cls(generate(difficulty, rng))

    @property
    def selected(self) -> Cell | None:
        return self._selected

    @property
    def conflicts(self) -> frozenset[Cell]:
        """All cells that break a rule, givens included."""
        return find_conflicts(self._board)

    @property
    def is_won(self) -> bool:
        return is_solved(self._board)

    @property
    def can_undo(self) -> bool:
        return bool(self._history) and not self.is_won

    def get(self, row: int, col: int) -> int:
        return self._board.get(row, col)

    def is_given(self, row: int, col: int) -> bool:
        return self._board.is_given(row, col)

    def select(self, row: int, col: int) -> None:
        """Select a cell. Givens can be selected too, but not changed."""
        self._board.get(row, col)  # Raises for a cell outside the board.
        self._selected = (row, col)

    def enter(self, digit: int) -> bool:
        """Write a digit 1-9 into the selected cell; return whether it changed.

        A digit that breaks a rule is accepted and shows up in conflicts.
        """
        if not 1 <= digit <= SIZE:
            raise ValueError(f"digit must be 1-{SIZE}, got {digit}")
        return self._change_selected(digit)

    def erase(self) -> bool:
        """Clear the selected cell; return whether it changed."""
        return self._change_selected(EMPTY)

    def undo(self) -> bool:
        """Take back the last change and select its cell; return whether it did."""
        if not self.can_undo:
            return False
        cell, old_value = self._history.pop()
        self._board.set(*cell, old_value)
        self._selected = cell
        return True

    def _change_selected(self, value: int) -> bool:
        if self._selected is None or self.is_won or self._board.is_given(*self._selected):
            return False
        old_value = self._board.get(*self._selected)
        if value == old_value:
            return False
        self._board.set(*self._selected, value)
        self._history.append((self._selected, old_value))
        return True
