# Sudoku: project rules for agents

Android sudoku app in Python with Flet. The roadmap and decisions live in GitHub issues and PRs.

## Commands
- Install: `uv sync`
- Tests: `uv run pytest`
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
- Add a dependency: `uv add <pkg>` (dev only: `uv add --dev <pkg>`). Never edit `uv.lock` by hand.

## Architecture
- `src/sudoku/core/`: pure Python game logic. It must **never** import `flet` or any UI code.
- `src/sudoku/ui/`: thin Flet layer. It only calls the core.
- Every core change comes with pytest tests in `tests/`. Write the tests first.

## Workflow
1. One GitHub issue → one branch (`feat/...`, `fix/...`, `chore/...`) → one PR with `Closes #N`.
2. Before each commit: ruff check, ruff format --check and pytest all pass.
3. Commit messages follow Conventional Commits (`feat:`, `fix:`, `test:`, `chore:`, `docs:`).
4. The agent pushes its branch. It opens the PR when `gh` is available; otherwise it drafts the PR title and body for the maintainer. **Only the maintainer merges.** Never merge, and never push to `main` directly.
5. After each PR, stop and summarize: what was done, the key lesson, the next step.
