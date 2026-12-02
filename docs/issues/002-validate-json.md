# Add `validate --json` output

**Label:** `good-first-issue`

## Context

`shadow-eval validate FILE` prints human-readable action/case counts. Scripts
that pre-check large input sets need a stable machine-readable response.

## Task

Add `--json` to `validate`. When set, print a JSON object and suppress the
human-readable lines. Suggested shape:

```json
{
  "file": "agent.jsonl",
  "actions": 120,
  "cases": 40,
  "synthetic": true,
  "agent_model": "agent-v3",
  "notes": []
}
```

Keep exit codes unchanged (0 on success, 1 on parse error).

## Acceptance criteria

- [ ] `validate FILE --json` emits one JSON object and no ANSI decoration.
- [ ] Errors still go to stderr with exit code 1.
- [ ] Tests cover JSON success and failure.
- [ ] README documents the option and field names.

## Files

`src/shadow_eval/cli.py`, `tests/test_cli.py`, `README.md`.
