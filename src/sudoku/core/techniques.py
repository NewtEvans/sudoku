"""Solves a puzzle the way a person does, to tell which techniques it needs."""

from collections.abc import Collection, Iterable, Iterator
from enum import IntEnum
from itertools import combinations

from sudoku.core.board import CELLS, EMPTY, SIZE, Board
from sudoku.core.rules import BOX, peers


class Technique(IntEnum):
    """Ways to make progress, from the easiest one to find to the hardest."""

    BOX_PLACE = 1  # The digit fits in one cell of a box.
    LINE_PLACE = 2  # The digit fits in one cell of a row or column.
    ONLY_DIGIT = 3  # The cell has one digit left.
    LOCKED = 4  # Where a box and a line cross, the digit must be in the shared cells.
    PAIR = 5  # Two cells of a unit share two digits, so nothing else fits there.
    TRIPLE = 6  # The same with three cells and three digits.
    X_WING = 7  # A digit has the same two places in two rows (or columns).


# These fill a cell. The others only rule digits out.
PLACING = (Technique.BOX_PLACE, Technique.LINE_PLACE, Technique.ONLY_DIGIT)

# What a step changes and why: the cells, the digits that go there or are ruled out there
# (as a set, see below), the cells that are the reason, and the unit they are the reason in.
# ONLY_DIGIT has no such cells and no unit, and X_WING has two lines.
type Step = tuple[Collection[int], int, Collection[int], frozenset[int]]

# Cells are numbered 0-80 here, row by row. A set of digits is an int, like in
# solver.py: bit n is on when it holds digit n.
_ALL = sum(1 << digit for digit in range(1, SIZE + 1))
ROWS = [frozenset(range(row * SIZE, row * SIZE + SIZE)) for row in range(SIZE)]
COLS = [frozenset(range(col, CELLS, SIZE)) for col in range(SIZE)]
BOXES = [
    frozenset((top + r) * SIZE + left + c for r in range(BOX) for c in range(BOX))
    for top in range(0, SIZE, BOX)
    for left in range(0, SIZE, BOX)
]
_NOWHERE = frozenset[int]()
_LINES = [*ROWS, *COLS]
_UNITS = [*_LINES, *BOXES]
_PEERS = [[row * SIZE + col for row, col in peers(*divmod(index, SIZE))] for index in range(CELLS)]
# Every box with every line that crosses it, both ways round: the cells they share,
# the other cells of the first one, the other cells of the second one, and the first one.
_CROSSINGS = [
    (box & line, one - other, other - one, one)
    for box in BOXES
    for line in _LINES
    if box & line
    for one, other in [(box, line), (line, box)]
]


def hardest_technique(board: Board, limit: Technique = Technique.X_WING) -> Technique | None:
    """Return the hardest technique that the board can not be solved without.

    None means that the techniques up to the limit are not enough, or that there is
    no solution. Any other answer proves that there is exactly one: no step was a guess.
    A full board needs nothing, so it counts as the easiest technique.
    """
    grid = Grid(board)
    if grid.is_broken:
        return None
    allowed = [technique for technique in Technique if technique <= limit]
    hardest = Technique.BOX_PLACE
    while grid.left:
        # Always the easiest one that helps, so a harder one is used only when it must be.
        used = next((technique for technique in allowed if grid.apply(technique)), None)
        if used is None:
            return None
        hardest = max(hardest, used)
    return hardest


class Grid:
    """The empty cells and the digits that can still go there."""

    def __init__(self, board: Board) -> None:
        self.options = [_ALL] * CELLS  # 0 for a filled cell.
        self.left = CELLS
        self.is_broken = False  # Whether the board repeats a digit in a unit.
        for index in range(CELLS):
            value = board.get(*divmod(index, SIZE))
            if value != EMPTY:
                if not self.options[index] >> value & 1:
                    self.is_broken = True
                self._place(index, 1 << value)

    def steps(self, technique: Technique) -> Iterator[Step]:
        """Find where a technique helps now. Steps may be taken while this goes on."""
        match technique:
            case Technique.BOX_PLACE:
                return self._only_place(BOXES)
            case Technique.LINE_PLACE:
                return self._only_place(_LINES)
            case Technique.ONLY_DIGIT:
                return self._only_digit()
            case Technique.LOCKED:
                return self._locked()
            case Technique.PAIR:
                return self._group(2)
            case Technique.TRIPLE:
                return self._group(3)
            case Technique.X_WING:
                return self._x_wing()

    def take(self, technique: Technique, step: Step) -> None:
        """Make the change that the step of this technique allows."""
        cells, digits, _, _ = step
        for index in cells:
            if technique in PLACING:
                self._place(index, digits)
            else:
                self.options[index] &= ~digits

    def apply(self, technique: Technique) -> bool:
        """Use a technique wherever it helps now. Return whether it did anywhere."""
        helped = False
        for step in self.steps(technique):
            self.take(technique, step)
            helped = True
        return helped

    def _place(self, index: int, bit: int) -> None:
        self.options[index] = 0
        self.left -= 1
        for peer in _PEERS[index]:
            self.options[peer] &= ~bit

    def any_of(self, cells: Iterable[int]) -> int:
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

    def _only_place(self, units: list[frozenset[int]]) -> Iterator[Step]:
        for unit in units:
            once, _ = self._counts(unit)
            if once:
                for index in unit:
                    bit = self.options[index] & once
                    # Two digits for one cell can only be a puzzle without a solution.
                    if bit.bit_count() == 1:
                        yield (index,), bit, (), unit

    def _only_digit(self) -> Iterator[Step]:
        for index in range(CELLS):
            if self.options[index].bit_count() == 1:
                yield (index,), self.options[index], (), _NOWHERE

    def _locked(self) -> Iterator[Step]:
        for shared, rest, others, unit in _CROSSINGS:
            locked = self.any_of(shared) & ~self.any_of(rest)
            if locked and self.any_of(others) & locked:
                yield others, locked, shared, unit

    def _group(self, size: int) -> Iterator[Step]:
        """Find as many cells as digits that belong together in a unit."""
        for unit in _UNITS:
            # Cells with no other digits than these: no other cell can have them.
            few = [index for index in unit if 2 <= self.options[index].bit_count() <= size]
            for cells in combinations(few, size):
                digits = self.any_of(cells)
                rest = unit.difference(cells)
                if digits.bit_count() == size and self.any_of(rest) & digits:
                    yield rest, digits, cells, unit
            # Digits with no other cells than these: these cells can not have others.
            places = []
            for digit in range(1, SIZE + 1):
                found = {index for index in unit if self.options[index] >> digit & 1}
                if 2 <= len(found) <= size:
                    places.append((1 << digit, found))
            for group in combinations(places, size):
                shared = set[int]().union(*(found for _, found in group))
                others = _ALL & ~sum(bit for bit, _ in group)
                if len(shared) == size and self.any_of(shared) & others:
                    yield shared, others, shared, unit

    def _x_wing(self) -> Iterator[Step]:
        for lines, crossing in ((ROWS, COLS), (COLS, ROWS)):
            twice = [self._counts(line)[1] for line in lines]
            for one, two in combinations(range(SIZE), 2):
                shared = twice[one] & twice[two]
                for digit in range(1, SIZE + 1):
                    bit = shared & 1 << digit
                    if not bit:
                        continue
                    both = lines[one] | lines[two]
                    places = {index for index in both if self.options[index] & bit}
                    crossed = [line for line in crossing if line & places]
                    if len(crossed) == 2:
                        rest = (crossed[0] | crossed[1]) - both
                        if self.any_of(rest) & bit:
                            yield rest, bit, places, both
