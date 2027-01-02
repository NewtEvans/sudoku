# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Android sudoku app in Python with Flet. The roadmap and decisions live in GitHub issues and PRs.

## Commands
- Install: `uv sync`
- Run in a desktop window: `uv run flet run`
- Tests: `uv run pytest`
- One test: `uv run pytest tests/core/test_game.py::test_name` (or `-k <expression>`)
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
- Types: `uv run mypy` (checks `src` and `tools`)
- Coverage: `uv run pytest --cov`. CI shows it on the summary page of the run; no percentage is required.
- Speed of creating puzzles: `uv run python tools/measure_speed.py`, or with `--against main` to compare with `main` on the same computer (under a minute). CI shows the comparison on the summary page of a pull request. `tests/core/test_speed.py` counts the work instead of the time; raise its limits only when a change is meant to need more.
- Add a dependency: `uv add <pkg>` (dev only: `uv add --dev <pkg>`). Never edit `uv.lock` by hand.

## Architecture
- `src/sudoku/core/`: pure Python game logic. It must **never** import `flet` or any UI code.
- `src/sudoku/ui/`: thin Flet layer. It only calls the core.
- Every core change comes with pytest tests in `tests/`. Write the tests first.

### Core
- `Board` holds values and givens; `rules` and `solver` only read it. `Game` is the mutable state of one game and the only thing the UI plays through.
- `Game` solves its puzzle on creation. A "wrong" digit is one that differs from that solution, not one that breaks a rule on the board.
- `techniques.py` solves a puzzle the way a person does, and `rating.py` rates that solution: the hardest technique, the cost of all steps and the number of ways to go on. `_TARGETS` in `generator.py` says what each `Difficulty` needs. The names in `Difficulty` are stored in saved games, so never rename them.
- Expert puzzles are too rare to search for on a phone. `expert.py` stores some, and `generate()` shuffles one. After changing the techniques or the Expert target, run `uv run python tools/find_expert.py`.
- Two ways to play. Digit first: `pick()` a digit, then `tap()` or `note()` cells. Cell first: `choose()` a cell, then `enter()` or `enter_note()` digits. New rules must work in both. Correct digits are locked; only mistakes can be replaced or erased.
- The mistake limit belongs to the game and never changes during it, so changing the setting starts a new game. Use `is_over` (won or lost) to ask whether the game has ended, not `is_won`.
- `core/save.py` turns a game into versioned JSON, and `Game.restore()` checks that the state is consistent. When adding a field, either give it a default for older saves (as `seconds` does) or raise `_VERSION`, which refuses all older saves.
- `hints.py` finds the next step with `Grid` from `techniques.py`, and leaves out the steps that the digit does not need. `Game` holds the hint until a digit is placed or erased, and `ui/texts.py` puts it into words.
- `core/stats.py` counts finished games. A win with hints is counted apart and has no time. It remembers the last counted puzzle, so the same game never counts twice, even if the app ends between storing the game and the statistics.

### UI
- `SudokuApp` in `ui/app.py` builds the controls once. `_refresh()` then sets all their colors, sizes and texts from the game, window and theme. Player changes go through `_changed()`, which redraws and saves.
- `ui/dialogs.py` builds the dialogs and holds no state of the game. `SudokuApp` passes in what they show and functions for the answers, and opens them with `_open_dialog()`. A new dialog belongs there. Texts that both files need are in `ui/texts.py`.
- Keep a reference to an inner control that changes later instead of reaching for it through `content`, which has no exact type.
- Redraw only from the event loop. Puzzle generation is slow, so it runs in a thread while `_busy` blocks input.
- Call `_count_time()` before changing anything that `_time_runs()` depends on, or the timer counts wrongly.
- Screen buttons are `ft.Container`s made by `_button()`, not Flet buttons, which would take keyboard focus and react to Enter.
- `ui/settings.py` stores the settings (theme, controls, mistake limit), the game and the statistics in `SharedPreferences`, each under its own key, so that a damaged one does not reset the others. Storage errors are logged and never stop the app.
- The keys of `THEMES` in `ui/style.py` and of `CONTROLS` and `LIMITS` in `ui/settings.py` are stored on players' devices, so never rename them.

### Tests
- `tests/ui/test_app.py` uses real Flet controls on a `FakePage`, without a window. `Screen` finds controls by their `key`, so give new controls one. Background work runs only when the test calls `run_tasks()`.
- Shared puzzles are in `tests/puzzles.py`, imported as `from puzzles import ...`.

## Workflow
1. One GitHub issue → one branch (`feat/...`, `fix/...`, `chore/...`) → one PR with `Closes #N`.
2. Before each commit: ruff check, ruff format --check, mypy and pytest all pass.
3. Commit messages follow Conventional Commits (`feat:`, `fix:`, `test:`, `chore:`, `docs:`).
4. The agent pushes its branch. It opens the PR when `gh` is available; otherwise it drafts the PR title and body for the maintainer. **Only the maintainer merges.** Never merge, and never push to `main` directly.
5. After each PR, stop and summarize: what was done, the key lesson, the next step.
