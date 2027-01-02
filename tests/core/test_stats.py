"""Tests for the statistics of finished games."""

import json

import pytest
from puzzles import HARD, PUZZLE, SEVENTEEN_CLUES, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.stats import Results, Stats


def finished(seconds: float, puzzle: tuple[str, str] = (PUZZLE, SOLUTION)) -> Game:
    """A won game that took this long."""
    return Game.restore(Board.from_string(puzzle[0]), puzzle[1], set(), None, int(seconds), {})


def lost() -> Game:
    game = Game(Board.from_string(PUZZLE), 1)
    game.select(0, 2)
    game.enter(1)
    assert game.is_lost
    return game


def test_starts_empty() -> None:
    for difficulty in Difficulty:
        results = Stats().of(difficulty)
        assert results == Results()
        assert results.best is results.average is None


def test_counts_wins_with_the_best_and_the_average_time() -> None:
    stats = Stats()
    assert stats.record(finished(100), Difficulty.EASY)
    assert not stats.record(finished(200, HARD), Difficulty.EASY)
    assert stats.record(finished(60, SEVENTEEN_CLUES), Difficulty.EASY)
    results = stats.of(Difficulty.EASY)
    assert (results.won, results.lost, results.best, results.average) == (3, 0, 60, 120)


def test_the_same_time_is_not_a_new_best() -> None:
    stats = Stats()
    stats.record(finished(100), Difficulty.EASY)
    assert not stats.record(finished(100, HARD), Difficulty.EASY)


def test_loss_has_no_time() -> None:
    stats = Stats()
    assert not stats.record(lost(), Difficulty.HARD)
    assert stats.of(Difficulty.HARD) == Results(lost=1)


def test_win_with_hints_is_counted_apart() -> None:
    stats = Stats()
    stats.record(finished(100), Difficulty.EASY)
    helped = Game.restore(Board.from_string(HARD[0]), HARD[1], set(), None, 5, {}, hints=1)
    assert not stats.record(helped, Difficulty.EASY)
    assert stats.of(Difficulty.EASY) == Results(won=1, seconds=100, best=100, hinted=1)
    assert Stats.from_text(stats.to_text()).of(Difficulty.EASY).hinted == 1


def test_statistics_from_before_hints_have_none() -> None:
    data = json.loads(Stats().to_text())
    data["results"] = {"EASY": {"won": 1, "lost": 0, "seconds": 9, "best": 9}}
    assert Stats.from_text(json.dumps(data)).of(Difficulty.EASY) == Results(1, 0, 9, 9, hinted=0)


def test_difficulties_are_separate() -> None:
    stats = Stats()
    stats.record(finished(50), Difficulty.EASY)
    assert stats.record(finished(100, HARD), Difficulty.HARD)
    assert stats.of(Difficulty.EASY).best == 50
    assert stats.of(Difficulty.MEDIUM) == Results()


def test_a_game_counts_once_also_after_a_restart() -> None:
    stats = Stats()
    stats.record(finished(100), Difficulty.EASY)
    assert not stats.record(finished(90), Difficulty.EASY)
    again = Stats.from_text(stats.to_text())
    assert not again.record(finished(90), Difficulty.EASY)
    assert again.of(Difficulty.EASY) == Results(won=1, seconds=100, best=100)


def test_an_unfinished_game_does_not_count() -> None:
    stats = Stats()
    game = Game(Board.from_string(PUZZLE))
    with pytest.raises(ValueError, match="not over"):
        stats.record(game, Difficulty.EASY)
    assert stats.of(Difficulty.EASY) == Results()


def test_reset_forgets_everything_but_the_last_game() -> None:
    stats = Stats()
    stats.record(finished(100), Difficulty.EASY)
    stats.reset()
    assert stats.of(Difficulty.EASY) == Results()
    # The finished game may still be stored, and must not come back.
    stats.record(finished(100), Difficulty.EASY)
    assert stats.of(Difficulty.EASY) == Results()


def test_text_keeps_everything() -> None:
    stats = Stats()
    stats.record(finished(100), Difficulty.EASY)
    stats.record(lost(), Difficulty.EASY)  # The same puzzle: not counted.
    stats.record(finished(70, HARD), Difficulty.EXPERT)
    again = Stats.from_text(stats.to_text())
    assert [again.of(each) for each in Difficulty] == [stats.of(each) for each in Difficulty]


@pytest.mark.parametrize(
    "change",
    [
        {"version": 0},
        {"last": 5},
        {"results": []},
        {"results": {"GONE": {"won": 0, "lost": 0, "seconds": 0, "best": None}}},
        {"results": {"EASY": {"won": -1, "lost": 0, "seconds": 0, "best": None}}},
        {"results": {"EASY": {"won": True, "lost": 0, "seconds": 9, "best": 9}}},
        {"results": {"EASY": {"won": 0, "lost": 0, "seconds": 0, "best": 5}}},
        {"results": {"EASY": {"won": 1, "lost": 0, "seconds": 9, "best": None}}},
        {"results": {"EASY": {"won": 2, "lost": 0, "seconds": 9, "best": 5}}},
        {"results": {"EASY": {"won": 1}}},
        {"results": {"EASY": 5}},
    ],
)
def test_damaged_text_is_refused(change: dict[str, object]) -> None:
    data = {**json.loads(Stats().to_text()), **change}
    with pytest.raises(ValueError):
        Stats.from_text(json.dumps(data))


@pytest.mark.parametrize("text", ["", "5", "[]", "{}", "[" * 100_000])
def test_other_text_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        Stats.from_text(text)
