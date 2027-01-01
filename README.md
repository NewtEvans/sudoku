# Sudoku

A simple sudoku game for Android, written in Python with [Flet](https://flet.dev).

This is a learning project: it is built step by step with an agentic workflow
(issue → branch → tests → pull request → review → merge).

## Project layout

```
src/sudoku/core/   # game logic in pure Python (no UI code)
src/sudoku/ui/     # Flet user interface
tests/             # pytest tests
```

## Development

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # create .venv and install dependencies
uv run flet run              # play in a desktop window
uv run pytest                # run tests
uv run ruff check .          # lint
uv run ruff format .         # format code
```
