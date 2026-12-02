# Add `--version` to the CLI

**Label:** `good-first-issue`

## Context

Users and bug reports need to know which shadow-eval version produced a report.
The package has `__version__`, but the CLI has no version flag.

## Task

Add `shadow-eval --version` (and, if natural with Typer, `shadow-eval version`)
that prints the package version from `shadow_eval.__version__`.

## Acceptance criteria

- [ ] `shadow-eval --version` exits 0 and prints a single version line.
- [ ] The value is not duplicated in a second source of truth.
- [ ] A CLI test covers the flag.
- [ ] README mentions it in the Commands section.

## Files

`src/shadow_eval/cli.py`, `tests/test_cli.py`, `README.md`.
