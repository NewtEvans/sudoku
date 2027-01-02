"""Counts finished games and their times, for each difficulty."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace

from sudoku.core.game import Game
from sudoku.core.generator import Difficulty

_VERSION = 1  # Raise it when the format changes. Older statistics are then refused.


@dataclass(frozen=True)
class Results:
    """The finished games of one difficulty. The names of the fields are stored."""

    won: int = 0  # Without hints. Only these have a best and an average time.
    lost: int = 0  # To the mistake limit.
    seconds: int = 0  # All games in won together.
    best: int | None = None  # The shortest time of a game in won.
    hinted: int = 0  # Won with hints.

    def __post_init__(self) -> None:
        for name, value in asdict(self).items():
            if name == "best" and value is None:
                continue
            # bool is a subclass of int, but True is not a number of games.
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} can not be {value!r}")
        if (self.best is None) != (self.won == 0) or self.won * (self.best or 0) > self.seconds:
            raise ValueError(f"the times do not fit the {self.won} won games")

    @property
    def average(self) -> float | None:
        return self.seconds / self.won if self.won else None


class Stats:
    def __init__(self) -> None:
        self._results: dict[Difficulty, Results] = {}
        # The puzzle that was counted last. A finished game stays stored until the next
        # one starts, so it can be seen again after a restart.
        self._last: str | None = None

    def of(self, difficulty: Difficulty) -> Results:
        return self._results.get(difficulty, Results())

    def record(self, game: Game, difficulty: Difficulty) -> bool:
        """Count a game that is over, but only once. Return whether its time is a new best."""
        if not game.is_over:
            raise ValueError("the game is not over")
        if game.puzzle == self._last:
            return False
        self._last = game.puzzle
        old = self.of(difficulty)
        if game.is_lost:
            self._results[difficulty] = replace(old, lost=old.lost + 1)
            return False
        if game.hints:
            self._results[difficulty] = replace(old, hinted=old.hinted + 1)
            return False
        seconds = int(game.seconds)  # As it is shown.
        is_best = old.best is None or seconds < old.best
        self._results[difficulty] = replace(
            old,
            won=old.won + 1,
            seconds=old.seconds + seconds,
            best=seconds if is_best else old.best,
        )
        return is_best

    def reset(self) -> None:
        """Forget all results. The last game still does not count again."""
        self._results.clear()

    def to_text(self) -> str:
        return json.dumps(
            {
                "version": _VERSION,
                "last": self._last,
                "results": {each.name: asdict(found) for each, found in self._results.items()},
            }
        )

    @classmethod
    def from_text(cls, text: str) -> Stats:
        """Load what to_text() saved. Raises ValueError if it is damaged or in another format."""
        try:
            data = json.loads(text)
            if data["version"] != _VERSION:
                raise ValueError(f"unknown version {data['version']!r}")
            stats = cls()
            stats._last = data["last"]
            if not isinstance(stats._last, str | None):
                raise TypeError(f"expected a puzzle, got {stats._last!r}")
            for name, found in data["results"].items():
                stats._results[Difficulty[name]] = Results(
                    won=found["won"],
                    lost=found["lost"],
                    seconds=found["seconds"],
                    best=found["best"],
                    hinted=found.get("hinted", 0),  # Missing before there were hints.
                )
            return stats
        except (KeyError, TypeError, AttributeError, RecursionError) as error:
            raise ValueError(f"not saved statistics: {error!r}") from error
