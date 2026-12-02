# Export the canary sample as CSV

**Label:** `good-first-issue`

## Context

Reviewers get the canary case ids in JSON/Markdown/HTML. A spreadsheet-friendly
export would make manual review easier without changing the core report schema.

## Task

Add `canary.csv` next to the other report files. Include at least:

```csv
case_id,labels,pair_count
case-0042,identical,2
```

Use the same redacted payload as the other reports. Keep it deterministic for a
given seed. Do not add a database or a new dependency.

## Acceptance criteria

- [ ] `write_reports` returns a `canary` path and writes the file.
- [ ] Only canary cases appear.
- [ ] Labels are the same labels shown in the HTML report.
- [ ] CSV is written from redacted data when redaction is enabled.
- [ ] Tests cover content and determinism.
- [ ] README lists the new file.

## Files

`src/shadow_eval/report.py`, `tests/test_report.py`, `README.md`.
