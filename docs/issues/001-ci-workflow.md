# Add a GitHub Actions workflow for offline tests and ruff

**Label:** `good-first-issue`

## Context

The repository documents `uv sync`, `uv run pytest` and `uv run ruff check .`
but has no CI. Tests are designed to run offline with no API keys.

## Task

Add `.github/workflows/ci.yml` that runs on pushes and pull requests:

- set up Python 3.11 (the declared floor);
- install `uv`;
- `uv sync --frozen`;
- `uv run ruff check .`;
- `uv run pytest`.

## Acceptance criteria

- [ ] The workflow runs on `push` and `pull_request`.
- [ ] No secrets or network-dependent tests are required.
- [ ] `uv.lock` is respected (`--frozen`).
- [ ] The workflow fails on lint or test failures.
- [ ] A short note is added to `README.md` if the badge or command differs.

## Notes

Do not add coverage uploads or third-party actions that need credentials.
