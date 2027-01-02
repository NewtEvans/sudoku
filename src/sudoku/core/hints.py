"""Finds the next step for a player who is stuck, with all that is needed to explain it."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from sudoku.core.board import CELLS, EMPTY, SIZE, Board
from sudoku.core.rules import Cell, peers
from sudoku.core.techniques import BOXES, COLS, PLACING, ROWS, Grid, Step, Technique


class House(Enum):
    """What nine cells with nine different digits can be."""

    ROW = 1
    COLUMN = 2
    BOX = 3


@dataclass(frozen=True)
class HintStep:
    """One thought. All but the last one of a hint only rule digits out."""

    technique: Technique
    digits: tuple[int, ...]  # Those that the step is about.
    cells: frozenset[Cell]  # The cells that explain it.
    area: frozenset[Cell]  # Where to look: one house, or two lines for an X-wing.
    house: House | None  # What the area is. None if only one cell matters.
    changed: frozenset[Cell]  # The cell to fill, or those where digits are ruled out.
    other: House | None = None  # Only for LOCKED: where the digit is ruled out.


@dataclass(frozen=True)
class Hint:
    cell: Cell
    digit: int
    steps: tuple[HintStep, ...]  # The last one places the digit.

    @property
    def technique(self) -> Technique:
        return self.steps[-1].technique


type _Move = tuple[Technique, Step]


def find_hint(board: Board) -> Hint | None:
    """Return the easiest next step. The board must hold no mistakes.

    Techniques that only rule digits out come first if nothing can be placed without
    them, but only those that this digit needs. None means that they are not enough.
    """
    grid = Grid(board)
    if grid.is_broken:
        return None
    moves: list[_Move] = []
    while grid.left:
        found = [(each, step) for each in PLACING for step in grid.steps(each)]
        if found:
            if not moves:
                return _explain(board, [], found[0])
            needed = [(_needed(board, moves, place), place) for place in found]
            # The first one with the fewest steps, so an easier technique wins a tie.
            return _explain(board, *min(needed, key=lambda each: len(each[0])))
        for technique in Technique:
            step = next(grid.steps(technique), None)
            if step is not None:
                break
        else:
            return None
        grid.take(technique, step)
        moves.append((technique, step))
    return None


def _needed(board: Board, moves: list[_Move], place: _Move) -> list[_Move]:
    """Leave out every move that the last one is possible without."""
    for index in reversed(range(len(moves))):
        shorter = _replay(board, [*moves[:index], *moves[index + 1 :]], place)
        if shorter is not None:
            moves = shorter
    return moves


def _replay(board: Board, moves: list[_Move], place: _Move) -> list[_Move] | None:
    """Make the moves again, as they are now. None if one of them is not possible."""
    grid = Grid(board)
    again: list[_Move] = []
    for technique, step in moves:
        now = next((each for each in grid.steps(technique) if _is_same(each, step)), None)
        if now is None:
            return None
        grid.take(technique, now)
        again.append((technique, now))
    technique, step = place
    for each in grid.steps(technique):
        if _is_same(each, step) and each[1] == step[1]:
            return again
    return None


def _is_same(one: Step, two: Step) -> bool:
    """Tell whether two steps have the same reason and the same cells."""
    return set(one[0]) == set(two[0]) and set(one[2]) == set(two[2]) and one[3] == two[3]


def _explain(board: Board, moves: list[_Move], place: _Move) -> Hint:
    grid = Grid(board)
    steps = []
    for technique, step in moves:
        steps.append(_ruling_out(grid, technique, step))
        grid.take(technique, step)
    technique, (cells, bit, _, unit) = place
    (index,) = cells
    digit = bit.bit_length() - 1
    steps.append(
        HintStep(
            technique,
            (digit,),
            _blockers(board, index, digit, unit),
            _cells(unit),
            _house(unit),
            _cells(cells),
        )
    )
    return Hint(divmod(index, SIZE), digit, tuple(steps))


def _ruling_out(grid: Grid, technique: Technique, step: Step) -> HintStep:
    changed, digits, reason, unit = step
    if set(changed) == set(reason):
        # The other digits are ruled out here, and the step is about those that stay.
        digits = grid.any_of(reason) & ~digits
    return HintStep(
        technique,
        tuple(digit for digit in range(1, SIZE + 1) if digits >> digit & 1),
        _cells(index for index in reason if grid.options[index] & digits),
        _cells(unit),
        _house(unit),
        _cells(index for index in changed if grid.options[index]),
        _house({*changed, *reason}) if technique is Technique.LOCKED else None,
    )


def _blockers(board: Board, index: int, digit: int, unit: frozenset[int]) -> frozenset[Cell]:
    """The filled cells that leave only this cell, or only this digit for the cell."""
    target = divmod(index, SIZE)
    if unit:
        empty = {cell for cell in _cells(unit) if board.get(*cell) == EMPTY and cell != target}
        return frozenset(
            cell
            for cell in _cells(range(CELLS))
            if board.get(*cell) == digit and not empty.isdisjoint(peers(*cell))
        )
    # One cell for each of the other digits is enough.
    seen = {board.get(*cell): cell for cell in sorted(peers(*target))}
    return frozenset(cell for value, cell in seen.items() if value != EMPTY)


def _house(cells: Iterable[int]) -> House | None:
    """Tell what the cells are, or what all of them are in. Two lines are like one."""
    wanted = set(cells)
    if not wanted:
        return None
    for house, units in ((House.ROW, ROWS), (House.COLUMN, COLS), (House.BOX, BOXES)):
        if all(unit <= wanted or unit.isdisjoint(wanted) for unit in units):
            return house
    return None


def _cells(indexes: Iterable[int]) -> frozenset[Cell]:
    return frozenset(divmod(index, SIZE) for index in indexes)
