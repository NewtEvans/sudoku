"""Tests for the screen: real Flet controls on a stand-in page, no window."""

import asyncio
import threading
from collections.abc import Callable, Coroutine, Iterator
from types import SimpleNamespace
from typing import Any

import flet as ft
import pytest
from puzzles import HARD, PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import from_text
from sudoku.core.stats import Results, Stats
from sudoku.ui import app as app_module
from sudoku.ui.app import SudokuApp, format_time
from sudoku.ui.settings import DEFAULT_CONTROLS, DEFAULT_LIMIT, DEFAULT_THEME
from sudoku.ui.style import PAPER, THEMES

ALMOST_SOLVED = SOLUTION[:2] + "0" + SOLUTION[3:]  # (0, 2) needs a 4.


class FakePage:
    """Records what the app does. Background work waits until run_tasks()."""

    def __init__(self) -> None:
        self.width, self.height = 412.0, 915.0
        self.platform_brightness = ft.Brightness.DARK  # Must not matter.
        self.window = SimpleNamespace()
        self.controls: list[ft.Control] = []
        self.dialogs: list[ft.AlertDialog] = []
        self.tasks: list[Callable[[], None]] = []
        self.media = SimpleNamespace(padding=ft.Padding.all(0))
        self.update_threads: set[int] = set()

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def update(self, *controls: ft.Control) -> None:
        self.update_threads.add(threading.get_ident())

    def run_task(self, handler: Callable[..., Coroutine[Any, Any, None]], *args: Any) -> None:
        self.tasks.append(lambda: asyncio.run(handler(*args)))

    def run_tasks(self) -> None:
        while self.tasks:
            self.tasks.pop(0)()

    def show_dialog(self, dialog: ft.AlertDialog) -> None:
        self.dialogs.append(dialog)

    def pop_dialog(self) -> None:
        dialog = self.dialogs.pop()
        if dialog.on_dismiss:
            dialog.on_dismiss(None)


def walk(control: Any) -> Iterator[ft.Control]:
    if isinstance(control, ft.Control):
        yield control
        for name in ("content", "controls", "actions"):
            yield from walk(getattr(control, name, None))
    elif isinstance(control, list):
        for item in control:
            yield from walk(item)


class Screen:
    """Finds controls by key and uses them the way a player would."""

    def __init__(
        self,
        page: FakePage,
        theme: str = DEFAULT_THEME,
        saved: tuple[Game, Difficulty] | None = None,
        controls: str = DEFAULT_CONTROLS,
        limit: str = DEFAULT_LIMIT,
        stats: Stats | None = None,
    ) -> None:
        self.page = page
        self.saved_themes: list[str] = []
        self.saved_controls: list[str] = []
        self.saved_limits: list[str] = []
        self.saved_games: list[str] = []
        self.saved_stats: list[str] = []
        store = SimpleNamespace(set=self._save)
        stats = stats or Stats()
        self.app = SudokuApp(page, store, theme, controls, limit, saved, stats)  # type: ignore[arg-type]

    @classmethod
    def resumed(cls, saved: tuple[Game, Difficulty]) -> "Screen":
        """Start with a saved game and choose to go on with it."""
        screen = cls(FakePage(), saved=saved)
        screen.tap("continue")
        return screen

    async def _save(self, key: str, value: Any) -> bool:
        {
            "sudoku.theme": self.saved_themes,
            "sudoku.controls": self.saved_controls,
            "sudoku.limit": self.saved_limits,
            "sudoku.game": self.saved_games,
            "sudoku.stats": self.saved_stats,
        }[key].append(value)
        return True

    def find(self, key: str) -> Any:
        places = [*self.page.controls, *self.page.dialogs[-1:]]
        found = [c for place in places for c in walk(place) if c.key == key]
        assert len(found) == 1, f"{key}: {len(found)} controls"
        return found[0]

    def tap(self, key: str) -> None:
        control = self.find(key)
        if not control.disabled:
            control.on_click(None)

    def choose(self, theme: str) -> None:
        """Pick a theme while the settings are open, like Flet does it."""
        self.find("theme").value = theme
        self.find("theme").on_select(None)

    def switch_controls(self, controls: str) -> None:
        """Change the way to play in the settings."""
        self.tap("settings")
        self.find("controls").value = controls
        self.find("controls").on_select(None)
        self.tap("close")

    def switch_limit(self, on: bool) -> None:
        """Open the settings and turn the limit of mistakes on or off."""
        self.tap("settings")
        self.find("limit").value = on
        self.find("limit").on_change(None)

    def press(self, key: str, ctrl: bool = False) -> None:
        event = SimpleNamespace(key=key, ctrl=ctrl, alt=False, meta=False, shift=False)
        self.page.on_keyboard_event(event)  # type: ignore[attr-defined]

    def text(self, row: int, col: int) -> str:
        # A cell with notes has a grid instead of a text.
        return self.find(f"cell-{row}-{col}").content.value or ""

    def background(self, button: str) -> str:
        return self.find(button).bgcolor


@pytest.fixture
def new_games(monkeypatch: pytest.MonkeyPatch) -> list[Difficulty]:
    """Replace the random generator with a known puzzle; record the requests."""
    requested: list[Difficulty] = []

    def new(difficulty: Difficulty, limit: int | None = None) -> Game:
        requested.append(difficulty)
        return Game(Board.from_string(PUZZLE), limit)

    monkeypatch.setattr(app_module.Game, "new", new)
    return requested


@pytest.fixture
def screen(new_games: list[Difficulty]) -> Screen:
    screen = Screen(FakePage())
    screen.page.run_tasks()
    return screen


@pytest.fixture
def almost_solved(monkeypatch: pytest.MonkeyPatch) -> Screen:
    game = Game(Board.from_string(ALMOST_SOLVED))
    monkeypatch.setattr(app_module.Game, "new", lambda difficulty, limit=None: game)
    screen = Screen(FakePage())
    screen.page.run_tasks()
    return screen


def test_starts_with_an_easy_game(screen: Screen, new_games: list[Difficulty]) -> None:
    assert new_games == [Difficulty.EASY]
    assert screen.text(0, 0) == "5"
    assert screen.text(0, 2) == ""
    assert screen.find("status").value == "Easy \u00b7 Mistakes: 0"


def test_picked_digit_stays_picked_and_fills_cells(screen: Screen) -> None:
    screen.tap("digit-4")
    assert screen.background("digit-4") == PAPER.selected
    screen.tap("cell-0-2")
    screen.tap("cell-1-7")
    assert screen.text(0, 2) == screen.text(1, 7) == "4"
    assert screen.background("digit-4") == PAPER.selected


def test_tapping_a_digit_in_the_grid_picks_its_button(screen: Screen) -> None:
    screen.tap("digit-4")
    screen.tap("cell-0-0")
    assert screen.background("digit-5") == PAPER.selected
    assert screen.background("digit-4") == PAPER.cell


def test_picking_another_digit_highlights_its_row_column_and_box(screen: Screen) -> None:
    screen.tap("digit-4")
    screen.tap("cell-0-2")
    assert screen.background("cell-0-2") == PAPER.selected
    screen.tap("digit-8")
    assert screen.background("cell-0-2") == PAPER.peer  # There is an 8 in this box.
    assert screen.background("cell-2-2") == PAPER.same
    assert screen.background("digit-8") == PAPER.selected


def test_picking_a_digit_leaves_an_empty_cell(screen: Screen) -> None:
    screen.tap("cell-0-2")
    assert screen.background("cell-0-2") == PAPER.selected
    screen.tap("digit-4")
    assert screen.background("cell-0-2") != PAPER.selected
    assert screen.background("cell-4-0") == PAPER.same


def test_one_click_erases_the_mistake_and_keeps_the_digit(screen: Screen) -> None:
    screen.tap("digit-1")
    screen.tap("cell-0-2")
    assert screen.find("status").value == "Easy \u00b7 Mistakes: 1"
    screen.tap("erase")
    assert screen.text(0, 2) == ""
    assert screen.background("erase") == PAPER.cell
    assert screen.background("digit-1") == PAPER.selected
    assert screen.find("status").value == "Easy \u00b7 Mistakes: 1"


def test_button_shows_how_many_digits_are_left(screen: Screen) -> None:
    left = 9 - PUZZLE.count("4")
    assert screen.find("left-4").value == str(left)
    screen.tap("digit-4")
    screen.tap("cell-0-2")
    assert screen.find("left-4").value == str(left - 1)


def test_finished_digit_leaves_a_gap(screen: Screen) -> None:
    screen.tap("digit-5")
    assert screen.find("digit-5").opacity == 1
    for index, digit in enumerate(SOLUTION):
        if digit == "5":
            screen.tap("cell-{}-{}".format(*divmod(index, 9)))
    button = screen.find("digit-5")
    # Invisible and dead, but still there, so the other buttons do not move.
    assert button.opacity == 0
    assert button.disabled
    assert button.visible


def test_finishing_a_digit_moves_on_to_the_next_one(screen: Screen) -> None:
    screen.tap("digit-5")
    for index, digit in enumerate(SOLUTION):
        if digit == "5" and PUZZLE[index] == "0":
            assert screen.background("digit-5") == PAPER.selected
            last = "cell-{}-{}".format(*divmod(index, 9))
            screen.tap(last)
    assert screen.background("digit-6") == PAPER.selected
    assert screen.background("cell-1-0") == PAPER.same  # A given 6.
    assert screen.background(last) != PAPER.selected


class TestDoubleTap:
    """(0, 2) needs the last 4. Placing it moves on to 5, which is missing at (0, 0)."""

    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
        clock = SimpleNamespace(now=100.0)
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        return clock

    @pytest.fixture
    def screen(self, clock: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> Screen:
        game = Game(Board.from_string("030" + SOLUTION[3:]))
        monkeypatch.setattr(app_module.Game, "new", lambda difficulty, limit=None: game)
        screen = Screen(FakePage())
        screen.page.run_tasks()
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        assert screen.app.game.picked == 5
        return screen

    def test_does_not_go_back_to_the_finished_digit(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        clock.now += 0.2
        screen.tap("cell-0-2")
        assert screen.app.game.picked == 5
        assert screen.app.game.selected is None

    def test_a_burst_of_taps_counts_as_one(self, screen: Screen, clock: SimpleNamespace) -> None:
        for _ in range(4):
            clock.now += 0.3
            screen.tap("cell-0-2")
        assert screen.app.game.picked == 5

    def test_slow_redraw_does_not_use_up_the_time(
        self, screen: Screen, clock: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def slow_update() -> None:
            clock.now += 1

        game = Game(Board.from_string("030" + SOLUTION[3:]))
        screen.app.game = game
        clock.now += 1  # Long after the tap in the fixture.
        screen.press("4")
        monkeypatch.setattr(screen.page, "update", slow_update)
        screen.tap("cell-0-2")
        assert game.picked == 5
        screen.tap("cell-0-2")  # Was waiting for the redraw to end.
        assert game.picked == 5

    def test_later_tap_picks_the_finished_digit(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        clock.now += 1
        screen.tap("cell-0-2")
        assert screen.app.game.picked == 4
        assert screen.app.game.selected == (0, 2)

    def test_quick_tap_on_another_cell_works(self, screen: Screen) -> None:
        screen.tap("cell-0-0")
        assert screen.text(0, 0) == "5"


class TestKeyboard:
    @pytest.mark.parametrize("pick", ["4", "Numpad 4"])
    @pytest.mark.parametrize("place", ["Enter", "Numpad Enter", " "])
    def test_pick_and_place(self, screen: Screen, pick: str, place: str) -> None:
        screen.app.game.select(0, 2)
        screen.press(pick)
        assert screen.text(0, 2) == ""
        screen.press(place)
        assert screen.text(0, 2) == "4"

    @pytest.mark.parametrize("key", ["Backspace", "Delete", "0", "Numpad 0"])
    def test_erase(self, screen: Screen, key: str) -> None:
        screen.tap("digit-1")
        screen.tap("cell-0-2")
        screen.press(key)
        assert screen.text(0, 2) == ""
        assert screen.app.game.picked == 1

    def test_digit_key_keeps_the_cell_to_play_in(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.press("1")
        assert screen.background("cell-0-2") == PAPER.selected
        screen.press("Enter")
        screen.press("4")
        screen.press("Enter")
        assert screen.text(0, 2) == "4"

    def test_arrows_move_and_stop_at_the_edge(self, screen: Screen) -> None:
        screen.tap("digit-4")
        screen.app.game.select(0, 1)
        for key, expected in [
            ("Arrow Left", (0, 0)),
            ("Arrow Left", (0, 0)),
            ("Arrow Up", (0, 0)),
            ("Arrow Down", (1, 0)),
            ("Arrow Right", (1, 1)),
        ]:
            screen.press(key)
            assert screen.app.game.selected == expected
        assert screen.app.game.picked == 4  # Moving over a digit does not pick it.

    def test_arrows_continue_where_the_last_cell_was(self, screen: Screen) -> None:
        screen.tap("cell-4-3")  # A given 8.
        screen.press("1")
        assert screen.app.game.selected is None
        screen.press("Enter")  # No current cell, so nothing to play.
        assert screen.app.game.picked == 1
        screen.press("Arrow Right")
        assert screen.app.game.selected == (4, 4)

    def test_first_arrow_selects_the_first_cell(self, screen: Screen) -> None:
        screen.press("Enter")  # Nothing to tap yet.
        screen.press("Arrow Down")
        assert screen.app.game.selected == (0, 0)

    def test_n_opens_the_new_game_dialog(self, screen: Screen) -> None:
        screen.press("N")
        assert len(screen.page.dialogs) == 1

    def test_no_button_on_the_game_screen_takes_keyboard_focus(self, screen: Screen) -> None:
        # Enter would press a focused button and play in the grid at the same time.
        # A Container without ink is not focusable; Flet buttons always are.
        for key in [
            "new-game",
            "settings",
            "stats",
            "hint",
            "erase",
            *(f"digit-{digit}" for digit in range(1, 10)),
        ]:
            button = screen.find(key)
            assert isinstance(button, ft.Container)
            assert not button.ink

    def test_other_keys_and_shortcuts_do_nothing(self, screen: Screen) -> None:
        for key in ["A", "Z", "F5", "Numpad Add"]:
            screen.press(key)
        screen.press("4", ctrl=True)
        screen.press("Z", ctrl=True)
        assert screen.app.game.picked is None


class TestNewGame:
    def test_choosing_a_difficulty(self, screen: Screen, new_games: list[Difficulty]) -> None:
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.page.run_tasks()
        assert new_games[1:] == [Difficulty.HARD]
        assert screen.page.dialogs == []
        assert screen.text(0, 2) == ""
        assert screen.find("status").value == "Hard \u00b7 Mistakes: 0"

    def test_every_difficulty_is_offered(self, screen: Screen) -> None:
        screen.tap("new-game")
        labels = [screen.find(f"choose-{name}").content for name in ("easy", "medium", "hard")]
        assert labels == ["Easy", "Medium", "Hard"]
        assert screen.find("choose-expert").content == "Expert"

    def test_cancel_keeps_the_game(self, screen: Screen, new_games: list[Difficulty]) -> None:
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        screen.tap("new-game")
        screen.tap("cancel")
        assert screen.page.dialogs == []
        assert new_games == [Difficulty.EASY]
        assert screen.text(0, 2) == "4"

    def test_keys_do_not_reach_the_game_under_a_dialog(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.press("4")
        assert screen.app.game.picked is None
        screen.tap("cancel")
        screen.press("4")
        assert screen.app.game.picked == 4

    def test_input_is_ignored_while_generating(
        self, screen: Screen, new_games: list[Difficulty]
    ) -> None:
        screen.tap("new-game")
        choose = screen.find("choose-medium").on_click
        choose(None)
        choose(None)  # A second tap before the dialog is gone.
        assert len(screen.page.tasks) == 1
        screen.tap("new-game")
        assert screen.page.dialogs == []
        screen.tap("cell-0-2")
        screen.press("Arrow Down")
        screen.tap("digit-4")
        assert screen.app.game.selected is None
        assert screen.app.game.picked is None
        screen.page.run_tasks()
        assert new_games[1:] == [Difficulty.MEDIUM]
        screen.tap("cell-0-2")
        assert screen.app.game.selected == (0, 2)

    def test_only_generating_leaves_the_main_thread(self, monkeypatch: pytest.MonkeyPatch) -> None:
        # Two threads drawing the same controls could leave the grid half updated.
        generated_in: list[int] = []

        def new(difficulty: Difficulty, limit: int | None = None) -> Game:
            generated_in.append(threading.get_ident())
            return Game(Board.from_string(PUZZLE))

        monkeypatch.setattr(app_module.Game, "new", new)
        page = FakePage()
        Screen(page)
        page.run_tasks()
        assert generated_in != [threading.get_ident()]
        assert page.update_threads == {threading.get_ident()}

    def test_dialog_can_scroll_on_a_low_screen(self, screen: Screen) -> None:
        screen.tap("new-game")
        assert screen.page.dialogs[0].scrollable


class TestWin:
    def test_last_digit_offers_a_new_game(self, almost_solved: Screen) -> None:
        almost_solved.tap("digit-4")
        almost_solved.tap("cell-0-2")
        [dialog] = almost_solved.page.dialogs
        assert dialog.title.value == "Solved!"
        assert almost_solved.find("result").value == "Mistakes: 0"
        almost_solved.page.run_tasks()  # Saving.
        almost_solved.tap("choose-easy")
        assert len(almost_solved.page.tasks) == 1

    def test_dialog_shows_only_once(self, almost_solved: Screen) -> None:
        almost_solved.tap("digit-4")
        almost_solved.tap("cell-0-2")
        almost_solved.tap("cancel")
        almost_solved.tap("cell-0-2")
        assert almost_solved.page.dialogs == []

    def test_win_is_shown_after_a_dialog_that_is_still_closing(self, almost_solved: Screen) -> None:
        # Flet reports a dialog dismissed by a tap outside only after its animation.
        almost_solved.tap("digit-4")
        almost_solved.tap("new-game")
        closing = almost_solved.page.dialogs.pop()
        almost_solved.tap("cell-0-2")
        assert almost_solved.app.game.is_won
        closing.on_dismiss(None)
        [dialog] = almost_solved.page.dialogs
        assert dialog.title.value == "Solved!"


class TestLayout:
    def test_no_row_uses_baseline(self, screen: Screen) -> None:
        """Flet before 1.1, like the Flet app on a phone, then draws a blank page."""
        rows = [c for place in screen.page.controls for c in walk(place) if isinstance(c, ft.Row)]
        assert rows
        assert all(r.vertical_alignment != ft.CrossAxisAlignment.BASELINE for r in rows)

    @pytest.mark.parametrize(
        ("width", "height"), [(320, 568), (360, 640), (412, 915), (1280, 800), (740, 360)]
    )
    def test_grid_fits_the_width(self, screen: Screen, width: int, height: int) -> None:
        screen.page.width, screen.page.height = width, height
        screen.page.on_resize(None)  # type: ignore[attr-defined]
        grid = screen.find("grid")
        assert 0 < grid.width <= width - 16
        assert grid.width == grid.height
        cell = screen.find("cell-0-0")
        assert cell.width == cell.height == int(cell.width)

    def test_everything_fits_between_the_system_bars(self, screen: Screen) -> None:
        screen.page.width, screen.page.height = 360, 640
        screen.page.media.padding = ft.Padding.only(top=24, bottom=48)
        screen.page.on_media_change(None)  # type: ignore[attr-defined]
        # Margins, header, switch and gaps around the grid and two rows of buttons.
        fixed = 2 * 12 + 52 + 36 + 3 * 12 + 8
        used = fixed + screen.find("grid").height + 2 * screen.find("digit-1").height
        assert used <= 640 - 24 - 48

    def test_side_insets_make_the_grid_narrower(self, screen: Screen) -> None:
        screen.page.width, screen.page.height = 360, 915
        screen.page.media.padding = ft.Padding.only(left=40)
        screen.page.on_media_change(None)  # type: ignore[attr-defined]
        assert screen.find("grid").width <= 360 - 40 - 2 * 12

    def test_header_and_pad_keep_their_width_on_a_low_screen(self, screen: Screen) -> None:
        screen.page.width, screen.page.height = 740, 360
        screen.page.on_resize(None)  # type: ignore[attr-defined]
        assert screen.find("grid").width < 300
        assert screen.find("content").width == 300


class TestSettings:
    def test_starts_with_paper(self, screen: Screen) -> None:
        assert screen.page.bgcolor == THEMES["paper"].palette.page
        screen.tap("settings")
        assert screen.find("theme").value == "paper"

    def test_dropdown_lists_every_theme(self, screen: Screen) -> None:
        screen.tap("settings")
        options = [(option.key, option.text) for option in screen.find("theme").options]
        assert options == [(key, theme.name) for key, theme in THEMES.items()]

    @pytest.mark.parametrize("key", THEMES)
    def test_change_shows_at_once(self, screen: Screen, key: str) -> None:
        screen.tap("settings")
        screen.choose(key)
        dialog, palette = screen.page.dialogs[0], THEMES[key].palette
        assert screen.page.bgcolor == dialog.bgcolor == palette.page
        assert screen.find("cell-8-0").bgcolor == palette.cell
        assert dialog.title.color == palette.ink
        dark = key == "night"
        assert screen.page.theme_mode == (ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT)

    def test_game_goes_on_after_a_change(self, screen: Screen, new_games: list[Difficulty]) -> None:
        screen.tap("digit-1")
        screen.tap("cell-0-2")
        game = screen.app.game
        screen.tap("settings")
        screen.choose("night")
        screen.press("4")  # Keys do not reach the game under the dialog.
        screen.tap("close")
        assert screen.page.dialogs == []
        assert screen.app.game is game
        assert new_games == [Difficulty.EASY]
        assert (game.picked, game.selected, game.mistakes) == (1, (0, 2), 1)
        screen.press("4")
        assert game.picked == 4

    def test_starts_with_the_saved_theme(self, new_games: list[Difficulty]) -> None:
        screen = Screen(FakePage(), "night")
        assert screen.page.bgcolor == THEMES["night"].palette.page
        screen.page.run_tasks()
        screen.tap("settings")
        assert screen.find("theme").value == "night"

    def test_every_change_is_saved(self, screen: Screen) -> None:
        screen.tap("settings")
        screen.page.run_tasks()
        assert screen.saved_themes == []
        screen.choose("ocean")
        screen.choose("night")
        screen.page.run_tasks()
        assert screen.saved_themes == ["ocean", "night"]

    def test_next_dialogs_use_the_chosen_theme(self, screen: Screen) -> None:
        screen.press("S")
        screen.choose("rose")
        screen.tap("close")
        screen.tap("settings")
        assert screen.find("theme").value == "rose"
        screen.tap("close")
        screen.tap("new-game")
        assert screen.page.dialogs[0].bgcolor == THEMES["rose"].palette.page

    def test_does_not_open_while_generating_or_over_a_dialog(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.press("S")
        assert len(screen.page.dialogs) == 1
        screen.tap("choose-easy")
        screen.tap("settings")
        assert screen.page.dialogs == []


class TestSavedGame:
    def restart(self, screen: Screen) -> Screen:
        """Start the app again with what the last run saved."""
        screen.page.run_tasks()
        again = Screen.resumed(from_text(screen.saved_games[-1]))
        again.page.run_tasks()
        return again

    def test_game_goes_on_after_a_restart(
        self, screen: Screen, new_games: list[Difficulty]
    ) -> None:
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.page.run_tasks()
        screen.tap("digit-1")
        screen.tap("cell-0-2")
        again = self.restart(screen)
        assert new_games == [Difficulty.EASY, Difficulty.HARD]  # None for the restart.
        assert again.find("status").value == "Hard \u00b7 Mistakes: 1"
        assert again.text(0, 2) == "1"
        assert again.background("digit-1") == PAPER.selected
        again.tap("digit-4")
        again.tap("cell-1-7")
        assert again.text(1, 7) == "4"

    def test_chosen_puzzle_is_saved(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.tap("choose-hard")
        assert self.restart(screen).find("status").value == "Hard \u00b7 Mistakes: 0"

    def test_first_puzzle_is_saved_only_after_a_change(self, screen: Screen) -> None:
        # The saved game may be there but could not be read this time.
        assert screen.saved_games == []
        screen.tap("digit-4")
        screen.page.run_tasks()
        assert len(screen.saved_games) == 1

    def test_erased_mistake_stays_erased(self, screen: Screen) -> None:
        screen.tap("digit-1")
        screen.tap("cell-0-2")
        screen.tap("erase")
        again = self.restart(screen)
        assert again.text(0, 2) == ""
        assert again.find("status").value == "Easy \u00b7 Mistakes: 1"

    def test_saves_do_not_overlap_and_the_last_one_wins(self, screen: Screen) -> None:
        running, most, stored = 0, 0, ""

        async def slow_set(key: str, value: str) -> bool:
            nonlocal running, most, stored
            running += 1
            most = max(most, running)
            # The first write is the slowest, so it would finish last.
            await asyncio.sleep(0.001 if stored or running > 1 else 0.02)
            running -= 1
            stored = value
            return True

        async def play() -> None:
            tasks: list[asyncio.Task[None]] = []
            screen.page.run_task = lambda handler, *args: tasks.append(  # type: ignore[method-assign]
                asyncio.create_task(handler(*args))
            )
            for digit in (1, 2, 3):
                screen.tap(f"digit-{digit}")
                await asyncio.sleep(0)
            while tasks:
                await tasks.pop()

        screen.app._store.set = slow_set  # type: ignore[method-assign]
        asyncio.run(play())
        assert most == 1
        assert from_text(stored)[0].picked == 3

    def test_old_game_is_kept_until_the_new_one_is_ready(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.tap("choose-hard")
        assert screen.saved_games == []
        screen.page.run_tasks()
        assert len(screen.saved_games) == 1

    def test_finished_game_is_replaced_by_one_of_the_same_difficulty(
        self, new_games: list[Difficulty]
    ) -> None:
        won = Game(Board.from_string(SOLUTION))
        screen = Screen(FakePage(), saved=(won, Difficulty.HARD))
        screen.page.run_tasks()
        assert new_games == [Difficulty.HARD]
        assert screen.page.dialogs == []
        assert screen.text(0, 2) == ""
        assert screen.find("status").value == "Hard \u00b7 Mistakes: 0"


class TestResumeDialog:
    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
        clock = SimpleNamespace(now=100.0)
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        return clock

    @pytest.fixture
    def screen(self, clock: SimpleNamespace, new_games: list[Difficulty]) -> Screen:
        """The app just started with a saved game of 10:51 and one mistake."""
        game = Game(Board.from_string(PUZZLE))
        game.pick(1)
        game.tap(0, 2)
        game.add_time(651)
        return Screen(FakePage(), saved=(game, Difficulty.MEDIUM))

    def wait(self, screen: Screen, clock: SimpleNamespace, seconds: int) -> None:
        for _ in range(seconds):
            clock.now += 1
            screen.app.tick()

    def test_shows_the_saved_game(self, screen: Screen) -> None:
        assert len(screen.page.dialogs) == 1
        assert screen.find("saved-game").value == "Medium \u00b7 Mistakes: 1"
        assert screen.find("saved-time").value == "Time: 10:51"

    def test_time_stands_still_until_the_player_goes_on(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        self.wait(screen, clock, 30)
        assert screen.find("time").value == "10:51"
        screen.tap("continue")
        assert screen.page.dialogs == []
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "10:53"
        assert screen.text(0, 2) == "1"

    def test_tap_outside_goes_on(self, screen: Screen, clock: SimpleNamespace) -> None:
        screen.page.pop_dialog()
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "10:53"

    def test_new_game_starts_from_zero(
        self, screen: Screen, clock: SimpleNamespace, new_games: list[Difficulty]
    ) -> None:
        screen.tap("choose-hard")
        screen.page.run_tasks()
        assert new_games == [Difficulty.HARD]
        assert screen.page.dialogs == []
        assert screen.find("time").value == "0:00"
        assert screen.text(0, 2) == ""
        assert from_text(screen.saved_games[-1])[1] == Difficulty.HARD

    def test_saved_game_is_left_alone_until_the_player_chooses(
        self, screen: Screen, clock: SimpleNamespace, new_games: list[Difficulty]
    ) -> None:
        self.wait(screen, clock, 30)
        screen.press("N")  # Keys do nothing under a dialog.
        screen.press("4")
        screen.page.run_tasks()
        assert (new_games, screen.saved_games) == ([], [])
        assert len(screen.page.dialogs) == 1

    def test_first_start_asks_nothing(self, new_games: list[Difficulty]) -> None:
        screen = Screen(FakePage())
        screen.page.run_tasks()
        assert screen.page.dialogs == []


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(0, "0:00"), (59.9, "0:59"), (60, "1:00"), (754, "12:34"), (3599, "59:59"), (3723, "1:02:03")],
)
def test_format_time(seconds: float, text: str) -> None:
    assert format_time(seconds) == text


class TestTimer:
    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
        clock = SimpleNamespace(now=100.0)
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        return clock

    @pytest.fixture
    def screen(self, clock: SimpleNamespace, new_games: list[Difficulty]) -> Screen:
        screen = Screen(FakePage())
        clock.now += 50  # Generating does not count.
        screen.page.run_tasks()
        return screen

    def wait(self, screen: Screen, clock: SimpleNamespace, seconds: int) -> None:
        for _ in range(seconds):
            clock.now += 1
            screen.app.tick()

    def lifecycle(self, screen: Screen, state: ft.AppLifecycleState) -> None:
        event = SimpleNamespace(state=state)
        screen.page.on_app_lifecycle_state_change(event)  # type: ignore[attr-defined]

    def test_runs_while_playing(self, screen: Screen, clock: SimpleNamespace) -> None:
        assert screen.find("time").value == "0:00"
        self.wait(screen, clock, 65)
        assert screen.find("time").value == "1:05"

    @pytest.mark.parametrize("button", ["new-game", "settings"])
    def test_stands_still_under_a_dialog(
        self, screen: Screen, clock: SimpleNamespace, button: str
    ) -> None:
        self.wait(screen, clock, 5)
        clock.now += 0.5
        screen.tap(button)
        self.wait(screen, clock, 30)
        assert screen.find("time").value == "0:05"
        screen.tap("cancel" if button == "new-game" else "close")
        clock.now += 0.5
        screen.app.tick()
        assert screen.find("time").value == "0:06"

    def test_goes_on_after_a_tap_outside_the_dialog(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        screen.tap("settings")
        clock.now += 30
        screen.page.pop_dialog()
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "0:02"

    @pytest.mark.parametrize("state", [ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE])
    def test_stands_still_in_the_background(
        self, screen: Screen, clock: SimpleNamespace, state: ft.AppLifecycleState
    ) -> None:
        self.wait(screen, clock, 5)
        self.lifecycle(screen, state)
        self.wait(screen, clock, 30)
        self.lifecycle(screen, ft.AppLifecycleState.SHOW)
        self.lifecycle(screen, ft.AppLifecycleState.RESUME)
        self.wait(screen, clock, 1)
        assert screen.find("time").value == "0:06"

    def test_runs_without_focus(self, screen: Screen, clock: SimpleNamespace) -> None:
        self.lifecycle(screen, ft.AppLifecycleState.INACTIVE)
        self.wait(screen, clock, 5)
        assert screen.find("time").value == "0:05"

    def test_new_game_starts_from_zero(self, screen: Screen, clock: SimpleNamespace) -> None:
        self.wait(screen, clock, 5)
        screen.tap("new-game")
        screen.tap("choose-hard")
        clock.now += 30
        screen.page.run_tasks()
        assert screen.find("time").value == "0:00"
        self.wait(screen, clock, 1)
        assert screen.find("time").value == "0:01"

    def test_win_stops_it_and_shows_it(
        self, clock: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        game = Game(Board.from_string(ALMOST_SOLVED))
        screen = Screen.resumed((game, Difficulty.EASY))
        screen.tap("digit-4")
        self.wait(screen, clock, 61)
        clock.now += 1
        screen.tap("cell-0-2")  # The time since the last tick counts too.
        assert screen.find("result-time").value == "Time: 1:02"
        screen.tap("cancel")
        self.wait(screen, clock, 30)
        assert screen.find("time").value == "1:02"

    def test_goes_on_after_a_restart(self, screen: Screen, clock: SimpleNamespace) -> None:
        screen.tap("digit-4")
        screen.page.run_tasks()
        self.wait(screen, clock, 65)  # No move since, only waiting.
        screen.page.run_tasks()
        again = Screen.resumed(from_text(screen.saved_games[-1]))
        assert 55 <= again.app.game.seconds <= 65
        before = again.app.game.seconds
        self.wait(again, clock, 1)
        assert again.app.game.seconds == before + 1
        assert len(screen.saved_games) <= 8  # Not every second.

    def test_going_to_the_background_saves(self, screen: Screen, clock: SimpleNamespace) -> None:
        screen.tap("digit-4")
        self.wait(screen, clock, 3)
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        screen.page.run_tasks()
        assert from_text(screen.saved_games[-1])[0].seconds == 3

    def test_untouched_first_puzzle_is_still_not_saved(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        self.wait(screen, clock, 60)
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        screen.page.run_tasks()
        assert screen.saved_games == []

    def test_stands_still_while_the_browser_is_disconnected(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        screen.page.on_disconnect(None)  # type: ignore[attr-defined]
        self.wait(screen, clock, 30)
        screen.page.on_connect(None)  # type: ignore[attr-defined]
        self.wait(screen, clock, 1)
        assert screen.find("time").value == "0:01"

    def test_clock_ends_with_the_window(
        self, screen: Screen, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Flet raises an error when a closed page is updated.
        async def close_meanwhile(seconds: float) -> None:
            screen.page.on_close(None)  # type: ignore[attr-defined]

        def tick() -> None:
            raise AssertionError("ticked after the window was closed")

        monkeypatch.setattr(app_module.asyncio, "sleep", close_meanwhile)
        monkeypatch.setattr(screen.app, "tick", tick)
        asyncio.run(screen.app.run_clock())

    def test_clock_sleeps_while_the_time_stands_still(
        self, screen: Screen, clock: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        sleeps: list[float] = []

        async def sleep(seconds: float) -> None:
            sleeps.append(seconds)
            screen.page.on_close(None)  # type: ignore[attr-defined]

        monkeypatch.setattr(app_module.asyncio, "sleep", sleep)
        clock.now += 5.995
        screen.tap("settings")
        asyncio.run(screen.app.run_clock())
        assert sleeps == [1]

    def test_browser_reconnecting_in_the_background_does_not_start_it(
        self, screen: Screen, clock: SimpleNamespace
    ) -> None:
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        screen.page.on_disconnect(None)  # type: ignore[attr-defined]
        screen.page.on_connect(None)  # type: ignore[attr-defined]
        self.wait(screen, clock, 5)
        assert screen.find("time").value == "0:00"

    def test_game_is_saved_after_reconnecting(self, screen: Screen, clock: SimpleNamespace) -> None:
        screen.tap("digit-4")
        screen.page.run_tasks()
        self.wait(screen, clock, 9)
        clock.now += 1
        screen.page.on_disconnect(None)  # type: ignore[attr-defined]
        screen.app.tick()
        assert screen.page.tasks == []  # Flet can not start a task now.
        screen.page.on_connect(None)  # type: ignore[attr-defined]
        screen.page.run_tasks()
        assert from_text(screen.saved_games[-1])[0].seconds == 10
        screen.tap("digit-5")
        screen.page.run_tasks()
        assert from_text(screen.saved_games[-1])[0].picked == 5

    @pytest.mark.parametrize("key", ["4", "Arrow Down", "Backspace"])
    def test_input_starts_it_again(self, screen: Screen, clock: SimpleNamespace, key: str) -> None:
        # A reloaded browser page reports that it was hidden, but not that it is back.
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        self.wait(screen, clock, 30)
        screen.press(key)
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "0:02"

    @pytest.mark.parametrize("use", [lambda s: s.press("P"), lambda s: s.tap("notes")])
    def test_turning_notes_on_starts_it_again(
        self, screen: Screen, clock: SimpleNamespace, use: Callable[[Screen], None]
    ) -> None:
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        use(screen)
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "0:02"

    @pytest.mark.parametrize(
        ("button", "close"),
        [
            ("settings", lambda s: s.tap("close")),
            ("new-game", lambda s: s.tap("cancel")),
            ("settings", lambda s: s.page.pop_dialog()),  # A tap outside.
        ],
    )
    def test_closing_a_dialog_starts_it_again(
        self,
        screen: Screen,
        clock: SimpleNamespace,
        button: str,
        close: Callable[[Screen], None],
    ) -> None:
        screen.tap(button)
        self.lifecycle(screen, ft.AppLifecycleState.HIDE)
        self.wait(screen, clock, 30)
        close(screen)
        self.wait(screen, clock, 2)
        assert screen.find("time").value == "0:02"


class TestNotes:
    def places(self, screen: Screen, row: int, col: int) -> list[ft.Container]:
        """The nine places for notes in a cell, row by row."""
        cell = screen.find(f"cell-{row}-{col}")
        return [c for c in walk(cell.content) if isinstance(c, ft.Container)]

    def shown(self, screen: Screen, row: int, col: int) -> str:
        """The notes a player can see in a cell."""
        return "".join(place.content.value for place in self.places(screen, row, col))

    def is_on(self, screen: Screen) -> bool:
        switch = screen.find("notes-switch")
        on = switch.alignment == ft.Alignment.CENTER_RIGHT
        assert switch.bgcolor == (PAPER.selected if on else PAPER.cell)
        return on

    def test_switch_turns_notes_on_and_off(self, screen: Screen) -> None:
        assert not self.is_on(screen)
        screen.tap("digit-4")
        screen.tap("notes")
        assert self.is_on(screen)
        screen.tap("cell-0-2")
        screen.tap("digit-1")
        screen.tap("cell-0-2")
        assert self.shown(screen, 0, 2) == "14"
        assert screen.text(0, 2) == ""
        screen.tap("cell-0-2")
        assert self.shown(screen, 0, 2) == "4"
        screen.tap("notes")
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        assert screen.text(0, 2) == "4"
        assert self.shown(screen, 0, 2) == ""

    @pytest.mark.parametrize("width", [320, 412])
    def test_every_digit_keeps_its_place(self, screen: Screen, width: int) -> None:
        screen.page.width = width
        screen.tap("notes")
        for digit in (1, 4):
            screen.tap(f"digit-{digit}")
            screen.tap("cell-0-2")
        places = self.places(screen, 0, 2)
        assert [place.content.value for place in places] == ["1", "", "", "4", *[""] * 5]
        # Places of one size line up, however wide the digits in them are.
        third = screen.find("cell-0-2").width / 3
        assert {(p.width, p.height) for p in places} == {(third, third)}
        assert all(place.alignment == ft.Alignment.CENTER for place in places)
        assert screen.find("cell-0-2").content.label == "Notes: 1 4"

    def test_notes_of_the_picked_digit_stand_out(self, screen: Screen) -> None:
        screen.tap("notes")
        for digit in (1, 4):
            screen.tap(f"digit-{digit}")
            screen.tap("cell-0-2")
        marked = [p.content.value for p in self.places(screen, 0, 2) if p.bgcolor]
        assert marked == ["4"]

    def test_impossible_note_turns_the_digit_in_the_way_red(self, screen: Screen) -> None:
        screen.tap("notes")
        screen.tap("digit-7")
        screen.tap("cell-0-2")
        assert self.shown(screen, 0, 2) == ""
        assert screen.background("cell-0-4") == PAPER.wrong
        assert "Mistakes: 0" in screen.find("status").value
        screen.tap("digit-4")
        assert screen.background("cell-0-4") == PAPER.cell

    def test_keyboard(self, screen: Screen) -> None:
        screen.press("Arrow Right")
        screen.press("Arrow Right")
        screen.press("Arrow Down")
        screen.press("P")
        for digit in "27":
            screen.press(digit)
            screen.press("Enter")
        assert self.shown(screen, 1, 1) == "27"
        screen.press("Backspace")
        assert self.shown(screen, 1, 1) == ""

    def test_new_game_starts_with_notes_off(self, screen: Screen) -> None:
        screen.tap("notes")
        screen.tap("new-game")
        screen.tap("choose-easy")
        screen.tap("notes")  # Ignored while generating.
        screen.page.run_tasks()
        assert not self.is_on(screen)

    def test_notes_are_saved(self, screen: Screen) -> None:
        screen.tap("notes")
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        screen.page.run_tasks()
        again = Screen.resumed(from_text(screen.saved_games[-1]))
        assert self.shown(again, 0, 2) == "4"
        assert not self.is_on(again)

    def test_double_click_on_erase_keeps_the_notes_under_a_mistake(
        self, screen: Screen, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clock = SimpleNamespace(now=app_module.monotonic())
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        screen.tap("digit-1")
        screen.tap("notes")
        screen.tap("cell-0-2")
        screen.tap("notes")
        screen.tap("cell-0-2")
        assert screen.text(0, 2) == "1"
        for _ in range(3):
            screen.tap("erase")
            clock.now += 0.3
        assert screen.text(0, 2) == ""
        assert self.shown(screen, 0, 2) == "1"
        clock.now += 0.2
        screen.tap("erase")
        assert self.shown(screen, 0, 2) == ""

    def test_erasing_notes_right_after_a_mistake_elsewhere(self, screen: Screen) -> None:
        screen.tap("notes")
        screen.tap("digit-1")
        screen.tap("cell-0-5")
        screen.tap("notes")
        screen.tap("cell-0-2")
        screen.tap("erase")
        for _ in range(3):
            screen.press("Arrow Right")
        screen.tap("erase")
        assert self.shown(screen, 0, 5) == ""


class TestCellFirst:
    @pytest.fixture
    def screen(self, screen: Screen) -> Screen:
        screen.switch_controls("cell")
        return screen

    def notes(self, screen: Screen) -> str:
        return screen.find("cell-0-2").content.label

    def test_settings_offer_both_ways_and_start_with_digit_first(
        self, new_games: list[Difficulty]
    ) -> None:
        screen = Screen(FakePage())
        screen.page.run_tasks()
        screen.tap("settings")
        controls = screen.find("controls")
        assert controls.value == "digit"
        assert [(o.key, o.text) for o in controls.options] == [
            ("digit", "Digit first"),
            ("cell", "Cell first"),
        ]

    def test_digit_goes_to_the_selected_cell(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.tap("cell-0-2")
        assert screen.text(0, 2) == ""
        assert screen.background("cell-0-2") == PAPER.selected
        assert screen.background("cell-0-3") == PAPER.peer
        screen.tap("digit-1")
        assert screen.text(0, 2) == "1"
        screen.tap("digit-4")
        assert screen.text(0, 2) == "4"
        assert screen.background("cell-0-2") == PAPER.selected
        assert "Mistakes: 1" in screen.find("status").value

    def test_digit_without_a_cell_does_nothing(self, screen: Screen) -> None:
        screen.tap("digit-4")
        screen.press("4")
        screen.page.run_tasks()
        assert screen.app.game.values == PUZZLE
        assert screen.background("digit-4") == PAPER.cell
        assert screen.saved_games == []

    def test_looking_around_is_not_saved_but_playing_is(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.page.run_tasks()
        assert screen.saved_games == []
        screen.tap("digit-4")
        screen.page.run_tasks()
        assert from_text(screen.saved_games[-1])[0].get(0, 2) == 4

    def test_erase(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.tap("digit-1")
        screen.tap("erase")
        assert screen.text(0, 2) == ""
        screen.tap("digit-4")
        assert screen.text(0, 2) == "4"

    def test_keyboard(self, screen: Screen) -> None:
        for _ in range(3):
            screen.press("Arrow Right")
        screen.press("1")
        for key in ("Enter", " "):
            screen.press(key)
        assert screen.text(0, 2) == "1"
        assert screen.background("digit-1") == PAPER.selected
        screen.press("Numpad 4")
        assert screen.text(0, 2) == "4"

    def test_notes(self, screen: Screen) -> None:
        screen.tap("notes")
        screen.tap("cell-0-2")
        screen.tap("digit-1")
        screen.press("4")
        assert self.notes(screen) == "Notes: 1 4"
        screen.tap("digit-1")
        assert self.notes(screen) == "Notes: 4"
        assert "Mistakes: 0" in screen.find("status").value

    def test_input_is_ignored_while_generating(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.tap("choose-easy")
        screen.tap("cell-0-2")
        screen.press("4")
        assert screen.app.game.selected is None

    def test_last_digit_wins_and_stops_the_time(
        self, almost_solved: Screen, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clock = SimpleNamespace(now=app_module.monotonic())
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        almost_solved.switch_controls("cell")
        almost_solved.tap("cell-0-2")
        before = almost_solved.app.game.seconds
        clock.now += 5
        almost_solved.tap("digit-4")
        assert almost_solved.page.dialogs[0].title.value == "Solved!"
        assert almost_solved.app.game.seconds == pytest.approx(before + 5)
        almost_solved.tap("cancel")
        clock.now += 5
        almost_solved.tap("cell-0-0")
        almost_solved.press("4")
        assert almost_solved.page.dialogs == []
        assert almost_solved.app.game.seconds == pytest.approx(before + 5)

    def test_changes_during_a_game_keep_everything(
        self, screen: Screen, new_games: list[Difficulty]
    ) -> None:
        screen.tap("cell-0-2")
        screen.tap("digit-1")
        game = screen.app.game
        screen.switch_controls("digit")
        assert screen.app.game is game
        assert (screen.text(0, 2), game.mistakes, game.selected) == ("1", 1, (0, 2))
        screen.tap("digit-4")
        assert screen.text(0, 2) == "1"  # Digit first: it is only picked.
        screen.tap("cell-1-7")
        assert screen.text(1, 7) == "4"
        assert new_games == [Difficulty.EASY]

    def test_every_change_is_saved_apart_from_the_theme(self, screen: Screen) -> None:
        screen.switch_controls("digit")
        screen.page.run_tasks()
        assert screen.saved_controls == ["cell", "digit"]
        assert screen.saved_themes == []

    def test_starts_with_the_saved_settings(self, new_games: list[Difficulty]) -> None:
        screen = Screen(FakePage(), "night", controls="cell")
        screen.page.run_tasks()
        screen.tap("settings")
        assert (screen.find("theme").value, screen.find("controls").value) == ("night", "cell")
        screen.tap("close")
        screen.tap("cell-0-2")
        screen.tap("digit-4")
        assert screen.text(0, 2) == "4"


class TestLimit:
    @pytest.fixture
    def clock(self, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
        clock = SimpleNamespace(now=100.0)
        monkeypatch.setattr(app_module, "monotonic", lambda: clock.now)
        return clock

    @pytest.fixture(params=["digit", "cell"])
    def limited(
        self, request: pytest.FixtureRequest, clock: SimpleNamespace, new_games: list[Difficulty]
    ) -> Screen:
        """A game with the limit, in each way to play."""
        screen = Screen(FakePage(), controls=request.param, limit="on")
        screen.page.run_tasks()
        return screen

    def play(self, screen: Screen, *digits: int) -> None:
        """Put digits in (0, 2), where only a 4 is right."""
        screen.tap("cell-0-2")
        for digit in digits:
            screen.press(str(digit))
            screen.press("Enter")  # Does nothing when playing cell first.

    def test_switch_is_off_at_first_and_every_change_is_saved(self, screen: Screen) -> None:
        screen.tap("settings")
        assert screen.find("limit").value is False
        screen.tap("close")
        screen.switch_limit(True)
        screen.page.run_tasks()
        assert screen.saved_limits == ["on"]
        screen.switch_limit(False)
        screen.page.run_tasks()
        assert screen.saved_limits == ["on", "off"]
        assert screen.saved_themes == screen.saved_controls == screen.saved_games == []

    def test_mistakes_are_shown_out_of_the_limit(self, limited: Screen) -> None:
        assert limited.find("status").value == "Easy \u00b7 Mistakes: 0/3"
        self.play(limited, 1)
        assert limited.find("status").value == "Easy \u00b7 Mistakes: 1/3"

    def test_third_mistake_ends_the_game(
        self, limited: Screen, clock: SimpleNamespace, new_games: list[Difficulty]
    ) -> None:
        self.play(limited, 1, 2)
        assert limited.page.dialogs == []
        clock.now += 5
        self.play(limited, 9)
        assert limited.page.dialogs[0].title.value == "Game over"
        assert limited.find("result").value == "Mistakes: 3/3"
        assert limited.find("result-time").value == "Time: 0:05"
        limited.tap("choose-hard")
        limited.page.run_tasks()
        assert new_games == [Difficulty.EASY, Difficulty.HARD]
        assert limited.page.dialogs == []
        assert limited.find("status").value == "Hard \u00b7 Mistakes: 0/3"
        self.play(limited, 1, 2, 9)  # The next one can be lost as well.
        assert limited.page.dialogs[0].title.value == "Game over"

    def test_lost_game_can_only_be_looked_at(self, limited: Screen, clock: SimpleNamespace) -> None:
        self.play(limited, 1, 2, 9)
        assert limited.find("cancel").content == "Close"
        limited.tap("cancel")
        values, seconds = limited.app.game.values, limited.app.game.seconds
        clock.now += 30
        limited.tap("erase")
        limited.press("Backspace")
        self.play(limited, 4)
        limited.tap("notes")
        limited.tap("cell-0-3")
        assert limited.background("cell-0-3") == PAPER.selected
        limited.tap("digit-2")
        limited.press("Enter")
        limited.app.tick()
        game = limited.app.game
        assert (game.values, game.noted, game.seconds) == (values, {}, seconds)
        assert limited.page.dialogs == []

    def test_lost_game_is_not_brought_back(
        self, limited: Screen, new_games: list[Difficulty]
    ) -> None:
        self.play(limited, 1, 2, 9)
        limited.page.run_tasks()
        again = Screen(FakePage(), saved=from_text(limited.saved_games[-1]))
        again.page.run_tasks()
        assert new_games == [Difficulty.EASY, Difficulty.EASY]
        assert again.page.dialogs == []
        assert again.text(0, 2) == ""

    def test_end_is_shown_after_a_dialog_that_is_still_closing(self, limited: Screen) -> None:
        self.play(limited, 1, 2)
        limited.tap("new-game")
        closing = limited.page.dialogs.pop()  # Flet has not reported it as closed yet.
        limited.tap("digit-9")
        limited.tap("cell-0-2")
        limited.tap("cell-0-2")  # Digit first: the first tap only selected the mistake.
        assert limited.app.game.is_lost
        assert limited.page.dialogs == []
        closing.on_dismiss(None)
        assert limited.page.dialogs[0].title.value == "Game over"

    @pytest.mark.parametrize(("on", "shown", "limit"), [(True, "0/3", 3), (False, "0", None)])
    def test_change_restarts_an_untouched_game_at_once(
        self, new_games: list[Difficulty], on: bool, shown: str, limit: int | None
    ) -> None:
        screen = Screen(FakePage(), limit="off" if on else "on")
        screen.page.run_tasks()
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.page.run_tasks()
        screen.tap("digit-4")  # Only picked.
        screen.switch_limit(on)
        assert screen.page.dialogs == []
        screen.page.run_tasks()
        assert new_games == [Difficulty.EASY, Difficulty.HARD, Difficulty.HARD]
        assert screen.find("status").value == f"Hard \u00b7 Mistakes: {shown}"
        assert from_text(screen.saved_games[-1])[0].limit == limit

    @pytest.mark.parametrize(
        ("on", "shown", "saved"), [(True, "0/3", "on"), (False, "0", "off")], ids=["on", "off"]
    )
    def test_change_asks_before_it_replaces_a_game(
        self, new_games: list[Difficulty], on: bool, shown: str, saved: str
    ) -> None:
        screen = Screen(FakePage(), limit="off" if on else "on")
        screen.page.run_tasks()
        self.play(screen, 4)
        screen.switch_limit(on)
        assert len(screen.page.dialogs) == 1
        assert screen.page.dialogs[0].title.value == "Start a new game?"
        assert screen.find("limit-question").value.startswith(f"Turning {saved} the mistake")
        screen.page.run_tasks()
        assert (new_games, screen.saved_limits) == ([Difficulty.EASY], [])
        screen.tap("confirm-limit")
        screen.page.run_tasks()
        assert screen.page.dialogs == []
        assert new_games == [Difficulty.EASY, Difficulty.EASY]
        assert screen.saved_limits == [saved]
        assert screen.text(0, 2) == ""
        assert screen.find("status").value == f"Easy \u00b7 Mistakes: {shown}"

    @pytest.mark.parametrize(
        "leave",
        [lambda screen: screen.tap("cancel"), lambda screen: screen.page.pop_dialog()],
        ids=["cancel", "tap outside"],
    )
    @pytest.mark.parametrize("on", [True, False])
    def test_refusing_keeps_the_game_and_the_setting(
        self, new_games: list[Difficulty], on: bool, leave: Callable[[Screen], None]
    ) -> None:
        screen = Screen(FakePage(), limit="off" if on else "on")
        screen.page.run_tasks()
        self.play(screen, 1, 2)
        game, status = screen.app.game, screen.find("status").value
        screen.switch_limit(on)
        leave(screen)
        screen.page.run_tasks()
        assert screen.page.dialogs == []
        assert screen.app.game is game
        assert screen.find("status").value == status
        assert (new_games, screen.saved_limits) == ([Difficulty.EASY], [])
        screen.tap("settings")
        assert screen.find("limit").value is not on

    def test_change_to_what_the_saved_game_has_keeps_it(
        self, limited: Screen, new_games: list[Difficulty]
    ) -> None:
        self.play(limited, 1)
        limited.page.run_tasks()
        again = Screen.resumed(from_text(limited.saved_games[-1]))  # The setting is off.
        again.switch_limit(True)
        again.page.run_tasks()
        assert again.saved_limits == ["on"]
        assert new_games == [Difficulty.EASY]
        assert again.find("status").value == "Easy \u00b7 Mistakes: 1/3"

    def test_saved_game_keeps_its_own_limit(self, limited: Screen) -> None:
        self.play(limited, 1)
        limited.page.run_tasks()
        again = Screen(FakePage(), saved=from_text(limited.saved_games[-1]), limit="off")
        assert again.find("saved-game").value == "Easy \u00b7 Mistakes: 1/3"


class TestHints:
    @pytest.mark.parametrize("controls", ["digit", "cell"])
    def test_two_presses_and_the_player_places_the_digit(
        self, new_games: list[Difficulty], controls: str
    ) -> None:
        screen = Screen(FakePage(), controls=controls)
        screen.page.run_tasks()
        before = screen.app.game.values
        screen.tap("hint")
        assert screen.find("hint-text").value.startswith("Look at this ")
        assert not screen.find("stats").visible
        screen.press("H")
        assert " fits only here" in screen.find("hint-text").value
        hint = screen.app.game.hint
        assert hint is not None
        cell = "cell-{}-{}".format(*hint.cell)
        assert screen.background(cell) == PAPER.selected
        assert screen.app.game.values == before
        for key in [f"digit-{hint.digit}", cell][:: 1 if controls == "digit" else -1]:
            screen.tap(key)
        assert screen.text(*hint.cell) == str(hint.digit)
        assert screen.find("hint-text").value == ""
        assert screen.find("stats").visible
        screen.page.run_tasks()
        assert from_text(screen.saved_games[-1])[0].hints == 1

    def test_win_shows_them_and_is_counted_apart(self, almost_solved: Screen) -> None:
        almost_solved.tap("hint")
        almost_solved.tap("digit-4")
        almost_solved.tap("cell-0-2")
        almost_solved.page.run_tasks()
        assert almost_solved.find("result-hints").value == "Hints: 1"
        results = Stats.from_text(almost_solved.saved_stats[-1]).of(Difficulty.EASY)
        assert results == Results(hinted=1)
        almost_solved.tap("cancel")
        almost_solved.tap("hint")  # The game is over.
        assert almost_solved.find("hint-text").value == ""

    def test_says_when_there_is_no_simple_step(self, screen: Screen) -> None:
        screen.app.game = Game(Board.from_string(HARD[0]))
        screen.tap("hint")
        assert screen.find("hint-text").value == "No simple step found"
        assert screen.app.game.hints == 0
        row, col = divmod(HARD[0].index("0"), 9)
        screen.tap(f"digit-{HARD[1][row * 9 + col]}")
        screen.tap(f"cell-{row}-{col}")
        assert screen.find("hint-text").value == ""

    def test_nothing_while_generating(self, screen: Screen) -> None:
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.press("H")
        assert screen.app.game.hints == 0


class TestStats:
    def win(self, screen: Screen) -> None:
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        screen.page.run_tasks()

    def easy(self, screen: Screen) -> Results:
        return Stats.from_text(screen.saved_stats[-1]).of(Difficulty.EASY)

    def test_win_is_counted_and_shown(self, almost_solved: Screen) -> None:
        almost_solved.tap("stats")
        assert almost_solved.find("stats-easy").value.startswith("Won: 0 \u00b7 Lost: 0")
        almost_solved.tap("close")
        almost_solved.app.game.add_time(62)
        self.win(almost_solved)
        assert almost_solved.find("new-best").value == "New best time!"
        almost_solved.tap("cancel")
        almost_solved.tap("stats")
        text = "Won: 1 \u00b7 Lost: 0\nBest: 1:02 \u00b7 Average: 1:02\nWon with hints: 0"
        assert almost_solved.find("stats-easy").value == text
        assert almost_solved.find("stats-hard").value.startswith("Won: 0 \u00b7 Lost: 0")
        assert self.easy(almost_solved).won == 1

    def test_slower_win_is_not_a_new_best(self, almost_solved: Screen) -> None:
        quick = Game.restore(Board.from_string(PUZZLE), SOLUTION, set(), None, 5, {})
        assert almost_solved.app._stats is not None
        almost_solved.app._stats.record(quick, Difficulty.EASY)
        almost_solved.app.game.add_time(62)
        self.win(almost_solved)
        assert self.easy(almost_solved) == Results(won=2, seconds=67, best=5)
        with pytest.raises(AssertionError, match="0 controls"):
            almost_solved.find("new-best")

    def test_loss_is_counted(self, new_games: list[Difficulty]) -> None:
        screen = Screen(FakePage(), controls="cell", limit="on")
        screen.page.run_tasks()
        screen.tap("cell-0-2")
        for digit in "129":
            screen.press(digit)
        screen.page.run_tasks()
        assert self.easy(screen) == Results(lost=1)

    def test_replaced_game_does_not_count(self, screen: Screen) -> None:
        screen.tap("digit-4")
        screen.tap("cell-0-2")
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.page.run_tasks()
        assert screen.saved_stats == []

    def test_finished_game_counts_once_after_a_restart(self, almost_solved: Screen) -> None:
        self.win(almost_solved)
        saved = from_text(almost_solved.saved_games[-1])
        counted = Stats.from_text(almost_solved.saved_stats[-1])
        # Also when the app ended before the statistics were stored.
        for stats in (counted, Stats()):
            again = Screen(FakePage(), saved=saved, stats=stats)
            again.page.run_tasks()
            assert self.easy(again).won == 1

    def test_reset_asks_first(self, almost_solved: Screen) -> None:
        self.win(almost_solved)
        almost_solved.tap("cancel")
        almost_solved.tap("stats")
        almost_solved.tap("reset-stats")
        almost_solved.tap("cancel")
        almost_solved.page.run_tasks()
        assert self.easy(almost_solved).won == 1
        almost_solved.tap("stats")
        almost_solved.tap("reset-stats")
        almost_solved.tap("confirm-reset")
        almost_solved.page.run_tasks()
        assert almost_solved.page.dialogs == []
        assert self.easy(almost_solved) == Results()

    def test_unreadable_ones_are_left_alone(self, almost_solved: Screen) -> None:
        almost_solved.app._stats = None
        self.win(almost_solved)
        almost_solved.tap("cancel")
        almost_solved.tap("stats")
        assert "could not be loaded" in almost_solved.find("stats-problem").value
        assert almost_solved.saved_stats == []

    @pytest.mark.parametrize("theme", THEMES)
    def test_dialog_has_the_colors_of_the_theme(
        self, new_games: list[Difficulty], theme: str
    ) -> None:
        screen = Screen(FakePage(), theme)
        screen.page.run_tasks()
        screen.tap("stats")
        palette = THEMES[theme].palette
        assert screen.page.dialogs[0].bgcolor == palette.page
        assert screen.find("stats-easy").color == palette.ink


class TestRestart:
    """The whole way through main(), with a store that outlives the app."""

    @pytest.fixture
    def stored(
        self, monkeypatch: pytest.MonkeyPatch, new_games: list[Difficulty]
    ) -> dict[str, Any]:
        stored: dict[str, Any] = {}

        async def get(key: str) -> Any:
            return stored.get(key)

        async def put(key: str, value: Any) -> bool:
            stored[key] = value
            return True

        store = SimpleNamespace(get=get, set=put)
        monkeypatch.setattr(app_module.ft, "SharedPreferences", lambda: store)
        return stored

    def start(self) -> Screen:
        screen = Screen.__new__(Screen)
        screen.page = FakePage()
        asyncio.run(app_module.main(screen.page))  # type: ignore[arg-type]
        screen.page.tasks.pop()  # The clock, which never ends.
        screen.page.run_tasks()
        return screen

    def settings(self, screen: Screen) -> tuple[str, str, bool]:
        screen.tap("settings")
        found = tuple(screen.find(key).value for key in ("theme", "controls", "limit"))
        screen.tap("close")
        return found  # type: ignore[return-value]

    def change_all(self) -> None:
        screen = self.start()
        assert self.settings(screen) == ("paper", "digit", False)
        screen.tap("settings")
        screen.choose("night")
        screen.tap("close")
        screen.switch_controls("cell")
        screen.switch_limit(True)
        screen.page.run_tasks()

    def test_all_settings_are_kept(self, stored: dict[str, Any]) -> None:
        self.change_all()
        again = self.start()
        assert self.settings(again) == ("night", "cell", True)
        assert again.find("status").value.endswith("0/3")

    def test_statistics_are_kept(self, stored: dict[str, Any]) -> None:
        stats = Stats()
        won = Game.restore(Board.from_string(PUZZLE), SOLUTION, set(), None, 5, {})
        stats.record(won, Difficulty.EASY)
        stored["sudoku.stats"] = stats.to_text()
        screen = self.start()
        screen.tap("stats")
        assert screen.find("stats-easy").value.startswith("Won: 1")

    @pytest.mark.parametrize(
        ("damaged", "expected"),
        [
            ("sudoku.stats", ("night", "cell", True)),
            ("sudoku.theme", ("paper", "cell", True)),
            ("sudoku.controls", ("night", "digit", True)),
            ("sudoku.limit", ("night", "cell", False)),
        ],
    )
    def test_damaged_one_does_not_reset_the_others(
        self, stored: dict[str, Any], damaged: str, expected: tuple[str, str, bool]
    ) -> None:
        self.change_all()
        stored["sudoku.stats"] = Stats().to_text()
        assert damaged in stored
        stored[damaged] = 5
        assert self.settings(self.start()) == expected
