"""Tests for remembering the theme and the game between runs."""

import asyncio
from typing import Any

import pytest
from puzzles import PUZZLE

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import to_text
from sudoku.ui import settings
from sudoku.ui.settings import DEFAULT_THEME, load_game, load_theme, save_game, save_theme
from sudoku.ui.style import THEMES


class FakeStore:
    def __init__(self, saved: Any = None) -> None:
        self.saved = saved
        self.keys: set[str] = set()

    async def get(self, key: str) -> Any:
        self.keys.add(key)
        return self.saved

    async def set(self, key: str, value: Any) -> bool:
        self.keys.add(key)
        self.saved = value
        return True


class BrokenStore:
    async def get(self, key: str) -> Any:
        raise RuntimeError("no store")

    async def set(self, key: str, value: Any) -> bool:
        raise RuntimeError("no store")


@pytest.mark.parametrize("theme", THEMES)
def test_saved_theme_is_loaded_again(theme: str) -> None:
    store = FakeStore()
    asyncio.run(save_theme(store, theme))
    assert asyncio.run(load_theme(store)) == theme
    assert len(store.keys) == 1


@pytest.mark.parametrize("saved", [None, "", "gone", "contrast", 5, ["ocean", "dark"], ["ocean"]])
def test_first_start_or_unknown_settings_give_paper(saved: Any) -> None:
    assert asyncio.run(load_theme(FakeStore(saved))) == "paper"


def test_game_works_without_a_store() -> None:
    assert asyncio.run(load_theme(BrokenStore())) == DEFAULT_THEME
    asyncio.run(save_theme(BrokenStore(), "ocean"))


def test_game_starts_when_the_store_never_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    class SilentStore(FakeStore):
        async def get(self, key: str) -> Any:
            await asyncio.Event().wait()

    async def load() -> tuple[str, Any]:
        async with asyncio.timeout(1):  # Fail instead of hanging.
            return await load_theme(SilentStore()), await load_game(SilentStore())

    monkeypatch.setattr(settings, "_LOAD_TIMEOUT", 0.01, raising=False)
    assert asyncio.run(load()) == (DEFAULT_THEME, None)


def test_saved_game_is_loaded_again() -> None:
    store = FakeStore()
    game = Game(Board.from_string(PUZZLE))
    game.pick(1)
    game.tap(0, 2)
    asyncio.run(save_game(store, to_text(game, Difficulty.HARD)))
    loaded = asyncio.run(load_game(store))
    assert loaded is not None
    assert (loaded[0].get(0, 2), loaded[0].mistakes, loaded[1]) == (1, 1, Difficulty.HARD)


def test_game_and_theme_do_not_share_a_key() -> None:
    store = FakeStore()
    asyncio.run(save_theme(store, "ocean"))
    asyncio.run(save_game(store, ""))
    assert len(store.keys) == 2


@pytest.mark.parametrize("saved", [None, "", "{}", "ocean", 5, ["{}"]])
def test_first_start_or_damaged_save_gives_no_game(saved: Any) -> None:
    assert asyncio.run(load_game(FakeStore(saved))) is None


def test_no_game_without_a_store() -> None:
    assert asyncio.run(load_game(BrokenStore())) is None
    asyncio.run(save_game(BrokenStore(), ""))


def test_save_that_is_never_answered_ends(monkeypatch: pytest.MonkeyPatch) -> None:
    class SilentStore(FakeStore):
        async def set(self, key: str, value: Any) -> bool:
            await asyncio.Event().wait()
            return True

    async def save() -> None:
        async with asyncio.timeout(1):  # Fail instead of hanging.
            await save_game(SilentStore(), "")

    monkeypatch.setattr(settings, "_SAVE_TIMEOUT", 0.01, raising=False)
    asyncio.run(save())
