"""Tests for the screen: real Flet controls on a stand-in page, no window."""

from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import flet as ft
import pytest
from puzzles import PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.ui import app as app_module
from sudoku.ui.app import SudokuApp
from sudoku.ui.style import DARK, LIGHT

ALMOST_SOLVED = SOLUTION[:2] + "0" + SOLUTION[3:]  # (0, 2) needs a 4.


class FakePage:
    """Records what the app does. Threads wait until run_threads()."""

    def __init__(self) -> None:
        self.width, self.height = 412.0, 915.0
        self.platform_brightness = ft.Brightness.LIGHT
        self.window = SimpleNamespace()
        self.controls: list[ft.Control] = []
        self.dialogs: list[ft.AlertDialog] = []
        self.threads: list[Callable[[], None]] = []

    def add(self, *controls: ft.Control) -> None:
        self.controls.extend(controls)

    def update(self) -> None:
        pass

    def run_thread(self, handler: Callable[..., None], *args: Any) -> None:
        self.threads.append(lambda: handler(*args))

    def run_threads(self) -> None:
        while self.threads:
            self.threads.pop(0)()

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

    def __init__(self, page: FakePage) -> None:
        self.page = page
        self.app = SudokuApp(page)  # type: ignore[arg-type]

    def find(self, key: str) -> Any:
        places = [*self.page.controls, *self.page.dialogs[-1:]]
        found = [c for place in places for c in walk(place) if c.key == key]
        assert len(found) == 1, f"{key}: {len(found)} controls"
        return found[0]

    def tap(self, key: str) -> None:
        control = self.find(key)
        if not control.disabled:
            control.on_click(None)

    def press(self, key: str, ctrl: bool = False) -> None:
        event = SimpleNamespace(key=key, ctrl=ctrl, alt=False, meta=False, shift=False)
        self.page.on_keyboard_event(event)  # type: ignore[attr-defined]

    def text(self, row: int, col: int) -> str:
        return self.find(f"cell-{row}-{col}").content.value


@pytest.fixture
def new_games(monkeypatch: pytest.MonkeyPatch) -> list[Difficulty]:
    """Replace the random generator with a known puzzle; record the requests."""
    requested: list[Difficulty] = []

    def new(difficulty: Difficulty) -> Game:
        requested.append(difficulty)
        return Game(Board.from_string(PUZZLE))

    monkeypatch.setattr(app_module.Game, "new", new)
    return requested


@pytest.fixture
def screen(new_games: list[Difficulty]) -> Screen:
    screen = Screen(FakePage())
    screen.page.run_threads()
    return screen


@pytest.fixture
def almost_solved(monkeypatch: pytest.MonkeyPatch) -> Screen:
    game = Game(Board.from_string(ALMOST_SOLVED))
    monkeypatch.setattr(app_module.Game, "new", lambda difficulty: game)
    screen = Screen(FakePage())
    screen.page.run_threads()
    return screen


def test_starts_with_an_easy_game(screen: Screen, new_games: list[Difficulty]) -> None:
    assert new_games == [Difficulty.EASY]
    assert screen.text(0, 0) == "5"
    assert screen.text(0, 2) == ""
    assert screen.find("difficulty").value == "Easy"


def test_tap_a_cell_then_a_digit(screen: Screen) -> None:
    screen.tap("cell-0-2")
    assert screen.find("cell-0-2").bgcolor == LIGHT.selected
    screen.tap("digit-4")
    assert screen.text(0, 2) == "4"


def test_erase_and_undo(screen: Screen) -> None:
    assert screen.find("undo").disabled
    screen.tap("cell-0-2")
    screen.tap("digit-4")
    assert not screen.find("undo").disabled
    screen.tap("erase")
    assert screen.text(0, 2) == ""
    screen.tap("undo")
    assert screen.text(0, 2) == "4"
    screen.tap("undo")
    assert screen.text(0, 2) == ""
    assert screen.find("undo").disabled


class TestKeyboard:
    @pytest.mark.parametrize("key", ["4", "Numpad 4"])
    def test_digits(self, screen: Screen, key: str) -> None:
        screen.tap("cell-0-2")
        screen.press(key)
        assert screen.text(0, 2) == "4"

    @pytest.mark.parametrize("key", ["Backspace", "Delete", "0", "Numpad 0"])
    def test_erase(self, screen: Screen, key: str) -> None:
        screen.tap("cell-0-2")
        screen.press("4")
        screen.press(key)
        assert screen.text(0, 2) == ""

    def test_ctrl_z_undoes_and_plain_z_does_not(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.press("4")
        screen.press("Z")
        assert screen.text(0, 2) == "4"
        screen.press("Z", ctrl=True)
        assert screen.text(0, 2) == ""

    def test_arrows_move_and_stop_at_the_edge(self, screen: Screen) -> None:
        screen.tap("cell-0-1")
        for key, expected in [
            ("Arrow Left", (0, 0)),
            ("Arrow Left", (0, 0)),
            ("Arrow Up", (0, 0)),
            ("Arrow Down", (1, 0)),
            ("Arrow Right", (1, 1)),
        ]:
            screen.press(key)
            assert screen.app.game.selected == expected

    def test_first_arrow_selects_the_first_cell(self, screen: Screen) -> None:
        screen.press("Arrow Down")
        assert screen.app.game.selected == (0, 0)

    def test_other_keys_and_shortcuts_do_nothing(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        for key in ["A", "Enter", "F5", "Numpad Add"]:
            screen.press(key)
        screen.press("4", ctrl=True)
        assert screen.text(0, 2) == ""


class TestNewGame:
    def test_choosing_a_difficulty(self, screen: Screen, new_games: list[Difficulty]) -> None:
        screen.tap("cell-0-2")
        screen.tap("digit-4")
        screen.tap("new-game")
        screen.tap("choose-hard")
        screen.page.run_threads()
        assert new_games[1:] == [Difficulty.HARD]
        assert screen.page.dialogs == []
        assert screen.text(0, 2) == ""
        assert screen.find("difficulty").value == "Hard"

    def test_cancel_keeps_the_game(self, screen: Screen, new_games: list[Difficulty]) -> None:
        screen.tap("cell-0-2")
        screen.tap("digit-4")
        screen.tap("new-game")
        screen.tap("cancel")
        assert screen.page.dialogs == []
        assert new_games == [Difficulty.EASY]
        assert screen.text(0, 2) == "4"

    def test_keys_do_not_reach_the_game_under_a_dialog(self, screen: Screen) -> None:
        screen.tap("cell-0-2")
        screen.tap("new-game")
        screen.press("4")
        assert screen.text(0, 2) == ""
        screen.tap("cancel")
        screen.press("4")
        assert screen.text(0, 2) == "4"

    def test_input_is_ignored_while_generating(
        self, screen: Screen, new_games: list[Difficulty]
    ) -> None:
        screen.tap("new-game")
        choose = screen.find("choose-medium").on_click
        choose(None)
        choose(None)  # A second tap before the dialog is gone.
        assert len(screen.page.threads) == 1
        screen.tap("new-game")
        assert screen.page.dialogs == []
        screen.tap("cell-0-2")
        screen.press("Arrow Down")
        screen.tap("digit-4")
        assert screen.app.game.selected is None
        screen.page.run_threads()
        assert new_games[1:] == [Difficulty.MEDIUM]
        screen.tap("cell-0-2")
        assert screen.app.game.selected == (0, 2)


class TestWin:
    def test_last_digit_offers_a_new_game(self, almost_solved: Screen) -> None:
        almost_solved.tap("cell-0-2")
        almost_solved.tap("digit-5")
        assert almost_solved.page.dialogs == []
        almost_solved.press("4")
        [dialog] = almost_solved.page.dialogs
        assert dialog.title.value == "Solved!"
        assert almost_solved.find("undo").disabled
        almost_solved.tap("choose-easy")
        assert len(almost_solved.page.threads) == 1

    def test_dialog_shows_only_once(self, almost_solved: Screen) -> None:
        almost_solved.tap("cell-0-2")
        almost_solved.tap("digit-4")
        almost_solved.tap("cancel")
        almost_solved.tap("digit-4")
        assert almost_solved.page.dialogs == []


class TestLayout:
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

    def test_follows_the_system_brightness(self, screen: Screen) -> None:
        assert screen.find("cell-8-0").bgcolor == LIGHT.cell
        screen.page.platform_brightness = ft.Brightness.DARK
        screen.page.on_platform_brightness_change(None)  # type: ignore[attr-defined]
        assert screen.find("cell-8-0").bgcolor == DARK.cell
