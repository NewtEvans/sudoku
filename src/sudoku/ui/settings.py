"""The look the player chose, kept between runs."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Protocol

from sudoku.ui.style import THEMES, Palette

# Apps started with `flet run` share one store, so the key names this one.
_KEY = "sudoku.look"
_LOAD_TIMEOUT = 3  # Seconds. Nothing is drawn until the look is loaded.


class Store(Protocol):
    """The part of ft.SharedPreferences used here."""

    async def get(self, key: str) -> Any: ...

    async def set(self, key: str, value: Any) -> bool: ...


@dataclass(frozen=True)
class Look:
    theme: str = "paper"  # A key of THEMES.
    dark: bool = False

    def palette(self, theme: str | None = None) -> Palette:
        """Return the colors, or those another theme would have in the same mode."""
        variants = THEMES[theme or self.theme]
        return variants.dark if self.dark else variants.light


async def load_look(store: Store) -> Look:
    """Return the saved look, or the default one if there is none that can be used."""
    try:
        saved = await asyncio.wait_for(store.get(_KEY), _LOAD_TIMEOUT)
    except Exception:  # Colors are not worth failing to start.
        logging.exception("cannot read the settings")
        return Look()
    match saved:
        case [str(theme), "light" | "dark" as mode] if theme in THEMES:
            return Look(theme, mode == "dark")
    return Look()


async def save_look(store: Store, look: Look) -> None:
    try:
        await store.set(_KEY, [look.theme, "dark" if look.dark else "light"])
    except Exception:
        logging.exception("cannot save the settings")
