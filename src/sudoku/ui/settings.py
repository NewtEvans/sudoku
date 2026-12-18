"""The theme the player chose, kept between runs."""

import asyncio
import logging
from typing import Any, Protocol

from sudoku.ui.style import THEMES

# Apps started with `flet run` share one store, so the key names this one.
_KEY = "sudoku.theme"
_LOAD_TIMEOUT = 3  # Seconds. Nothing is drawn until the theme is loaded.
DEFAULT_THEME = "paper"


class Store(Protocol):
    """The part of ft.SharedPreferences used here."""

    async def get(self, key: str) -> Any: ...

    async def set(self, key: str, value: Any) -> bool: ...


async def load_theme(store: Store) -> str:
    """Return the saved key of THEMES, or the default one if there is none that can be used."""
    try:
        saved = await asyncio.wait_for(store.get(_KEY), _LOAD_TIMEOUT)
    except Exception:  # Colors are not worth failing to start.
        logging.exception("cannot read the settings")
        return DEFAULT_THEME
    return saved if isinstance(saved, str) and saved in THEMES else DEFAULT_THEME


async def save_theme(store: Store, theme: str) -> None:
    try:
        await store.set(_KEY, theme)
    except Exception:
        logging.exception("cannot save the settings")
