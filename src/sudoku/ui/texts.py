"""Texts about a game that both the screen and the dialogs show."""

from sudoku.core.game import Game
from sudoku.core.generator import Difficulty
from sudoku.core.hints import HintStep, House
from sudoku.core.techniques import Technique

NO_HINT = "No simple step found"
_HOUSES = {House.ROW: "row", House.COLUMN: "column", House.BOX: "box"}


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


def hint_text(game: Game) -> str:
    """Say what the hint shows now. Short, because it has to fit next to the buttons."""
    hint, step = game.hint, game.hint_step
    if hint is None or step is None:
        return ""
    if game.hint_stage == 0:
        return f"Look at {_place(step)}"
    count = len(hint.steps)
    return (f"{game.hint_stage}/{count}: " if count > 1 else "") + _explain(step)


def _place(step: HintStep) -> str:
    if step.house is None:
        return "this cell"
    house = _HOUSES[step.house]
    return f"these two {house}s" if step.technique is Technique.X_WING else f"this {house}"


def _explain(step: HintStep) -> str:
    *first, last = map(str, step.digits)
    digits = f"{', '.join(first)} and {last}" if first else last
    place = _place(step)
    if step.technique is Technique.ONLY_DIGIT:
        return f"Only {digits} fits in this cell"
    if step.technique is Technique.LOCKED and step.other is not None:
        return f"In {place}, {digits} must be here, so nowhere else in the {_HOUSES[step.other]}"
    if step.technique is Technique.X_WING:
        crossing = "columns" if step.house is House.ROW else "rows"
        return f"In {place}, {digits} fits only here, so nowhere else in the {crossing}"
    if step.technique in (Technique.PAIR, Technique.TRIPLE):
        if step.changed <= step.cells:
            return f"In {place}, {digits} fit only here, so no other digit does"
        return f"These cells need {digits}, so nowhere else in {place}"
    return f"In {place}, {digits} fits only here"
