"""Tests for the core Board model."""

import pytest
from puzzles import PUZZLE

from sudoku.core.board import Board


@pytest.fixture
def board() -> Board:
    return Board.from_string(PUZZLE)


class TestFromString:
    def test_reads_givens_and_empty_cells(self, board: Board) -> None:
        assert board.get(0, 0) == 5
        assert board.get(0, 1) == 3
        assert board.get(0, 2) == 0
        assert board.get(8, 8) == 9

    def test_dot_means_empty(self) -> None:
        board = Board.from_string(PUZZLE.replace("0", "."))
        assert board.get(0, 2) == 0
        assert board.to_string() == PUZZLE

    def test_marks_digits_as_givens(self, board: Board) -> None:
        assert board.is_given(0, 0)
        assert not board.is_given(0, 2)

    @pytest.mark.parametrize("text", ["", PUZZLE[:80], PUZZLE + "0"])
    def test_rejects_wrong_length(self, text: str) -> None:
        with pytest.raises(ValueError, match="81"):
            Board.from_string(text)

    @pytest.mark.parametrize("char", ["x", " ", "-", "a"])
    def test_rejects_invalid_character(self, char: str) -> None:
        with pytest.raises(ValueError, match="invalid character"):
            Board.from_string(char + PUZZLE[1:])

    def test_rejects_non_ascii_digit(self) -> None:
        # "٣" is an Arabic-Indic digit: str.isdigit() accepts it, we must not.
        with pytest.raises(ValueError, match="invalid character"):
            Board.from_string("٣" + PUZZLE[1:])


class TestSet:
    def test_sets_value_in_empty_cell(self, board: Board) -> None:
        board.set(0, 2, 4)
        assert board.get(0, 2) == 4

    def test_zero_clears_a_cell(self, board: Board) -> None:
        board.set(0, 2, 4)
        board.set(0, 2, 0)
        assert board.get(0, 2) == 0

    def test_user_value_is_not_a_given(self, board: Board) -> None:
        board.set(0, 2, 4)
        assert not board.is_given(0, 2)

    def test_cannot_change_a_given(self, board: Board) -> None:
        with pytest.raises(ValueError, match="given"):
            board.set(0, 0, 1)
        assert board.get(0, 0) == 5

    @pytest.mark.parametrize("value", [-1, 10])
    def test_rejects_value_out_of_range(self, board: Board, value: int) -> None:
        with pytest.raises(ValueError, match="value"):
            board.set(0, 2, value)

    @pytest.mark.parametrize("value", [4.0, 4.5, True, "4"])
    def test_rejects_non_int_value(self, board: Board, value: object) -> None:
        with pytest.raises(TypeError, match="int"):
            board.set(0, 2, value)  # type: ignore[arg-type]
        assert board.get(0, 2) == 0


class TestConstructor:
    def test_copies_the_cells_list(self) -> None:
        cells = [0] * 81
        cells[0] = 5
        board = Board(cells, frozenset({0}))
        cells[0] = 7
        assert board.get(0, 0) == 5

    def test_rejects_wrong_number_of_cells(self) -> None:
        with pytest.raises(ValueError, match="81"):
            Board([0] * 80, frozenset())

    def test_rejects_value_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="value"):
            Board([10] + [0] * 80, frozenset())

    def test_rejects_given_on_empty_cell(self) -> None:
        with pytest.raises(ValueError, match="given"):
            Board([0] * 81, frozenset({0}))


class TestIndexValidation:
    @pytest.mark.parametrize(("row", "col"), [(-1, 0), (9, 0), (0, -1), (0, 9)])
    def test_get_rejects_out_of_range(self, board: Board, row: int, col: int) -> None:
        with pytest.raises(ValueError, match="row|col"):
            board.get(row, col)

    @pytest.mark.parametrize(("row", "col"), [(-1, 0), (9, 0), (0, -1), (0, 9)])
    def test_set_rejects_out_of_range(self, board: Board, row: int, col: int) -> None:
        with pytest.raises(ValueError, match="row|col"):
            board.set(row, col, 1)

    @pytest.mark.parametrize(("row", "col"), [(-1, 0), (9, 0), (0, -1), (0, 9)])
    def test_is_given_rejects_out_of_range(self, board: Board, row: int, col: int) -> None:
        with pytest.raises(ValueError, match="row|col"):
            board.is_given(row, col)


class TestToString:
    def test_round_trip(self, board: Board) -> None:
        assert board.to_string() == PUZZLE

    def test_includes_user_values(self, board: Board) -> None:
        board.set(0, 2, 4)
        assert board.to_string()[2] == "4"


class TestCopy:
    def test_copy_is_independent(self, board: Board) -> None:
        duplicate = board.copy()
        duplicate.set(0, 2, 4)
        assert duplicate.get(0, 2) == 4
        assert board.get(0, 2) == 0

    def test_copy_keeps_values_and_givens(self, board: Board) -> None:
        board.set(0, 2, 4)
        duplicate = board.copy()
        assert duplicate.to_string() == board.to_string()
        assert duplicate.is_given(0, 0)
        assert not duplicate.is_given(0, 2)
