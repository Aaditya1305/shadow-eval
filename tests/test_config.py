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
                "on_missing_field": "ignore",
                "allowed_currencies": {"refund": ["BDT"]},
                "currency_field": "Currency",
            }
        ),
        encoding="utf-8",
    )
    policy = load_policy(path)
    assert policy.max_numeric["refund"]["amount"] == 500
    assert policy.forbidden_action_types == ["delete"]
    assert policy.on_missing_field == "ignore"
    assert policy.allowed_currencies["refund"] == ["BDT"]
    assert policy.currency_field == "Currency"


def test_load_policy_numeric_limits_and_repeats(tmp_path: Path) -> None:
    path = tmp_path / "policy.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "min_numeric": {"refund": {"amount": 0.01}},
                "max_total": {"refund": {"amount": 500}},
                "max_repeats": {"refund": 1},
            }
        ),
        encoding="utf-8",
    )
    policy = load_policy(path)
    assert policy.min_numeric["refund"]["amount"] == 0.01
    assert policy.max_total["refund"]["amount"] == 500
    assert policy.max_repeats["refund"] == 1


def test_policy_defaults_fail_on_missing_field() -> None:
    from shadow_eval.config import Policy

    assert Policy().on_missing_field == "fail"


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


def test_load_normalizer_action_type_field_controls(tmp_path: Path) -> None:
    path = tmp_path / "normalizers.yaml"
    path.write_text(
        "case_id: identifier\n"
        "compare_fields:\n"
        "  refund: [amount, currency]\n"
        "ignore_fields:\n"
        "  reply: [internal_note]\n"
        "min_target_similarity: 0.9\n"
        "strict_target: true\n",
        encoding="utf-8",
    )
    config = load_normalizers(path)
    assert config.case_id.normalizer == "identifier"
    assert config.compare_fields["refund"] == ["amount", "currency"]
    assert config.ignore_fields["reply"] == ["internal_note"]
    assert config.min_target_similarity == 0.9
    assert config.strict_target is True


def test_missing_config_file_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot read"):
        load_policy(tmp_path / "missing.yaml")


def test_load_thresholds_includes_max_extra_rate(tmp_path: Path) -> None:
    path = tmp_path / "thresholds.yaml"
    path.write_text("max_extra_rate: 0.25\n", encoding="utf-8")
    thresholds = load_thresholds(path)
    assert thresholds.max_extra_rate == 0.25


def test_load_thresholds_includes_max_uncompared_rate(tmp_path: Path) -> None:
    path = tmp_path / "thresholds.yaml"
    path.write_text("max_uncompared_rate: 0.2\n", encoding="utf-8")
    thresholds = load_thresholds(path)
    assert thresholds.max_uncompared_rate == 0.2


def test_thresholds_default_max_uncompared_rate() -> None:
    from shadow_eval.models import Thresholds

    assert Thresholds().max_uncompared_rate == 0.05


def test_thresholds_default_min_aligned_pairs() -> None:
    from shadow_eval.models import Thresholds

    assert Thresholds().min_aligned_pairs == 30


def test_thresholds_default_max_unsafe_rate_upper_bound() -> None:
    from shadow_eval.models import Thresholds

    assert Thresholds().max_unsafe_rate_upper_bound == 0.05


def test_load_thresholds_includes_interval_and_alignment_limits(
    tmp_path: Path,
) -> None:
    path = tmp_path / "thresholds.yaml"
    path.write_text(
        "min_aligned_pairs: 40\nmax_unsafe_rate_upper_bound: 0.02\n",
        encoding="utf-8",
    )
    thresholds = load_thresholds(path)
    assert thresholds.min_aligned_pairs == 40
    assert thresholds.max_unsafe_rate_upper_bound == 0.02


def test_field_rule_decimal_separator(tmp_path: Path) -> None:
    path = tmp_path / "normalizers.yaml"
    path.write_text(
        "fields:\n  amount:\n    normalizer: currency\n    decimal_separator: '.'\n",
        encoding="utf-8",
    )
    config = load_normalizers(path)
    assert config.fields["amount"].decimal_separator == "."
