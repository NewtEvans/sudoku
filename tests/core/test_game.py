"""Tests for the state of a game in progress."""

from random import Random

import pytest
from puzzles import HARD, PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import MISTAKE_LIMIT, Game
from sudoku.core.generator import Difficulty, generate

# In PUZZLE, (0, 2) is empty and needs a 4. A 1 there breaks no rule yet, but it is wrong.
CELL, RIGHT, WRONG = (0, 2), 4, 1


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
        assert game.get(*CELL) == 0
        assert game.is_given(0, 0)
        assert not game.is_given(*CELL)
        assert game.selected is None
        assert game.picked is None
        assert game.mistakes == 0
        assert not game.is_won

    def test_plays_on_its_own_copy(self) -> None:
        board = Board.from_string(PUZZLE)
        game = Game(board)
        game.pick(RIGHT)
        game.tap(*CELL)
        assert board.get(*CELL) == 0

    def test_new_generates_a_puzzle(self) -> None:
        game = Game.new(Difficulty.EASY, Random(1))
        expected = generate(Difficulty.EASY, Random(1)).to_string()
        cells = [game.get(row, col) for row in range(9) for col in range(9)]
        assert "".join(map(str, cells)) == expected

    def test_rejects_a_puzzle_without_a_solution(self) -> None:
        with pytest.raises(ValueError, match="solution"):
            Game(Board.from_string("55" + "0" * 79))


class TestSelect:
    def test_selects_a_cell_without_playing(self, game: Game) -> None:
        game.pick(RIGHT)
        game.select(*CELL)
        assert game.selected == CELL
        assert game.get(*CELL) == 0

    @pytest.mark.parametrize("action", ["select", "tap"])
    @pytest.mark.parametrize(("row", "col"), [(-1, 0), (9, 0), (0, -1), (0, 9)])
    def test_rejects_out_of_range(self, game: Game, action: str, row: int, col: int) -> None:
        game.select(4, 4)
        with pytest.raises(ValueError, match="row|col"):
            getattr(game, action)(row, col)
        assert game.selected == (4, 4)


class TestPick:
    def test_picked_digit_fills_several_cells(self, game: Game) -> None:
        game.pick(4)
        for cell in [(0, 2), (1, 7), (2, 5)]:
            game.tap(*cell)
            assert game.get(*cell) == 4
            assert game.selected == cell
        assert game.picked == 4

    def test_tap_without_a_pick_only_selects(self, game: Game) -> None:
        game.tap(*CELL)
        assert game.selected == CELL
        assert game.get(*CELL) == 0

    def test_tapping_a_given_picks_its_digit(self, game: Game) -> None:
        game.pick(4)
        game.tap(0, 0)
        assert game.picked == 5
        assert game.get(0, 0) == 5

    def test_tapping_a_correct_digit_picks_it_and_keeps_it(self, game: Game) -> None:
        game.pick(RIGHT)
        game.tap(*CELL)
        game.pick(WRONG)
        game.tap(*CELL)
        assert game.picked == RIGHT
        assert game.get(*CELL) == RIGHT
        assert game.mistakes == 0

    @pytest.mark.parametrize("digit", [-1, 0, 10])
    def test_rejects_an_invalid_digit(self, game: Game, digit: int) -> None:
        game.select(0, 0)
        with pytest.raises(ValueError, match="digit"):
            game.pick(digit)
        assert game.selected == (0, 0)

    @pytest.mark.parametrize("cell", [(0, 0), CELL], ids=["given", "placed"])
    def test_picking_another_digit_leaves_a_correct_cell(
        self, game: Game, cell: tuple[int, int]
    ) -> None:
        game.pick(RIGHT)
        game.tap(*CELL)
        game.tap(*cell)
        game.pick(8)
        assert game.selected is None
        assert game.position == cell
        assert game.picked == 8

    def test_picking_the_digit_of_the_current_cell_leaves_it_too(self, game: Game) -> None:
        game.tap(0, 0)
        game.pick(5)
        assert game.selected is None
        game.pick(WRONG)
        game.tap(*CELL)
        game.pick(WRONG)
        assert game.selected is None

    def test_picking_leaves_an_empty_cell(self, game: Game) -> None:
        game.select(*CELL)
        game.pick(RIGHT)
        assert game.selected is None
        assert game.position == CELL

    def test_picking_leaves_a_mistake_and_the_next_tap_selects_it(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.pick(RIGHT)
        assert game.selected is None
        game.tap(*CELL)
        assert game.selected == CELL
        assert game.get(*CELL) == WRONG
        game.tap(*CELL)
        assert game.get(*CELL) == RIGHT

    def test_picking_can_keep_an_empty_cell_or_a_mistake(self, game: Game) -> None:
        game.select(*CELL)
        game.pick(WRONG, keep_cell=True)
        assert game.selected == CELL
        game.tap(*CELL)
        game.pick(RIGHT, keep_cell=True)
        assert game.selected == CELL
        game.tap(*CELL)
        game.pick(8, keep_cell=True)
        assert game.selected is None  # Nothing can be played on a correct digit.

    def test_position_follows_the_current_cell(self, game: Game) -> None:
        assert game.position is None
        game.select(3, 3)
        assert game.position == (3, 3)
        game.tap(4, 4)
        assert game.position == (4, 4)


class TestMistakes:
    def test_wrong_digit_counts_even_without_a_visible_conflict(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        assert game.get(*CELL) == WRONG
        assert game.is_wrong(*CELL)
        assert game.mistakes == 1

    def test_right_empty_and_given_cells_are_not_wrong(self, game: Game) -> None:
        game.pick(RIGHT)
        game.tap(*CELL)
        assert not game.is_wrong(*CELL)
        assert not game.is_wrong(0, 3)
        assert not game.is_wrong(0, 0)

    def test_fixing_a_mistake_keeps_the_count(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.pick(RIGHT)
        game.select(*CELL)
        game.tap(*CELL)
        assert game.get(*CELL) == RIGHT
        assert game.mistakes == 1

    def test_the_same_mistake_counts_once(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.tap(*CELL)
        game.erase()
        game.tap(*CELL)
        assert game.mistakes == 1

    def test_tapping_a_mistake_elsewhere_only_selects_it(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.select(8, 8)
        game.pick(2)
        game.tap(*CELL)
        assert game.selected == CELL
        assert game.get(*CELL) == WRONG
        assert game.picked == 2
        assert game.mistakes == 1
        game.tap(*CELL)
        assert game.get(*CELL) == 2

    def test_another_wrong_digit_or_cell_counts_again(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(0, 5)
        game.tap(*CELL)
        game.pick(2)
        game.select(*CELL)
        game.tap(*CELL)
        assert game.mistakes == 3


class TestErase:
    def test_clears_the_mistake_and_keeps_the_pick(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.erase()
        assert game.get(*CELL) == 0
        assert game.selected == CELL
        assert game.picked == WRONG
        assert game.mistakes == 1

    @pytest.mark.parametrize("cell", [(0, 0), CELL, (0, 3)], ids=["given", "correct", "empty"])
    def test_leaves_other_cells_alone(self, game: Game, cell: tuple[int, int]) -> None:
        game.pick(RIGHT)
        game.tap(*CELL)
        game.select(*cell)
        before = game.get(*cell)
        game.erase()
        assert game.get(*cell) == before
        assert game.picked == RIGHT

    def test_without_a_current_cell_does_nothing(self, game: Game) -> None:
        game.erase()
        assert game.selected is None


class TestRemaining:
    def test_counts_only_correct_digits(self, game: Game) -> None:
        assert game.remaining(1) == 9 - PUZZLE.count("1")
        before = game.remaining(WRONG)
        game.pick(WRONG)
        game.tap(*CELL)
        assert game.remaining(WRONG) == before
        before = game.remaining(RIGHT)
        game.pick(RIGHT)
        game.select(*CELL)
        game.tap(*CELL)
        assert game.remaining(RIGHT) == before - 1

    def test_finished_digit_can_be_shown_but_not_placed(self, game: Game) -> None:
        game.pick(5)
        for index, digit in enumerate(SOLUTION):
            if digit == "5":
                game.tap(*divmod(index, 9))
        assert game.remaining(5) == 0
        game.pick(5)
        game.tap(*CELL)
        assert game.get(*CELL) == 0
        assert game.mistakes == 0
        game.pick(4)
        game.tap(0, 0)
        assert game.picked == 5


class TestNextDigit:
    """Finishing a digit picks the next one that is not finished."""

    @staticmethod
    def without(*cells: tuple[int, int]) -> Game:
        """Start with the solution, only the given cells are empty."""
        empty = {row * 9 + col for row, col in cells}
        return Game(
            Board.from_string("".join("0" if i in empty else d for i, d in enumerate(SOLUTION)))
        )

    def test_last_one_picks_the_next_digit(self) -> None:
        game = self.without((0, 2), (0, 0))  # 4 and 5
        game.pick(4)
        game.tap(0, 2)
        assert game.picked == 5
        assert game.selected is None
        assert game.position == (0, 2)

    def test_earlier_ones_keep_the_digit(self) -> None:
        game = self.without((0, 2), (1, 7), (0, 0))  # 4, 4 and 5
        game.pick(4)
        game.tap(0, 2)
        assert game.picked == 4
        assert game.selected == (0, 2)

    def test_skips_finished_digits(self) -> None:
        game = self.without((0, 2), (0, 5))  # 4 and 8
        game.pick(4)
        game.tap(0, 2)
        assert game.picked == 8

    def test_goes_from_9_back_to_1(self) -> None:
        game = self.without((0, 6), (0, 7))  # 9 and 1
        game.pick(9)
        game.tap(0, 6)
        assert game.picked == 1

    def test_fixing_the_last_mistake_moves_on(self) -> None:
        game = self.without((0, 2), (0, 0))  # 4 and 5
        game.pick(5)
        game.tap(0, 2)
        assert game.picked == 5  # A mistake finishes nothing.
        game.pick(4)
        game.select(0, 2)
        game.tap(0, 2)
        assert game.picked == 5
        assert game.mistakes == 1

    def test_winning_keeps_the_digit(self) -> None:
        game = self.without((0, 2))
        game.pick(4)
        game.tap(0, 2)
        assert game.is_won
        assert game.picked == 4
        assert game.selected == (0, 2)

    def test_tapping_a_finished_digit_only_picks_it(self) -> None:
        game = self.without((0, 2))
        game.tap(0, 0)
        assert game.picked == 5
        assert game.selected == (0, 0)


class TestWin:
    def test_last_correct_digit_wins(self, almost_won: Game) -> None:
        almost_won.pick(RIGHT)
        almost_won.tap(*CELL)
        assert almost_won.is_won

    def test_full_board_with_a_mistake_is_not_won(self) -> None:
        # (0, 2) needs a 4 and (0, 3) a 6; both digits are still available.
        game = Game(Board.from_string(SOLUTION[:2] + "00" + SOLUTION[4:]))
        game.pick(6)
        game.tap(0, 2)
        game.pick(4)
        game.tap(0, 3)
        assert not game.is_won
        game.select(0, 2)
        game.tap(0, 2)
        game.pick(6)
        game.select(0, 3)
        game.tap(0, 3)
        assert game.is_won
        assert game.mistakes == 2

    def test_whole_game_from_start_to_win(self, game: Game) -> None:
        for digit in range(1, 10):
            game.pick(digit)
            for index, solution in enumerate(SOLUTION):
                cell = divmod(index, 9)
                if solution == str(digit) and not game.is_given(*cell):
                    assert not game.is_won
                    game.tap(*cell)
            assert game.remaining(digit) == 0
        assert game.is_won
        assert game.mistakes == 0


class TestTime:
    def test_adds_up(self, game: Game) -> None:
        assert game.seconds == 0
        game.add_time(1.5)
        game.add_time(2)
        assert game.seconds == 3.5

    def test_stops_with_the_last_digit(self, almost_won: Game) -> None:
        almost_won.add_time(5)
        almost_won.pick(4)
        almost_won.tap(0, 2)
        almost_won.add_time(5)
        assert almost_won.seconds == 5

    def test_never_goes_back(self, game: Game) -> None:
        with pytest.raises(ValueError):
            game.add_time(-1)


class TestNotes:
    def test_note_is_added_and_removed(self, game: Game) -> None:
        for digit in (4, 1):
            game.pick(digit)
            game.note(*CELL)
        assert game.notes(*CELL) == {1, 4}
        assert game.selected == CELL
        assert (game.get(*CELL), game.mistakes) == (0, 0)
        game.note(*CELL)
        assert game.notes(*CELL) == {4}

    def test_nothing_to_note_without_a_digit(self, game: Game) -> None:
        game.note(*CELL)
        assert game.notes(*CELL) == set()
        assert game.selected == CELL

    def test_noting_a_correct_digit_picks_it(self, game: Game) -> None:
        game.pick(4)
        game.note(0, 0)
        assert game.picked == 5
        assert game.notes(0, 0) == set()

    def test_noting_a_mistake_only_selects_it(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.pick(2)
        game.note(*CELL)
        game.note(*CELL)
        assert game.selected == CELL
        assert game.get(*CELL) == WRONG
        assert game.noted == {}

    def test_correct_digit_clears_the_same_note_around_it(self, game: Game) -> None:
        same = [(0, 8), (8, 2), (2, 0)]  # Row, column and box.
        for digit in (RIGHT, 2):
            game.pick(digit)
            for cell in [*same, (1, 7), CELL]:
                game.note(*cell)
        game.pick(RIGHT)
        game.tap(*CELL)
        assert game.noted == {(0, 8): {2}, (8, 2): {2}, (2, 0): {2}, (1, 7): {2, 4}}

    def test_mistake_only_hides_the_notes(self, game: Game) -> None:
        game.pick(WRONG)
        game.note(*CELL)
        game.note(0, 6)
        game.tap(*CELL)
        assert game.notes(*CELL) == set()
        assert game.notes(0, 6) == {WRONG}
        game.erase()
        assert game.notes(*CELL) == {WRONG}

    def test_erase_clears_the_notes_of_an_empty_cell(self, game: Game) -> None:
        game.pick(4)
        game.note(*CELL)
        game.note(0, 8)
        game.select(*CELL)
        game.erase()
        assert game.noted == {(0, 8): {4}}

    def test_digit_used_in_the_row_column_or_box_is_refused(self, game: Game) -> None:
        for digit, cell, clashes in [
            (7, CELL, {(0, 4)}),  # Row.
            (8, (7, 2), {(2, 2)}),  # Column.
            (6, CELL, {(1, 0)}),  # Box.
            (5, (0, 5), {(0, 0), (1, 5)}),  # More than one.
        ]:
            game.pick(digit)
            game.note(*cell)
            assert game.clashes == clashes
            assert game.selected == cell
        assert (game.noted, game.mistakes) == ({}, 0)

    def test_clashes_last_until_the_next_action(self, game: Game) -> None:
        for action in (
            lambda: game.pick(4),
            lambda: game.select(8, 0),
            lambda: game.erase(),
            lambda: game.tap(*CELL),
        ):
            game.pick(7)
            game.note(*CELL)
            assert game.clashes == {(0, 4)}
            action()
            assert game.clashes == set()

    def test_mistake_does_not_refuse_a_note(self, game: Game) -> None:
        # The digit may well belong there, and the mistake is red already.
        game.pick(2)
        game.tap(*CELL)
        assert game.is_wrong(*CELL)
        game.note(0, 8)
        assert game.notes(0, 8) == {2}
        assert game.clashes == set()

    def test_finished_digit_can_not_be_noted(self) -> None:
        # The 4 is finished, (0, 0) still needs a 5.
        game = Game(Board.from_string("0" + SOLUTION[1:]))
        game.pick(4)
        game.note(0, 0)
        assert game.noted == {}

    def test_finishing_a_digit_clears_all_its_notes(self) -> None:
        # (0, 0) needs a 5 and (8, 8) a 9. They share no row, column or box.
        game = Game(Board.from_string("0" + SOLUTION[1:-1] + "0"))
        for digit in (9, 5):
            game.pick(digit)
            game.note(0, 0)
        game.pick(9)
        game.tap(8, 8)
        assert game.noted == {(0, 0): {5}}


class TestCellFirst:
    """The other way to play: choose() a cell, then enter() digits in it."""

    def test_choosing_an_empty_cell_never_writes(self, game: Game) -> None:
        game.pick(RIGHT)
        for _ in range(2):
            game.choose(*CELL)
            assert (game.selected, game.picked, game.get(*CELL)) == (CELL, None, 0)

    def test_choosing_a_correct_digit_picks_it_for_highlighting(self, game: Game) -> None:
        game.choose(0, 0)
        assert (game.selected, game.picked) == ((0, 0), 5)

    def test_choosing_a_mistake_never_replaces_it(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter(WRONG)
        game.pick(RIGHT, keep_cell=True)
        game.choose(*CELL)
        assert (game.get(*CELL), game.picked) == (WRONG, None)

    def test_entered_digit_goes_to_the_chosen_cell_which_stays(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter(RIGHT)
        assert (game.get(*CELL), game.selected, game.picked) == (RIGHT, CELL, RIGHT)
        assert game.mistakes == 0

    @pytest.mark.parametrize("action", ["enter", "enter_note"])
    def test_nothing_happens_without_a_cell(self, game: Game, action: str) -> None:
        before = game.values
        getattr(game, action)(RIGHT)
        assert (game.values, game.noted, game.picked) == (before, {}, None)

    @pytest.mark.parametrize("action", ["enter", "enter_note"])
    @pytest.mark.parametrize("digit", [0, 10])
    def test_rejects_an_invalid_digit(self, game: Game, action: str, digit: int) -> None:
        game.choose(*CELL)
        with pytest.raises(ValueError, match="digit"):
            getattr(game, action)(digit)

    def test_mistake_can_be_replaced_or_erased(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter(WRONG)
        game.enter(WRONG)
        assert (game.get(*CELL), game.mistakes) == (WRONG, 1)
        game.erase()
        assert game.get(*CELL) == 0
        game.enter(WRONG)
        game.enter(RIGHT)
        assert (game.get(*CELL), game.mistakes) == (RIGHT, 1)

    @pytest.mark.parametrize("action", ["enter", "enter_note"])
    def test_correct_digits_are_locked(self, game: Game, action: str) -> None:
        game.choose(*CELL)
        game.enter(RIGHT)
        for cell, digit in ((CELL, RIGHT), ((0, 0), 5)):
            game.choose(*cell)
            getattr(game, action)(WRONG)
            assert (game.get(*cell), game.picked) == (digit, digit)
        assert (game.mistakes, game.noted) == (0, {})

    def test_note_is_added_and_removed(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter_note(RIGHT)
        game.enter_note(WRONG)
        assert (game.notes(*CELL), game.selected) == ({RIGHT, WRONG}, CELL)
        game.enter_note(WRONG)
        assert game.notes(*CELL) == {RIGHT}
        assert game.mistakes == 0

    def test_impossible_note_is_refused_until_the_next_action(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter_note(7)
        assert (game.notes(*CELL), game.clashes) == (frozenset(), {(0, 4)})
        game.enter(RIGHT)
        assert game.clashes == frozenset()

    def test_mistake_takes_no_notes(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter(WRONG)
        game.enter_note(RIGHT)
        assert game.noted == {}

    def test_correct_digit_clears_the_same_note_around_it(self, game: Game) -> None:
        game.choose(0, 3)
        game.enter_note(RIGHT)
        game.enter_note(2)
        game.choose(*CELL)
        game.enter(RIGHT)
        assert game.notes(0, 3) == {2}

    def test_finished_digit_stays_picked_and_can_not_be_entered_again(self) -> None:
        # (0, 2) is the last 4, (0, 3) needs a 6.
        game = Game(Board.from_string(SOLUTION[:2] + "00" + SOLUTION[4:]))
        game.choose(0, 2)
        game.enter(4)
        assert (game.selected, game.picked) == ((0, 2), 4)
        game.choose(0, 3)
        game.enter(4)
        assert (game.get(0, 3), game.mistakes, game.picked) == (0, 0, None)

    def test_last_correct_digit_wins(self, almost_won: Game) -> None:
        almost_won.choose(*CELL)
        almost_won.enter(RIGHT)
        assert almost_won.is_won

    def test_ways_to_play_can_be_mixed(self, game: Game) -> None:
        game.pick(WRONG)
        game.tap(*CELL)
        game.enter(RIGHT)
        game.tap(1, 7)  # The entered digit is the picked one.
        assert (game.get(*CELL), game.get(1, 7), game.mistakes) == (RIGHT, 4, 1)


class TestIsTouched:
    def test_looking_around_changes_nothing(self, game: Game) -> None:
        game.select(*CELL)
        game.pick(RIGHT)
        game.add_time(60)
        assert not game.is_touched

    @pytest.mark.parametrize("digit", [RIGHT, WRONG])
    def test_digit(self, game: Game, digit: int) -> None:
        game.choose(*CELL)
        game.enter(digit)
        assert game.is_touched

    def test_erased_mistake_still_counts(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter(WRONG)
        game.erase()
        assert game.is_touched

    def test_note_counts_until_it_is_removed(self, game: Game) -> None:
        game.choose(*CELL)
        game.enter_note(RIGHT)
        assert game.is_touched
        game.enter_note(RIGHT)
        assert not game.is_touched


class TestLimit:
    """Three mistakes in PUZZLE: a 1, a 2 and a 9 in (0, 2)."""

    @pytest.fixture
    def limited(self) -> Game:
        return Game(Board.from_string(PUZZLE), MISTAKE_LIMIT)

    def lose(self, game: Game) -> None:
        game.choose(*CELL)
        for digit in (1, 2, 9):
            game.enter(digit)

    def test_third_mistake_loses(self, limited: Game) -> None:
        limited.choose(*CELL)
        limited.enter(1)
        limited.enter(2)
        assert not limited.is_lost
        assert not limited.is_over
        limited.enter(9)
        assert limited.is_lost
        assert limited.is_over
        assert not limited.is_won

    def test_third_mistake_loses_digit_first(self, limited: Game) -> None:
        for digit in (1, 2, 9):
            assert not limited.is_lost
            limited.pick(digit, keep_cell=True)
            limited.tap(*CELL)
        assert limited.is_lost

    def test_without_a_limit_mistakes_never_lose(self, game: Game) -> None:
        self.lose(game)
        assert (game.limit, game.mistakes) == (None, 3)
        assert not game.is_over

    def test_same_mistake_counts_once_and_erasing_does_not_take_it_back(
        self, limited: Game
    ) -> None:
        limited.choose(*CELL)
        for digit in (1, 1, 2, 1, 2):
            limited.enter(digit)
            limited.erase()
        assert limited.mistakes == 2
        assert not limited.is_lost
        limited.enter(9)
        assert limited.is_lost

    def test_lost_game_can_not_be_changed(self, limited: Game) -> None:
        limited.choose(0, 3)
        limited.enter_note(2)
        self.lose(limited)
        values, noted = limited.values, limited.noted
        limited.erase()  # The mistake stays.
        limited.enter(RIGHT)
        limited.pick(RIGHT, keep_cell=True)
        limited.tap(*CELL)
        limited.tap(1, 7)
        limited.pick(6)
        limited.note(0, 3)
        limited.choose(0, 3)
        limited.enter(6)
        limited.enter_note(6)
        limited.erase()  # The notes stay.
        assert (limited.values, limited.noted, limited.mistakes) == (values, noted, 3)

    def test_lost_game_can_be_looked_at(self, limited: Game) -> None:
        self.lose(limited)
        limited.select(0, 0)
        limited.pick(7)
        assert (limited.position, limited.picked) == ((0, 0), 7)

    def test_time_stops(self, limited: Game) -> None:
        limited.add_time(5)
        self.lose(limited)
        limited.add_time(5)
        assert limited.seconds == 5

    def test_winning_with_two_mistakes(self, limited: Game) -> None:
        limited.choose(*CELL)
        limited.enter(1)
        limited.enter(2)
        for index, digit in enumerate(SOLUTION):
            limited.choose(*divmod(index, 9))
            limited.enter(int(digit))
        assert limited.mistakes == 2
        assert limited.is_won
        assert limited.is_over
        assert not limited.is_lost

    def test_new_takes_the_limit(self) -> None:
        assert Game.new(Difficulty.EASY, Random(1), limit=3).limit == 3
        assert Game.new(Difficulty.EASY, Random(1)).limit is None

    @pytest.mark.parametrize("limit", [0, -1])
    def test_rejects_an_impossible_limit(self, limit: int) -> None:
        with pytest.raises(ValueError, match="limit"):
            Game(Board.from_string(PUZZLE), limit)


class TestHints:
    @pytest.fixture
    def game(self) -> Game:
        return Game(Board.from_string(PUZZLE))

    def test_first_shows_where_to_look_then_explains(self, game: Game) -> None:
        assert (game.hint, game.hint_step, game.hints) == (None, None, 0)
        before = game.values
        assert game.ask_hint()
        hint = game.hint
        assert hint is not None
        assert (game.hint_stage, game.hint_step, game.hints) == (0, hint.steps[0], 1)
        for _ in range(3):  # Stays at the last step.
            assert game.ask_hint()
            assert (game.hint, game.hint_stage, game.hints) == (hint, 1, 1)
        assert game.values == before

    @pytest.mark.parametrize("cell_first", [False, True])
    def test_stays_until_a_digit_is_placed(self, game: Game, cell_first: bool) -> None:
        game.ask_hint()
        assert game.hint is not None
        cell, digit = game.hint.cell, game.hint.digit
        if cell_first:
            game.choose(*cell)
            assert game.hint is not None
            game.enter(digit)
        else:
            game.pick(digit)
            assert game.hint is not None
            game.tap(*cell)
        assert game.hint is None
        assert game.get(*cell) == digit
        game.ask_hint()
        assert (game.hint_stage, game.hints) == (0, 2)

    def test_mistakes_do_not_mislead(self, game: Game) -> None:
        game.ask_hint()
        right = game.hint
        assert right is not None
        game.select(*right.cell)
        game.enter(right.digit % 9 + 1)
        assert game.is_wrong(*right.cell)
        assert game.hint is None
        game.ask_hint()
        assert game.hint == right
        game.select(*right.cell)
        game.erase()
        assert game.hint is None

    def test_none_in_a_game_that_is_over(self) -> None:
        won = Game(Board.from_string(SOLUTION))
        lost = Game(Board.from_string(PUZZLE), 1)
        lost.select(0, 2)
        lost.enter(1)
        for game in (won, lost):
            assert not game.ask_hint()
            assert (game.hint, game.hints) == (None, 0)

    def test_none_when_the_techniques_are_not_enough(self) -> None:
        game = Game(Board.from_string(HARD[0]))
        assert not game.ask_hint()
        assert game.hints == 0
