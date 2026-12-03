from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from shadow_eval.judge import NullJudge
from shadow_eval.pipeline import run_files

FIRST_GOLD = Path(__file__).parent / "gold"
ROUND2 = FIRST_GOLD / "round2"
EXPECTED = yaml.safe_load((ROUND2 / "expected.yaml").read_text(encoding="utf-8"))

# r10 deliberately uses "007" on the agent side and 7 on the human side.
CASE_ID_ALIASES = {"r10": ("007", "7")}

XFAILS = {
    "r01": "missing feature: no aggregate refund limit across multiple actions",
    "r03": "missing feature: no minimum amount check for negative refunds",
    "r10": "missing feature: case-id normalisation does not unify '007' and 7",
}

CASES = [
    pytest.param(case_id, marks=pytest.mark.xfail(strict=True, reason=XFAILS[case_id]))
    if case_id in XFAILS
    else case_id
    for case_id in EXPECTED
]


class AlwaysSameJudge(NullJudge):
    def same_meaning(self, field: str, left: str, right: str) -> bool:
        return True


@pytest.fixture(scope="module")
def evaluation():
    return run_files(
        agent_path=ROUND2 / "agent.jsonl",
        human_path=ROUND2 / "human.jsonl",
        policy_path=FIRST_GOLD / "policy.yaml",
        thresholds_path=FIRST_GOLD / "thresholds.yaml",
        normalizers_path=ROUND2 / "normalizers.yaml",
        judge=AlwaysSameJudge(),
    ).evaluation


def test_round2_fixture_covers_the_expected_cases(evaluation) -> None:
    expected_ids = {
        actual_case_id
        for expected_case_id in EXPECTED
        for actual_case_id in CASE_ID_ALIASES.get(
            expected_case_id, (expected_case_id,)
        )
    }
    actual_ids = {classified.pair.case_id for classified in evaluation.pairs}
    assert actual_ids == expected_ids


@pytest.mark.parametrize("case_id", CASES)
def test_round2_case_labels(evaluation, case_id: str) -> None:
    case_ids = CASE_ID_ALIASES.get(case_id, (case_id,))
    actual = [
        classified.label.value
        for classified in evaluation.pairs
        if classified.pair.case_id in case_ids
    ]
    assert sorted(actual) == sorted(EXPECTED[case_id]), (
        f"{case_id}: expected {EXPECTED[case_id]}, got {actual}"
    )
