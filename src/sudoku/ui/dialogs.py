"""Builds the dialogs. They keep no state of the game: SudokuApp opens and closes them,
and every answer of the player goes to a function that it passes in."""

from collections.abc import Callable, Sequence

import flet as ft

from sudoku.core.game import MISTAKE_LIMIT, Game
from sudoku.core.generator import Difficulty
from sudoku.core.stats import Results, Stats
from sudoku.ui.settings import CONTROLS, LIMIT_OFF, LIMIT_ON
from sudoku.ui.style import THEMES, Palette
from sudoku.ui.texts import difficulty_name, format_time, mistakes, summary

_WIDTH = 240
_GAP = 8  # Between the controls.
_CHOICE = 52  # The height of the main buttons.
_CLOSE = 44  # The height of the button that only closes the dialog.


def new_game_dialog(
    title: str,
    game: Game,
    palette: Palette,
    on_choose: Callable[[Difficulty], None],
    on_cancel: Callable[[], None],
    new_best: bool = False,
) -> ft.AlertDialog:
    """Ask for a difficulty. After a game that is over, show its result as well."""
    results = [
        _text(f"Time: {format_time(game.seconds)}", palette, "result-time"),
        _text(mistakes(game), palette, "result"),
        _text(f"Hints: {game.hints}", palette, "result-hints"),
    ]
    if new_best:
        best = _text("New best time!", palette, "new-best")
        best.weight = ft.FontWeight.BOLD
        results.insert(0, best)
    return _dialog(
        title,
        palette,
        [
            *(results if game.is_over else []),
            _text("Choose the next puzzle:", palette),
            *_choices(palette, on_choose),
            _cancel("Close" if game.is_over else "Cancel", palette, on_cancel),
        ],
    )


def resume_dialog(
    game: Game,
    difficulty: Difficulty,
    palette: Palette,
    on_continue: Callable[[], None],
    on_choose: Callable[[Difficulty], None],
) -> ft.AlertDialog:
    """Show what was saved, so that the time does not start at a surprising value."""
    return _dialog(
        "Continue game?",
        palette,
        [
            _text(summary(game, difficulty), palette, "saved-game"),
            _text(f"Time: {format_time(game.seconds)}", palette, "saved-time"),
            _button("Continue", "continue", palette, on_continue, picked=True),
            _text("Or start a new puzzle:", palette),
            *_choices(palette, on_choose),
        ],
    )


def limit_dialog(
    limit: str,
    palette: Palette,
    on_confirm: Callable[[], None],
    on_cancel: Callable[[], None],
) -> ft.AlertDialog:
    """Ask before a new limit, a key of LIMITS, replaces the current game."""
    turning = "on" if limit == LIMIT_ON else "off"
    question = f"Turning {turning} the mistake limit starts a new game. Continue?"
    return _dialog(
        "Start a new game?",
        palette,
        [
            _text(question, palette, "limit-question"),
            _button("Continue", "confirm-limit", palette, on_confirm, picked=True),
            _cancel("Cancel", palette, on_cancel),
        ],
    )


def stats_dialog(
    stats: Stats | None,
    palette: Palette,
    on_reset: Callable[[], None],
    on_close: Callable[[], None],
) -> ft.AlertDialog:
    """Show the results of every difficulty. None means that they could not be loaded."""
    close = _cancel("Close", palette, on_close, key="close")
    if stats is None:
        problem = "The statistics could not be loaded. Restart the app to try again."
        return _dialog("Statistics", palette, [_text(problem, palette, "stats-problem"), close])
    found = [(difficulty, stats.of(difficulty)) for difficulty in Difficulty]
    reset = _button("Reset", "reset-stats", palette, on_reset)
    is_empty = all(results == Results() for _, results in found)
    return _dialog(
        "Statistics",
        palette,
        [*(_results(*each, palette) for each in found), *([] if is_empty else [reset]), close],
    )


def reset_dialog(
    palette: Palette, on_confirm: Callable[[], None], on_cancel: Callable[[], None]
) -> ft.AlertDialog:
    return _dialog(
        "Reset statistics?",
        palette,
        [
            _text("This deletes the results of all difficulties.", palette),
            _button("Reset", "confirm-reset", palette, on_confirm, picked=True),
            _cancel("Cancel", palette, on_cancel),
        ],
    )


def _results(difficulty: Difficulty, results: Results, palette: Palette) -> ft.Control:
    """Show one difficulty in short lines, which fit a narrow screen and a large font."""
    key = f"stats-{difficulty.name.lower()}"
    name = _text(difficulty_name(difficulty), palette)
    name.weight = ft.FontWeight.BOLD
    lines = [f"Won: {results.won} \u00b7 Lost: {results.lost}"]
    if results.best is not None and results.average is not None:
        best, average = format_time(results.best), format_time(results.average)
        lines.append(f"Best: {best} \u00b7 Average: {average}")
    lines.append(f"Won with hints: {results.hinted}")
    return ft.Column([name, _text("\n".join(lines), palette, key)], spacing=0)


class SettingsDialog:
    """The only dialog that changes while it is open: paint() gives it a new theme."""

    def __init__(
        self,
        theme: str,
        controls: str,
        limit: str,
        on_theme: Callable[[str], None],
        on_controls: Callable[[str], None],
        on_limit: Callable[[str], None],
        on_close: Callable[[], None],
    ) -> None:
        """Show these settings, which are keys of THEMES, CONTROLS and LIMITS."""
        palette = THEMES[theme].palette
        self._theme = _dropdown("theme", "Theme", theme, {k: t.name for k, t in THEMES.items()})
        self._controls = _dropdown("controls", "Controls", controls, CONTROLS)
        self._limit = ft.Switch(
            key="limit", label=f"Limit of {MISTAKE_LIMIT} mistakes", value=limit == LIMIT_ON
        )
        self._limit_hint = ft.Text("Changing it starts a new game", size=13)
        self._close = _cancel("Close", palette, on_close, key="close")
        self._title = _title("Settings", palette)
        self.dialog = _dialog(
            self._title,
            palette,
            [
                ft.Container(self._theme, padding=ft.Padding.only(top=6)),
                ft.Container(self._controls, padding=ft.Padding.only(top=6)),
                self._limit,
                self._limit_hint,
                self._close,
            ],
        )
        self._theme.on_select = lambda _: on_theme(self._theme.value or theme)
        self._controls.on_select = lambda _: on_controls(self._controls.value or controls)
        self._limit.on_change = lambda _: on_limit(LIMIT_ON if self._limit.value else LIMIT_OFF)
        self.paint(palette)

    def paint(self, palette: Palette) -> None:
        self.dialog.bgcolor = palette.page
        self.dialog.shape = _shape(palette)
        self._title.color = palette.ink
        _paint_dropdown(self._theme, palette)
        _paint_dropdown(self._controls, palette)
        _paint_limit(self._limit, palette)
        self._limit_hint.color = palette.ink
        for option, theme in zip(self._theme.options, THEMES.values(), strict=True):
            option.leading_icon = _sample(theme.palette)
        self._close.style = ft.ButtonStyle(color=palette.ink)


def _dialog(
    title: str | ft.Text, palette: Palette, controls: Sequence[ft.Control]
) -> ft.AlertDialog:
    return ft.AlertDialog(
        title=_title(title, palette) if isinstance(title, str) else title,
        content=ft.Column(
            list(controls),
            width=_WIDTH,
            tight=True,
            spacing=_GAP,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
        content_padding=ft.Padding.only(left=24, top=12, right=24, bottom=12),
        actions_padding=0,
        scrollable=True,
        bgcolor=palette.page,
        shape=_shape(palette),
    )


def _title(text: str, palette: Palette) -> ft.Text:
    return ft.Text(text, size=22, weight=ft.FontWeight.BOLD, color=palette.ink)


def _text(text: str, palette: Palette, key: str | None = None) -> ft.Text:
    return ft.Text(text, key=key, size=15, color=palette.ink)


def _choices(palette: Palette, on_choose: Callable[[Difficulty], None]) -> list[ft.Control]:
    """Build a button for each difficulty that starts a new game."""

    def build(difficulty: Difficulty) -> ft.Control:
        key = f"choose-{difficulty.name.lower()}"
        return _button(difficulty_name(difficulty), key, palette, lambda: on_choose(difficulty))

    return [build(difficulty) for difficulty in Difficulty]


def _button(
    text: str, key: str, palette: Palette, on_click: Callable[[], None], picked: bool = False
) -> ft.OutlinedButton:
    """Build a button that looks like the ones on the game screen."""
    return ft.OutlinedButton(
        text,
        key=key,
        height=_CHOICE,
        style=ft.ButtonStyle(
            color=palette.ink,
            bgcolor=palette.selected if picked else palette.cell,
            side=ft.BorderSide(1, palette.line),
            shape=ft.RoundedRectangleBorder(radius=8),
            text_style=ft.TextStyle(size=15, weight=ft.FontWeight.W_600),
        ),
        on_click=lambda _: on_click(),
    )


def _cancel(
    text: str, palette: Palette, on_click: Callable[[], None], key: str = "cancel"
) -> ft.TextButton:
    return ft.TextButton(
        text,
        key=key,
        height=_CLOSE,
        style=ft.ButtonStyle(color=palette.ink),
        on_click=lambda _: on_click(),
    )


def _dropdown(key: str, label: str, value: str, names: dict[str, str]) -> ft.Dropdown:
    return ft.Dropdown(
        key=key,
        label=label,
        value=value,
        width=_WIDTH,
        menu_width=_WIDTH,
        options=[ft.DropdownOption(key=each, text=name) for each, name in names.items()],
    )


def _shape(palette: Palette) -> ft.OutlinedBorder:
    # Without the line a black dialog would not stand out from a black page.
    return ft.RoundedRectangleBorder(radius=12, side=ft.BorderSide(1, palette.line))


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
