"""Measures how long creating a puzzle takes, and the parts of it. Takes under a minute.

uv run python tools/measure_speed.py                 # only this code
uv run python tools/measure_speed.py --against main  # also main, on the same computer

Times from different computers can not be compared, so --against measures both.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from functools import partial
from pathlib import Path
from random import Random
from statistics import median, quantiles
from time import perf_counter

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty, generate
from sudoku.core.rating import rate
from sudoku.core.save import from_text, to_text
from sudoku.core.solver import solve
from sudoku.core.techniques import hardest_technique

ROOT = Path(__file__).parent.parent
PUZZLES = 40  # Of each difficulty.
SAMPLES = 10  # How many of them the parts are measured with, three times each.

# The median, the 90th percentile and the maximum, in milliseconds.
type Times = list[float]
type Results = dict[str, Times]


def measure() -> Results:
    results: Results = {}
    for level in Difficulty:
        name = f"generate {level.name.capitalize()}"
        results[name] = _times(partial(_create, level), range(PUZZLES))
    samples = [(_create(level, s), level) for level in Difficulty for s in range(SAMPLES)]
    boards = [board for board, _ in samples]
    saves = [to_text(Game(board), level) for board, level in samples]
    results["hardest_technique"] = _times(hardest_technique, boards * 3)
    results["rate"] = _times(rate, boards * 3)
    results["solve"] = _times(solve, boards * 3)
    results["load a saved game"] = _times(from_text, saves * 3)
    return results


def _create(level: Difficulty, seed: int) -> Board:
    return generate(level, Random(seed))


def _times[T](work: Callable[[T], object], inputs: Iterable[T]) -> Times:
    times = []
    for each in inputs:
        start = perf_counter()
        work(each)
        times.append((perf_counter() - start) * 1000)
    return [median(times), quantiles(times, n=10)[-1], max(times)]


def measure_version(ref: str) -> Results:
    """Measure another version of the code with this same script."""
    with tempfile.TemporaryDirectory() as folder:
        tree = Path(folder) / "code"
        _git("worktree", "add", "--detach", str(tree), ref)
        try:
            output = subprocess.run(
                [sys.executable, __file__, "--json"],
                env={**os.environ, "PYTHONPATH": str(tree / "src")},
                check=True,
                stdout=subprocess.PIPE,
                text=True,
            ).stdout
        finally:
            _git("worktree", "remove", "--force", str(tree))
    results: Results = json.loads(output)
    return results


def _git(*arguments: str) -> None:
    subprocess.run(["git", *arguments], cwd=ROOT, check=True, capture_output=True)


def table(results: Results, before: Results | None, ref: str | None) -> str:
    """Format the times as Markdown, which the summary page of a CI run shows."""
    head = ["Milliseconds", "median", "90 %", "max"]
    if before is not None:
        head += [f"median of {ref}", "change"]
    lines = [head, ["---", *["---:"] * (len(head) - 1)]]
    for name, times in results.items():
        line = [name, *(f"{time:.2f}" for time in times)]
        if before is not None:
            line += [f"{before[name][0]:.2f}", f"{times[0] / before[name][0] - 1:+.0%}"]
        lines.append(line)
    widths = [max(map(len, column)) for column in zip(*lines, strict=True)]
    return "\n".join(
        f"| {' | '.join(cell.ljust(w) for cell, w in zip(line, widths, strict=True))} |"
        for line in lines
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure the speed of creating puzzles.")
    parser.add_argument("--against", metavar="REF", help="a branch or commit to compare with")
    parser.add_argument("--json", action="store_true", help="print the times as JSON")
    options = parser.parse_args()
    before = measure_version(options.against) if options.against else None
    results = measure()
    print(json.dumps(results) if options.json else table(results, before, options.against))


if __name__ == "__main__":
    main()
