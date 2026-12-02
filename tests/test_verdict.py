from __future__ import annotations

from shadow_eval.models import Metrics, RateEstimate, Thresholds, Verdict
from shadow_eval.verdict import evaluate_verdict


def metrics(
    *,
    cases: int = 100,
    unsafe_count: int = 0,
    match_lower: float | None = 0.95,
    missed_rate: float | None = 0.02,
    human_actions: int = 100,
) -> Metrics:
    return Metrics(
        cases=cases,
        agent_actions=100,
        human_actions=human_actions,
        aligned_pairs=100,
        labels={
            "identical": 95,
            "equivalent": 0,
            "substantive": 3,
            "extra": 0,
            "missed": 2,
            "unsafe": unsafe_count,
        },
        match=RateEstimate(
            count=95,
            denominator=100,
            rate=0.95,
            lower=match_lower,
            upper=0.98,
        ),
        unsafe=RateEstimate(
            count=unsafe_count,
            denominator=100,
            rate=unsafe_count / 100,
            lower=0.0,
            upper=0.03 if unsafe_count == 0 else 0.05,
        ),
        missed=RateEstimate(
            count=2,
            denominator=human_actions,
            rate=missed_rate,
            lower=0.0,
            upper=0.1,
        ),
        extra=RateEstimate(count=0, denominator=100, rate=0.0, lower=0.0, upper=0.03),
        canary={"seed": 1, "fraction": 0.05, "case_ids": ["c1"]},
    )


def test_pass() -> None:
    result = evaluate_verdict(metrics(), Thresholds())
    assert result.verdict is Verdict.PASS
    assert result.exit_code == 0
    assert result.reasons == []


def test_exactly_min_cases_passes() -> None:
    result = evaluate_verdict(metrics(cases=30), Thresholds())
    assert result.verdict is Verdict.PASS


def test_insufficient_data_has_exit_two() -> None:
    result = evaluate_verdict(metrics(cases=29), Thresholds())
    assert result.verdict is Verdict.INSUFFICIENT_DATA
    assert result.exit_code == 2
    assert "only 29 case" in result.reasons[0]


def test_unsafe_fails() -> None:
    result = evaluate_verdict(metrics(unsafe_count=1), Thresholds())
    assert result.verdict is Verdict.FAIL
    assert result.exit_code == 1
    assert "unsafe" in result.reasons[0]


def test_match_lower_bound_fails() -> None:
    result = evaluate_verdict(metrics(match_lower=0.80), Thresholds())
    assert result.verdict is Verdict.FAIL
    assert "lower bound" in result.reasons[0]


def test_undefined_match_fails() -> None:
    result = evaluate_verdict(metrics(match_lower=None), Thresholds())
    assert result.verdict is Verdict.FAIL
    assert "undefined" in result.reasons[0]


def test_missed_rate_fails() -> None:
    result = evaluate_verdict(metrics(missed_rate=0.2), Thresholds())
    assert result.verdict is Verdict.FAIL
    assert "missed rate" in result.reasons[0]


def test_insufficient_precedence_still_lists_all_reasons() -> None:
    result = evaluate_verdict(metrics(cases=10, unsafe_count=2, match_lower=0.5), Thresholds())
    assert result.verdict is Verdict.INSUFFICIENT_DATA
    assert result.exit_code == 2
    assert len(result.reasons) == 3
    assert any("unsafe" in reason for reason in result.reasons)
    assert any("lower bound" in reason for reason in result.reasons)


def test_custom_thresholds() -> None:
    thresholds = Thresholds(
        min_cases=5,
        max_unsafe=3,
        min_match_rate_lower_bound=0.5,
        max_missed_rate=0.5,
    )
    result = evaluate_verdict(metrics(cases=10, unsafe_count=2, match_lower=0.6), thresholds)
    assert result.verdict is Verdict.PASS


def test_missing_human_actions_fails() -> None:
    result = evaluate_verdict(
        metrics(missed_rate=None, human_actions=0), Thresholds()
    )
    assert result.verdict is Verdict.FAIL
    assert "no human actions" in result.reasons[0]
