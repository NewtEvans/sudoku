"""Turns a game in progress into text and back, so that it can be stored."""

import json
from typing import Any

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty

_VERSION = 1  # Raise it when the format changes. Older saves are then refused.


def to_text(game: Game, difficulty: Difficulty) -> str:
    """Save everything but the current cell."""
    return json.dumps(
        {
            "version": _VERSION,
            "difficulty": difficulty.name,
            "puzzle": game.puzzle,
            "values": game.values,
            "mistakes": sorted([row, col, digit] for (row, col), digit in game.mistakes_made),
            "picked": game.picked,
            "seconds": int(game.seconds),
            "notes": sorted([*cell, sorted(digits)] for cell, digits in game.noted.items()),
            "limit": game.limit,
            "hints": game.hints,
        }
    )


def from_text(text: str) -> tuple[Game, Difficulty]:
    """Load what to_text() saved. Raises ValueError if it is damaged or in another format."""
    try:
        data = json.loads(text)
        if data["version"] != _VERSION:
            raise ValueError(f"unknown version {data['version']!r}")
        game = Game.restore(
            Board.from_string(_string(data["puzzle"])),
            _string(data["values"]),
            {((_int(row), _int(col)), _int(digit)) for row, col, digit in data["mistakes"]},
            None if data["picked"] is None else _int(data["picked"]),
            # Older saves have no time, notes, limit or hints.
            _int(data.get("seconds", 0)),
            {
                (_int(row), _int(col)): {_int(digit) for digit in digits}
                for row, col, digits in data.get("notes", [])
            },
            None if data.get("limit") is None else _int(data["limit"]),
            _int(data.get("hints", 0)),
        )
        return game, Difficulty[data["difficulty"]]
    except (KeyError, TypeError, RecursionError) as error:
        raise ValueError(f"not a saved game: {error!r}") from error


def _string(value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected a string, got {value!r}")
    return value


def _int(value: Any) -> int:
    # bool is a subclass of int, but True is not a digit.
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"expected an int, got {value!r}")
    return value
