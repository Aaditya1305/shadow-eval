# Harden the LLM judge with retries and batching

**Label:** `help-wanted`

## Context

`LLMJudge` makes one blocking chat-completions request per free-text field
difference, with a single timeout and no retry. Large reports can be slow and
transient failures abort the run. It must remain optional and must never run in
the offline test suite.

## Task

Improve the judge without changing the `Judge` protocol:

- retry only clearly transient failures (timeouts, 429, 5xx) with bounded
  exponential backoff and jitter;
- do not retry authentication or malformed-response errors;
- batch multiple field comparisons into one request when possible, or document
  why batching is unsafe;
- add a per-run request cap and a clear error when exceeded;
- cache identical comparisons (already present) and report cache statistics;
- keep every prompt free of secrets beyond the compared field values;
- add tests with a fake HTTP transport; no real network.

## Acceptance criteria

- [ ] Retry policy is documented and tested.
- [ ] No API keys or network access are needed for tests.
- [ ] Timeouts and retries are configurable via env vars.
- [ ] A failed judge run exits cleanly with a user-facing error, not a traceback.
- [ ] The report records the judge model and any fallback/failure.
- [ ] README documents limits and cost/privacy implications.

## Files

`src/shadow_eval/judge.py`, `tests/test_judge.py`, `README.md`.
