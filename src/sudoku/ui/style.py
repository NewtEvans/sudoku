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


@dataclass(frozen=True)
class Theme:
    name: str
    palette: Palette
    dark: bool = False  # Tells Flet how to color what the palette does not cover.


PAPER = Palette(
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

# The keys are stored in the player's settings, so they must not change.
THEMES = {
    "paper": Theme("Paper", PAPER),
    "ocean": Theme(
        "Ocean",
        Palette(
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
    ),
    "forest": Theme(
        "Forest",
        Palette(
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
    ),
    "rose": Theme(
        "Rose",
        Palette(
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
    ),
    "night": Theme(
        "Night",
        Palette(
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
        ),
        dark=True,
    ),
}


@dataclass(frozen=True)
class CellLook:
    text: str
    background: str
    color: str
    bold: bool
    underline: bool
    notes: frozenset[int] = frozenset()


def cell_looks(game: Game, palette: Palette) -> dict[Cell, CellLook]:
    """Decide how every cell looks in the current state of the game."""
    paths = frozenset[Cell]() if game.hint else _paths(game)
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
    if wrong or (row, col) in game.clashes:
        color = palette.wrong_ink
    else:
        color = palette.ink if given else palette.pen
    return CellLook(
        text=str(digit) if digit != EMPTY else "",
        background=_background(game, row, col, palette, paths),
        color=color,
        bold=digit != EMPTY and not wrong,
        underline=wrong,  # Mistakes must not depend on color alone.
        notes=game.notes(row, col),
    )


def _background(game: Game, row: int, col: int, palette: Palette, paths: frozenset[Cell]) -> str:
    if game.selected == (row, col):
        return palette.selected
    if game.is_wrong(row, col) or (row, col) in game.clashes:
        return palette.wrong
    if game.hint is not None:
        return _hint_background(game, row, col, palette)
    digit = game.get(row, col)
    if digit != EMPTY and digit == game.picked:
        return palette.same
    if (row, col) in paths:
        return palette.peer
    return palette.cell


def _hint_background(game: Game, row: int, col: int, palette: Palette) -> str:
    """Show only the hint, without the picked digit: both would use the same colors."""
    hint, step = game.hint, game.hint_step
    if hint is None or step is None:
        return palette.cell
    explained = game.hint_stage > 0
    is_last = game.hint_stage == len(hint.steps)
    # A cell that is the only place to look at can not be kept secret.
    if (row, col) == hint.cell and (is_last or not (explained or step.area)):
        return palette.selected if game.selected is None else palette.same
    if explained and (row, col) in step.cells:
        return palette.same
    return palette.peer if (row, col) in step.area else palette.cell
