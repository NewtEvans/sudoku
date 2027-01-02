"""Finds the puzzles in src/sudoku/core/expert.py. Takes a few minutes.

Run it again after changing the techniques or what Expert means in generator.py:
uv run python tools/find_expert.py
"""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from sudoku.core.generator import Difficulty, search

COUNT = 200
TARGET = Path(__file__).parent.parent / "src/sudoku/core/expert.py"


def find(seed: int) -> str:
    return search(Difficulty.EXPERT, Random(seed)).to_string()


def main() -> None:
    # Half of the processors, so that the computer stays usable.
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        puzzles = sorted(set(pool.map(find, range(COUNT))))
    lines = "".join(f'    "{puzzle}",\n' for puzzle in puzzles)
    TARGET.write_text(
        '"""Expert puzzles, found in advance by tools/find_expert.py. Do not edit by hand."""\n\n'
        f"PUZZLES = (\n{lines})\n"
    )


if __name__ == "__main__":
    main()
