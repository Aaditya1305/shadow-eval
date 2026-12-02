# Improve HTML report accessibility

**Label:** `good-first-issue`

## Context

The single-file HTML report has semantic tables and labelled filter buttons, but
it can be improved for keyboard and screen-reader users.

## Task

Improve the template and add a rendered-HTML test:

- give the case filter group a visible or screen-reader heading;
- ensure focus styles are visible on filter buttons;
- keep `aria-pressed` in sync (already done) and announce visible counts via the
  existing `aria-live` region;
- add captions or `aria-label`s to summary and diff tables;
- ensure every diff table header uses `scope`;
- test that filtering logic is present and tables have accessible names.

## Acceptance criteria

- [ ] Keyboard-only users can filter cases.
- [ ] Each table has an accessible name.
- [ ] `aria-pressed` and the live region update together.
- [ ] No external assets are introduced; CSS/JS stay inline.
- [ ] HTML still renders from the redacted payload only.

## Files

`src/shadow_eval/templates/report.html.j2`, `tests/test_report.py`.
