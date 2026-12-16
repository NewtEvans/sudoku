"""Tests for the sudoku solver."""

import pytest
from puzzles import HARD, PUZZLE, SEVENTEEN_CLUES, SOLUTION

from sudoku.core.board import Board
from sudoku.core.solver import count_solutions, solve

EMPTY_GRID = "0" * 81


def without(text: str, cells: list[tuple[int, int]]) -> str:
    chars = list(text)
    for row, col in cells:
        chars[row * 9 + col] = "0"
    return "".join(chars)


# These four cells hold 6 7 / 7 6, which can be swapped: exactly two solutions.
TWO_SOLUTIONS = without(SOLUTION, [(0, 3), (0, 4), (3, 3), (3, 4)])

# No rule is broken yet, but (0, 8) needs a 9 and its column already has one.
DEAD_END = "123456780" + "0" * 9 + "000000009" + "0" * 54

# No solution, but no cell runs out of candidates early. A search that looks only
# at cells, not at where each digit still fits, would run for minutes here.
SLOW_DEAD_END = "000005080000601043000000000010500000000106000300000005530000061000000004000000000"

# Two 5s in the first row, with empty cells left.
CONFLICT = "55" + "0" * 79


class TestSolve:
    @pytest.mark.parametrize(
        ("puzzle", "solution"),
        [(PUZZLE, SOLUTION), HARD, SEVENTEEN_CLUES, (SOLUTION, SOLUTION)],
        ids=["easy", "hard", "17 clues", "already solved"],
    )
    def test_finds_the_known_solution(self, puzzle: str, solution: str) -> None:
        solved = solve(Board.from_string(puzzle))
        assert solved is not None
        assert solved.to_string() == solution

    @pytest.mark.parametrize(
        "text",
        [DEAD_END, SLOW_DEAD_END, CONFLICT, "1" + SOLUTION[1:]],
        ids=["dead end", "slow dead end", "conflict", "full board with a mistake"],
    )
    def test_returns_none_without_a_solution(self, text: str) -> None:
        assert solve(Board.from_string(text)) is None

    def test_does_not_change_the_input(self) -> None:
        board = Board.from_string(PUZZLE)
        solve(board)
        assert board.to_string() == PUZZLE

    def test_keeps_the_original_givens(self) -> None:
        board = Board.from_string(PUZZLE)
        board.set(0, 2, 4)
        solved = solve(board)
        assert solved is not None
        assert solved.is_given(0, 0)
        assert not solved.is_given(0, 2)
        assert not solved.is_given(0, 3)

    def test_respects_player_entries(self) -> None:
        board = Board.from_string(PUZZLE)
        board.set(0, 2, 1)  # Allowed by the rules, but the solution has 4 here.
        assert solve(board) is None


class TestCountSolutions:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            pytest.param(PUZZLE, 1, id="unique"),
            pytest.param(SEVENTEEN_CLUES[0], 1, id="17 clues"),
            pytest.param(SOLUTION, 1, id="already solved"),
            pytest.param(TWO_SOLUTIONS, 2, id="two solutions"),
            pytest.param(DEAD_END, 0, id="dead end"),
            pytest.param(SLOW_DEAD_END, 0, id="slow dead end"),
            pytest.param(CONFLICT, 0, id="conflict"),
        ],
    )
    def test_counts(self, text: str, expected: int) -> None:
        assert count_solutions(Board.from_string(text), limit=10) == expected

    def test_stops_at_the_limit(self) -> None:
        board = Board.from_string(EMPTY_GRID)
        assert count_solutions(board) == 2
        assert count_solutions(board, limit=5) == 5

    def test_does_not_change_the_input(self) -> None:
        board = Board.from_string(PUZZLE)
        count_solutions(board)
        assert board.to_string() == PUZZLE

    @pytest.mark.parametrize("limit", [0, -1])
    def test_rejects_limit_below_one(self, limit: int) -> None:
        with pytest.raises(ValueError, match="limit"):
            count_solutions(Board.from_string(PUZZLE), limit=limit)
