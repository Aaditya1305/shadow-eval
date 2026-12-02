# Expand redaction edge-case tests

**Label:** `good-first-issue`

## Context

Reports redact emails and phone-like strings by default. The current tests cover
basic emails, international/plain phone numbers, ISO dates and amounts, but not
several ambiguous shapes.

## Task

Add tests (and fix bugs they reveal) for:

- multiple emails and phones in one string;
- phone numbers with extensions (`+1 555 123 4567 x89`);
- dotted and parenthesised formats;
- Unicode full-width digits;
- ISO datetimes and date ranges (must not be treated as phones);
- long numeric ids and short ids;
- values embedded in JSON keys vs values (keys are intentionally unchanged).

Document any remaining known false positives/negatives in `README.md` under
"Reports and redaction".

## Acceptance criteria

- [ ] Tests assert both redaction and non-redaction cases.
- [ ] No ISO date or ordinary amount is redacted.
- [ ] The documentation states that redaction is best-effort, not guaranteed.
- [ ] `pytest` and `ruff` pass offline.

## Files

`src/shadow_eval/redact.py`, `tests/test_redact.py`, `README.md`.
