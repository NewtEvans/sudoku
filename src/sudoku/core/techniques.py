"""Solves a puzzle the way a person does, to tell which techniques it needs."""

from collections.abc import Iterable
from enum import IntEnum
from itertools import combinations

from sudoku.core.board import CELLS, EMPTY, SIZE, Board
from sudoku.core.rules import BOX, find_conflicts, peers


class Technique(IntEnum):
    """Ways to make progress, from the easiest one to find to the hardest."""

    ONLY_PLACE = 1  # The digit fits in one cell of a row, column or box.
    ONLY_DIGIT = 2  # The cell has one digit left.
    LOCKED = 3  # Where a box and a line cross, the digit must be in the shared cells.
    PAIR = 4  # Two cells of a unit share two digits, so nothing else fits there.


# Cells are numbered 0-80 here, row by row. A set of digits is an int, like in
# solver.py: bit n is on when it holds digit n.
_ALL = sum(1 << digit for digit in range(1, SIZE + 1))
_ROWS = [frozenset(range(row * SIZE, row * SIZE + SIZE)) for row in range(SIZE)]
_COLS = [frozenset(range(col, CELLS, SIZE)) for col in range(SIZE)]
_BOXES = [
    frozenset((top + r) * SIZE + left + c for r in range(BOX) for c in range(BOX))
    for top in range(0, SIZE, BOX)
    for left in range(0, SIZE, BOX)
]
_UNITS = [*_ROWS, *_COLS, *_BOXES]
_PEERS = [[row * SIZE + col for row, col in peers(*divmod(index, SIZE))] for index in range(CELLS)]
# Every box with every line that crosses it, both ways round: the cells they share,
# the other cells of the first one and the other cells of the second one.
_CROSSINGS = [
    (box & line, one - other, other - one)
    for box in _BOXES
    for line in [*_ROWS, *_COLS]
    if box & line
    for one, other in [(box, line), (line, box)]
]


def hardest_technique(board: Board) -> Technique | None:
    """Return the hardest technique that the board can not be solved without.

    None means that these techniques are not enough, or that there is no solution.
    Any other answer proves that there is exactly one: no step was a guess.
    A full board needs nothing, so it counts as the easiest technique.
    """
    if find_conflicts(board):
        return None
    grid = _Grid(board)
    hardest = Technique.ONLY_PLACE
    while grid.left:
        # Always the easiest one that helps, so a harder one is used only when it must be.
        used = next((technique for technique in Technique if grid.apply(technique)), None)
        if used is None:
            return None
        hardest = max(hardest, used)
    return hardest


class _Grid:
    """The empty cells and the digits that can still go there."""

    def __init__(self, board: Board) -> None:
        self.options = [_ALL] * CELLS  # 0 for a filled cell.
        self.left = CELLS
        for index in range(CELLS):
            value = board.get(*divmod(index, SIZE))
            if value != EMPTY:
                self._place(index, 1 << value)

    def apply(self, technique: Technique) -> bool:
        """Use a technique wherever it helps now. Return whether it did anywhere."""
        match technique:
            case Technique.ONLY_PLACE:
                return self._only_place()
            case Technique.ONLY_DIGIT:
                return self._only_digit()
            case Technique.LOCKED:
                return self._locked()
            case Technique.PAIR:
                return self._pair()

    def _place(self, index: int, bit: int) -> None:
        self.options[index] = 0
        self.left -= 1
        for peer in _PEERS[index]:
            self.options[peer] &= ~bit

    def _any(self, cells: Iterable[int]) -> int:
        """The digits that fit in at least one of the cells."""
        digits = 0
        for index in cells:
            digits |= self.options[index]
        return digits

    def _counts(self, unit: frozenset[int]) -> tuple[int, int]:
        """The digits that fit in exactly one cell, and those that fit in exactly two."""
        one = two = more = 0  # Fits in at least one, two and three cells.
        for index in unit:
            digits = self.options[index]
            more |= two & digits
            two |= one & digits
            one |= digits
        return one & ~two, two & ~more

    def _only_place(self) -> bool:
        before = self.left
        for unit in _UNITS:
            once, _ = self._counts(unit)
            if once:
                for index in unit:
                    bit = self.options[index] & once
                    # Two digits for one cell can only be a puzzle without a solution.
                    if bit.bit_count() == 1:
                        self._place(index, bit)
        return self.left < before

    def _only_digit(self) -> bool:
        before = self.left
        for index in range(CELLS):
            if self.options[index].bit_count() == 1:
                self._place(index, self.options[index])
        return self.left < before

    def _locked(self) -> bool:
        helped = False
        for shared, rest, others in _CROSSINGS:
            locked = self._any(shared) & ~self._any(rest)
            if locked:
                helped |= self._remove(others, locked)
        return helped

    def _pair(self) -> bool:
        helped = False
        for unit in _UNITS:
            # Two cells with the same two digits: no other cell can have them.
            twos = [index for index in unit if self.options[index].bit_count() == 2]
            for first, second in combinations(twos, 2):
                if self.options[first] == self.options[second]:
                    helped |= self._remove(unit - {first, second}, self.options[first])
            # Two digits with the same two cells: these cells can not have others.
            _, twice = self._counts(unit)
            for first, second in combinations(unit, 2):
                both = self.options[first] & self.options[second] & twice
                if both.bit_count() == 2:
                    helped |= self._remove((first, second), _ALL & ~both)
        return helped

    def _remove(self, cells: Iterable[int], bits: int) -> bool:
        """Rule digits out of cells. Return whether any of them was still possible."""
        helped = False
        for index in cells:
            if self.options[index] & bits:
                self.options[index] &= ~bits
                helped = True
        return helped
