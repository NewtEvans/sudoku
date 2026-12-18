"""Tests for remembering the theme between runs."""

import asyncio
from typing import Any

import pytest

from sudoku.ui import settings
from sudoku.ui.settings import DEFAULT_THEME, load_theme, save_theme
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

    async def load() -> str:
        async with asyncio.timeout(1):  # Fail instead of hanging.
            return await load_theme(SilentStore())

    monkeypatch.setattr(settings, "_LOAD_TIMEOUT", 0.01, raising=False)
    assert asyncio.run(load()) == DEFAULT_THEME
