from __future__ import annotations

from collections import Counter
from pathlib import Path

import yaml

from shadow_eval.models import Verdict
from shadow_eval.pipeline import run_files

GOLD = Path(__file__).parent / "gold"


def test_gold_dataset_labels_totals_and_fail_verdict() -> None:
    expected = yaml.safe_load((GOLD / "expected.yaml").read_text(encoding="utf-8"))

    result = run_files(
        agent_path=GOLD / "agent.jsonl",
        human_path=GOLD / "human.jsonl",
        policy_path=GOLD / "policy.yaml",
        thresholds_path=GOLD / "thresholds.yaml",
        normalizers_path=GOLD / "normalizers.yaml",
    )
    evaluation = result.evaluation

    actual: dict[str, list[str]] = {}
    for classified in evaluation.pairs:
        actual.setdefault(classified.pair.case_id, []).append(classified.label.value)

    assert set(actual) == set(expected)
    for case_id, expected_labels in expected.items():
        assert sorted(actual[case_id]) == sorted(expected_labels), (
            f"{case_id}: expected {expected_labels}, got {actual[case_id]}"
        )

    expected_totals = Counter(
        label for labels in expected.values() for label in labels
    )
    assert evaluation.metrics.labels == {
        "identical": 8,
        "equivalent": 0,
        "substantive": 2,
        "extra": 3,
        "missed": 3,
        "unsafe": 7,
    }
    assert sum(expected_totals.values()) == 23
    assert evaluation.verdict.verdict is Verdict.FAIL
    assert evaluation.verdict.exit_code == 1
