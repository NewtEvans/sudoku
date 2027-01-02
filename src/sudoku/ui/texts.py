"""Texts about a game that both the screen and the dialogs show."""

from sudoku.core.game import Game
from sudoku.core.generator import Difficulty


def difficulty_name(difficulty: Difficulty) -> str:
    return difficulty.name.capitalize()


def format_time(seconds: float) -> str:
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{rest:02}" if hours else f"{minutes}:{rest:02}"


def mistakes(game: Game) -> str:
    limit = "" if game.limit is None else f"/{game.limit}"
    return f"Mistakes: {game.mistakes}{limit}"


def summary(game: Game, difficulty: Difficulty) -> str:
    return f"{difficulty_name(difficulty)} \u00b7 {mistakes(game)}"
