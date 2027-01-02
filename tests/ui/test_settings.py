"""Tests for remembering the settings and the game between runs."""

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from puzzles import PUZZLE

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import to_text
from sudoku.core.stats import Stats
from sudoku.ui import settings
from sudoku.ui.settings import (
    CONTROLS,
    DEFAULT_THEME,
    load_controls,
    load_game,
    load_limit,
    load_stats,
    load_theme,
    save_controls,
    save_game,
    save_limit,
    save_stats,
    save_theme,
)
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


@pytest.mark.parametrize("controls", CONTROLS)
def test_saved_controls_are_loaded_again(controls: str) -> None:
    store = FakeStore()
    asyncio.run(save_controls(store, controls))
    assert asyncio.run(load_controls(store)) == controls


@pytest.mark.parametrize("saved", [None, "", "gone", 5, ["cell"]])
def test_first_start_or_unknown_controls_give_digit_first(saved: Any) -> None:
    assert asyncio.run(load_controls(FakeStore(saved))) == "digit"


@pytest.mark.parametrize("limit", ["off", "on"])
def test_saved_limit_is_loaded_again(limit: str) -> None:
    store = FakeStore()
    asyncio.run(save_limit(store, limit))
    assert asyncio.run(load_limit(store)) == limit


@pytest.mark.parametrize("saved", [None, "", "gone", 3, True, ["on"]])
def test_first_start_or_unknown_limit_gives_none(saved: Any) -> None:
    assert asyncio.run(load_limit(FakeStore(saved))) == "off"


@pytest.mark.parametrize(
    ("damaged", "expected"),
    [
        ("sudoku.theme", ("paper", "cell", "on")),
        ("sudoku.controls", ("night", "digit", "on")),
        ("sudoku.limit", ("night", "cell", "off")),
    ],
)
def test_damaged_setting_does_not_reset_the_others(
    damaged: str, expected: tuple[str, str, str]
) -> None:
    saved: dict[str, Any] = {}

    async def get(key: str) -> Any:
        return saved[key]

    async def put(key: str, value: Any) -> bool:
        saved[key] = value
        return True

    async def load(store: Any) -> tuple[str, str, str]:
        return await load_theme(store), await load_controls(store), await load_limit(store)

    async def run() -> tuple[str, str, str]:
        store = SimpleNamespace(get=get, set=put)
        await save_theme(store, "night")
        await save_controls(store, "cell")
        await save_limit(store, "on")
        assert await load(store) == ("night", "cell", "on")
        del saved[damaged]  # Reading it now raises an error.
        return await load(store)

    assert asyncio.run(run()) == expected


def test_game_works_without_a_store() -> None:
    assert asyncio.run(load_theme(BrokenStore())) == DEFAULT_THEME
    asyncio.run(save_theme(BrokenStore(), "ocean"))
    assert asyncio.run(load_controls(BrokenStore())) == "digit"
    asyncio.run(save_controls(BrokenStore(), "cell"))
    assert asyncio.run(load_limit(BrokenStore())) == "off"
    asyncio.run(save_limit(BrokenStore(), "on"))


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


def test_game_and_settings_do_not_share_a_key() -> None:
    store = FakeStore()
    asyncio.run(save_theme(store, "ocean"))
    asyncio.run(save_controls(store, "cell"))
    asyncio.run(save_limit(store, "on"))
    asyncio.run(save_game(store, ""))
    asyncio.run(save_stats(store, ""))
    assert len(store.keys) == 5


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


def test_saved_statistics_are_loaded_again() -> None:
    stats, store = Stats(), FakeStore()
    lost = Game(Board.from_string(PUZZLE), 1)
    lost.select(0, 2)
    lost.enter(1)
    stats.record(lost, Difficulty.HARD)
    asyncio.run(save_stats(store, stats.to_text()))
    loaded = asyncio.run(load_stats(store))
    assert loaded is not None
    assert loaded.of(Difficulty.HARD).lost == 1


@pytest.mark.parametrize("saved", [None, "", "{}", 5, ["{}"]])
def test_first_start_or_damaged_statistics_give_empty_ones(saved: Any) -> None:
    loaded = asyncio.run(load_stats(FakeStore(saved)))
    assert loaded is not None
    assert loaded.to_text() == Stats().to_text()


def test_unreadable_statistics_are_not_empty_ones() -> None:
    # Empty ones would later replace those that could not be read.
    assert asyncio.run(load_stats(BrokenStore())) is None
    asyncio.run(save_stats(BrokenStore(), ""))
