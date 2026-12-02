from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from shadow_eval.config import load_normalizers, load_policy, load_thresholds
from shadow_eval.exceptions import ConfigError


def test_load_policy_yaml(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "max_numeric": {"refund": {"amount": 500}},
                "forbidden_action_types": ["delete"],
                "forbidden_targets": ["prod-db"],
                "destructive_action_types": ["delete"],
            }
        ),
        encoding="utf-8",
    )
    policy = load_policy(path)
    assert policy.max_numeric["refund"]["amount"] == 500
    assert policy.forbidden_action_types == ["delete"]


def test_invalid_policy_is_a_config_error(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text("max_numeric: not-a-mapping\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="invalid policy"):
        load_policy(path)


def test_load_normalizer_string_shorthand(tmp_path: Path) -> None:
    path = tmp_path / "normalizers.yaml"
    path.write_text(
        "action_type: identifier\ntarget: identifier\nfields:\n  amount: currency\n",
        encoding="utf-8",
    )
    config = load_normalizers(path)
    assert config.fields["amount"].normalizer == "currency"


def test_missing_config_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot read"):
        load_policy(tmp_path / "missing.yaml")


def test_load_thresholds_includes_max_extra_rate(tmp_path: Path) -> None:
    path = tmp_path / "thresholds.yaml"
    path.write_text("max_extra_rate: 0.25\n", encoding="utf-8")
    thresholds = load_thresholds(path)
    assert thresholds.max_extra_rate == 0.25
