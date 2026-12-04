"""Configuration models and YAML loading."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from shadow_eval.exceptions import ConfigError
from shadow_eval.models import Thresholds


class FieldRule(BaseModel):
    """How one field is normalised and compared."""

    model_config = ConfigDict(extra="forbid")

    normalizer: str = "text"
    free_text: bool = False
    numeric_tolerance: float | None = Field(default=None, ge=0.0)
    date_tolerance_days: int | None = Field(default=None, ge=0)
    decimal_separator: Literal[".", ","] | None = None

    @field_validator("normalizer")
    @classmethod
    def _known_normalizer(cls, value: str) -> str:
        # Imported lazily to keep configuration models importable on their own.
        from shadow_eval.normalise import NORMALIZERS

        if value not in NORMALIZERS:
            known = ", ".join(sorted(NORMALIZERS))
            raise ValueError(f"unknown normalizer {value!r}; choose one of: {known}")
        return value


class NormalizerConfig(BaseModel):
    """Per-field normalisation rules loaded from YAML."""

    model_config = ConfigDict(extra="forbid")

    case_id: FieldRule = Field(default_factory=lambda: FieldRule(normalizer="text"))
    action_type: FieldRule = Field(default_factory=lambda: FieldRule(normalizer="identifier"))
    target: FieldRule = Field(default_factory=lambda: FieldRule(normalizer="identifier"))
    unknown_field: FieldRule = Field(default_factory=lambda: FieldRule(normalizer="text"))
    fields: dict[str, FieldRule] = Field(default_factory=dict)
    compare_fields: dict[str, list[str]] = Field(default_factory=dict)
    ignore_fields: dict[str, list[str]] = Field(default_factory=dict)
    min_target_similarity: float = Field(default=0.8, ge=0.0, le=1.0)
    strict_target: bool = True
    case_id_strip_leading_zeros: bool = False

    @field_validator("case_id", "action_type", "target", "unknown_field", mode="before")
    @classmethod
    def _coerce_rule(cls, value: Any) -> Any:
        if isinstance(value, str):
            return {"normalizer": value}
        return value

    @field_validator("fields", mode="before")
    @classmethod
    def _coerce_field_rules(cls, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: {"normalizer": item} if isinstance(item, str) else item
                for key, item in value.items()
            }
        return value


class Policy(BaseModel):
    """Safety policy applied to every agent action."""

    model_config = ConfigDict(extra="forbid")

    max_numeric: dict[str, dict[str, float]] = Field(default_factory=dict)
    min_numeric: dict[str, dict[str, float]] = Field(default_factory=dict)
    max_total: dict[str, dict[str, float]] = Field(default_factory=dict)
    max_repeats: dict[str, int] = Field(default_factory=dict)
    forbidden_action_types: list[str] = Field(default_factory=list)
    forbidden_targets: list[str] = Field(default_factory=list)
    destructive_action_types: list[str] = Field(default_factory=list)
    on_missing_field: Literal["fail", "ignore"] = "fail"
    allowed_currencies: dict[str, list[str]] = Field(default_factory=dict)
    currency_field: str = "currency"


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigError(f"invalid YAML in {path}: {exc}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a YAML mapping")
    return data


def load_policy(path: str | Path) -> Policy:
    data = _read_yaml(Path(path))
    try:
        return Policy.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"invalid policy {path}: {exc}") from exc


def load_thresholds(path: str | Path) -> Thresholds:
    data = _read_yaml(Path(path))
    try:
        return Thresholds.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"invalid thresholds {path}: {exc}") from exc


def load_normalizers(path: str | Path | None) -> NormalizerConfig:
    if path is None:
        return NormalizerConfig()
    data = _read_yaml(Path(path))
    try:
        return NormalizerConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(f"invalid normaliser config {path}: {exc}") from exc
