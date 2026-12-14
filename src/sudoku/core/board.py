"""The 9x9 sudoku grid."""

from __future__ import annotations

SIZE = 9
CELLS = SIZE * SIZE
EMPTY = 0

_DIGITS = "123456789"
_EMPTY_CHARS = "0."


class Board:
    """A 9x9 grid of values 0-9, where 0 means an empty cell.

    Cells filled in the puzzle string are *givens* and cannot be changed.
    """

    def __init__(self, cells: list[int], givens: frozenset[int]) -> None:
        self._cells = cells
        self._givens = givens

    @classmethod
    def from_string(cls, text: str) -> Board:
        """Parse 81 characters, row by row: 1-9 are givens, 0 or . are empty."""
        if len(text) != CELLS:
            raise ValueError(f"expected {CELLS} characters, got {len(text)}")
        cells: list[int] = []
        for index, char in enumerate(text):
            if char in _DIGITS:
                cells.append(int(char))
            elif char in _EMPTY_CHARS:
                cells.append(EMPTY)
            else:
                raise ValueError(f"invalid character {char!r} at position {index}")
        givens = frozenset(i for i, value in enumerate(cells) if value != EMPTY)
        return cls(cells, givens)

    def get(self, row: int, col: int) -> int:
        return self._cells[_index(row, col)]

    def set(self, row: int, col: int, value: int) -> None:
        """Write a value 1-9 into a non-given cell; 0 clears it."""
        index = _index(row, col)
        if index in self._givens:
            raise ValueError(f"cell ({row}, {col}) is a given and cannot be changed")
        if not 0 <= value <= SIZE:
            raise ValueError(f"value must be 0-{SIZE}, got {value}")
        self._cells[index] = value

    def is_given(self, row: int, col: int) -> bool:
        return _index(row, col) in self._givens

    def to_string(self) -> str:
        """Serialize to 81 characters, with 0 for empty cells."""
        return "".join(str(value) for value in self._cells)


def _index(row: int, col: int) -> int:
    if not 0 <= row < SIZE:
        raise ValueError(f"row must be 0-{SIZE - 1}, got {row}")
    if not 0 <= col < SIZE:
        raise ValueError(f"col must be 0-{SIZE - 1}, got {col}")
    return row * SIZE + col
