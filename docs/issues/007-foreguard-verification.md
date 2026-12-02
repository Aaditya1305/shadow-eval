# Verify and document the Foreguard ledger format

**Label:** `help-wanted`

## Context

`src/shadow_eval/adapters/foreguard.py` is explicitly experimental. It was
written without access to a published, versioned Foreguard ledger specification.
Field-name candidates and payload conventions are guesses. The adapter requires
`--case-id-field` or a `--case-map`, warns on every load, and records the
uncertainty in the report notes.

## Task

Someone with real Foreguard ledger samples and documentation should:

1. Confirm the actual record shape(s), versioning and metadata conventions.
2. Replace guessed field candidates with documented ones.
3. Decide whether a case id can be derived reliably without a user mapping.
4. Add redacted fixtures that represent the real format.
5. Update `README.md`, the adapter docstring and `DECISIONS.md`.
6. Remove the experimental warning only if the format is verified and tested.

If the format cannot be verified publicly, document that clearly instead of
guessing.

## Acceptance criteria

- [ ] At least one redacted real-format fixture is tested.
- [ ] The adapter no longer claims candidates that are not documented.
- [ ] Behaviour when no case id exists is documented and tested.
- [ ] Docs distinguish verified facts from guesses.
- [ ] No network calls or external services in tests.

## Do not

Do not invent a format or copy field names from unrelated tools. "Best effort"
must stay labelled as such.
