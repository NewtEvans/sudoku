"""Color themes, and what each cell should look like."""

from dataclasses import dataclass

from sudoku.core.board import EMPTY, SIZE
from sudoku.core.game import Game
from sudoku.core.rules import BOX, Cell, peers


@dataclass(frozen=True)
class Palette:
    page: str
    cell: str
    ink: str  # Givens and other text.
    pen: str  # The player's digits.
    line: str  # Between cells.
    strong_line: str  # Between boxes and around the grid.
    selected: str  # The current cell and the picked button.
    same: str  # Cells with the picked digit.
    peer: str  # The row, column and box from _paths().
    wrong: str
    wrong_ink: str


# The Paper theme.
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
    wrong="#FBD9D5",
    wrong_ink="#A81616",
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
    wrong="#5A2320",
    wrong_ink="#FFB0A8",
)


@dataclass(frozen=True)
class Theme:
    name: str
    light: Palette
    dark: Palette


# The keys are stored in the player's settings, so they must not change.
THEMES = {
    "paper": Theme("Paper", light=LIGHT, dark=DARK),
    "ocean": Theme(
        "Ocean",
        light=Palette(
            page="#E6F0F5",
            cell="#FFFFFF",
            ink="#0C2A3A",
            pen="#0A5A9C",
            line="#B3C9D4",
            strong_line="#12394D",
            selected="#FFD98A",
            same="#B5E0EE",
            peer="#E8F2F6",
            wrong="#FBD9D5",
            wrong_ink="#A81616",
        ),
        dark=Palette(
            page="#081A24",
            cell="#10303F",
            ink="#E6F3F8",
            pen="#8FD3FF",
            line="#2B5063",
            strong_line="#7FA9BC",
            selected="#5E4A12",
            same="#1A5470",
            peer="#1A3D4E",
            wrong="#5A2320",
            wrong_ink="#FFB0A8",
        ),
    ),
    "forest": Theme(
        "Forest",
        light=Palette(
            page="#EAF1E4",
            cell="#FFFFFF",
            ink="#17291A",
            pen="#1F6B33",
            line="#BACBB2",
            strong_line="#1F3B24",
            selected="#FBDD74",
            same="#C3E6C0",
            peer="#EBF3E6",
            wrong="#FBD9D5",
            wrong_ink="#A81616",
        ),
        dark=Palette(
            page="#0E1A10",
            cell="#1A2E1D",
            ink="#EAF4E6",
            pen="#A5E0A0",
            line="#3B543D",
            strong_line="#8DAC8C",
            selected="#5A4C0C",
            same="#2A5935",
            peer="#273F2A",
            wrong="#5A2320",
            wrong_ink="#FFB0A8",
        ),
    ),
    "rose": Theme(
        "Rose",
        light=Palette(
            page="#FAECEF",
            cell="#FFFFFF",
            ink="#36151F",
            pen="#9A2C78",
            line="#DDBFC7",
            strong_line="#4A1D2B",
            selected="#FFE08A",
            same="#E9CDF2",
            peer="#FAEFF2",
            wrong="#FFCFC4",
            wrong_ink="#A81616",
        ),
        dark=Palette(
            page="#1F0F15",
            cell="#341C25",
            ink="#FBEAEF",
            pen="#F2B0E4",
            line="#5E3A47",
            strong_line="#BC8D9C",
            selected="#5E4A12",
            same="#663069",
            peer="#44262F",
            wrong="#6E1F12",
            wrong_ink="#FFB9A6",
        ),
    ),
    "contrast": Theme(
        "High contrast",
        light=Palette(
            page="#FFFFFF",
            cell="#FFFFFF",
            ink="#000000",
            pen="#0000C8",
            line="#767676",
            strong_line="#000000",
            selected="#FFE000",
            same="#A9D0FF",
            peer="#E4E4E4",
            wrong="#FFC9C4",
            wrong_ink="#960000",
        ),
        dark=Palette(
            page="#000000",
            cell="#000000",
            ink="#FFFFFF",
            pen="#8CD2FF",
            line="#8A8A8A",
            strong_line="#FFFFFF",
            selected="#5C4E00",
            same="#00429E",
            peer="#333333",
            wrong="#640000",
            wrong_ink="#FFB8B0",
        ),
    ),
}


@dataclass(frozen=True)
class CellLook:
    text: str
    background: str
    color: str
    bold: bool
    underline: bool


def cell_looks(game: Game, palette: Palette) -> dict[Cell, CellLook]:
    """Decide how every cell looks in the current state of the game."""
    paths = _paths(game)
    return {
        (row, col): _cell_look(game, row, col, palette, paths)
        for row in range(SIZE)
        for col in range(SIZE)
    }


def _paths(game: Game) -> frozenset[Cell]:
    """Return the row, column and box of the current cell.

    Without one, return those of a single correct picked digit, the one nearest to
    the top left box. Those of every copy would cover most of the grid.
    """
    if game.selected is not None:
        return peers(*game.selected)
    if game.picked is None:
        return frozenset()
    placed = [
        (row, col)
        for row in range(SIZE)
        for col in range(SIZE)
        if game.get(row, col) == game.picked and not game.is_wrong(row, col)
    ]
    if not placed:
        return frozenset()
    return peers(*min(placed, key=lambda cell: (cell[0] // BOX, cell[1] // BOX)))


def _cell_look(
    game: Game, row: int, col: int, palette: Palette, paths: frozenset[Cell]
) -> CellLook:
    digit = game.get(row, col)
    given = game.is_given(row, col)
    wrong = game.is_wrong(row, col)
    if wrong:
        color = palette.wrong_ink
    else:
        color = palette.ink if given else palette.pen
    return CellLook(
        text=str(digit) if digit != EMPTY else "",
        background=_background(game, row, col, palette, paths),
        color=color,
        bold=digit != EMPTY and not wrong,
        underline=wrong,  # Mistakes must not depend on color alone.
    )


def _background(game: Game, row: int, col: int, palette: Palette, paths: frozenset[Cell]) -> str:
    if game.selected == (row, col):
        return palette.selected
    if game.is_wrong(row, col):
        return palette.wrong
    digit = game.get(row, col)
    if digit != EMPTY and digit == game.picked:
        return palette.same
    if (row, col) in paths:
        return palette.peer
    return palette.cell
