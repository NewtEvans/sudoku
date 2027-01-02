"""The game screen: draws a Game and passes input to it. No game rules here."""

import asyncio
from collections.abc import Callable
from time import monotonic

import flet as ft

from sudoku.core.board import CELLS, SIZE, Board
from sudoku.core.game import MISTAKE_LIMIT, Game
from sudoku.core.generator import Difficulty
from sudoku.core.rules import BOX, Cell
from sudoku.core.save import to_text
from sudoku.ui.settings import (
    CELL_FIRST,
    CONTROLS,
    LIMIT_OFF,
    LIMIT_ON,
    LIMITS,
    Store,
    load_controls,
    load_game,
    load_limit,
    load_theme,
    save_controls,
    save_game,
    save_limit,
    save_theme,
)
from sudoku.ui.style import THEMES, CellLook, Palette, cell_looks

_MARGIN = 12  # Around the whole screen.
_GAP = 12  # Between the parts of the screen.
_HEADER = 52
_MIN_BUTTON, _MAX_BUTTON = 56, 80  # The number pad.
_CHOICE = 52  # Buttons in the dialog.
_PAD_ROWS = 2
_PAD_GAP = 8
_SWITCH = 36  # The row with the switch for notes.

_THIN, _THICK = 1, 3  # Grid lines.
_LINES = 2 * BOX * _THIN + (BOX + 1) * _THICK
_MIN_CELL, _MAX_CELL = 24, 56
_MIN_CONTENT = 300  # What the header and the buttons need when the grid is small.

_DOUBLE_TAP = 0.4  # Seconds.
_SAVE_TIME = 10  # Seconds between saves while the player only thinks.

_DIGITS = range(1, SIZE + 1)
_ARROWS = {
    "Arrow Up": (-1, 0),
    "Arrow Down": (1, 0),
    "Arrow Left": (0, -1),
    "Arrow Right": (0, 1),
}


async def main(page: ft.Page) -> None:
    page.title = "Sudoku"
    page.window.width, page.window.height = 440, 820
    page.window.min_width, page.window.min_height = 340, 600
    store = ft.SharedPreferences()
    # Loaded before anything is drawn, so that the default colors do not flash.
    theme, controls, limit, saved = await asyncio.gather(
        load_theme(store), load_controls(store), load_limit(store), load_game(store)
    )
    app = SudokuApp(page, store, theme, controls, limit, saved)
    page.run_task(app.run_clock)


def run() -> None:
    ft.run(main)


class SudokuApp:
    def __init__(
        self,
        page: ft.Page,
        store: Store,
        theme: str,
        controls: str,
        limit: str,
        saved: tuple[Game, Difficulty] | None,
    ) -> None:
        """Offer to go on with the saved game. Start one if there is none or it is over."""
        self.page = page
        self.game = Game(Board.from_string("0" * CELLS))  # Shown until the first puzzle.
        self._difficulty = Difficulty.EASY
        self._busy = False  # Generating a puzzle: input is ignored.
        self._dialog: ft.AlertDialog | None = None
        self._end_shown = False  # The dialog after a won or lost game.
        self._noting = False  # The player writes notes instead of digits.
        self._store = store
        self._unsaved: str | None = None  # The latest game that waits to be stored.
        self._saving = False
        self._is_stored = False  # False only for a first puzzle nobody has touched.
        self._saved_seconds = 0.0  # The time of the game when it was last saved.
        self._visible = True
        self._connected = True
        self._closed = False
        self._counted_at = monotonic()  # Up to when the time has been added to the game.
        self._theme = theme  # A key of THEMES.
        self._controls = controls  # A key of CONTROLS.
        self._limit = limit  # A key of LIMITS, for the next new game.
        self._finished: tuple[Cell, float] | None = None  # Where and when a digit was finished.
        self._erased: tuple[Cell, float] | None = None  # Where and when a mistake was erased.

        self._build()
        page.on_resize = lambda _: self._refresh()
        page.on_media_change = lambda _: self._refresh()
        page.on_keyboard_event = self._on_key
        page.on_app_lifecycle_state_change = self._on_lifecycle
        page.on_disconnect = lambda _: self._on_connection(False)  # Only in a browser.
        page.on_connect = lambda _: self._on_connection(True)
        page.on_close = lambda _: self._stop_clock()
        if saved is not None:
            game, self._difficulty = saved
            if not game.is_over:
                self.game = game
                self._is_stored, self._saved_seconds = True, game.seconds
                self._refresh()
                self._ask_resume()
                return
        # Not saved until the player changes something: an older game may be stored
        # that could not be read this time.
        self._start(self._difficulty, save=False)

    # Building the controls. Colors and sizes are set in _refresh().

    def _build(self) -> None:
        # In a narrow window the title is cut off, never the time.
        self._title = ft.Text(
            "Sudoku",
            size=24,
            weight=ft.FontWeight.BOLD,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
            expand=True,
            expand_loose=True,
        )
        self._time = ft.Text(
            key="time",
            size=15,
            weight=ft.FontWeight.W_600,
            max_lines=1,
            margin=ft.Margin.only(bottom=3),  # Puts it on the baseline of the title.
        )
        self._status = ft.Text(
            key="status", size=13, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS
        )
        self._new_game = _button("new-game", ft.Text("New game", size=15), self._ask_new_game)
        self._new_game.width, self._new_game.height = 96, 44
        self._gear = _button(
            "settings", ft.Icon(ft.Icons.SETTINGS_OUTLINED, size=22), self._ask_settings
        )
        self._gear.width = self._gear.height = 44
        self._gear.tooltip = "Settings"
        self._header = ft.Row(
            [
                ft.Column(
                    [
                        ft.Row(
                            [self._title, self._time],
                            spacing=_PAD_GAP,
                            # Not BASELINE: Flet before 1.1 then draws a blank page.
                            vertical_alignment=ft.CrossAxisAlignment.END,
                        ),
                        self._status,
                    ],
                    spacing=0,
                    expand=True,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                self._new_game,
                self._gear,
            ],
            spacing=_PAD_GAP,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            height=_HEADER,
        )

        self._digits = {(r, c): ft.Text() for r in range(SIZE) for c in range(SIZE)}
        self._note_grids: dict[Cell, ft.Semantics] = {}  # Built when a cell first needs one.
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

        self._left = {digit: ft.Text(key=f"left-{digit}", size=12) for digit in _DIGITS}
        self._digit_buttons = {digit: self._build_digit(digit) for digit in _DIGITS}
        self._erase_button = _button("erase", ft.Text("Erase", size=15), self._erase, expand=True)
        # Not a Flet switch, for the same reason as in _button().
        self._switch = ft.Container(
            ft.Container(
                ft.Icon(ft.Icons.EDIT, size=15),
                width=24,
                height=24,
                border_radius=12,
                alignment=ft.Alignment.CENTER,
            ),
            key="notes-switch",
            width=52,
            height=30,
            padding=2,
            border_radius=15,
            animate=150,
        )
        self._notes_button = _button("notes", self._switch, self._toggle_notes)
        self._notes_button.width, self._notes_button.height = 60, _SWITCH
        self._notes_button.alignment = ft.Alignment.CENTER_RIGHT
        self._notes_button.tooltip = "Notes"
        digits = list(self._digit_buttons.values())
        pad = ft.Column(
            [
                ft.Row(digits[:5], spacing=_PAD_GAP),
                ft.Row([*digits[5:], self._erase_button], spacing=_PAD_GAP),
            ],
            spacing=_PAD_GAP,
        )

        self._content = ft.Column(
            [
                self._header,
                self._grid,
                ft.Row([self._notes_button], alignment=ft.MainAxisAlignment.END),
                pad,
            ],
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
            content=self._digits[row, col],
            alignment=ft.Alignment.CENTER,
            on_click=lambda _: self._press_cell(row, col),
        )

    def _build_digit(self, digit: int) -> ft.Container:
        content = ft.Column(
            [ft.Text(str(digit), size=24, style=ft.TextStyle(height=1.1)), self._left[digit]],
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
        return _button(f"digit-{digit}", content, lambda: self._press_digit(digit), expand=True)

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
            if look.notes:
                container.content = self._draw_notes(cell, look, cell_size)
                continue
            text = container.content = self._digits[cell]
            text.value = look.text
            text.style = ft.TextStyle(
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

        # Parts that Flet colors by itself, such as shadows and arrows in lists.
        dark = THEMES[self._theme].dark
        self.page.theme_mode = ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT
        self.page.bgcolor = palette.page
        self._title.color = self._time.color = self._status.color = palette.ink
        self._time.value = format_time(self.game.seconds)
        self._status.value = "Generating..." if self._busy else self._summary()
        for button in (self._new_game, self._gear, self._erase_button):
            _paint(button, palette, disabled=self._busy)
        self._erase_button.height = button_height
        self._paint_switch(palette)
        for digit, button in self._digit_buttons.items():
            _paint(button, palette, disabled=self._busy, picked=digit == self.game.picked)
            button.height = button_height
            left = self.game.remaining(digit)
            self._left[digit].value = str(left)
            # A finished digit disappears but keeps its place in the row.
            if not left:
                button.opacity, button.disabled = 0, True
        self.page.update()

    def _draw_notes(self, cell: Cell, look: CellLook, cell_size: int) -> ft.Control:
        """Bring the notes of a cell up to date. Each digit has its own place in a 3x3 grid."""
        if cell not in self._note_grids:
            places = [ft.Container(ft.Text(), alignment=ft.Alignment.CENTER) for _ in _DIGITS]
            rows = [ft.Row(places[i : i + BOX], spacing=0) for i in range(0, SIZE, BOX)]
            self._note_grids[cell] = ft.Semantics(
                content=ft.Column(rows, spacing=0), exclude_semantics=True
            )
        grid = self._note_grids[cell]
        grid.label = f"Notes: {' '.join(map(str, sorted(look.notes)))}"
        palette = self._palette()
        places = [place for row in grid.content.controls for place in row.controls]
        for digit, place in zip(_DIGITS, places, strict=True):
            noted = digit in look.notes
            picked = noted and digit == self.game.picked
            place.width = place.height = cell_size / BOX
            place.bgcolor = palette.same if picked else None
            place.border_radius = 3
            place.content.value = str(digit) if noted else ""
            place.content.style = ft.TextStyle(
                size=cell_size * 0.27, height=1, color=palette.pen if picked else palette.ink
            )
        return grid

    def _paint_switch(self, palette: Palette) -> None:
        self._notes_button.disabled = self._busy
        self._notes_button.opacity = 0.4 if self._busy else 1
        on = self._noting
        self._switch.alignment = ft.Alignment.CENTER_RIGHT if on else ft.Alignment.CENTER_LEFT
        self._switch.bgcolor = palette.selected if on else palette.cell
        self._switch.border = ft.Border.all(1, palette.strong_line)
        knob = self._switch.content
        knob.bgcolor, knob.content.color = palette.ink, palette.page

    def _palette(self) -> Palette:
        return THEMES[self._theme].palette

    def _sizes(self) -> tuple[int, int, int]:
        """Return the content width, cell size and button height that fit the window."""
        bars = self.page.media.padding  # Status bar, navigation bar and notch.
        width = int((self.page.width or 0) - bars.left - bars.right) - 2 * _MARGIN
        height = int((self.page.height or 0) - bars.top - bars.bottom) - 2 * _MARGIN
        # What is left for the cells and the number pad.
        free = height - _HEADER - _SWITCH - 3 * _GAP - (_PAD_ROWS - 1) * _PAD_GAP - _LINES
        cell = min(width - _LINES, free - _PAD_ROWS * _MIN_BUTTON) // SIZE
        cell = max(_MIN_CELL, min(_MAX_CELL, cell))
        button = max(_MIN_BUTTON, min(_MAX_BUTTON, (free - SIZE * cell) // _PAD_ROWS))
        content = max(SIZE * cell + _LINES, min(width, _MIN_CONTENT))
        return content, cell, button

    # Time.

    async def run_clock(self) -> None:
        while True:
            # Wakes up just after the shown second changes.
            await asyncio.sleep(1.01 - self.game.seconds % 1 if self._time_runs() else 1)
            if self._closed:
                return
            self.tick()

    def _stop_clock(self) -> None:
        self._closed = True  # Updating a closed page is an error.

    def tick(self) -> None:
        self._count_time()
        if not self._connected:
            return
        text = format_time(self.game.seconds)
        if text != self._time.value:
            self._time.value = text
            self.page.update(self._time)
        if self._is_stored and self.game.seconds - self._saved_seconds >= _SAVE_TIME:
            self._save()

    def _time_runs(self) -> bool:
        return (
            self._visible
            and self._connected
            and not self._busy
            and self._dialog is None
            and not self.game.is_over
        )

    def _count_time(self) -> None:
        """Add the time since the last call to the game, unless it stands still.

        Call it before anything that stops or starts the time.
        """
        now = monotonic()
        if self._time_runs():
            self.game.add_time(now - self._counted_at)
        self._counted_at = now

    def _on_lifecycle(self, event: ft.AppLifecycleStateChangeEvent) -> None:
        state = ft.AppLifecycleState
        if event.state in (state.HIDE, state.PAUSE):
            self._set_visible(False)
            if self._is_stored:
                self._save()  # A phone may end the app without a warning.
        elif event.state in (state.SHOW, state.RESUME):
            self._set_visible(True)

    def _set_visible(self, visible: bool) -> None:
        self._count_time()
        self._visible = visible

    def _on_connection(self, connected: bool) -> None:
        self._count_time()
        self._connected = connected
        if connected and self._is_stored:
            self._save()  # The last save may have been lost with the connection.

    # Input.

    def _changed(self) -> None:
        """Show and save the game after a change."""
        self._set_visible(True)  # A reloaded browser page does not report that it is back.
        self._refresh()
        self._save()

    def _save(self) -> None:
        self._unsaved = to_text(self.game, self._difficulty)
        self._is_stored, self._saved_seconds = True, self.game.seconds
        if self._connected and not self._saving:
            self.page.run_task(self._store_game)
            self._saving = True

    async def _store_game(self) -> None:
        """Store one game at a time, so that an older one can not end up last."""
        try:
            while self._unsaved is not None:
                text, self._unsaved = self._unsaved, None
                await save_game(self._store, text)
        finally:
            self._saving = False

    def _press_cell(self, row: int, col: int) -> None:
        # A lost game can only be looked at.
        if self._controls == CELL_FIRST or self.game.is_lost:
            if not self.game.is_won:
                self._go_to(row, col)
        else:
            self._tap(row, col)

    def _press_digit(self, digit: int, keep_cell: bool = False) -> None:
        if self._controls == CELL_FIRST:
            self._enter(digit)
        else:
            self._pick(digit, keep_cell)

    def _enter(self, digit: int) -> None:
        """Play a digit in the current cell."""
        if self._busy or self.game.is_over:
            return
        self._set_visible(True)  # Also counts the time: this may end the game.
        if self.game.selected is None:
            return
        self._erased = None
        if self._noting:
            self.game.enter_note(digit)
        else:
            self.game.enter(digit)
        self._changed()
        if self.game.is_over:
            self._show_end()

    def _tap(self, row: int, col: int) -> None:
        if self._busy or self.game.is_over:
            return
        if self._is_repeated((row, col), self._finished):
            # It would pick the finished digit again.
            self._finished = (row, col), monotonic()  # More taps may follow.
            return
        self._count_time()  # This may end the game.
        self._erased = None
        if self._noting:
            self.game.note(row, col)
        else:
            self.game.tap(row, col)
        self._changed()
        # The game leaves the cell only when it moves on to the next digit.
        # Timed after the redraw, because a quick second tap waits for it.
        self._finished = ((row, col), monotonic()) if self.game.selected is None else None
        if self.game.is_over:
            self._show_end()

    def _is_repeated(self, cell: Cell, last: tuple[Cell, float] | None) -> bool:
        """Tell whether this follows the last action in the same cell too soon to be meant."""
        return last is not None and last[0] == cell and monotonic() - last[1] < _DOUBLE_TAP

    def _show_end(self) -> None:
        if self._dialog is None:
            self._end_shown = True
            self._ask("Solved!" if self.game.is_won else "Game over")

    def _pick(self, digit: int, keep_cell: bool = False) -> None:
        if not self._busy:
            self.game.pick(digit, keep_cell)
            self._changed()

    def _toggle_notes(self) -> None:
        if not self._busy:
            self._set_visible(True)
            self._noting = not self._noting
            self._refresh()

    def _erase(self) -> None:
        if self._busy or self.game.is_over:
            return
        self._set_visible(True)
        cell = self.game.selected
        if cell is None:
            return
        if self._is_repeated(cell, self._erased):
            # A double click on a mistake must not clear the notes under it as well.
            self._erased = cell, monotonic()
            return
        wrong = self.game.is_wrong(*cell)
        self.game.erase()
        self._changed()
        self._erased = (cell, monotonic()) if wrong else None

    def _move(self, rows: int, cols: int) -> None:
        self._go_to(*self._neighbor(rows, cols))

    def _go_to(self, row: int, col: int) -> None:
        """Make a cell the current one without playing in it."""
        if self._busy:
            return
        self._set_visible(True)
        if self._controls == CELL_FIRST:
            self.game.choose(row, col)
        else:
            self.game.select(row, col)
        self._refresh()

    def _on_key(self, event: ft.KeyboardEvent) -> None:
        if self._dialog is not None or event.ctrl or event.meta or event.alt:
            return
        key = event.key.removeprefix("Numpad ")
        if key in _ARROWS:
            self._move(*_ARROWS[key])
        elif key in ("Enter", " "):
            if self._controls != CELL_FIRST and self.game.selected is not None:
                self._tap(*self.game.selected)
        elif key in ("0", "Backspace", "Delete"):
            self._erase()
        elif key == "N":
            self._ask_new_game()
        elif key == "P":
            self._toggle_notes()
        elif key == "S":
            self._ask_settings()
        elif len(key) == 1 and key in "123456789":
            self._press_digit(int(key), keep_cell=True)  # Enter plays in the current cell.

    def _neighbor(self, rows: int, cols: int) -> Cell:
        if self.game.position is None:
            return 0, 0
        row, col = self.game.position
        return min(max(row + rows, 0), SIZE - 1), min(max(col + cols, 0), SIZE - 1)

    # Settings.

    def _ask_settings(self) -> None:
        if self._busy or self._dialog is not None:
            return
        theme = ft.Dropdown(
            key="theme",
            label="Theme",
            value=self._theme,
            width=240,
            menu_width=240,
            options=[ft.DropdownOption(key=key, text=t.name) for key, t in THEMES.items()],
        )
        controls = ft.Dropdown(
            key="controls",
            label="Controls",
            value=self._controls,
            width=240,
            menu_width=240,
            options=[ft.DropdownOption(key=key, text=name) for key, name in CONTROLS.items()],
        )
        limit = ft.Switch(
            key="limit",
            label=f"Limit of {MISTAKE_LIMIT} mistakes",
            value=self._limit == LIMIT_ON,
        )
        limit_hint = ft.Text(key="limit-hint", size=13)
        close = ft.TextButton(
            "Close", key="close", height=44, on_click=lambda _: self._close_dialog()
        )
        dialog = self._open_dialog(
            "Settings",
            [
                ft.Container(dropdown, padding=ft.Padding.only(top=6))
                for dropdown in (theme, controls)
            ]
            + [limit, limit_hint, close],
        )

        def paint() -> None:
            palette = self._palette()
            dialog.bgcolor = palette.page
            dialog.shape = _dialog_shape(palette)
            dialog.title.color = palette.ink
            _paint_dropdown(theme, palette)
            _paint_dropdown(controls, palette)
            _paint_limit(limit, palette)
            limit_hint.color = palette.ink
            limit_hint.value = (
                "Turning it on starts a new game"
                if self._limit == LIMIT_OFF and self.game.limit is None
                else "Turning it off applies from the next game"
            )
            for option in theme.options:
                option.leading_icon = _sample(THEMES[option.key].palette)
            close.style = ft.ButtonStyle(color=palette.ink)

        def change_theme() -> None:
            self._theme = theme.value
            paint()
            self._refresh()
            self.page.run_task(save_theme, self._store, self._theme)

        def change_controls() -> None:
            self._controls = controls.value
            self.page.run_task(save_controls, self._store, self._controls)

        def change_limit() -> None:
            if limit.value and self.game.limit is None:
                # The current game can not get a limit, so a new one is needed.
                self._close_dialog()
                if self.game.is_touched:
                    self._ask_limit()
                else:
                    self._start_with_limit()
                return
            self._set_limit(LIMIT_ON if limit.value else LIMIT_OFF)
            paint()
            self.page.update()

        theme.on_select = lambda _: change_theme()
        controls.on_select = lambda _: change_controls()
        limit.on_change = lambda _: change_limit()
        paint()
        self.page.update()

    def _set_limit(self, limit: str) -> None:
        self._limit = limit
        self.page.run_task(save_limit, self._store, limit)

    def _ask_limit(self) -> None:
        """Ask before the limit replaces the current game. Cancelling leaves it off."""

        def confirm() -> None:
            if self._dialog is not None:
                self._close_dialog()
                self._start_with_limit()

        self._open_dialog(
            "Start a new game?",
            [
                self._dialog_text("Turning on the mistake limit starts a new game. Continue?"),
                ft.OutlinedButton(
                    "Continue",
                    key="confirm-limit",
                    height=_CHOICE,
                    style=_button_style(self._palette(), picked=True),
                    on_click=lambda _: confirm(),
                ),
                ft.TextButton(
                    "Cancel",
                    key="cancel",
                    height=44,
                    style=ft.ButtonStyle(color=self._palette().ink),
                    on_click=lambda _: self._close_dialog(),
                ),
            ],
        )

    def _start_with_limit(self) -> None:
        self._set_limit(LIMIT_ON)
        # A first puzzle nobody has touched is not saved, and neither is its replacement.
        self._start(self._difficulty, save=self._is_stored)

    # Starting a new game.

    def _ask_new_game(self) -> None:
        self._ask("New game")

    def _ask(self, title: str) -> None:
        """Ask for a difficulty. Cancelling keeps the current game."""
        if self._busy or self._dialog is not None:
            return
        palette = self._palette()
        cancel = ft.TextButton(
            "Close" if self.game.is_over else "Cancel",
            key="cancel",
            height=44,
            style=ft.ButtonStyle(color=palette.ink),
            on_click=lambda _: self._close_dialog(),
        )
        results = [
            self._dialog_text(f"Time: {format_time(self.game.seconds)}", "result-time"),
            self._dialog_text(_mistakes(self.game), "result"),
        ]
        self._open_dialog(
            title,
            [
                *(results if self.game.is_over else []),
                self._dialog_text("Choose the next puzzle:"),
                *self._choices(),
                cancel,
            ],
        )

    def _ask_resume(self) -> None:
        """Show what was saved, so that the time does not start at a surprising value.

        The time stands still until the player answers. A tap outside goes on.
        """
        self._open_dialog(
            "Continue game?",
            [
                self._dialog_text(self._summary(), "saved-game"),
                self._dialog_text(f"Time: {format_time(self.game.seconds)}", "saved-time"),
                ft.OutlinedButton(
                    "Continue",
                    key="continue",
                    height=_CHOICE,
                    style=_button_style(self._palette(), picked=True),
                    on_click=lambda _: self._close_dialog(),
                ),
                self._dialog_text("Or start a new puzzle:"),
                *self._choices(),
            ],
        )

    def _choices(self) -> list[ft.Control]:
        """Build a button for each difficulty that starts a new game."""
        return [
            ft.OutlinedButton(
                _name(difficulty),
                key=f"choose-{difficulty.name.lower()}",
                height=_CHOICE,
                style=_button_style(self._palette()),
                on_click=lambda _, difficulty=difficulty: self._choose(difficulty),
            )
            for difficulty in Difficulty
        ]

    def _dialog_text(self, text: str, key: str | None = None) -> ft.Text:
        return ft.Text(text, key=key, size=15, color=self._palette().ink)

    def _summary(self) -> str:
        return f"{_name(self._difficulty)} \u00b7 {_mistakes(self.game)}"

    def _open_dialog(self, title: str, controls: list[ft.Control]) -> ft.AlertDialog:
        palette = self._palette()
        dialog = ft.AlertDialog(
            title=ft.Text(title, size=22, weight=ft.FontWeight.BOLD, color=palette.ink),
            content=ft.Column(
                controls,
                width=240,
                tight=True,
                spacing=_PAD_GAP,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
            content_padding=ft.Padding.only(left=24, top=12, right=24, bottom=12),
            actions_padding=0,
            scrollable=True,
            bgcolor=palette.page,
            shape=_dialog_shape(palette),
            on_dismiss=lambda _: self._forget_dialog(dialog),
        )
        self._count_time()
        self._dialog = dialog
        self.page.show_dialog(dialog)
        return dialog

    def _choose(self, difficulty: Difficulty) -> None:
        if self._dialog is not None:
            self._close_dialog()
            self._start(difficulty)

    def _close_dialog(self) -> None:
        if self._dialog is not None:
            self._set_visible(True)
            self._dialog = None
            self.page.pop_dialog()

    def _forget_dialog(self, dialog: ft.AlertDialog) -> None:
        # Flet reports a closed dialog late, when another one may be open already.
        if self._dialog is dialog:
            self._set_visible(True)  # The player tapped outside.
            self._dialog = None
            if self.game.is_over and not self._end_shown:
                self._show_end()  # Ended while the dialog was still closing.

    def _start(self, difficulty: Difficulty, save: bool = True) -> None:
        self._count_time()
        self._busy = True
        self._refresh()
        self.page.run_task(self._generate, difficulty, save)

    async def _generate(self, difficulty: Difficulty, save: bool) -> None:
        try:
            # This takes a while on a phone, so it runs in a thread. Everything else
            # stays on the event loop: two threads must not redraw at the same time.
            self.game = await asyncio.to_thread(Game.new, difficulty, limit=LIMITS[self._limit])
            self._difficulty = difficulty
            self._end_shown = self._noting = False
            self._is_stored, self._saved_seconds = False, 0.0
            if save:
                self._save()
        finally:
            self._count_time()
            self._busy = False
            self._refresh()


def _name(difficulty: Difficulty) -> str:
    return difficulty.name.capitalize()


def format_time(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def _mistakes(game: Game) -> str:
    limit = "" if game.limit is None else f"/{game.limit}"
    return f"Mistakes: {game.mistakes}{limit}"


def _button(
    key: str, content: ft.Control, on_click: Callable[[], None], expand: bool = False
) -> ft.Container:
    """Build a button for the game screen.

    Not a Flet button, because those take keyboard focus: Enter would press the
    button and play in the grid at the same time.
    """
    return ft.Container(
        content,
        key=key,
        expand=expand,
        alignment=ft.Alignment.CENTER,
        border_radius=8,
        on_click=lambda _: on_click(),
    )


def _paint(
    button: ft.Container, palette: Palette, disabled: bool = False, picked: bool = False
) -> None:
    button.bgcolor = palette.selected if picked else palette.cell
    button.border = ft.Border.all(1, palette.line)
    button.disabled = disabled
    button.opacity = 0.4 if disabled else 1
    texts = button.content.controls if isinstance(button.content, ft.Column) else [button.content]
    for text in texts:
        text.color = palette.ink
        if isinstance(text, ft.Text):
            text.weight = ft.FontWeight.W_600


def _paint_dropdown(dropdown: ft.Dropdown, palette: Palette) -> None:
    dropdown.text_style = ft.TextStyle(size=15, color=palette.ink)
    dropdown.label_style = ft.TextStyle(size=15, color=palette.ink)
    dropdown.border = ft.OutlineInputBorder(
        side=ft.BorderSide(1, palette.strong_line), border_radius=8
    )
    dropdown.bgcolor = palette.cell
    for option in dropdown.options:
        option.style = ft.ButtonStyle(color=palette.ink, text_style=ft.TextStyle(size=15))


def _paint_limit(switch: ft.Switch, palette: Palette) -> None:
    """Make the switch look like the one for notes."""
    state = ft.ControlState
    switch.label_text_style = ft.TextStyle(size=15, color=palette.ink)
    switch.thumb_color = palette.ink
    switch.track_color = {state.SELECTED: palette.selected, state.DEFAULT: palette.cell}
    switch.track_outline_color = palette.strong_line


def _sample(palette: Palette) -> ft.Control:
    """Show the main colors of a theme as three stripes."""
    return ft.Container(
        ft.Row(
            [
                ft.Container(width=10, height=20, bgcolor=color)
                for color in (palette.page, palette.same, palette.pen)
            ],
            spacing=0,
            tight=True,
        ),
        border=ft.Border.all(1, palette.strong_line),
    )


def _dialog_shape(palette: Palette) -> ft.OutlinedBorder:
    # Without the line a black dialog would not stand out from a black page.
    return ft.RoundedRectangleBorder(radius=12, side=ft.BorderSide(1, palette.line))


def _button_style(palette: Palette, picked: bool = False) -> ft.ButtonStyle:
    """Make the buttons in the dialog look like the ones on the game screen."""
    return ft.ButtonStyle(
        color=palette.ink,
        bgcolor=palette.selected if picked else palette.cell,
        side=ft.BorderSide(1, palette.line),
        shape=ft.RoundedRectangleBorder(radius=8),
        text_style=ft.TextStyle(size=15, weight=ft.FontWeight.W_600),
    )
