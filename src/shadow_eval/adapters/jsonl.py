"""Generic JSONL adapter.

Each non-empty line is one JSON object. A metadata line is an object with
``"_type": "metadata"``; its keys are merged into the file's metadata. Action
objects require ``case_id``, ``action_type`` and ``target``. Scalar top-level
keys beyond the envelope become fields, and an explicit ``fields`` object is
merged on top.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shadow_eval.adapters.common import metadata_from_dict, parse_scalar_fields
from shadow_eval.exceptions import AdapterError
from shadow_eval.models import Action, InputMetadata, LoadedInput, Source

# Optional dependency-free YAML is not needed here; metadata lines are JSON.


def _metadata_merge(target: InputMetadata, incoming: InputMetadata) -> InputMetadata:
    return InputMetadata(
        synthetic=target.synthetic or incoming.synthetic,
        agent_model=target.agent_model or incoming.agent_model,
        dataset=target.dataset or incoming.dataset,
        extra={**target.extra, **incoming.extra},
    )


def _action_from_record(record: dict[str, Any], source: Source, line_no: int, path: Path) -> Action:
    missing = [key for key in ("case_id", "action_type", "target") if key not in record]
    if missing:
        raise AdapterError(f"{path}:{line_no}: missing required key(s): {', '.join(missing)}")
    declared_source = record.get("source")
    if declared_source is not None and declared_source != source.value:
        raise AdapterError(
            f"{path}:{line_no}: record source {declared_source!r} conflicts with "
            f"the {source.value!r} side"
        )
    try:
        return Action(
            case_id=record["case_id"],
            source=source,
            action_type=record["action_type"],
            target=record["target"],
            fields=parse_scalar_fields(record),
            timestamp=record.get("timestamp"),
            raw=record,
        )
    except (ValueError, TypeError) as exc:
        raise AdapterError(f"{path}:{line_no}: {exc}") from exc


def load_jsonl(path: str | Path, *, source: Source) -> LoadedInput:
    file_path = Path(path)
    try:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise AdapterError(f"cannot read {file_path}: {exc}") from exc

    actions: list[Action] = []
    metadata = InputMetadata()
    metadata_lines = 0
    for line_no, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise AdapterError(f"{file_path}:{line_no}: invalid JSON: {exc}") from exc
        if not isinstance(record, dict):
            raise AdapterError(f"{file_path}:{line_no}: each line must be a JSON object")
        if record.get("_type") == "metadata":
            metadata = _metadata_merge(metadata, metadata_from_dict(record))
            metadata_lines += 1
            continue
        actions.append(_action_from_record(record, source, line_no, file_path))

    notes = []
    if metadata_lines:
        notes.append(f"read {metadata_lines} metadata line(s) from {file_path.name}")
    return LoadedInput(
        actions=actions,
        metadata=metadata,
        notes=notes,
        source_path=str(file_path),
    )
