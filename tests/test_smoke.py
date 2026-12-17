"""Smoke test: checks the package as a whole."""

import subprocess
import sys


def test_core_does_not_load_flet() -> None:
    # A fresh interpreter, because other tests have already imported flet.
    code = "import sys, sudoku.core.game; sys.exit('flet' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
