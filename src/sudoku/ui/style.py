"""Pen-and-paper look: colors, and what each cell should look like."""

from dataclasses import dataclass

from sudoku.core.board import EMPTY, SIZE
from sudoku.core.game import Game
from sudoku.core.rules import Cell, peers


@dataclass(frozen=True)
class Palette:
    page: str
    cell: str
    ink: str  # Givens and other text.
    pen: str  # The player's digits.
    line: str  # Between cells.
    strong_line: str  # Between boxes and around the grid.
    selected: str
    same: str  # Cells with the same digit as the selected one.
    peer: str  # The row, column and box of the selected cell.
    conflict: str
    conflict_ink: str


LIGHT = Palette(
    page="#F6F3EA",
    cell="#FFFFFF",
    ink="#1B1A17",
    pen="#1746D1",
    line="#C2BDAD",
    strong_line="#1B1A17",
    selected="#FFE066",
    same="#CBDCFF",
    peer="#F1EEE3",
    conflict="#FBD9D5",
    conflict_ink="#A81616",
)

DARK = Palette(
    page="#16150F",
    cell="#24221B",
    ink="#F3F0E4",
    pen="#A9C1FF",
    line="#4A473B",
    strong_line="#A8A290",
    selected="#584A0C",
    same="#33436B",
    peer="#33302A",
    conflict="#5A2320",
    conflict_ink="#FFB0A8",
)


@dataclass(frozen=True)
class CellLook:
    text: str
    background: str
    color: str
    bold: bool
    underline: bool


def cell_looks(game: Game, palette: Palette) -> dict[Cell, CellLook]:
    """Decide how every cell looks in the current state of the game."""
    conflicts = game.conflicts  # Computed once: it scans the whole board.
    return {
        (row, col): _cell_look(game, row, col, (row, col) in conflicts, palette)
        for row in range(SIZE)
        for col in range(SIZE)
    }


def _cell_look(game: Game, row: int, col: int, conflict: bool, palette: Palette) -> CellLook:
    digit = game.get(row, col)
    given = game.is_given(row, col)
    if conflict:
        color = palette.conflict_ink
    else:
        color = palette.ink if given else palette.pen
    return CellLook(
        text=str(digit) if digit != EMPTY else "",
        background=_background(game, row, col, conflict, palette),
        color=color,
        bold=given,
        underline=conflict,  # Conflicts must not depend on color alone.
    )


def _background(game: Game, row: int, col: int, conflict: bool, palette: Palette) -> str:
    if game.selected == (row, col):
        return palette.selected
    if conflict:
        return palette.conflict
    if game.selected is None:
        return palette.cell
    digit = game.get(row, col)
    if digit != EMPTY and digit == game.get(*game.selected):
        return palette.same
    if (row, col) in peers(*game.selected):
        return palette.peer
    return palette.cell
