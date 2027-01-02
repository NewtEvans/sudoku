"""Tests for solving the way a person does."""

from random import Random

import pytest
from puzzles import HARD, PUZZLE, SOLUTION

from sudoku.core import generator
from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.solver import count_solutions, solve
from sudoku.core.techniques import Grid, Technique, hardest_technique

# One puzzle for each technique that it can not be solved without. Those for LINE_PLACE,
# TRIPLE and X_WING come from the public domain bank of Sudoku Exchange.
NEEDS = {
    Technique.LINE_PLACE: (
        "002806100000090000300000007003000200600704008820000045000010000140080063030050080"
    ),
    Technique.TRIPLE: (
        "013090460800000005000040000200000001970010043060705090089403710000000000000678000"
    ),
    Technique.X_WING: (
        "970306042805000109000050000207000304010020080400738001000905000000000000100847003"
    ),
    Technique.BOX_PLACE: (
        "001800002050000091000014050807600000046200085000000040900471006072008100410002000"
    ),
    Technique.ONLY_DIGIT: (
        "400000000000450197009206500890300000057004380300570020020000000040035060500020004"
    ),
    Technique.LOCKED: (
        "320070804140023009076050000000000936003007000000305040000600003000008105060500790"
    ),
    Technique.PAIR: (
        "040000600082060031650300040090006700060700005000200810000005170800900000030002954"
    ),
}


def grid_with(options: dict[int, set[int]]) -> Grid:
    """An empty grid, but with only these digits possible in some cells (0-80)."""
    grid = Grid(Board.from_string("0" * CELLS))
    for index, digits in options.items():
        grid.options[index] = sum(1 << digit for digit in digits)
    return grid


def options(grid: Grid, index: int) -> set[int]:
    return {digit for digit in range(1, SIZE + 1) if grid.options[index] >> digit & 1}


class TestHardestTechnique:
    @pytest.mark.parametrize("technique", Technique)
    def test_names_the_technique_a_puzzle_needs(self, technique: Technique) -> None:
        assert hardest_technique(Board.from_string(NEEDS[technique])) == technique

    def test_well_known_puzzle_is_easy(self) -> None:
        assert hardest_technique(Board.from_string(PUZZLE)) == Technique.BOX_PLACE

    def test_full_board_needs_nothing_harder(self) -> None:
        assert hardest_technique(Board.from_string(SOLUTION)) == Technique.BOX_PLACE

    @pytest.mark.parametrize(
        "text",
        [
            pytest.param(HARD[0], id="too hard"),
            pytest.param("0" * CELLS, id="many solutions"),
            pytest.param("55" + "0" * 79, id="broken rule"),
            pytest.param("123456780" + "0" * 9 + "000000009" + "0" * 54, id="dead end"),
        ],
    )
    def test_none_when_the_techniques_are_not_enough(self, text: str) -> None:
        assert hardest_technique(Board.from_string(text)) is None

    def test_none_when_the_limit_is_too_low(self) -> None:
        board = Board.from_string(NEEDS[Technique.PAIR])
        assert hardest_technique(board, limit=Technique.LOCKED) is None
        assert hardest_technique(board, limit=Technique.PAIR) == Technique.PAIR

    def test_does_not_change_the_input(self) -> None:
        board = Board.from_string(PUZZLE)
        hardest_technique(board)
        assert board.to_string() == PUZZLE


class TestTechniques:
    def test_only_place_in_a_line(self) -> None:
        # No other cell of the first row can have a 5.
        grid = grid_with({index: {1, 2, 3, 4, 6, 7, 8, 9} for index in range(1, SIZE)})
        assert not grid.apply(Technique.BOX_PLACE)
        assert grid.apply(Technique.LINE_PLACE)
        assert options(grid, 0) == set()  # Filled.
        assert 5 not in options(grid, 9)

    def test_only_place_in_a_box(self) -> None:
        others = (1, 2, 9, 10, 11, 18, 19, 20)
        grid = grid_with({index: {1, 2, 3, 4, 6, 7, 8, 9} for index in others})
        assert grid.apply(Technique.BOX_PLACE)
        assert options(grid, 0) == set()

    def test_only_digit(self) -> None:
        grid = grid_with({40: {7}})
        assert grid.apply(Technique.ONLY_DIGIT)
        assert grid.left == CELLS - 1
        assert 7 not in options(grid, 36)

    def test_locked_in_a_box(self) -> None:
        # In the first box, 5 fits only in the first row.
        grid = grid_with({index: {1, 2, 3} for index in (9, 10, 11, 18, 19, 20)})
        assert grid.apply(Technique.LOCKED)
        assert all(5 not in options(grid, index) for index in range(3, SIZE))
        assert all(5 in options(grid, index) for index in range(3))

    def test_locked_in_a_line(self) -> None:
        # In the first row, 5 fits only in the first box.
        grid = grid_with({index: {1, 2, 3} for index in range(3, SIZE)})
        assert grid.apply(Technique.LOCKED)
        assert all(5 not in options(grid, index) for index in (9, 10, 11, 18, 19, 20))
        assert all(5 in options(grid, index) for index in range(3))

    def test_two_cells_with_the_same_two_digits(self) -> None:
        grid = grid_with({0: {4, 6}, 5: {4, 6}})
        assert grid.apply(Technique.PAIR)
        assert options(grid, 0) == options(grid, 5) == {4, 6}
        assert all(options(grid, index).isdisjoint({4, 6}) for index in (1, 2, 3, 4, 6, 7, 8))

    def test_two_digits_with_the_same_two_cells(self) -> None:
        # In the first row, 4 and 6 fit only in cells 0 and 5.
        others = (1, 2, 3, 4, 6, 7, 8)
        grid = grid_with({index: {1, 2, 3, 5, 7, 8, 9} for index in others})
        assert grid.apply(Technique.PAIR)
        assert options(grid, 0) == options(grid, 5) == {4, 6}

    def test_three_cells_with_the_same_three_digits(self) -> None:
        # No cell has to have all three.
        grid = grid_with({0: {4, 6}, 4: {6, 8}, 8: {4, 8}})
        assert not grid.apply(Technique.PAIR)
        assert grid.apply(Technique.TRIPLE)
        assert options(grid, 0) == {4, 6}
        assert all(options(grid, index).isdisjoint({4, 6, 8}) for index in (1, 2, 3, 5, 6, 7))

    def test_three_digits_with_the_same_three_cells(self) -> None:
        # In the first row, 4, 6 and 8 fit only in cells 0, 4 and 8.
        grid = grid_with({index: {1, 2, 3, 5, 7, 9} for index in (1, 2, 3, 5, 6, 7)})
        assert grid.apply(Technique.TRIPLE)
        assert all(options(grid, index) == {4, 6, 8} for index in (0, 4, 8))

    @pytest.mark.parametrize("turned", [False, True], ids=["rows", "columns"])
    def test_x_wing(self, turned: bool) -> None:
        def at(row: int, col: int) -> int:
            return col * SIZE + row if turned else row * SIZE + col

        # In two rows, 5 fits only in the same two columns.
        no_five = {1, 2, 3, 4, 6, 7, 8, 9}
        grid = grid_with({at(row, col): no_five for row in (0, 4) for col in range(9) if col % 7})
        assert grid.apply(Technique.X_WING)
        for row in range(SIZE):
            assert all((5 in options(grid, at(row, col))) == (row in (0, 4)) for col in (0, 7))
            assert row in (0, 4) or 5 in options(grid, at(row, 1))

    @pytest.mark.parametrize("technique", Technique)
    def test_reports_when_it_does_not_help(self, technique: Technique) -> None:
        assert not grid_with({}).apply(technique)

    @pytest.mark.parametrize("seed", range(20))
    def test_never_rules_out_the_right_digit(self, seed: int) -> None:
        rng = Random(seed)
        solution = generator._full_grid(rng).to_string()
        # Random clues with a single solution, also puzzles that are too hard.
        chars = list(solution)
        for index in rng.sample(range(CELLS), CELLS):
            digit, chars[index] = chars[index], "0"
            if count_solutions(Board.from_string("".join(chars))) != 1:
                chars[index] = digit
        board = Board.from_string("".join(chars))
        assert solve(board) is not None
        grid = Grid(board)
        while any(grid.apply(technique) for technique in Technique):
            for index, digit in enumerate(solution):
                assert not grid.options[index] or int(digit) in options(grid, index)
