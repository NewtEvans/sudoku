"""Tests for turning a game into text and back."""

import json
from typing import Any

import pytest
from puzzles import PUZZLE, SOLUTION

from sudoku.core.board import Board
from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.save import from_text, to_text

# In PUZZLE, (0, 2) is empty and needs a 4.
CELL, RIGHT, WRONG = (0, 2), 4, 1


def values(game: Game) -> str:
    return "".join(str(game.get(row, col)) for row in range(9) for col in range(9))


def played() -> Game:
    """A game with a correct digit, a mistake on the board and an erased one."""
    game = Game(Board.from_string(PUZZLE))
    game.pick(WRONG)
    game.tap(*CELL)
    game.erase()
    game.pick(RIGHT)
    game.tap(*CELL)
    game.pick(9)
    game.tap(0, 3)
    game.add_time(75.8)
    for digit in (2, 6):
        game.pick(digit)
        game.note(0, 5)
    game.pick(9)
    game.note(0, 3)  # Only selects the mistake.
    return game


def changed(**changes: Any) -> str:
    """The text of played() with some of its fields replaced."""
    return json.dumps(json.loads(to_text(played(), Difficulty.HARD)) | changes)


@pytest.mark.parametrize("difficulty", Difficulty)
def test_game_goes_on(difficulty: Difficulty) -> None:
    before = played()
    game, loaded_difficulty = from_text(to_text(before, difficulty))
    assert loaded_difficulty is difficulty
    assert values(game) == values(before)
    assert game.picked == 9
    assert game.mistakes == 2
    assert game.seconds == 75
    assert game.noted == {(0, 5): {2, 6}}
    assert game.is_wrong(0, 3)
    assert game.is_given(0, 0)
    assert not game.is_given(*CELL)


def test_new_game() -> None:
    game, _ = from_text(to_text(Game(Board.from_string(PUZZLE)), Difficulty.EASY))
    assert values(game) == PUZZLE
    assert (game.picked, game.selected, game.mistakes) == (None, None, 0)


def test_old_mistake_still_counts_only_once() -> None:
    game, _ = from_text(to_text(played(), Difficulty.EASY))
    game.select(0, 3)
    game.erase()
    game.tap(0, 3)
    assert game.mistakes == 2


def test_won_game_stays_won() -> None:
    game = Game(Board.from_string(SOLUTION[:2] + "0" + SOLUTION[3:]))
    game.pick(RIGHT)
    game.tap(*CELL)
    loaded, _ = from_text(to_text(game, Difficulty.EASY))
    assert loaded.is_won


def test_unchanged_fields_load() -> None:
    """Guards the tests below: only their change may be the reason to fail."""
    assert from_text(changed())[0].mistakes == 2


@pytest.mark.parametrize(
    "text",
    ["", "{", "null", "5", "[]", "{}", "[" * 100_000, to_text(played(), Difficulty.EASY)[:-9]],
    ids=["empty", "open", "null", "number", "list", "no fields", "deep", "cut off"],
)
def test_text_that_is_not_a_save(text: str) -> None:
    with pytest.raises(ValueError):
        from_text(text)


@pytest.mark.parametrize(
    "changes",
    [
        {"version": 0},
        {"version": None},
        {"difficulty": "EXTREME"},
        {"difficulty": 40},
        {"difficulty": []},
        {"puzzle": PUZZLE[:-1]},
        {"puzzle": None},
        {"puzzle": list(PUZZLE)},
        {"puzzle": "0" * 81},  # Many solutions.
        {"puzzle": "55" + PUZZLE[2:]},  # No solution.
        {"values": PUZZLE + "0"},
        {"values": "x" * 81},
        {"values": 5},
        {"values": "0" + PUZZLE[1:]},  # A given is missing.
        {"values": "1" + PUZZLE[1:]},  # A given is different.
        {"mistakes": []},  # The one on the board is missing.
        {"mistakes": None},
        {"mistakes": [5]},
        {"mistakes": [[0, 3]]},
        {"mistakes": [[0, 3, 9], [0, 2, 4]]},  # Not a mistake.
        {"mistakes": [[0, 3, 9], [0, 0, 1]]},  # In a given.
        {"mistakes": [[0, 3, 9], [0, 9, 1]]},
        {"mistakes": [[0, 3, 9], [0, 2, 10]]},
        {"mistakes": [[0, 3, 9], [0, 2, "1"]]},
        {"mistakes": [[0, 3, 9], [0, 2, True]]},
        {"picked": 0},
        {"picked": 10},
        {"picked": "4"},
        {"picked": True},
        {"picked": 4.0},
        {"notes": None},
        {"notes": [5]},
        {"notes": [[0, 5]]},
        {"notes": [[0, 5, 2]]},
        {"notes": [[0, 5, "2"]]},
        {"notes": [[0, 5, [0]]]},
        {"notes": [[0, 5, [10]]]},
        {"notes": [[0, 5, [True]]]},
        {"notes": [[0, 5, []]]},
        {"notes": [[0, 9, [2]]]},
        {"notes": [[0, 0, [2]]]},  # In a given.
        {"notes": [[0, 2, [2]]]},  # Under a correct digit.
        {"seconds": -1},
        {"seconds": "5"},
        {"seconds": None},
        {"seconds": True},
        {"seconds": 10**400},
        {"limit": 0},
        {"limit": 1},  # Fewer than the mistakes made.
        {"limit": "3"},
        {"limit": True},
    ],
    ids=str,
)
def test_damaged_save(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        from_text(changed(**changes))


def test_notes_under_a_mistake_are_saved() -> None:
    game = Game(Board.from_string(PUZZLE))
    game.pick(WRONG)
    game.note(*CELL)
    game.tap(*CELL)
    loaded, _ = from_text(to_text(game, Difficulty.EASY))
    loaded.select(*CELL)
    loaded.erase()
    assert loaded.notes(*CELL) == {WRONG}


def test_save_from_before_notes_has_none() -> None:
    data = json.loads(changed())
    del data["notes"]
    assert from_text(json.dumps(data))[0].noted == {}


def test_save_from_before_the_timer_starts_at_zero() -> None:
    data = json.loads(changed())
    del data["seconds"]
    game, _ = from_text(json.dumps(data))
    assert game.seconds == 0
    assert game.mistakes == 2


@pytest.mark.parametrize("limit", [None, 3])
def test_limit_is_saved(limit: int | None) -> None:
    game, _ = from_text(to_text(Game(Board.from_string(PUZZLE), limit), Difficulty.EASY))
    assert game.limit == limit


def test_save_from_before_the_limit_has_none() -> None:
    data = json.loads(changed())
    del data["limit"]
    assert from_text(json.dumps(data))[0].limit is None


def test_hints_are_saved() -> None:
    game = played()
    game.ask_hint()
    loaded, _ = from_text(to_text(game, Difficulty.EASY))
    assert (loaded.hints, loaded.hint) == (1, None)


def test_save_from_before_hints_has_none() -> None:
    data = json.loads(changed())
    del data["hints"]
    assert from_text(json.dumps(data))[0].hints == 0


@pytest.mark.parametrize("hints", [-1, 1.5, True, None, 10**9])
def test_damaged_number_of_hints(hints: Any) -> None:
    with pytest.raises(ValueError):
        from_text(changed(hints=hints))


def test_lost_game_stays_lost() -> None:
    game = Game(Board.from_string(PUZZLE), 3)
    game.choose(*CELL)
    for digit in (1, 2, 9):
        game.enter(digit)
    assert from_text(to_text(game, Difficulty.EASY))[0].is_lost


@pytest.mark.parametrize(
    "field", ["version", "difficulty", "puzzle", "values", "mistakes", "picked"]
)
def test_missing_field(field: str) -> None:
    data = json.loads(changed())
    del data[field]
    with pytest.raises(ValueError):
        from_text(json.dumps(data))
