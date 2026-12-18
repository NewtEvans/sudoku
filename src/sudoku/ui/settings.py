"""What is kept between runs: the theme and the game in progress."""

import asyncio
import logging
from typing import Any, Protocol

from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import from_text
from sudoku.ui.style import THEMES

# Apps started with `flet run` share one store, so the keys name this one.
_THEME_KEY = "sudoku.theme"
_GAME_KEY = "sudoku.game"
_LOAD_TIMEOUT = 3  # Seconds. Nothing is drawn until everything is loaded.
_SAVE_TIMEOUT = 5  # Seconds. A browser that was closed meanwhile never answers.
DEFAULT_THEME = "paper"


class Store(Protocol):
    """The part of ft.SharedPreferences used here."""

    async def get(self, key: str) -> Any: ...

    async def set(self, key: str, value: Any) -> bool: ...


async def load_theme(store: Store) -> str:
    """Return the saved key of THEMES, or the default one if there is none that can be used."""
    try:
        saved = await asyncio.wait_for(store.get(_THEME_KEY), _LOAD_TIMEOUT)
    except Exception:  # Colors are not worth failing to start.
        logging.exception("cannot read the settings")
        return DEFAULT_THEME
    return saved if isinstance(saved, str) and saved in THEMES else DEFAULT_THEME


async def save_theme(store: Store, theme: str) -> None:
    try:
        await store.set(_THEME_KEY, theme)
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
