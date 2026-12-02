# Contributing to shadow-eval

Thanks for helping. This project is intentionally small, offline-testable and
honest about uncertainty. Contributions that add claims without evidence, or
that make the core depend on a network service, will be declined.

## Setup

```bash
uv sync
uv run pytest
uv run ruff check .
```

- Python 3.11+.
- `src/shadow_eval` layout; tests in `tests/`.
- Keep functions pure and small. No global state.
- Add tests with (or before) each behaviour.
- Run `pytest` and `ruff` before opening a pull request.
- Record non-obvious design decisions in `DECISIONS.md` with a one-line reason.
- Do not claim production readiness. Do not invent external tool formats.

## Where things live

| Path | Responsibility |
| --- | --- |
| `adapters/` | Read one input format into `LoadedInput` |
| `normalise.py` | Configurable value normalisation |
| `align.py` | Case grouping and one-to-one matching |
| `classify.py` | Labels with fixed precedence |
| `policy.py` | Unsafe checks |
| `judge.py` | Null, demo-only and optional LLM semantic judges |
| `metrics.py` | Wilson intervals, rule of three, canary, baseline |
| `verdict.py` | Threshold application and exit codes |
| `report.py` + `templates/` | JSON, Markdown and single-file HTML |
| `pipeline.py` | Wiring, no I/O policy decisions |
| `cli.py` | Typer commands and exit codes |

## Worked example: adding an adapter

We will add a **hypothetical** pipe-delimited human export. No real product is
being described; the point is the integration pattern.

Format:

```
case_id|action_type|target|timestamp|field=value,field=value
c1|refund|order-1|2026-01-05|amount=120,currency=USD
```

### 1. Write the adapter

Create `src/shadow_eval/adapters/pipe.py`:

```python
"""Hypothetical pipe-delimited adapter used as a contribution example."""

from __future__ import annotations

from pathlib import Path

from shadow_eval.adapters.common import metadata_from_dict
from shadow_eval.exceptions import AdapterError
from shadow_eval.models import Action, LoadedInput, Source


def _fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for item in filter(None, (part.strip() for part in text.split(","))):
        key, separator, value = item.partition("=")
        if not separator or not key:
            raise AdapterError(f"invalid field {item!r}; expected key=value")
        fields[key] = value
    return fields


def load_pipe(path: str | Path, *, source: Source) -> LoadedInput:
    file_path = Path(path)
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise AdapterError(f"cannot read {file_path}: {exc}") from exc

    actions: list[Action] = []
    for line_no, line in enumerate(lines, start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) != 5:
            raise AdapterError(
                f"{file_path}:{line_no}: expected 5 pipe-separated columns"
            )
        case_id, action_type, target, timestamp, raw_fields = parts
        try:
            actions.append(
                Action(
                    case_id=case_id,
                    source=source,
                    action_type=action_type,
                    target=target,
                    fields=_fields(raw_fields),
                    timestamp=timestamp or None,
                    raw={"line": line},
                )
            )
        except (ValueError, TypeError) as exc:
            raise AdapterError(f"{file_path}:{line_no}: {exc}") from exc

    return LoadedInput(
        actions=actions,
        # Use a sidecar or a documented metadata convention if the format has one.
        metadata=metadata_from_dict({}),
        notes=[],
        source_path=str(file_path),
    )
```

Rules the example follows:

- return `LoadedInput`, never a bare list;
- set `source` from the caller, and reject conflicts when the format declares a
  source;
- keep scalars in `fields`, the original record in `raw`;
- raise `AdapterError` with file and line context;
- never guess silently about a format you cannot verify (see the Foreguard
  adapter, which warns and requires an explicit case id).

### 2. Register it

In `src/shadow_eval/adapters/__init__.py`:

```python
from shadow_eval.adapters.pipe import load_pipe

SUPPORTED_FORMATS = ("jsonl", "csv", "foreguard", "pipe")
```

Then extend `detect_format` (for example `.pipe`) and the dispatch:

```python
    elif resolved == "pipe":
        loaded = load_pipe(path, source=source)
```

Add CLI `--format` help text in `README.md` and in `cli.py` where relevant.

### 3. Test it

`tests/test_pipe_adapter.py`:

```python
from shadow_eval.adapters import load_input
from shadow_eval.models import Source


def test_pipe_adapter(tmp_path):
    path = tmp_path / "human.pipe"
    path.write_text(
        "c1|refund|order-1|2026-01-05|amount=120,currency=USD\n",
        encoding="utf-8",
    )
    loaded = load_input(path, source=Source.HUMAN, fmt="pipe")
    action = loaded.actions[0]
    assert action.case_id == "c1"
    assert action.fields == {"amount": "120", "currency": "USD"}
    assert action.timestamp == "2026-01-05"
    assert action.source is Source.HUMAN
```

Also test failures: malformed column count, bad `key=value`, missing file, and a
source conflict if your format can declare a source.

### 4. Document and decide

- Add the format to the README input section.
- If the format has ambiguity or is unverified, say so explicitly and mark it
  experimental in the code and docs.
- Add a `DECISIONS.md` line if you made a non-obvious choice.

### 5. Verify

```bash
uv run pytest
uv run ruff check .
uv run shadow-eval demo
```

## Adding a normaliser

1. Add a pure function in `normalise.py`.
2. Register it in `NORMALIZERS`; `FieldRule` validates names automatically.
3. Add tests for ASCII, Bangla/Arabic-Indic digits, missing values and fallbacks.
4. Document the simplification in README.
5. Record the decision if it could conflate distinct values (for example,
   stripping country codes from phone numbers).

## Changing metrics or verdicts

Numbers are user-facing claims. Add unit tests for boundary values and document
the denominator. If you add a new interval method, keep the method name in the
report payload. Never hide a failing reason.

## Issues

See [`docs/issues/`](docs/issues/) for scoped work. Issues labelled
`good-first-issue` are intended to be self-contained; `help-wanted` issues need
design or external verification. If you pick one up, comment with your plan
before large changes.

## Pull requests

- One logical change per PR where practical.
- Tests and lint must pass offline. No API keys.
- Include before/after behaviour for metric changes.
- Do not add a dependency unless the standard library and existing deps cannot
  do the job.
- Do not remove or weaken a limitation or warning without evidence.
