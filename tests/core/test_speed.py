"""Notices when creating puzzles gets much slower.

These tests count the work instead of the time, so a slow computer does not fail them.
For times, run tools/measure_speed.py.
"""

from collections import Counter
from collections.abc import Callable
from random import Random
from typing import Any

import pytest

from sudoku.core import generator
from sudoku.core.generator import Difficulty, generate
from sudoku.core.techniques import Grid

SEEDS = range(10)


@pytest.fixture
def work(monkeypatch: pytest.MonkeyPatch) -> Counter[str]:
    """Count the calls of the slow parts."""
    calls: Counter[str] = Counter()

    def count(owner: Any, name: str) -> None:
        original: Callable[..., Any] = getattr(owner, name)

        def counted(*args: Any) -> Any:
            calls[name] += 1
            return original(*args)

        monkeypatch.setattr(owner, name, counted)

    for name in ("_full_grid", "hardest_technique", "rate"):
        count(generator, name)
    count(Grid, "steps")
    return calls


# About twice what 10 puzzles needed when this was written.
@pytest.mark.parametrize(
    ("difficulty", "most"),
    [
        (
            Difficulty.EASY,
            {"_full_grid": 30, "hardest_technique": 1000, "steps": 12000, "rate": 50},
        ),
        (
            Difficulty.MEDIUM,
            {"_full_grid": 110, "hardest_technique": 4400, "steps": 35000, "rate": 25},
        ),
        (
            Difficulty.HARD,
            {"_full_grid": 115, "hardest_technique": 4600, "steps": 48000, "rate": 20},
        ),
        (Difficulty.EXPERT, {"rate": 20, "steps": 3300}),
    ],
)
def test_a_puzzle_does_not_need_much_more_work(
    difficulty: Difficulty, most: dict[str, int], work: Counter[str]
) -> None:
    for seed in SEEDS:
        generate(difficulty, Random(seed))
    assert {name: count for name, count in work.items() if count > most.get(name, 0)} == {}
