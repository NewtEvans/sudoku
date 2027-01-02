"""Tests for the puzzle generator."""

from random import Random

import pytest

from sudoku.core import generator
from sudoku.core.board import Board
from sudoku.core.generator import Difficulty, generate
from sudoku.core.solver import count_solutions
from sudoku.core.techniques import Technique, hardest_technique


def count_givens(board: Board) -> int:
    return sum(board.is_given(row, col) for row in range(9) for col in range(9))


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize(
    ("difficulty", "needs"),
    [
        (Difficulty.EASY, {Technique.ONLY_PLACE}),
        (Difficulty.MEDIUM, {Technique.ONLY_DIGIT}),
        (Difficulty.HARD, {Technique.LOCKED, Technique.PAIR}),
    ],
)
def test_puzzle_matches_its_difficulty(
    difficulty: Difficulty, needs: set[Technique], seed: int
) -> None:
    board = generate(difficulty, Random(seed))
    assert hardest_technique(board) in needs
    assert count_solutions(board) == 1


@pytest.mark.parametrize("seed", range(10))
def test_number_of_clues(seed: int) -> None:
    assert count_givens(generate(Difficulty.EASY, Random(seed))) == 40
    assert count_givens(generate(Difficulty.MEDIUM, Random(seed))) <= 34
    assert count_givens(generate(Difficulty.HARD, Random(seed))) <= 28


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
    remove_clues = generator._remove_clues
    grids: list[str] = []

    def fail_twice(solution: Board, difficulty: Difficulty, rng: Random) -> Board | None:
        grids.append(solution.to_string())
        return None if len(grids) <= 2 else remove_clues(solution, difficulty, rng)

    monkeypatch.setattr(generator, "_remove_clues", fail_twice)
    board = generate(Difficulty.EASY, Random(1))
    assert count_givens(board) == 40
    assert len(set(grids)) == 3  # Each attempt used a new full grid.


def test_remove_clues_reports_an_unreachable_target() -> None:
    # Not every grid leads to a hard puzzle, so some of these attempts must fail.
    results = [
        generator._remove_clues(generator._full_grid(Random(seed)), Difficulty.HARD, Random(seed))
        for seed in range(10)
    ]
    assert None in results
    assert any(results)
