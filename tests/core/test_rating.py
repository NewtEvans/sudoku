"""Tests for rating the whole solution of a puzzle."""

import pytest
from puzzles import HARD, PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.rating import rate
from sudoku.core.techniques import Technique

NEEDS_A_PAIR = "040000600082060031650300040090006700060700005000200810000005170800900000030002954"


def test_rates_an_easy_puzzle() -> None:
    rating = rate(Board.from_string(PUZZLE))
    assert rating is not None
    assert rating.hardest <= Technique.LINE_PLACE
    assert rating.hard_steps == 0


def test_counts_the_steps_that_only_rule_digits_out() -> None:
    rating = rate(Board.from_string(NEEDS_A_PAIR))
    assert rating is not None
    assert rating.hardest == Technique.PAIR
    assert rating.hard_steps >= 1


def test_harder_puzzle_has_a_higher_score_and_fewer_ways() -> None:
    easy, hard = rate(Board.from_string(PUZZLE)), rate(Board.from_string(NEEDS_A_PAIR))
    assert easy is not None and hard is not None
    assert hard.score > easy.score
    assert hard.ways < easy.ways


def test_one_empty_cell() -> None:
    rating = rate(Board.from_string("0" + SOLUTION[1:]))
    assert rating is not None
    # One way to go on. The step costs 4 and one of 729 candidates is left.
    assert (rating.hardest, rating.ways) == (Technique.BOX_PLACE, 1)
    assert rating.score == pytest.approx(4 / 729)


def test_full_board_has_nothing_to_rate() -> None:
    rating = rate(Board.from_string(SOLUTION))
    assert rating is not None
    assert (rating.hard_steps, rating.score, rating.ways) == (0, 0, 0)


@pytest.mark.parametrize("text", [HARD[0], "0" * 81, "55" + "0" * 79])
def test_none_when_the_techniques_are_not_enough(text: str) -> None:
    assert rate(Board.from_string(text)) is None


def test_does_not_change_the_input() -> None:
    board = Board.from_string(PUZZLE)
    rate(board)
    assert board.to_string() == PUZZLE
