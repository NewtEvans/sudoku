"""Smoke test: checks that the package can be imported at all."""

import sudoku


def test_package_imports() -> None:
    assert callable(sudoku.main)
