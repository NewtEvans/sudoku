"""Tests for the next step that is shown to a player."""

from random import Random

import pytest
from puzzles import PUZZLE, SEVENTEEN_CLUES, SOLUTION

from sudoku.core.board import Board
from sudoku.core.generator import Difficulty, generate
from sudoku.core.hints import Hint, House, find_hint
from sudoku.core.rules import peers
from sudoku.core.solver import solve
from sudoku.core.techniques import PLACING, Technique


def hint(text: str) -> Hint:
    found = find_hint(Board.from_string(text))
    assert found is not None
    return found


def test_only_place_in_a_box() -> None:
    # The 1s in rows 0 and 1 leave row 2, where the first box has one empty cell.
    found = hint("000100000" + "000000100" + "023000000" + "0" * 54)
    assert (found.cell, found.digit, found.technique) == ((2, 0), 1, Technique.BOX_PLACE)
    [step] = found.steps
    assert step.digits == (1,)
    assert step.house is House.BOX
    assert step.cells == {(0, 3), (1, 6)}
    assert step.area == {(row, col) for row in range(3) for col in range(3)}
    assert step.changed == {(2, 0)}


@pytest.mark.parametrize("turned", [False, True])
def test_only_place_in_a_line(turned: bool) -> None:
    # Row 0 misses 7, 8 and 9 at columns 0, 4 and 8. The 9s are in columns 4 and 8.
    rows = ["023406780".replace("7", "1").replace("8", "5")] + ["0" * 9] * 8
    rows[4] = "000090000"
    rows[7] = "000000009"
    if turned:
        rows = ["".join(row[col] for row in rows) for col in range(9)]
    found = hint("".join(rows))
    assert (found.cell, found.digit, found.technique) == ((0, 0), 9, Technique.LINE_PLACE)
    assert found.steps[0].house is (House.COLUMN if turned else House.ROW)
    expected = {(4, 4), (7, 8)}
    assert found.steps[0].cells == ({(c, r) for r, c in expected} if turned else expected)


def test_only_digit_left_in_a_cell() -> None:
    rows = [
        "012300008",
        *["0" * 9] * 3,
        "400000000",
        "500000000",
        "0" * 9,
        "600000000",
        "7" + "0" * 8,
    ]
    found = hint("".join(rows))
    assert (found.cell, found.digit, found.technique) == ((0, 0), 9, Technique.ONLY_DIGIT)
    [step] = found.steps
    assert step.area == frozenset()
    assert step.house is None
    assert step.cells == {(0, 1), (0, 2), (0, 3), (0, 8), (4, 0), (5, 0), (7, 0), (8, 0)}


def test_an_easy_step_comes_before_a_hard_one() -> None:
    found = hint(PUZZLE)
    assert found.technique is Technique.BOX_PLACE
    assert len(found.steps) == 1


def test_nothing_to_do() -> None:
    assert find_hint(Board.from_string(SOLUTION)) is None
    assert find_hint(Board.from_string("0" * 81)) is None
    assert find_hint(Board.from_string("11" + "0" * 79)) is None


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("difficulty", Difficulty)
def test_hints_solve_the_whole_puzzle(difficulty: Difficulty, seed: int) -> None:
    board = generate(difficulty, Random(seed))
    solution = solve(board)
    assert solution is not None
    used = set()
    while "0" in board.to_string():
        found = find_hint(board)
        assert found is not None
        row, col = found.cell
        assert board.get(row, col) == 0
        assert found.digit == solution.get(row, col)
        *before, last = found.steps
        assert last.technique in PLACING
        assert last.digits == (found.digit,)
        assert last.changed == {found.cell}
        for step in before:
            used.add(step.technique)
            assert step.technique not in PLACING
            assert step.changed and step.cells and step.digits
            assert step.house is not None
            assert step.cells <= step.area
            assert (step.other is not None) == (step.technique is Technique.LOCKED)
            assert step.other is not step.house
            # What stays true: the digits are in these cells, or nowhere else near them.
            assert all(board.get(*cell) == 0 for cell in step.cells | step.changed)
            inside = {solution.get(*cell) for cell in step.cells}
            assert set(step.digits) <= inside
            if step.changed.isdisjoint(step.cells):
                assert not {solution.get(*cell) for cell in step.changed} & set(step.digits)
            else:
                assert inside == set(step.digits)
        board.set(row, col, found.digit)
    if difficulty in (Difficulty.HARD, Difficulty.EXPERT):
        assert used


@pytest.mark.parametrize("seed", range(10))
def test_only_needed_steps_are_explained(seed: int) -> None:
    board = generate(Difficulty.HARD, Random(seed))
    while "0" in board.to_string():
        found = find_hint(board)
        assert found is not None
        *before, last = found.steps
        # Each one must touch the target, its area or the area of a later step.
        for index, step in enumerate(before):
            near = set(last.area or {found.cell})
            for later in before[index + 1 :]:
                near |= later.area | later.cells
                near |= {cell for each in later.cells for cell in peers(*each)}
            assert step.changed & near
        board.set(*found.cell, found.digit)


def test_seventeen_clues_has_a_hint() -> None:
    assert hint(SEVENTEEN_CLUES[0]).digit
