# Support more than two human reviewers

**Label:** `help-wanted`

## Context

The optional baseline compares one human log with a second human log. Real
review programmes often have three or more reviewers, and pairwise agreement can
hide a reviewer who disagrees with everyone.

## Task

Design a multi-reviewer baseline:

- accept `--human2`, `--human3`, ... or a repeatable `--reviewer` option;
- compute pairwise match rates for every pair using the same aligner and
  classifier;
- report a per-reviewer summary (match rate against the majority or another
  documented reference);
- keep the existing two-log `--human2` behaviour backward compatible;
- warn below 20 cases as today;
- define and document what "majority" means when reviewers disagree or propose
  different numbers of actions.

## Acceptance criteria

- [ ] CLI and API accept three or more human logs.
- [ ] Pairwise results are deterministic and sorted.
- [ ] A per-reviewer table appears in JSON/Markdown/HTML.
- [ ] The meaning of the reference is documented; no hidden tie-breaking.
- [ ] Tests include 3 reviewers, a missing case, and many-to-one actions.
- [ ] Report payload remains backward compatible for two logs.

## Files

`src/shadow_eval/models.py`, `src/shadow_eval/metrics.py`,
`src/shadow_eval/pipeline.py`, `src/shadow_eval/cli.py`,
`src/shadow_eval/report.py`, tests, README.
