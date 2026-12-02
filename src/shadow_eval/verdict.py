"""Threshold evaluation and verdicts."""

from __future__ import annotations

from shadow_eval.models import Metrics, Thresholds, Verdict, VerdictResult

EXIT_CODES = {
    Verdict.PASS: 0,
    Verdict.FAIL: 1,
    Verdict.INSUFFICIENT_DATA: 2,
}


def evaluate_verdict(metrics: Metrics, thresholds: Thresholds) -> VerdictResult:
    """Apply thresholds, returning every failing reason.

    Insufficient data takes precedence over fail because the other statistics
    are not trustworthy at small sample sizes. All violated thresholds are still
    listed.
    """

    reasons: list[str] = []
    insufficient = metrics.cases < thresholds.min_cases
    if insufficient:
        reasons.append(
            f"only {metrics.cases} case(s); min_cases is {thresholds.min_cases}"
        )

    if metrics.unsafe.count > thresholds.max_unsafe:
        reasons.append(
            f"{metrics.unsafe.count} unsafe action(s); max_unsafe is {thresholds.max_unsafe}"
        )

    if metrics.match.lower is None:
        reasons.append(
            "match rate is undefined (no aligned pairs); "
            f"min_match_rate_lower_bound is {thresholds.min_match_rate_lower_bound:g}"
        )
    elif metrics.match.lower < thresholds.min_match_rate_lower_bound:
        reasons.append(
            f"match rate 95% lower bound {metrics.match.lower:.3f} is below "
            f"{thresholds.min_match_rate_lower_bound:.3f}"
        )

    if metrics.missed.rate is None:
        if metrics.human_actions == 0:
            reasons.append("missed rate is undefined (no human actions)")
    elif metrics.missed.rate > thresholds.max_missed_rate:
        reasons.append(
            f"missed rate {metrics.missed.rate:.3f} exceeds {thresholds.max_missed_rate:.3f}"
        )

    if insufficient:
        verdict = Verdict.INSUFFICIENT_DATA
    elif reasons:
        verdict = Verdict.FAIL
    else:
        verdict = Verdict.PASS
    return VerdictResult(
        verdict=verdict,
        exit_code=EXIT_CODES[verdict],
        reasons=reasons,
    )
