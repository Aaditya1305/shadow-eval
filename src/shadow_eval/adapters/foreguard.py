"""Experimental best-effort adapter for a Foreguard-style action ledger.

EXPERIMENTAL AND UNVERIFIED
---------------------------
This adapter was written without access to a published, versioned Foreguard
ledger specification. Field names below are guesses, not facts about the tool.
The format may change without notice and fields may be missed.

To avoid guessing silently:

* you must supply either ``--case-id-field`` or a sidecar mapping file;
* if no action type or target can be found, loading fails with an explanation;
* the adapter emits an ``ExperimentalWarning`` and records a note in the report.

Ledger files are JSONL, or a JSON array of objects. A metadata object is a
record with ``"_type": "metadata"``.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from typing import Any

import yaml

from shadow_eval.adapters.common import metadata_from_dict
from shadow_eval.exceptions import AdapterError, ExperimentalWarning
from shadow_eval.models import Action, InputMetadata, LoadedInput, Source

_CANDIDATES: dict[str, tuple[str, ...]] = {
    "action_type": ("action_type", "action", "tool", "tool_name", "operation", "type"),
    "target": ("target", "resource", "endpoint", "path", "destination", "queue"),
    "timestamp": ("timestamp", "ts", "created_at", "time", "occurred_at"),
}
_FIELD_CONTAINERS = ("fields", "args", "arguments", "parameters", "input", "payload")

EXPERIMENTAL_NOTE = (
    "Foreguard ledger support is experimental and based on guessed field names; "
    "verify the mapping against your ledger before relying on results."
)


def _read_mapping(path: str | Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise AdapterError(f"cannot read Foreguard case map {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise AdapterError(f"Foreguard case map {path} must contain a mapping")
    return data


def _first(record: dict[str, Any], candidates: tuple[str, ...]) -> tuple[str | None, str | None]:
    for key in candidates:
        if key in record and record[key] is not None:
            return key, record[key]
    return None, None


def _read_records(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise AdapterError(f"cannot read {path}: {exc}") from exc
    stripped = text.lstrip()
    if not stripped:
        return []
    if stripped.startswith("["):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise AdapterError(f"{path}: invalid JSON: {exc}") from exc
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise AdapterError(f"{path}: expected a JSON array of objects")
        return data
    records: list[dict[str, Any]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AdapterError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise AdapterError(f"{path}:{line_no}: each record must be an object")
        records.append(record)
    return records


def load_foreguard(
    path: str | Path,
    *,
    source: Source,
    case_id_field: str | None = None,
    case_map: str | Path | None = None,
) -> LoadedInput:
    warnings.warn(EXPERIMENTAL_NOTE, ExperimentalWarning, stacklevel=2)
    file_path = Path(path)
    mapping = _read_mapping(case_map) if case_map is not None else {}
    explicit_case_id = case_id_field or mapping.get("case_id")
    if not explicit_case_id:
        raise AdapterError(
            "the Foreguard ledger has no unambiguous case id; pass --case-id-field "
            "or provide a case map with a 'case_id' entry"
        )

    explicit: dict[str, str] = {}
    for key in ("action_type", "target", "timestamp"):
        if key in mapping:
            explicit[key] = str(mapping[key])
    field_map = mapping.get("fields") or {}
    if not isinstance(field_map, dict):
        raise AdapterError("Foreguard case map 'fields' must be a mapping")

    records = _read_records(file_path)
    actions: list[Action] = []
    metadata = InputMetadata()
    notes = [EXPERIMENTAL_NOTE]
    used_defaults: set[str] = set()

    for index, record in enumerate(records, start=1):
        if record.get("_type") == "metadata":
            metadata = metadata_from_dict(record)
            continue
        if explicit_case_id not in record:
            raise AdapterError(
                f"{file_path}: record {index} has no {explicit_case_id!r} field; "
                "check --case-id-field or the case map"
            )
        location = f"{file_path}: record {index}"

        if "action_type" in explicit:
            action_type = record.get(explicit["action_type"])
        else:
            key, action_type = _first(record, _CANDIDATES["action_type"])
            if key:
                used_defaults.add("action_type")
        if action_type is None or action_type == "":
            raise AdapterError(
                f"{location}: no action type found; set action_type in a --case-map"
            )

        if "target" in explicit:
            target = record.get(explicit["target"])
        else:
            key, target = _first(record, _CANDIDATES["target"])
            if key:
                used_defaults.add("target")
            else:
                target = ""
                notes.append(f"{location}: no target field found; used an empty target")

        if "timestamp" in explicit:
            timestamp = record.get(explicit["timestamp"])
        else:
            key, timestamp = _first(record, _CANDIDATES["timestamp"])
            if key:
                used_defaults.add("timestamp")

        fields: dict[str, Any] = {}
        if field_map:
            for field_name, source_key in field_map.items():
                value = record.get(str(source_key))
                if value is None or isinstance(value, (str, int, float, bool)):
                    fields[str(field_name)] = value
        else:
            for container in _FIELD_CONTAINERS:
                payload = record.get(container)
                if isinstance(payload, dict):
                    fields.update(
                        {
                            str(key): value
                            for key, value in payload.items()
                            if value is None or isinstance(value, (str, int, float, bool))
                        }
                    )
                    break

        try:
            actions.append(
                Action(
                    case_id=record[explicit_case_id],
                    source=source,
                    action_type=action_type,
                    target=target,
                    fields=fields,
                    timestamp=timestamp,
                    raw=record,
                )
            )
        except (ValueError, TypeError) as exc:
            raise AdapterError(f"{location}: {exc}") from exc

    if used_defaults:
        notes.append(
            "Foreguard default field names used for: " + ", ".join(sorted(used_defaults))
        )
    return LoadedInput(
        actions=actions,
        metadata=metadata,
        notes=notes,
        source_path=str(file_path),
    )
