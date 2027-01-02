"""Tests for how a cell looks. No window needed."""

from itertools import product

import pytest
from puzzles import PUZZLE

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.rules import peers
from sudoku.ui.style import PAPER, THEMES, CellLook, Palette, cell_looks


@pytest.fixture
def game() -> Game:
    return Game(Board.from_string(PUZZLE))


def look(game: Game, row: int, col: int) -> CellLook:
    return cell_looks(game, PAPER)[row, col]


def test_correct_digits_are_bold_and_the_player_ones_are_pen(game: Game) -> None:
    game.pick(4)
    game.tap(0, 2)
    game.pick(1)
    game.select(8, 8)
    assert look(game, 0, 0) == CellLook("5", PAPER.cell, PAPER.ink, bold=True, underline=False)
    assert look(game, 0, 2) == CellLook("4", PAPER.cell, PAPER.pen, bold=True, underline=False)


def test_empty_cell_has_no_text(game: Game) -> None:
    assert look(game, 0, 2) == CellLook("", PAPER.cell, PAPER.pen, bold=False, underline=False)


def test_current_cell_highlights_row_column_and_box(game: Game) -> None:
    game.tap(4, 1)
    assert look(game, 4, 1).background == PAPER.selected
    for cell in [(4, 8), (8, 1), (3, 2)]:
        assert look(game, *cell).background == PAPER.peer
    assert look(game, 8, 8).background == PAPER.cell


def test_picked_digit_is_highlighted_without_a_current_cell(game: Game) -> None:
    game.pick(5)
    assert look(game, 0, 0).background == PAPER.same
    assert look(game, 1, 5).background == PAPER.same


def test_picked_digit_highlights_the_row_column_and_box_of_one_copy() -> None:
    # The 1 is given at (0, 3), (1, 2), (2, 6) and (3, 1). The top left box comes
    # first, although the 1 in the next box is in a higher row.
    game = Game(
        Board.from_string(
            "063180004841600037009734106910000608006007002052860009000340060690008403000906020"
        )
    )
    game.pick(1)
    looks = cell_looks(game, PAPER)
    copies = {(0, 3), (1, 2), (2, 6), (3, 1)}
    assert {cell for cell in looks if looks[cell].background == PAPER.same} == copies
    shaded = {cell for cell in looks if looks[cell].background == PAPER.peer}
    assert shaded == peers(1, 2)


def test_wrongly_placed_digit_highlights_nothing_else(game: Game) -> None:
    game.pick(1)  # Given at (1, 3), (4, 8) and (7, 4).
    game.tap(0, 2)  # Wrong, and in the top left box.
    game.pick(1)
    assert game.selected is None
    assert look(game, 0, 2).background == PAPER.wrong
    assert look(game, 2, 1).background == PAPER.cell  # In the box of the wrong 1.
    assert look(game, 2, 5).background == PAPER.peer  # In the box of the right one.


def test_current_cell_hides_the_paths_of_the_picked_digit(game: Game) -> None:
    game.pick(5)
    game.select(4, 1)
    assert look(game, 0, 8).background == PAPER.cell
    assert look(game, 4, 8).background == PAPER.peer


def test_only_the_wrong_digit_turns_red(game: Game) -> None:
    game.pick(5)
    game.tap(0, 2)
    game.select(8, 0)
    wrong = look(game, 0, 2)
    assert wrong == CellLook("5", PAPER.wrong, PAPER.wrong_ink, bold=False, underline=True)
    # The given 5 in the same row is correct, so it keeps its ink.
    assert look(game, 0, 0).color == PAPER.ink
    assert not look(game, 0, 0).underline


def test_current_cell_stays_yellow_when_wrong(game: Game) -> None:
    game.pick(5)
    game.tap(0, 2)
    assert look(game, 0, 2).background == PAPER.selected
    assert look(game, 0, 2).color == PAPER.wrong_ink
    assert look(game, 0, 2).underline


def luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


ALL_PALETTES = [pytest.param(theme.palette, id=theme.name) for theme in THEMES.values()]


@pytest.mark.parametrize("palette", ALL_PALETTES)
def test_digits_are_readable_on_every_background(palette: Palette) -> None:
    backgrounds = [palette.cell, palette.peer, palette.same, palette.selected]
    pairs = list(product([palette.ink, palette.pen, palette.wrong_ink], backgrounds))
    pairs += [(palette.wrong_ink, palette.wrong), (palette.ink, palette.page)]
    # 4.5 is the WCAG AA minimum for normal text.
    assert {pair: round(contrast(*pair), 2) for pair in pairs if contrast(*pair) < 4.5} == {}


@pytest.mark.parametrize("palette", ALL_PALETTES)
def test_every_highlight_has_its_own_color(palette: Palette) -> None:
    highlights = [palette.cell, palette.peer, palette.same, palette.selected, palette.wrong]
    assert len(set(highlights)) == len(highlights)


@pytest.mark.parametrize("palette", ALL_PALETTES)
def test_mistakes_are_red(palette: Palette) -> None:
    for color, ratio in [(palette.wrong_ink, 1.3), (palette.wrong, 1.1)]:
        red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
        assert red > ratio * max(green, blue)


def test_only_night_is_dark() -> None:
    names = [theme.name for theme in THEMES.values()]
    assert names == ["Paper", "Ocean", "Forest", "Rose", "Night"]
    for theme in THEMES.values():
        brightness = luminance(theme.palette.page)
        assert brightness < 0.1 if theme.dark else brightness > 0.5
    assert [theme.name for theme in THEMES.values() if theme.dark] == ["Night"]


def test_digit_that_refuses_a_note_is_red(game: Game) -> None:
    game.pick(7)
    game.note(0, 2)
    # Not underlined, because it is no mistake.
    assert look(game, 0, 4) == CellLook(
        "7", PAPER.wrong, PAPER.wrong_ink, bold=True, underline=False
    )
    assert look(game, 0, 2).background == PAPER.selected
    game.pick(4)
    assert look(game, 0, 4).color == PAPER.ink


def test_notes_show_only_in_an_empty_cell(game: Game) -> None:
    game.pick(1)
    game.note(0, 2)
    assert look(game, 0, 2).notes == {1}
    assert look(game, 0, 2).text == ""
    game.tap(0, 2)
    assert look(game, 0, 2).notes == set()
    assert look(game, 0, 2).text == "1"


def test_hint_shows_the_area_first_and_then_the_cell(game: Game) -> None:
    game.pick(5)
    game.ask_hint()
    hint = game.hint
    assert hint is not None
    [step] = hint.steps

    def cells(background: str) -> set[tuple[int, int]]:
        looks = cell_looks(game, PAPER).items()
        return {cell for cell, each in looks if each.background == background}

    assert cells(PAPER.peer) == step.area
    assert cells(PAPER.same) == cells(PAPER.selected) == set()  # Not even the picked 5.
    game.ask_hint()
    assert cells(PAPER.selected) == {hint.cell}
    assert cells(PAPER.same) == step.cells
    assert cells(PAPER.peer) == step.area - step.cells - {hint.cell}
    game.select(8, 0)
    assert cells(PAPER.selected) == {(8, 0)}
    assert hint.cell in cells(PAPER.same)
