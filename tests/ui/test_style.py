"""Tests for how a cell looks. No window needed."""

from itertools import product

import pytest

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.ui.style import DARK, LIGHT, CellLook, Palette, cell_looks

# Givens: 5 at (0, 0), 7 at (0, 8) and 5 at (4, 4).
PUZZLE = "500000007" + "0" * 27 + "000050000" + "0" * 36


@pytest.fixture
def game() -> Game:
    return Game(Board.from_string(PUZZLE))


def look(game: Game, row: int, col: int) -> CellLook:
    return cell_looks(game, LIGHT)[row, col]


def test_given_is_bold_ink_and_player_digit_is_pen(game: Game) -> None:
    game.select(8, 8)
    game.enter(1)
    assert look(game, 0, 0) == CellLook("5", LIGHT.cell, LIGHT.ink, bold=True, underline=False)
    assert look(game, 8, 8).text == "1"
    assert look(game, 8, 8).color == LIGHT.pen
    assert not look(game, 8, 8).bold


def test_empty_cell_has_no_text(game: Game) -> None:
    assert look(game, 5, 0) == CellLook("", LIGHT.cell, LIGHT.pen, bold=False, underline=False)


def test_selection_highlights_row_column_and_box(game: Game) -> None:
    game.select(4, 1)
    assert look(game, 4, 1).background == LIGHT.selected
    for cell in [(4, 8), (8, 1), (3, 2)]:
        assert look(game, *cell).background == LIGHT.peer
    assert look(game, 8, 8).background == LIGHT.cell


def test_selection_highlights_the_same_digit(game: Game) -> None:
    game.select(0, 0)
    assert look(game, 4, 4).background == LIGHT.same
    assert look(game, 0, 8).background == LIGHT.peer


def test_empty_selection_does_not_match_other_empty_cells(game: Game) -> None:
    game.select(8, 8)
    assert look(game, 5, 0).background == LIGHT.cell


def test_conflict_wins_over_highlights_but_not_over_selection(game: Game) -> None:
    game.select(0, 4)
    game.enter(5)
    # (0, 0) is a peer with the same digit and (4, 4) has the same digit.
    for cell in [(0, 0), (4, 4)]:
        assert look(game, *cell).background == LIGHT.conflict
        assert look(game, *cell).color == LIGHT.conflict_ink
        assert look(game, *cell).underline
    selected = look(game, 0, 4)
    assert selected.background == LIGHT.selected
    assert selected.color == LIGHT.conflict_ink
    assert selected.underline


def luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("palette", [LIGHT, DARK], ids=["light", "dark"])
def test_digits_are_readable_on_every_background(palette: Palette) -> None:
    backgrounds = [palette.cell, palette.peer, palette.same, palette.selected]
    pairs = list(product([palette.ink, palette.pen, palette.conflict_ink], backgrounds))
    pairs += [(palette.conflict_ink, palette.conflict), (palette.ink, palette.page)]
    # 4.5 is the WCAG AA minimum for normal text.
    assert {pair: round(contrast(*pair), 2) for pair in pairs if contrast(*pair) < 4.5} == {}
