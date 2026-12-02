# Support dotted paths in JSONL field mappings

**Label:** `help-wanted`

## Context

JSONL actions may carry useful values in nested objects (for example
`{"payload": {"amount": 10}}`). Today nested values are kept only in `raw` and
cannot be normalised or compared as fields. Flattening everything silently
would be surprising.

## Task

Add an **opt-in** field mapping for JSONL, similar to the Foreguard case map:

```yaml
fields:
  amount: payload.amount
  text: message.body
```

Requirements:

- only explicitly mapped paths are extracted;
- dotted lookup is documented, including missing-path behaviour;
- collisions with top-level fields fail loudly;
- the raw record is still preserved;
- no implicit deep flattening;
- CLI option name should match existing mapping options where sensible.

## Acceptance criteria

- [ ] `--agent-field-map`/`--human-field-map` (or one documented `--field-map`)
      works for both JSONL sides.
- [ ] Missing paths produce an `AdapterError` with file/line context, or a
      documented null—choose one and test it.
- [ ] Collisions are rejected.
- [ ] Tests cover nested success, missing paths, collision and non-scalar values.
- [ ] README has a complete example.
- [ ] No new dependency.

## Files

`src/shadow_eval/adapters/jsonl.py`, `src/shadow_eval/adapters/common.py`,
`src/shadow_eval/cli.py`, tests, README.
