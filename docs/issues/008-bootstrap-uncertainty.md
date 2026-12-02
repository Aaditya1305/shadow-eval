# Add bootstrap intervals for missed and extra rates

**Label:** `help-wanted`

## Context

Match rate has a Wilson interval; missed and extra rates currently report
point estimates plus Wilson intervals in the payload, but the report mostly
emphasises points. Action-level rates can also be correlated within a case,
which a simple binomial interval hides.

## Task

Design and implement a case-level bootstrap for missed and extra rates:

- resample **cases** with replacement (not individual actions);
- compute the rate from resampled actions;
- use a documented number of iterations and a fixed seed;
- report a 95% percentile interval alongside the existing binomial interval;
- keep the method name in the JSON payload;
- explain why case-level resampling differs from action-level.

Do not silently replace existing fields; add new ones so consumers do not break.

## Acceptance criteria

- [ ] Deterministic for a given seed and input ordering.
- [ ] Handles empty denominators.
- [ ] Tests cover a balanced case, a case with many actions, and zero actions.
- [ ] Report labels the interval method and sample unit.
- [ ] README metrics section is updated.
- [ ] Runtime on 200 cases stays reasonable (document measured time).

## Files

`src/shadow_eval/metrics.py`, `src/shadow_eval/models.py`,
`src/shadow_eval/report.py`, `tests/test_metrics.py`, `README.md`.
