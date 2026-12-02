"""Input adapters.

The generic JSONL and CSV adapters are the supported formats. The Foreguard
adapter is experimental because its ledger format has not been verified
against a published specification; it uses an explicit, user-supplied field
mapping and refuses to guess a case id.
"""

from __future__ import annotations

from pathlib import Path

from shadow_eval.adapters.csv_adapter import load_csv
from shadow_eval.adapters.foreguard import load_foreguard
from shadow_eval.adapters.jsonl import load_jsonl
from shadow_eval.exceptions import AdapterError
from shadow_eval.models import LoadedInput, Source

SUPPORTED_FORMATS = ("jsonl", "csv", "foreguard")


def detect_format(path: str | Path) -> str:
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return "csv"
    if suffix in (".jsonl", ".ndjson", ".json"):
        return "jsonl"
    raise AdapterError(
        f"cannot detect a format for {path}; pass --agent-format/--human-format"
    )


def load_input(
    path: str | Path,
    *,
    source: Source,
    fmt: str = "auto",
    case_id_field: str | None = None,
    case_map: str | Path | None = None,
    csv_map: str | Path | None = None,
) -> LoadedInput:
    """Load one side of the comparison.

    ``source`` records which side the file represents; a record that explicitly
    claims the other source is rejected.
    """

    resolved = detect_format(path) if fmt == "auto" else fmt
    if resolved not in SUPPORTED_FORMATS:
        raise AdapterError(
            f"unknown format {resolved!r}; choose one of {', '.join(SUPPORTED_FORMATS)}"
        )
    if resolved == "jsonl":
        loaded = load_jsonl(path, source=source)
    elif resolved == "csv":
        loaded = load_csv(path, source=source, column_map=csv_map)
    else:
        loaded = load_foreguard(
            path, source=source, case_id_field=case_id_field, case_map=case_map
        )
    return loaded
