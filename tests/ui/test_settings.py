"""Tests for remembering the look between runs."""

import asyncio
from typing import Any

import pytest

from sudoku.ui import settings
from sudoku.ui.settings import Look, load_look, save_look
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
@pytest.mark.parametrize("dark", [False, True])
def test_saved_look_is_loaded_again(theme: str, dark: bool) -> None:
    store = FakeStore()
    asyncio.run(save_look(store, Look(theme, dark)))
    assert asyncio.run(load_look(store)) == Look(theme, dark)
    assert len(store.keys) == 1


@pytest.mark.parametrize(
    "saved",
    [None, [], ["ocean"], ["gone", "dark"], ["ocean", "gray"], [1, "dark"], "ocean", 5],
)
def test_first_start_or_damaged_settings_give_light_paper(saved: Any) -> None:
    assert asyncio.run(load_look(FakeStore(saved))) == Look("paper", dark=False)


def test_game_works_without_a_store() -> None:
    assert asyncio.run(load_look(BrokenStore())) == Look()
    asyncio.run(save_look(BrokenStore(), Look("ocean")))


def test_game_starts_when_the_store_never_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    class SilentStore(FakeStore):
        async def get(self, key: str) -> Any:
            await asyncio.Event().wait()

    async def load() -> Look:
        async with asyncio.timeout(1):  # Fail instead of hanging.
            return await load_look(SilentStore())

    monkeypatch.setattr(settings, "_LOAD_TIMEOUT", 0.01, raising=False)
    assert asyncio.run(load()) == Look()


def test_palette_of_another_theme_keeps_the_mode() -> None:
    look = Look("ocean", dark=True)
    assert look.palette() == THEMES["ocean"].dark
    assert look.palette("rose") == THEMES["rose"].dark
