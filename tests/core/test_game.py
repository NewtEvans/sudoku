"""Tests for the state of a game in progress."""

from random import Random

import pytest
from puzzles import PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty, generate


@pytest.fixture
def game() -> Game:
    return Game(Board.from_string(PUZZLE))


@pytest.fixture
def almost_won() -> Game:
    """Only (0, 2) is missing and it needs a 4."""
    return Game(Board.from_string(SOLUTION[:2] + "0" + SOLUTION[3:]))


class TestNewGame:
    def test_starts_with_the_puzzle(self, game: Game) -> None:
        assert game.get(0, 0) == 5
        assert game.get(0, 2) == 0
        assert game.is_given(0, 0)
        assert not game.is_given(0, 2)
        assert game.selected is None
        assert game.conflicts == frozenset()
        assert not game.is_won

    def test_plays_on_its_own_copy(self) -> None:
        board = Board.from_string(PUZZLE)
        game = Game(board)
        game.select(0, 2)
        game.enter(4)
        assert board.get(0, 2) == 0

    def test_new_generates_a_puzzle(self) -> None:
        game = Game.new(Difficulty.EASY, Random(1))
        expected = generate(Difficulty.EASY, Random(1)).to_string()
        cells = [game.get(row, col) for row in range(9) for col in range(9)]
        assert "".join(map(str, cells)) == expected


class TestSelect:
    @pytest.mark.parametrize("cell", [(0, 0), (0, 2)], ids=["given", "empty"])
    def test_selects_any_cell(self, game: Game, cell: tuple[int, int]) -> None:
        game.select(*cell)
        assert game.selected == cell

    @pytest.mark.parametrize(("row", "col"), [(-1, 0), (9, 0), (0, -1), (0, 9)])
    def test_rejects_out_of_range(self, game: Game, row: int, col: int) -> None:
        game.select(4, 4)
        with pytest.raises(ValueError, match="row|col"):
            game.select(row, col)
        assert game.selected == (4, 4)


class TestEnterAndErase:
    def test_enter_fills_the_selected_cell(self, game: Game) -> None:
        game.select(0, 2)
        assert game.enter(4)
        assert game.get(0, 2) == 4

    def test_enter_overwrites_and_erase_clears(self, game: Game) -> None:
        game.select(0, 2)
        game.enter(4)
        assert game.enter(1)
        assert game.get(0, 2) == 1
        assert game.erase()
        assert game.get(0, 2) == 0

    def test_nothing_selected_changes_nothing(self, game: Game) -> None:
        assert not game.enter(4)
        assert not game.erase()

    def test_given_cannot_be_changed(self, game: Game) -> None:
        game.select(0, 0)
        assert not game.enter(4)
        assert not game.erase()
        assert game.get(0, 0) == 5

    @pytest.mark.parametrize("digit", [-1, 0, 10])
    def test_enter_rejects_an_invalid_digit(self, game: Game, digit: int) -> None:
        # Invalid even with nothing selected: it is a bug in the caller.
        with pytest.raises(ValueError, match="digit"):
            game.enter(digit)

    def test_wrong_digit_is_accepted_and_reported(self, game: Game) -> None:
        game.select(0, 2)
        assert game.enter(5)
        assert game.conflicts == {(0, 0), (0, 2)}


class TestUndo:
    def test_nothing_to_undo(self, game: Game) -> None:
        assert not game.undo()

    def test_takes_back_changes_one_by_one(self, game: Game) -> None:
        game.select(0, 2)
        game.enter(4)
        game.enter(1)
        game.erase()
        seen = []
        while game.undo():
            seen.append(game.get(0, 2))
        assert seen == [1, 4, 0]

    def test_selects_the_changed_cell(self, game: Game) -> None:
        game.select(0, 2)
        game.enter(4)
        game.select(8, 0)
        game.undo()
        assert game.selected == (0, 2)

    def test_skips_actions_that_changed_nothing(self, game: Game) -> None:
        game.select(0, 2)
        assert not game.erase()
        assert game.enter(4)
        assert not game.enter(4)
        assert game.undo()
        assert game.get(0, 2) == 0
        assert not game.undo()

    def test_can_undo_only_after_a_change(self, game: Game) -> None:
        assert not game.can_undo
        game.select(0, 2)
        assert not game.can_undo
        game.enter(4)
        assert game.can_undo
        game.undo()
        assert not game.can_undo

    def test_cannot_undo_a_won_game(self, almost_won: Game) -> None:
        almost_won.select(0, 2)
        almost_won.enter(4)
        assert not almost_won.can_undo


class TestWin:
    def test_last_correct_digit_wins(self, almost_won: Game) -> None:
        almost_won.select(0, 2)
        almost_won.enter(4)
        assert almost_won.is_won

    def test_full_board_with_a_mistake_is_not_won(self, almost_won: Game) -> None:
        almost_won.select(0, 2)
        almost_won.enter(5)
        assert not almost_won.is_won
        assert almost_won.enter(4)
        assert almost_won.is_won

    def test_won_game_no_longer_changes(self, almost_won: Game) -> None:
        almost_won.select(0, 2)
        almost_won.enter(4)
        assert not almost_won.enter(5)
        assert not almost_won.erase()
        assert not almost_won.undo()
        assert almost_won.is_won

    def test_whole_game_from_start_to_win(self, game: Game) -> None:
        for index, digit in enumerate(SOLUTION):
            row, col = divmod(index, 9)
            if not game.is_given(row, col):
                assert not game.is_won
                game.select(row, col)
                assert game.enter(int(digit))
        assert game.is_won
