"""The state of one game in progress. The UI draws it and passes taps to it."""

from __future__ import annotations

from collections.abc import Mapping, Set
from random import Random

from sudoku.core.board import EMPTY, SIZE, Board
from sudoku.core.generator import Difficulty, generate
from sudoku.core.hints import Hint, HintStep, find_hint
from sudoku.core.rules import Cell, is_solved, peers
from sudoku.core.solver import count_solutions, solve

MISTAKE_LIMIT = 3  # For games that are played with a limit.
_MAX_SECONDS = 10**9  # About 30 years. More can only be a damaged save.
_MAX_HINTS = 10**6


class Game:
    """A puzzle being played.

    Digit first: pick() a digit, then tap() or note() the cells it goes to.
    Cell first: choose() a cell, then enter() or enter_note() the digits for it.
    With a limit, that many mistakes lose the game. Nothing can be changed then.
    ask_hint() helps in both ways to play. It never changes a cell.
    """

    def __init__(self, board: Board, limit: int | None = None) -> None:
        """Start with a puzzle that has one solution, the one the player must find."""
        if limit is not None and limit < 1:
            raise ValueError(f"the limit must be at least 1, got {limit}")
        solution = solve(board)
        if solution is None:
            raise ValueError("the puzzle has no solution")
        self._board = board.copy()
        self._solution = solution
        self._limit = limit
        self._selected: Cell | None = None
        self._position: Cell | None = None
        self._picked: int | None = None
        self._mistakes: set[tuple[Cell, int]] = set()
        self._seconds = 0.0
        self._notes: dict[Cell, set[int]] = {}  # Never an empty set.
        self._clashes: frozenset[Cell] = frozenset()
        self._hints = 0
        self._hint: Hint | None = None
        self._hint_stage = 0

    @classmethod
    def new(
        cls, difficulty: Difficulty, rng: Random | None = None, limit: int | None = None
    ) -> Game:
        """Start a game with a freshly generated puzzle."""
        return cls(generate(difficulty, rng), limit)

    @classmethod
    def restore(
        cls,
        puzzle: Board,
        values: str,
        mistakes: set[tuple[Cell, int]],
        picked: int | None,
        seconds: int,
        notes: Mapping[Cell, Set[int]],
        limit: int | None = None,
        hints: int = 0,
    ) -> Game:
        """Continue a game from what its properties returned. The notes are those of noted.

        Raises ValueError if they can not come from one game.
        """
        if count_solutions(puzzle) != 1:
            raise ValueError("the puzzle must have exactly one solution")
        if not 0 <= seconds <= _MAX_SECONDS:
            raise ValueError("the time is out of range")
        if limit is not None and len(mistakes) > limit:
            raise ValueError("there are more mistakes than the limit allows")
        if not 0 <= hints <= _MAX_HINTS:
            raise ValueError("the number of hints is out of range")
        game = cls(puzzle, limit)
        game._seconds = float(seconds)
        game._hints = hints
        if picked is not None:
            game.pick(picked)
        for (row, col), digit in mistakes:
            right = game._solution.get(row, col)
            if puzzle.is_given(row, col) or not 1 <= digit <= SIZE or digit == right:
                raise ValueError(f"{digit} in cell ({row}, {col}) is not a mistake")
        game._mistakes = set(mistakes)
        filled = Board.from_string(values)
        for row in range(SIZE):
            for col in range(SIZE):
                value = filled.get(row, col)
                if puzzle.is_given(row, col):
                    if value != puzzle.get(row, col):
                        raise ValueError(f"the given in cell ({row}, {col}) has changed")
                    continue
                game._board.set(row, col, value)
                if game.is_wrong(row, col) and ((row, col), value) not in mistakes:
                    raise ValueError(f"the mistake in cell ({row}, {col}) was not counted")
        for (row, col), digits in notes.items():
            if game._is_right(row, col) or not digits or not digits <= set(range(1, SIZE + 1)):
                raise ValueError(f"cell ({row}, {col}) can not have the notes {digits}")
            game._notes[row, col] = set(digits)
        return game

    @property
    def puzzle(self) -> str:
        """The givens as 81 characters, with 0 for the cells to fill."""
        return "".join(
            str(self._board.get(row, col) if self._board.is_given(row, col) else EMPTY)
            for row in range(SIZE)
            for col in range(SIZE)
        )

    @property
    def values(self) -> str:
        """The current digits as 81 characters, with 0 for empty cells."""
        return self._board.to_string()

    @property
    def selected(self) -> Cell | None:
        """The current cell, or None at the start and after picking a digit."""
        return self._selected

    @property
    def position(self) -> Cell | None:
        """The last current cell. Moving continues from here even if there is none now."""
        return self._position

    @property
    def picked(self) -> int | None:
        """The digit to place next, or None at the start.

        When playing cell first, the digit that was entered or chosen last, if any.
        """
        return self._picked

    @property
    def mistakes(self) -> int:
        """How many wrong digits were placed. The same one in the same cell counts once."""
        return len(self._mistakes)

    @property
    def mistakes_made(self) -> frozenset[tuple[Cell, int]]:
        """Every wrong digit placed so far with its cell, also if it was erased."""
        return frozenset(self._mistakes)

    @property
    def limit(self) -> int | None:
        """How many mistakes lose the game, or None if they never do."""
        return self._limit

    @property
    def seconds(self) -> float:
        """How long the game has been played."""
        return self._seconds

    def add_time(self, seconds: float) -> None:
        """Count more playing time. A game that is over takes no more."""
        if seconds < 0:
            raise ValueError(f"seconds must not be negative, got {seconds}")
        if not self.is_over:
            self._seconds += seconds

    @property
    def is_touched(self) -> bool:
        """Tell whether a new game would lose anything: digits, notes or mistakes."""
        return self.values != self.puzzle or bool(self._mistakes or self._notes)

    @property
    def is_won(self) -> bool:
        return is_solved(self._board)

    @property
    def is_lost(self) -> bool:
        return self._limit is not None and self.mistakes >= self._limit

    @property
    def is_over(self) -> bool:
        return self.is_lost or self.is_won

    def get(self, row: int, col: int) -> int:
        return self._board.get(row, col)

    def is_given(self, row: int, col: int) -> bool:
        return self._board.is_given(row, col)

    def is_wrong(self, row: int, col: int) -> bool:
        """Tell whether the cell holds a digit that is not in the solution."""
        return self._board.get(row, col) not in (EMPTY, self._solution.get(row, col))

    def _is_right(self, row: int, col: int) -> bool:
        return self._board.get(row, col) == self._solution.get(row, col)

    def notes(self, row: int, col: int) -> frozenset[int]:
        """The digits noted in an empty cell. A mistake hides them until it is erased."""
        if self._board.get(row, col) != EMPTY:
            return frozenset()
        return frozenset(self._notes.get((row, col), ()))

    @property
    def noted(self) -> dict[Cell, frozenset[int]]:
        """The notes of every cell that has any, also the hidden ones."""
        return {cell: frozenset(digits) for cell, digits in self._notes.items()}

    @property
    def clashes(self) -> frozenset[Cell]:
        """The cells whose digits refused the last note, until the next action."""
        return self._clashes

    @property
    def hints(self) -> int:
        """How many hints were used. All steps of one hint count once."""
        return self._hints

    @property
    def hint(self) -> Hint | None:
        """The hint that is shown, until a digit is placed or erased."""
        return self._hint

    @property
    def hint_stage(self) -> int:
        """0 while the hint only shows where to look, then the number of its step."""
        return self._hint_stage

    @property
    def hint_step(self) -> HintStep | None:
        """The step that the hint is at. At stage 0, the one to look for."""
        return self._hint.steps[max(self._hint_stage - 1, 0)] if self._hint else None

    def ask_hint(self) -> bool:
        """Show where the next step is. Asked again, explain it, one thought at a time.

        Mistakes count as empty cells. Return False if there is no step to show, which
        is so only in a game that is over or saved by an old version.
        """
        if self.is_over:
            return False
        if self._hint is not None:
            self._hint_stage = min(self._hint_stage + 1, len(self._hint.steps))
            return True
        board = self._board.copy()
        for row in range(SIZE):
            for col in range(SIZE):
                if self.is_wrong(row, col):
                    board.set(row, col, EMPTY)
        self._hint, self._hint_stage = find_hint(board), 0
        if self._hint is None:
            return False
        self._hints += 1
        self._selected = None  # So that only the hint stands out.
        return True

    def remaining(self, digit: int) -> int:
        """Count the cells that still need this digit. Wrongly placed ones do not help."""
        return sum(
            self._solution.get(row, col) == digit != self._board.get(row, col)
            for row in range(SIZE)
            for col in range(SIZE)
        )

    def pick(self, digit: int, keep_cell: bool = False) -> None:
        """Pick a digit 1-9. It stays picked until another one is.

        Leaves the current cell. With keep_cell, an empty cell or a mistake stays
        current, so that the digit can be played there.
        """
        _check(digit)
        self._picked = digit
        self._clashes = frozenset()
        if self._selected is not None:
            playable = self._board.get(*self._selected) == EMPTY or self.is_wrong(*self._selected)
            if not (keep_cell and playable):
                self._selected = None

    def select(self, row: int, col: int) -> None:
        """Move to a cell without changing it."""
        self._board.get(row, col)  # Raises for a cell outside the board.
        self._selected = self._position = (row, col)
        self._clashes = frozenset()

    def tap(self, row: int, col: int) -> None:
        """Place the picked digit in a cell.

        A correct digit is locked: tapping it picks that digit instead.
        A mistake elsewhere is only selected, so that it can be erased.
        Tapping it again replaces it.
        Placing the last one of a digit picks the next digit and leaves the cell.
        """
        if self.is_lost:
            return
        was_selected = self._selected == (row, col)
        self.select(row, col)
        value = self._board.get(row, col)
        if value != EMPTY and not self.is_wrong(row, col):
            self._picked = value
        elif value != EMPTY and not was_selected:
            return
        elif self._picked is not None and self.remaining(self._picked) > 0:
            self._place((row, col), self._picked)
            if self.remaining(self._picked) == 0:
                self._pick_next(self._picked)

    def note(self, row: int, col: int) -> None:
        """Add the picked digit to the notes of an empty cell, or remove it.

        A digit that its row, column or box already has is refused, see clashes.
        Mistakes do not count there, because the digit may still belong here.
        A correct digit is picked, like in tap(). A mistake is only selected.
        """
        if self.is_lost:
            return
        self.select(row, col)
        if self._is_right(row, col):
            self._picked = self._board.get(row, col)
        elif self._board.get(row, col) != EMPTY or self._picked is None:
            return
        else:
            self._toggle_note((row, col), self._picked)

    def choose(self, row: int, col: int) -> None:
        """Move to a cell to enter digits there. Never changes the cell.

        A correct digit is picked, so that its other copies can be shown.
        """
        self.select(row, col)
        self._picked = self._board.get(row, col) if self._is_right(row, col) else None

    def enter(self, digit: int) -> None:
        """Place a digit in the current cell and stay there.

        Does nothing without a current cell, in one with a correct digit,
        and with a digit that has no cells left to fill.
        """
        _check(digit)
        cell = self._selected
        if self.is_lost or cell is None or self._is_right(*cell) or self.remaining(digit) == 0:
            return
        self._clashes = frozenset()
        self._picked = digit
        self._place(cell, digit)

    def enter_note(self, digit: int) -> None:
        """Add a digit to the notes of the current cell, or remove it.

        Does nothing unless the cell is empty. Refuses the same digits as note().
        """
        _check(digit)
        cell = self._selected
        if self.is_lost or cell is None or self._board.get(*cell) != EMPTY:
            return
        self._clashes = frozenset()
        self._picked = digit
        self._toggle_note(cell, digit)

    def _place(self, cell: Cell, digit: int) -> None:
        """Write a digit. A mistake is counted, a correct digit clears the notes it settles."""
        self._board.set(*cell, digit)
        self._hint = None
        if self.is_wrong(*cell):
            self._mistakes.add((cell, digit))
            return
        self._notes.pop(cell, None)
        finished = self.remaining(digit) == 0
        for other in list(self._notes) if finished else peers(*cell):
            self._remove_note(other, digit)

    def _toggle_note(self, cell: Cell, digit: int) -> None:
        if digit in self.notes(*cell):
            self._remove_note(cell, digit)
            return
        self._clashes = frozenset(
            other
            for other in peers(*cell)
            if self._board.get(*other) == digit and self._is_right(*other)
        )
        if not self._clashes:
            self._notes.setdefault(cell, set()).add(digit)

    def _remove_note(self, cell: Cell, digit: int) -> None:
        digits = self._notes.get(cell, set())
        digits.discard(digit)
        if not digits:
            self._notes.pop(cell, None)

    def _pick_next(self, finished: int) -> None:
        """Pick the next digit that still has cells to fill. After 9 comes 1."""
        for digit in [*range(finished + 1, SIZE + 1), *range(1, finished)]:
            if self.remaining(digit) > 0:
                self.pick(digit)
                return

    def erase(self) -> None:
        """Clear the mistake in the current cell, or the notes if it is empty."""
        self._clashes = frozenset()
        if self.is_lost or self._selected is None:
            return
        if self.is_wrong(*self._selected):
            self._board.set(*self._selected, EMPTY)
            self._hint = None
        elif self._board.get(*self._selected) == EMPTY:
            self._notes.pop(self._selected, None)


def _check(digit: int) -> None:
    if not 1 <= digit <= SIZE:
        raise ValueError(f"digit must be 1-{SIZE}, got {digit}")
