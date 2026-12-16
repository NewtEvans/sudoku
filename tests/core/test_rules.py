"""Tests for the sudoku rules."""

import pytest

from sudoku.core.board import Board
from sudoku.core.rules import find_conflicts, is_solved, is_valid_move, peers

PUZZLE = "".join(
    [
        "530070000",
        "600195000",
        "098000060",
        "800060003",
        "400803001",
        "700020006",
        "060000280",
        "000419005",
        "000080079",
    ]
)

SOLUTION = "".join(
    [
        "534678912",
        "672195348",
        "198342567",
        "859761423",
        "426853791",
        "713924856",
        "961537284",
        "287419635",
        "345286179",
    ]
)

OUT_OF_RANGE = [(-1, 0), (9, 0), (0, -1), (0, 9)]


@pytest.fixture
def board() -> Board:
    return Board.from_string(PUZZLE)


@pytest.fixture
def empty_board() -> Board:
    return Board.from_string("0" * 81)


class TestPeers:
    def test_every_cell_has_20_peers_without_itself(self) -> None:
        for row in range(9):
            for col in range(9):
                assert len(peers(row, col)) == 20
                assert (row, col) not in peers(row, col)

    def test_center_cell(self) -> None:
        row = {(4, col) for col in range(9)}
        column = {(r, 4) for r in range(9)}
        box = {(r, c) for r in (3, 4, 5) for c in (3, 4, 5)}
        assert peers(4, 4) == (row | column | box) - {(4, 4)}

    def test_corner_cell_uses_its_own_box(self) -> None:
        assert (7, 7) in peers(8, 8)
        assert (5, 5) not in peers(8, 8)

    @pytest.mark.parametrize(("row", "col"), OUT_OF_RANGE)
    def test_rejects_out_of_range(self, row: int, col: int) -> None:
        with pytest.raises(ValueError, match="row|col"):
            peers(row, col)


class TestIsValidMove:
    @pytest.mark.parametrize(
        ("row", "col"),
        [
            pytest.param(0, 8, id="same row"),
            pytest.param(8, 0, id="same column"),
            pytest.param(1, 1, id="same box"),
        ],
    )
    def test_rejects_value_held_by_a_peer(self, empty_board: Board, row: int, col: int) -> None:
        empty_board.set(0, 0, 5)
        assert not is_valid_move(empty_board, row, col, 5)
        assert is_valid_move(empty_board, row, col, 6)

    def test_allows_same_value_in_unrelated_cell(self, empty_board: Board) -> None:
        empty_board.set(0, 0, 5)
        assert is_valid_move(empty_board, 4, 4, 5)

    def test_rejects_given_cell(self, board: Board) -> None:
        assert not is_valid_move(board, 0, 0, 5)

    def test_ignores_the_current_value_of_the_cell(self, board: Board) -> None:
        board.set(0, 2, 4)
        assert is_valid_move(board, 0, 2, 4)
        assert is_valid_move(board, 0, 2, 1)

    def test_does_not_change_the_board(self, board: Board) -> None:
        is_valid_move(board, 0, 2, 4)
        assert board.to_string() == PUZZLE

    @pytest.mark.parametrize("value", [-1, 0, 10])
    def test_rejects_value_out_of_range(self, board: Board, value: int) -> None:
        with pytest.raises(ValueError, match="value"):
            is_valid_move(board, 0, 2, value)

    @pytest.mark.parametrize(("row", "col"), OUT_OF_RANGE)
    def test_rejects_index_out_of_range(self, board: Board, row: int, col: int) -> None:
        with pytest.raises(ValueError, match="row|col"):
            is_valid_move(board, row, col, 1)


class TestFindConflicts:
    @pytest.mark.parametrize("text", ["0" * 81, PUZZLE, SOLUTION])
    def test_consistent_board_has_none(self, text: str) -> None:
        assert find_conflicts(Board.from_string(text)) == frozenset()

    def test_reports_both_cells_of_a_pair(self, empty_board: Board) -> None:
        empty_board.set(0, 0, 5)
        empty_board.set(0, 8, 5)
        assert find_conflicts(empty_board) == {(0, 0), (0, 8)}

    def test_reports_all_cells_that_clash(self, empty_board: Board) -> None:
        # (0, 8) and (8, 0) only clash with (0, 0), not with each other.
        empty_board.set(0, 0, 5)
        empty_board.set(0, 8, 5)
        empty_board.set(8, 0, 5)
        assert find_conflicts(empty_board) == {(0, 0), (0, 8), (8, 0)}

    def test_includes_givens(self, board: Board) -> None:
        board.set(0, 2, 5)
        assert find_conflicts(board) == {(0, 0), (0, 2)}


class TestIsSolved:
    def test_correct_solution(self) -> None:
        assert is_solved(Board.from_string(SOLUTION))

    @pytest.mark.parametrize("text", ["0" * 81, PUZZLE, SOLUTION[:80] + "0"])
    def test_incomplete_board(self, text: str) -> None:
        assert not is_solved(Board.from_string(text))

    def test_full_board_with_a_mistake(self) -> None:
        assert not is_solved(Board.from_string("1" + SOLUTION[1:]))
