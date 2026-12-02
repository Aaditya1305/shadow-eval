"""Shared adapter helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shadow_eval.exceptions import AdapterError
from shadow_eval.models import InputMetadata

ACTION_KEYS = {"case_id", "source", "action_type", "target", "fields", "timestamp"}


def parse_scalar_fields(record: dict[str, Any], known: set[str] | None = None) -> dict[str, Any]:
    """Collect scalar top-level keys that are not part of the action envelope."""

    known = ACTION_KEYS if known is None else known
    fields: dict[str, Any] = {}
    explicit = record.get("fields")
    if explicit is not None:
        if not isinstance(explicit, dict):
            raise AdapterError("'fields' must be an object")
        fields.update(explicit)
    for key, value in record.items():
        if key in known or key == "fields":
            continue
        if value is None or isinstance(value, (str, int, float, bool)):
            fields[key] = value
    return fields


def metadata_from_dict(data: dict[str, Any]) -> InputMetadata:
    """Turn a free-form metadata object into :class:`InputMetadata`."""

    known = {"synthetic", "agent_model", "dataset", "extra"}
    extra = dict(data.get("extra") or {})
    for key, value in data.items():
        if key not in known:
            extra[key] = value
    return InputMetadata(
        synthetic=bool(data.get("synthetic", False)),
        agent_model=data.get("agent_model"),
        dataset=data.get("dataset"),
        extra=extra,
    )


def read_metadata_sidecar(path: str | Path) -> InputMetadata | None:
    """Read ``<file>.meta.json`` if present (used by the CSV adapter)."""

    sidecar = Path(f"{path}.meta.json")
    if not sidecar.is_file():
        return None
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdapterError(f"invalid metadata sidecar {sidecar}: {exc}") from exc
    if not isinstance(data, dict):
        raise AdapterError(f"metadata sidecar {sidecar} must contain an object")
    return metadata_from_dict(data)
