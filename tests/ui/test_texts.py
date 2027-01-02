"""Tests for the sentences that explain a hint."""

from types import SimpleNamespace

import pytest

from sudoku.core.hints import Hint, HintStep, House
from sudoku.core.techniques import Technique
from sudoku.ui.texts import hint_text

HERE, THERE = frozenset({(0, 0)}), frozenset({(5, 5)})
ROW, COLUMN, BOX = House
PAIR, TRIPLE = Technique.PAIR, Technique.TRIPLE


def text(step: HintStep, stage: int = 1, count: int = 1) -> str:
    hint = Hint((0, 0), 7, (step,) * count)
    return hint_text(SimpleNamespace(hint=hint, hint_step=step, hint_stage=stage))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("technique", "digits", "house", "other", "changed", "look", "explained"),
    [
        (Technique.LINE_PLACE, (7,), ROW, None, THERE, "this row", "In this row, 7 fits only here"),
        (Technique.BOX_PLACE, (7,), BOX, None, THERE, "this box", "In this box, 7 fits only here"),
        (Technique.ONLY_DIGIT, (7,), None, None, THERE, "this cell", "Only 7 fits in this cell"),
        (
            *(Technique.LOCKED, (7,), BOX, COLUMN, THERE, "this box"),
            "In this box, 7 must be here, so nowhere else in the column",
        ),
        (
            *(PAIR, (2, 5), ROW, None, THERE, "this row"),
            "These cells need 2 and 5, so nowhere else in this row",
        ),
        (
            *(TRIPLE, (2, 5, 9), COLUMN, None, HERE, "this column"),
            "In this column, 2, 5 and 9 fit only here, so no other digit does",
        ),
        (
            *(Technique.X_WING, (7,), ROW, None, THERE, "these two rows"),
            "In these two rows, 7 fits only here, so nowhere else in the columns",
        ),
    ],
)
def test_sentences(
    technique: Technique,
    digits: tuple[int, ...],
    house: House | None,
    other: House | None,
    changed: frozenset[tuple[int, int]],
    look: str,
    explained: str,
) -> None:
    step = HintStep(technique, digits, HERE, HERE, house, changed, other)
    assert text(step, stage=0) == f"Look at {look}"
    assert text(step) == explained
    assert text(step, stage=2, count=3) == f"2/3: {explained}"
