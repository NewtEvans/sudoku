"""Tests for the puzzle generator."""

from random import Random

import pytest

from sudoku.core import generator
from sudoku.core.board import Board
from sudoku.core.generator import Difficulty, generate
from sudoku.core.solver import count_solutions


def count_givens(board: Board) -> int:
    return sum(board.is_given(row, col) for row in range(9) for col in range(9))


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("difficulty", Difficulty)
def test_puzzle_has_the_right_clues_and_one_solution(difficulty: Difficulty, seed: int) -> None:
    board = generate(difficulty, Random(seed))
    assert count_givens(board) == difficulty.value
    assert board.to_string().count("0") == 81 - difficulty.value
    assert count_solutions(board) == 1


def test_harder_puzzles_have_fewer_clues() -> None:
    assert Difficulty.EASY.value > Difficulty.MEDIUM.value > Difficulty.HARD.value


def test_same_seed_gives_the_same_puzzle() -> None:
    first = generate(Difficulty.EASY, Random(7))
    second = generate(Difficulty.EASY, Random(7))
    assert first.to_string() == second.to_string()


def test_different_seeds_give_different_puzzles() -> None:
    puzzles = {generate(Difficulty.EASY, Random(seed)).to_string() for seed in range(5)}
    assert len(puzzles) == 5


def test_puzzles_differ_without_a_seed() -> None:
    first, second = generate(Difficulty.EASY), generate(Difficulty.EASY)
    assert first.to_string() != second.to_string()


def test_starts_again_when_the_target_is_out_of_reach(monkeypatch: pytest.MonkeyPatch) -> None:
    # A real miss is too rare to wait for, so make the first two attempts fail.
    remove_clues = generator._remove_clues
    grids: list[str] = []

    def fail_twice(solution: Board, clues: int, rng: Random) -> Board | None:
        grids.append(solution.to_string())
        return None if len(grids) <= 2 else remove_clues(solution, clues, rng)

    monkeypatch.setattr(generator, "_remove_clues", fail_twice)
    board = generate(Difficulty.EASY, Random(1))
    assert count_givens(board) == Difficulty.EASY.value
    assert len(set(grids)) == 3  # Each attempt used a new full grid.


def test_remove_clues_reports_an_unreachable_target() -> None:
    # No sudoku with fewer than 17 clues has a single solution.
    solution = generator._full_grid(Random(1))
    assert generator._remove_clues(solution, 16, Random(1)) is None
