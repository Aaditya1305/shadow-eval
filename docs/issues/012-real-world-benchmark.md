# Design a real-world shadow evaluation benchmark protocol

**Label:** `help-wanted`

## Context

The only bundled dataset is synthetic. The project needs a documented protocol
for evaluating shadow-eval itself against real, consented, redacted shadow-mode
runs—without claiming production readiness.

## Task

Write a protocol (and, if possible, a small public fixture set) covering:

- consent, data minimisation and redaction before data enters the repo;
- how agent proposals are captured with side effects stubbed;
- how human ground truth is selected and timestamped;
- case id construction and de-duplication;
- which action types are in scope and which are excluded;
- known leakage risks (the human may have seen the agent's suggestion);
- multi-step truncation and its effect on recall;
- inter-rater disagreement and the baseline;
- a pre-registered analysis plan: thresholds, exclusions, canary policy;
- reporting of negative results.

## Acceptance criteria

- [ ] A `docs/benchmark-protocol.md` exists with the above sections.
- [ ] Any fixture data is synthetic or explicitly consented and redacted.
- [ ] The protocol states that shadow evaluation measures precision better than
      recall and that write stubs can change agent behaviour.
- [ ] No claim of production readiness.
- [ ] A maintainer review checklist is included.

## Notes

This is a design/research task. Do not scrape private logs. Do not add a
dataset whose licence or consent is unclear.
