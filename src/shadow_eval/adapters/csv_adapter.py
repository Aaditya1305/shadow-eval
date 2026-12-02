"""CSV adapter for human actions.

Default columns are ``case_id``, ``action_type``, ``target`` and optional
``timestamp``. Every other column becomes a field under its header name. A
custom column map can rename those columns and field columns::

    case_id: Ticket ID
    action_type: Action
    target: Queue
    timestamp: Logged at
    fields:
      amount: Refund amount
      text: Reply body

Unmapped columns are still kept as fields under their original header. Metadata
can be supplied in a ``<file>.meta.json`` sidecar because CSV has no metadata
row convention.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import yaml

from shadow_eval.adapters.common import metadata_from_dict, read_metadata_sidecar
from shadow_eval.exceptions import AdapterError
from shadow_eval.models import Action, LoadedInput, Source

_DEFAULT_COLUMNS = {
    "case_id": "case_id",
    "action_type": "action_type",
    "target": "target",
    "timestamp": "timestamp",
}


def _load_map(path: str | Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise AdapterError(f"cannot read CSV column map {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise AdapterError(f"CSV column map {path} must contain a mapping")
    return data


def _resolve_columns(path: str | Path | None) -> tuple[dict[str, str], dict[str, str]]:
    data = _load_map(path) if path is not None else {}
    core = dict(_DEFAULT_COLUMNS)
    for key in _DEFAULT_COLUMNS:
        if key in data:
            core[key] = str(data[key])
    raw_fields = data.get("fields") or {}
    if not isinstance(raw_fields, dict):
        raise AdapterError("CSV column map 'fields' must be a mapping")
    return core, {str(header): str(field) for field, header in raw_fields.items()}


def load_csv(
    path: str | Path,
    *,
    source: Source,
    column_map: str | Path | None = None,
) -> LoadedInput:
    file_path = Path(path)
    columns, field_names = _resolve_columns(column_map)
    used_headers = set(columns.values())

    try:
        handle = file_path.open("r", encoding="utf-8", newline="")
    except OSError as exc:
        raise AdapterError(f"cannot read {file_path}: {exc}") from exc

    actions: list[Action] = []
    with handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise AdapterError(f"{file_path}: CSV file has no header row")
        missing = [header for header in columns.values() if header not in reader.fieldnames]
        if missing:
            raise AdapterError(
                f"{file_path}: missing CSV column(s): {', '.join(missing)}; "
                "use --human-csv-map to rename them"
            )
        for row_no, row in enumerate(reader, start=2):
            if all(not (value or "").strip() for value in row.values()):
                continue
            record: dict[str, Any] = {}
            for logical, header in columns.items():
                value = row.get(header)
                record[logical] = value.strip() if isinstance(value, str) else value
            fields: dict[str, Any] = {}
            for header, value in row.items():
                if header in used_headers or header is None:
                    continue
                if value is None or not value.strip():
                    continue
                fields[field_names.get(header, header)] = value.strip()
            try:
                actions.append(
                    Action(
                        case_id=record.get("case_id", ""),
                        source=source,
                        action_type=record.get("action_type", ""),
                        target=record.get("target", ""),
                        fields=fields,
                        timestamp=record.get("timestamp") or None,
                        raw=dict(row),
                    )
                )
            except (ValueError, TypeError) as exc:
                raise AdapterError(f"{file_path}:{row_no}: {exc}") from exc

    metadata = read_metadata_sidecar(file_path)
    notes = []
    if metadata is None:
        metadata = metadata_from_dict({})
    else:
        notes.append(f"read metadata sidecar {file_path.name}.meta.json")
    return LoadedInput(
        actions=actions,
        metadata=metadata,
        notes=notes,
        source_path=str(file_path),
    )
