"""What is kept between runs: the settings, the game in progress and the statistics."""

import asyncio
import logging
from collections.abc import Container
from typing import Any, Protocol

from sudoku.core.game import MISTAKE_LIMIT, Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import from_text
from sudoku.core.stats import Stats
from sudoku.ui.style import THEMES

# Apps started with `flet run` share one store, so the keys name this one.
_THEME_KEY = "sudoku.theme"
_CONTROLS_KEY = "sudoku.controls"
_LIMIT_KEY = "sudoku.limit"
_GAME_KEY = "sudoku.game"
_STATS_KEY = "sudoku.stats"
_LOAD_TIMEOUT = 3  # Seconds. Nothing is drawn until everything is loaded.
_SAVE_TIMEOUT = 5  # Seconds. A browser that was closed meanwhile never answers.
DEFAULT_THEME = "paper"

# The ways to play. The keys are stored on players' devices, so never rename them.
DIGIT_FIRST, CELL_FIRST = "digit", "cell"
CONTROLS = {DIGIT_FIRST: "Digit first", CELL_FIRST: "Cell first"}
DEFAULT_CONTROLS = DIGIT_FIRST

# How many mistakes lose a new game. These keys are stored as well.
LIMIT_OFF, LIMIT_ON = "off", "on"
LIMITS = {LIMIT_OFF: None, LIMIT_ON: MISTAKE_LIMIT}
DEFAULT_LIMIT = LIMIT_OFF


class Store(Protocol):
    """The part of ft.SharedPreferences used here."""

    async def get(self, key: str) -> Any: ...

    async def set(self, key: str, value: Any) -> bool: ...


async def load_theme(store: Store) -> str:
    """Return the saved key of THEMES, or the default one if there is none that can be used."""
    return await _load_choice(store, _THEME_KEY, THEMES, DEFAULT_THEME)


async def save_theme(store: Store, theme: str) -> None:
    await _save_choice(store, _THEME_KEY, theme)


async def load_controls(store: Store) -> str:
    """Return the saved key of CONTROLS, or the default one if there is none that can be used."""
    return await _load_choice(store, _CONTROLS_KEY, CONTROLS, DEFAULT_CONTROLS)


async def save_controls(store: Store, controls: str) -> None:
    await _save_choice(store, _CONTROLS_KEY, controls)


async def load_limit(store: Store) -> str:
    """Return the saved key of LIMITS, or the default one if there is none that can be used."""
    return await _load_choice(store, _LIMIT_KEY, LIMITS, DEFAULT_LIMIT)


async def save_limit(store: Store, limit: str) -> None:
    await _save_choice(store, _LIMIT_KEY, limit)


async def _load_choice(store: Store, key: str, choices: Container[str], default: str) -> str:
    """Load one setting. Each has its own key, so a damaged one does not reset the others."""
    try:
        saved = await asyncio.wait_for(store.get(key), _LOAD_TIMEOUT)
    except Exception:  # Settings are not worth failing to start.
        logging.exception("cannot read the settings")
        return default
    return saved if isinstance(saved, str) and saved in choices else default


async def _save_choice(store: Store, key: str, choice: str) -> None:
    try:
        await store.set(key, choice)
    except Exception:
        logging.exception("cannot save the settings")


async def load_game(store: Store) -> tuple[Game, Difficulty] | None:
    """Return the saved game, or None if there is none that can be used."""
    try:
        saved = await asyncio.wait_for(store.get(_GAME_KEY), _LOAD_TIMEOUT)
        return None if saved is None else from_text(saved)
    except Exception:  # A new game is better than no game.
        logging.exception("cannot load the saved game")
        return None


async def save_game(store: Store, text: str) -> None:
    """Store what to_text() returned."""
    try:
        await asyncio.wait_for(store.set(_GAME_KEY, text), _SAVE_TIMEOUT)
    except Exception:
        logging.exception("cannot save the game")


async def load_stats(store: Store) -> Stats | None:
    """Return the saved statistics, or empty ones if there are none or they are damaged.

    None means that they could not be read this time. They may still be fine, so they
    must not be replaced.
    """
    try:
        saved = await asyncio.wait_for(store.get(_STATS_KEY), _LOAD_TIMEOUT)
    except Exception:
        logging.exception("cannot read the statistics")
        return None
    try:
        return Stats() if saved is None else Stats.from_text(saved)
    except ValueError:
        logging.exception("the statistics are damaged")
        return Stats()


async def save_stats(store: Store, text: str) -> None:
    """Store what Stats.to_text() returned."""
    try:
        await asyncio.wait_for(store.set(_STATS_KEY, text), _SAVE_TIMEOUT)
    except Exception:
        logging.exception("cannot save the statistics")
