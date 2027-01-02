"""Tests for the puzzle generator."""

from random import Random

import pytest

from sudoku.core import generator
from sudoku.core.board import Board
from sudoku.core.expert import PUZZLES
from sudoku.core.generator import Difficulty, generate
from sudoku.core.rating import rate
from sudoku.core.solver import count_solutions
from sudoku.core.techniques import Technique, hardest_technique


def count_givens(board: Board) -> int:
    return sum(board.is_given(row, col) for row in range(9) for col in range(9))


@pytest.mark.parametrize("seed", range(10))
@pytest.mark.parametrize(
    ("difficulty", "needs"),
    [
        (Difficulty.EASY, {Technique.BOX_PLACE, Technique.LINE_PLACE}),
        (Difficulty.MEDIUM, {Technique.ONLY_DIGIT}),
        (Difficulty.HARD, {Technique.LOCKED, Technique.PAIR}),
        (Difficulty.EXPERT, {Technique.TRIPLE, Technique.X_WING}),
    ],
)
def test_puzzle_matches_its_difficulty(
    difficulty: Difficulty, needs: set[Technique], seed: int
) -> None:
    board = generate(difficulty, Random(seed))
    assert hardest_technique(board) in needs
    assert count_solutions(board) == 1
    assert count_givens(board) <= 32
    # Symmetric around the center.
    empty = [char == "0" for char in board.to_string()]
    assert empty == empty[::-1]


@pytest.mark.parametrize("seed", range(10))
def test_easy_has_more_ways_to_go_on_than_medium(seed: int) -> None:
    easy = rate(generate(Difficulty.EASY, Random(seed)))
    medium = rate(generate(Difficulty.MEDIUM, Random(seed)))
    assert easy is not None and medium is not None
    assert easy.ways >= 10 > 8 >= medium.ways


@pytest.mark.parametrize("seed", range(30))
@pytest.mark.parametrize("difficulty", [Difficulty.HARD, Difficulty.EXPERT])
def test_hard_techniques_are_needed_more_than_once(difficulty: Difficulty, seed: int) -> None:
    rating = rate(generate(difficulty, Random(seed)))
    assert rating is not None
    assert rating.hard_steps >= 2


def test_every_stored_puzzle_is_an_expert_one() -> None:
    assert len(set(PUZZLES)) == len(PUZZLES) >= 100
    for puzzle in PUZZLES:
        assert hardest_technique(Board.from_string(puzzle)) in (Technique.TRIPLE, Technique.X_WING)


def test_a_stored_puzzle_looks_different_every_time() -> None:
    boards = [generator._vary(PUZZLES[0], Random(seed)) for seed in range(50)]
    assert len({board.to_string() for board in boards}) == 50
    expected = hardest_technique(Board.from_string(PUZZLES[0]))
    assert {hardest_technique(board) for board in boards} == {expected}


@pytest.mark.parametrize("difficulty", Difficulty)
def test_same_seed_gives_the_same_puzzle(difficulty: Difficulty) -> None:
    first = generate(difficulty, Random(7))
    second = generate(difficulty, Random(7))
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
    assert hardest_technique(board) is not None
    assert len(set(grids)) == len(grids) >= 3  # Each attempt used a new full grid.


def test_remove_clues_reports_an_unreachable_target() -> None:
    # Not every grid leads to a hard puzzle, so some of these attempts must fail.
    results = [
        generator._remove_clues(generator._full_grid(Random(seed)), Difficulty.HARD, Random(seed))
        for seed in range(10)
    ]
    assert None in results
    assert any(results)
