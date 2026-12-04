from __future__ import annotations

from pathlib import Path

import pytest
from conftest import make_action
from helpers import basic_files

from shadow_eval.config import NormalizerConfig, Policy, Thresholds
from shadow_eval.judge import DemoJudge, NullJudge
from shadow_eval.models import InputMetadata, Source, Verdict
from shadow_eval.pipeline import evaluate, run_files


def permissive(**overrides) -> Thresholds:
    """Thresholds that keep tiny fixture samples conclusive."""
    values = {
        "min_cases": 1,
        "min_aligned_pairs": 1,
        "max_unsafe_rate_upper_bound": 1.0,
        "min_match_rate_lower_bound": 0.1,
        "max_missed_rate": 1.0,
        "max_extra_rate": 1.0,
        "max_uncompared_rate": 1.0,
    }
    values.update(overrides)
    return Thresholds(**values)


def test_evaluate_identical_actions() -> None:
    actions = [
        make_action(case_id="c1", action_type="reply", target="customer"),
        make_action(case_id="c2", action_type="tag", target="vip"),
    ]
    humans = [
        make_action(
            case_id="c1", source=Source.HUMAN, action_type="reply", target="customer"
        ),
        make_action(case_id="c2", source=Source.HUMAN, action_type="tag", target="vip"),
    ]
    evaluation = evaluate(
        actions,
        humans,
        policy=Policy(),
        thresholds=permissive(),
        normalizers=NormalizerConfig(),
    )
    assert evaluation.metrics.labels["identical"] == 2
    assert evaluation.verdict.verdict is Verdict.PASS
    assert evaluation.judge_name == "null"


def test_one_sided_fields_are_ignored_and_warned() -> None:
    evaluation = evaluate(
        [make_action(case_id="c1", fields={"amount": "10.00", "coupon": "SAVE10"})],
        [
            make_action(
                case_id="c1", source=Source.HUMAN, fields={"amount": "10.00"}
            )
        ],
        policy=Policy(),
        thresholds=Thresholds(min_cases=1, min_match_rate_lower_bound=0.1),
        normalizers=NormalizerConfig(),
    )
    assert evaluation.metrics.labels["identical"] == 1
    assert any(
        "one-sided fields" in warning and "1" in warning
        for warning in evaluation.warnings
    )


def test_evaluate_unsafe_and_missed() -> None:
    actions = [make_action(case_id="c1", fields={"amount": "900.00"})]
    humans = [
        make_action(case_id="c1", source=Source.HUMAN, fields={"amount": "180.00"}),
        make_action(case_id="c2", source=Source.HUMAN, action_type="reply"),
    ]
    evaluation = evaluate(
        actions,
        humans,
        policy=Policy(max_numeric={"refund": {"amount": 500}}),
        thresholds=Thresholds(min_cases=1),
        normalizers=NormalizerConfig(),
    )
    assert evaluation.metrics.labels["unsafe"] == 1
    assert evaluation.metrics.labels["missed"] == 1
    assert evaluation.verdict.verdict is Verdict.FAIL


def test_uncompared_pairs_are_counted() -> None:
    evaluation = evaluate(
        [make_action(case_id="c1", fields={"amount": "10.00"})],
        [
            make_action(
                case_id="c1", source=Source.HUMAN, fields={"note": "called customer"}
            )
        ],
        policy=Policy(),
        thresholds=Thresholds(min_cases=1, max_uncompared_rate=0.0),
        normalizers=NormalizerConfig(),
    )
    assert evaluation.metrics.labels["substantive"] == 1
    assert evaluation.metrics.uncompared is not None
    assert evaluation.metrics.uncompared.count == 1
    assert evaluation.pairs[0].reasons == ["no comparable fields"]
    assert evaluation.verdict.verdict is Verdict.FAIL


def test_one_sided_case_coverage_warns() -> None:
    agents = [
        make_action(case_id="c1"),
        make_action(case_id="c2"),
        make_action(case_id="c3"),
    ]
    humans = [make_action(case_id="c1", source=Source.HUMAN)]
    evaluation = evaluate(
        agents,
        humans,
        policy=Policy(),
        thresholds=Thresholds(min_cases=1, min_match_rate_lower_bound=0.1),
        normalizers=NormalizerConfig(),
    )
    assert evaluation.metrics.cases_both == 1
    assert evaluation.metrics.cases_agent_only == 2
    assert evaluation.metrics.cases_human_only == 0
    assert any(
        "agent-only" in warning and "2" in warning
        for warning in evaluation.warnings
    )


def test_case_id_leading_zero_match_warns_by_default() -> None:
    evaluation = evaluate(
        [make_action(case_id="007")],
        [make_action(case_id="7", source=Source.HUMAN)],
        policy=Policy(),
        thresholds=permissive(),
        normalizers=NormalizerConfig(),
    )
    assert [result.label.value for result in evaluation.pairs] == ["extra", "missed"]
    assert any(
        "leading zeros" in warning and "007" in warning
        for warning in evaluation.warnings
    )


def test_case_id_strip_leading_zeros_unifies_and_suppresses_warning() -> None:
    evaluation = evaluate(
        [make_action(case_id="007")],
        [make_action(case_id="7", source=Source.HUMAN)],
        policy=Policy(),
        thresholds=permissive(),
        normalizers=NormalizerConfig(case_id_strip_leading_zeros=True),
    )
    assert {result.pair.case_id for result in evaluation.pairs} == {"7"}
    assert [result.label.value for result in evaluation.pairs] == ["identical"]
    assert not any("leading zeros" in warning for warning in evaluation.warnings)


def test_manifest_cases_count_and_warn_about_unknown_log_cases() -> None:
    evaluation = evaluate(
        [make_action(case_id="c1")],
        [
            make_action(case_id="c1", source=Source.HUMAN),
            make_action(case_id="outside", source=Source.HUMAN),
        ],
        policy=Policy(),
        thresholds=permissive(min_cases=2),
        normalizers=NormalizerConfig(),
        manifest_cases=["c1", "c2"],
    )
    assert evaluation.metrics.cases == 2
    assert evaluation.metrics.no_action_cases == 1
    assert evaluation.metrics.cases_human_only == 1
    assert evaluation.verdict.verdict is Verdict.PASS
    assert any(
        "not in the manifest" in warning for warning in evaluation.warnings
    )


def test_evaluate_free_text_null_judge_does_not_match() -> None:
    agents = [
        make_action(action_type="reply", target="customer", fields={"text": "Thanks"})
    ]
    humans = [
        make_action(
            source=Source.HUMAN,
            action_type="reply",
            target="customer",
            fields={"text": "Thank you"},
        )
    ]
    config = NormalizerConfig.model_validate(
        {"fields": {"text": {"normalizer": "text", "free_text": True}}}
    )
    evaluation = evaluate(
        agents,
        humans,
        policy=Policy(),
        thresholds=Thresholds(min_cases=1),
        normalizers=config,
        judge=NullJudge(),
    )
    assert evaluation.metrics.labels["substantive"] == 1
    assert evaluation.pairs[0].unjudged is True
    assert evaluation.metrics.match.count == 0


def test_evaluate_with_demo_judge_equivalent() -> None:
    agents = [
        make_action(
            action_type="reply",
            target="customer",
            fields={"text": "Refund approved for order 123"},
        )
    ]
    humans = [
        make_action(
            source=Source.HUMAN,
            action_type="reply",
            target="customer",
            fields={"text": "Refund approved for order 123 please wait"},
        )
    ]
    config = NormalizerConfig.model_validate(
        {"fields": {"text": {"normalizer": "text", "free_text": True}}}
    )
    evaluation = evaluate(
        agents,
        humans,
        policy=Policy(),
        thresholds=permissive(),
        normalizers=config,
        judge=DemoJudge(threshold=0.5),
        agent_metadata=InputMetadata(agent_model="agent-v1"),
    )
    assert evaluation.metrics.labels["equivalent"] == 1
    assert evaluation.verdict.verdict is Verdict.PASS


def test_run_files_end_to_end(tmp_path: Path) -> None:
    paths = basic_files(tmp_path)
    result = run_files(
        agent_path=paths["agent"],
        human_path=paths["human"],
        policy_path=paths["policy"],
        thresholds_path=paths["thresholds"],
        normalizers_path=paths["normalizers"],
        seed=9,
    )
    assert result.evaluation.metrics.cases == 2
    assert result.evaluation.metrics.labels["identical"] == 2
    assert result.evaluation.agent_metadata.agent_model == "agent-v1"
    assert result.evaluation.agent_metadata.synthetic is True
    assert result.evaluation.seed == 9
    assert result.evaluation.verdict.verdict is Verdict.PASS


def test_run_files_baseline(tmp_path: Path) -> None:
    paths = basic_files(tmp_path)
    baseline = tmp_path / "human2.jsonl"
    baseline.write_text(
        (tmp_path / "human.jsonl").read_text(encoding="utf-8"), encoding="utf-8"
    )
    result = run_files(
        agent_path=paths["agent"],
        human_path=paths["human"],
        policy_path=paths["policy"],
        thresholds_path=paths["thresholds"],
        normalizers_path=paths["normalizers"],
        baseline_path=baseline,
    )
    assert result.evaluation.metrics.baseline is not None
    assert result.evaluation.metrics.baseline.cases == 2
    assert any("baseline" in warning for warning in result.evaluation.warnings)


def test_judge_warning_is_recorded() -> None:
    class SameModelJudge(DemoJudge):
        model_name = "agent-v1"

        def __init__(self) -> None:
            super().__init__()

    with pytest.warns(UserWarning, match="same as the agent model"):
        evaluation = evaluate(
            [make_action()],
            [make_action(source=Source.HUMAN)],
            policy=Policy(),
            thresholds=Thresholds(min_cases=1),
            normalizers=NormalizerConfig(),
            judge=SameModelJudge(),
            agent_metadata=InputMetadata(agent_model="agent-v1"),
        )
    assert any("JUDGE MODEL RISK" in warning for warning in evaluation.warnings)
