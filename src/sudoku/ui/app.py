"""The game screen: draws a Game and passes input to it. No game rules here."""

import asyncio

import flet as ft

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.rules import BOX, Cell
from sudoku.ui.style import DARK, LIGHT, Palette, cell_looks

_MARGIN = 12  # Around the whole screen.
_GAP = 12  # Between the parts of the screen.
_HEADER = 48
_MIN_BUTTON, _MAX_BUTTON = 52, 68
_PAD_GAP = 8

_THIN, _THICK = 1, 3  # Grid lines.
_LINES = 2 * BOX * _THIN + (BOX + 1) * _THICK
_MIN_CELL, _MAX_CELL = 24, 56
_MIN_CONTENT = 300  # What the header and the buttons need when the grid is small.

_ARROWS = {
    "Arrow Up": (-1, 0),
    "Arrow Down": (1, 0),
    "Arrow Left": (0, -1),
    "Arrow Right": (0, 1),
}


def main(page: ft.Page) -> None:
    page.title = "Sudoku"
    page.window.width, page.window.height = 440, 820
    page.window.min_width, page.window.min_height = 340, 600
    SudokuApp(page)


def run() -> None:
    ft.run(main)


class SudokuApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.game = Game(Board.from_string("0" * CELLS))  # Shown until the first puzzle.
        self._difficulty = Difficulty.EASY
        self._busy = False  # Generating a puzzle: input is ignored.
        self._dialog: ft.AlertDialog | None = None

        self._build()
        page.on_resize = lambda _: self._refresh()
        page.on_media_change = lambda _: self._refresh()
        page.on_platform_brightness_change = lambda _: self._refresh()
        page.on_keyboard_event = self._on_key
        self._start(Difficulty.EASY)

    # Building the controls. Colors and sizes are set in _refresh().

    def _build(self) -> None:
        self._title = ft.Text("Sudoku", size=24, weight=ft.FontWeight.BOLD)
        self._level = ft.Text(
            key="difficulty",
            size=14,
            expand=True,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        self._new_game = ft.OutlinedButton(
            "New game",
            key="new-game",
            width=104,
            height=44,
            on_click=lambda _: self._ask("New game"),
        )
        self._header = ft.Row(
            [
                ft.Row(
                    [self._title, self._level],
                    spacing=10,
                    expand=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                self._new_game,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            height=_HEADER,
        )

        self._cells = {(r, c): self._build_cell(r, c) for r in range(SIZE) for c in range(SIZE)}
        self._boxes = [
            self._build_box(r, c) for r in range(0, SIZE, BOX) for c in range(0, SIZE, BOX)
        ]
        self._grid = ft.Container(
            key="grid",
            padding=_THICK,
            content=ft.Column(
                [
                    ft.Row(self._boxes[i : i + BOX], spacing=_THICK)
                    for i in range(0, len(self._boxes), BOX)
                ],
                spacing=_THICK,
            ),
        )

        digits = [
            ft.OutlinedButton(
                str(digit),
                key=f"digit-{digit}",
                expand=True,
                on_click=lambda _, digit=digit: self._enter(digit),
            )
            for digit in range(1, SIZE + 1)
        ]
        erase = ft.OutlinedButton(
            "Erase", key="erase", expand=True, on_click=lambda _: self._erase()
        )
        self._undo_button = ft.OutlinedButton(
            "Undo", key="undo", expand=True, on_click=lambda _: self._undo()
        )
        self._pad_digits = digits
        self._pad_actions = [erase, self._undo_button]
        pad = ft.Column(
            [
                ft.Row(digits[:5], spacing=_PAD_GAP),
                ft.Row([*digits[5:], erase], spacing=_PAD_GAP),
                ft.Row([self._undo_button]),
            ],
            spacing=_PAD_GAP,
        )

        self._content = ft.Column(
            [self._header, self._grid, pad],
            key="content",
            spacing=_GAP,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        self.page.padding = 0
        self.page.add(
            ft.SafeArea(
                expand=True,
                content=ft.Column(
                    [
                        ft.Container(
                            self._content, padding=_MARGIN, alignment=ft.Alignment.TOP_CENTER
                        )
                    ],
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                ),
            )
        )

    def _build_cell(self, row: int, col: int) -> ft.Container:
        return ft.Container(
            key=f"cell-{row}-{col}",
            content=ft.Text(),
            alignment=ft.Alignment.CENTER,
            on_click=lambda _: self._select(row, col),
        )

    def _build_box(self, top: int, left: int) -> ft.Container:
        return ft.Container(
            ft.Column(
                [
                    ft.Row(
                        [self._cells[row, col] for col in range(left, left + BOX)], spacing=_THIN
                    )
                    for row in range(top, top + BOX)
                ],
                spacing=_THIN,
            )
        )

    # Drawing.

    def _refresh(self) -> None:
        """Bring every control in line with the game, the window and the theme."""
        palette = self._palette()
        content_width, cell_size, button_height = self._sizes()

        for cell, look in cell_looks(self.game, palette).items():
            container = self._cells[cell]
            container.width = container.height = cell_size
            container.bgcolor = look.background
            container.content.value = look.text
            container.content.style = ft.TextStyle(
                size=round(cell_size * 0.58),
                height=1,
                color=look.color,
                weight=ft.FontWeight.BOLD if look.bold else ft.FontWeight.NORMAL,
                decoration=ft.TextDecoration.UNDERLINE if look.underline else None,
                decoration_color=look.color,
            )
        for box in self._boxes:
            box.bgcolor = palette.line
        self._grid.bgcolor = palette.strong_line
        self._grid.width = self._grid.height = SIZE * cell_size + _LINES
        self._content.width = content_width

        self.page.bgcolor = palette.page
        self._title.color = self._level.color = palette.ink
        self._level.value = "Generating..." if self._busy else _name(self._difficulty)
        for button in self._pad_digits:
            button.style = _button_style(palette, text_size=22)
        for button in [*self._pad_actions, self._new_game]:
            button.style = _button_style(palette, text_size=15)
        for button in [*self._pad_digits, *self._pad_actions]:
            button.height = button_height
        for button in [*self._pad_digits, *self._pad_actions, self._new_game]:
            button.disabled = self._busy
        self._undo_button.disabled = self._busy or not self.game.can_undo
        self.page.update()

    def _palette(self) -> Palette:
        return DARK if self.page.platform_brightness == ft.Brightness.DARK else LIGHT

    def _sizes(self) -> tuple[int, int, int]:
        """Return the content width, cell size and button height that fit the window."""
        bars = self.page.media.padding  # Status bar, navigation bar and notch.
        width = int((self.page.width or 0) - bars.left - bars.right) - 2 * _MARGIN
        height = int((self.page.height or 0) - bars.top - bars.bottom) - 2 * _MARGIN
        # What is left for the cells and the three rows of buttons.
        free = height - _HEADER - 2 * _GAP - 2 * _PAD_GAP - _LINES
        cell = min(width - _LINES, free - 3 * _MIN_BUTTON) // SIZE
        cell = max(_MIN_CELL, min(_MAX_CELL, cell))
        button = max(_MIN_BUTTON, min(_MAX_BUTTON, (free - SIZE * cell) // 3))
        content = max(SIZE * cell + _LINES, min(width, _MIN_CONTENT))
        return content, cell, button

    # Input.

    def _select(self, row: int, col: int) -> None:
        if not self._busy:
            self.game.select(row, col)
            self._refresh()

    def _enter(self, digit: int) -> None:
        if not self._busy and self.game.enter(digit):
            self._refresh()
            if self.game.is_won:
                self._ask("Solved!")

    def _erase(self) -> None:
        if not self._busy and self.game.erase():
            self._refresh()

    def _undo(self) -> None:
        if not self._busy and self.game.undo():
            self._refresh()

    def _on_key(self, event: ft.KeyboardEvent) -> None:
        if self._dialog is not None:
            return
        key = event.key.removeprefix("Numpad ")
        if event.ctrl or event.meta:
            if key == "Z":
                self._undo()
        elif key in _ARROWS:
            self._select(*self._neighbor(*_ARROWS[key]))
        elif key in ("0", "Backspace", "Delete"):
            self._erase()
        elif len(key) == 1 and key in "123456789":
            self._enter(int(key))

    def _neighbor(self, rows: int, cols: int) -> Cell:
        if self.game.selected is None:
            return 0, 0
        row, col = self.game.selected
        return min(max(row + rows, 0), SIZE - 1), min(max(col + cols, 0), SIZE - 1)

    # Starting a new game.

    def _ask(self, title: str) -> None:
        """Ask for a difficulty. Cancelling keeps the current game."""
        if self._busy or self._dialog is not None:
            return
        palette = self._palette()
        choices = [
            ft.OutlinedButton(
                _name(difficulty),
                key=f"choose-{difficulty.name.lower()}",
                height=_MIN_BUTTON,
                style=_button_style(palette, text_size=16),
                on_click=lambda _, difficulty=difficulty: self._choose(difficulty),
            )
            for difficulty in Difficulty
        ]
        cancel = ft.TextButton(
            "Close" if self.game.is_won else "Cancel",
            key="cancel",
            height=44,
            style=ft.ButtonStyle(color=palette.ink),
            on_click=lambda _: self._close_dialog(),
        )
        dialog = ft.AlertDialog(
            title=ft.Text(title, size=22, weight=ft.FontWeight.BOLD, color=palette.ink),
            content=ft.Column(
                [ft.Text("Choose the next puzzle:", size=15, color=palette.ink), *choices, cancel],
                width=240,
                tight=True,
                spacing=_PAD_GAP,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            content_padding=ft.Padding.only(left=24, top=12, right=24, bottom=12),
            actions_padding=0,
            scrollable=True,
            bgcolor=palette.page,
            shape=ft.RoundedRectangleBorder(radius=12),
            on_dismiss=lambda _: self._forget_dialog(dialog),
        )
        self._dialog = dialog
        self.page.show_dialog(dialog)

    def _choose(self, difficulty: Difficulty) -> None:
        if self._dialog is not None:
            self._close_dialog()
            self._start(difficulty)

    def _close_dialog(self) -> None:
        if self._dialog is not None:
            self._dialog = None
            self.page.pop_dialog()

    def _forget_dialog(self, dialog: ft.AlertDialog) -> None:
        # Flet reports a closed dialog late, when another one may be open already.
        if self._dialog is dialog:
            self._dialog = None

    def _start(self, difficulty: Difficulty) -> None:
        self._busy = True
        self._refresh()
        self.page.run_task(self._generate, difficulty)

    async def _generate(self, difficulty: Difficulty) -> None:
        try:
            # This takes a while on a phone, so it runs in a thread. Everything else
            # stays on the event loop: two threads must not redraw at the same time.
            self.game = await asyncio.to_thread(Game.new, difficulty)
            self._difficulty = difficulty
        finally:
            self._busy = False
            self._refresh()


def _name(difficulty: Difficulty) -> str:
    return difficulty.name.capitalize()


def _button_style(palette: Palette, text_size: int) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        color={
            ft.ControlState.DEFAULT: palette.ink,
            ft.ControlState.DISABLED: ft.Colors.with_opacity(0.4, palette.ink),
        },
        bgcolor=palette.cell,
        side=ft.BorderSide(1, palette.line),
        shape=ft.RoundedRectangleBorder(radius=8),
        padding=ft.Padding.symmetric(horizontal=4),
        text_style=ft.TextStyle(size=text_size, weight=ft.FontWeight.W_600),
    )
