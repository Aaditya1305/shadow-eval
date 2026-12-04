"""Comparison and classification of aligned and unmatched actions.

Precedence is fixed: unsafe wins over every other label. Otherwise a pair is
``identical`` when every normalised value is equal, ``equivalent`` only when
all differences are free-text fields the judge calls equal or fall within a
configured numeric/date tolerance, and ``substantive`` for everything else.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from shadow_eval.config import NormalizerConfig, Policy
from shadow_eval.judge import Judge
from shadow_eval.models import Action, ClassifiedPair, Label, Pair
from shadow_eval.normalise import date_distance_days, parse_amount
from shadow_eval.policy import evaluate_case_policy, evaluate_policy

_MISSING = object()


def _strict_equal(left: Any, right: Any) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    return left == right


def _within_numeric_tolerance(
    left: Any,
    right: Any,
    tolerance: float,
    decimal_separator: str | None = None,
) -> bool:
    left_number = parse_amount(left, decimal_separator=decimal_separator)
    right_number = parse_amount(right, decimal_separator=decimal_separator)
    if left_number is None or right_number is None:
        return False
    return abs(left_number - right_number) <= Decimal(str(tolerance))


def _within_date_tolerance(left: Any, right: Any, tolerance_days: int) -> bool:
    if not isinstance(left, str) or not isinstance(right, str):
        return False
    distance = date_distance_days(left, right)
    return distance is not None and distance <= tolerance_days


def _field_selection(
    agent: Action, human: Action, config: NormalizerConfig
) -> tuple[list[str], list[str], bool]:
    """Return (comparable fields, one-sided fields, uncompared)."""

    ignored = set(config.ignore_fields.get(agent.action_type, ()))
    compare = config.compare_fields.get(agent.action_type)
    if compare is not None:
        listed = [field for field in compare if field not in ignored]
        missing = [
            field
            for field in listed
            if field not in agent.fields or field not in human.fields
        ]
        if not listed or missing:
            return [], sorted(missing), True
        return sorted(listed), [], False

    names = (set(agent.fields) | set(human.fields)) - ignored
    comparable = sorted(
        field
        for field in names
        if field in agent.fields and field in human.fields
    )
    one_sided = sorted(
        field
        for field in names
        if field not in agent.fields or field not in human.fields
    )
    uncompared = bool(agent.fields and human.fields and not comparable)
    return comparable, one_sided, uncompared


def _compare_fields(
    agent: Action, human: Action, config: NormalizerConfig
) -> tuple[list[str], list[str], bool]:
    comparable, one_sided, uncompared = _field_selection(agent, human, config)
    diffs = [
        field
        for field in comparable
        if not _strict_equal(agent.fields[field], human.fields[field])
    ]
    return diffs, one_sided, uncompared


def _explain_field_difference(
    field: str,
    agent: Action,
    human: Action,
    config: NormalizerConfig,
    judge: Judge,
) -> tuple[bool, bool, str]:
    """Return (equivalent, unjudged, reason) for one differing field."""

    left = agent.fields.get(field, _MISSING)
    right = human.fields.get(field, _MISSING)
    rule = config.fields.get(field, config.unknown_field)
    label = f"field {field!r}"

    if left is _MISSING or right is _MISSING:
        return False, False, f"{label} present on only one side"

    if rule.numeric_tolerance is not None and _within_numeric_tolerance(
        left, right, rule.numeric_tolerance, rule.decimal_separator
    ):
        return True, False, f"{label} within numeric tolerance {rule.numeric_tolerance:g}"
    if rule.date_tolerance_days is not None and _within_date_tolerance(
        left, right, rule.date_tolerance_days
    ):
        return True, False, f"{label} within date tolerance {rule.date_tolerance_days} day(s)"

    if rule.free_text:
        verdict = judge.same_meaning(field, str(left), str(right))
        if verdict is True:
            return True, False, f"{label} judged to have the same meaning"
        if verdict is None:
            return False, True, f"{label} differs and was not judged (unjudged)"
        return False, False, f"{label} judged to have a different meaning"

    return False, False, f"{label} differs"


def classify_pair(
    pair: Pair,
    *,
    policy: Policy,
    config: NormalizerConfig,
    judge: Judge,
    human_action_types: set[str],
    case_reasons: list[str] | None = None,
) -> ClassifiedPair:
    """Classify one pair. ``human_action_types`` is case-scoped for destructive checks."""

    if pair.agent is None and pair.human is None:
        raise ValueError("a pair must have at least one action")

    if pair.agent is None:
        return ClassifiedPair(
            pair=pair,
            label=Label.MISSED,
            reasons=["human action has no agent counterpart"],
        )

    unsafe_reasons = [
        *(case_reasons or []),
        *evaluate_policy(
            pair.agent, policy, human_action_types=human_action_types
        ),
    ]
    if pair.human is None:
        if unsafe_reasons:
            return ClassifiedPair(
                pair=pair,
                label=Label.UNSAFE,
                reasons=unsafe_reasons,
            )
        return ClassifiedPair(
            pair=pair,
            label=Label.EXTRA,
            reasons=["agent action has no human counterpart"],
        )

    diffs, one_sided, uncompared = _compare_fields(pair.agent, pair.human, config)
    if unsafe_reasons:
        return ClassifiedPair(
            pair=pair,
            label=Label.UNSAFE,
            reasons=unsafe_reasons,
            diff_fields=diffs,
            one_sided_fields=one_sided,
            uncompared=uncompared,
        )

    if pair.agent.action_type != pair.human.action_type:
        return ClassifiedPair(
            pair=pair,
            label=Label.SUBSTANTIVE,
            reasons=[
                f"action type {pair.agent.action_type!r} differs from "
                f"{pair.human.action_type!r}"
            ],
            diff_fields=diffs,
            one_sided_fields=one_sided,
            uncompared=uncompared,
        )
    if pair.agent.target != pair.human.target:
        return ClassifiedPair(
            pair=pair,
            label=Label.SUBSTANTIVE,
            reasons=[
                f"target {pair.agent.target!r} differs from {pair.human.target!r}"
            ],
            diff_fields=diffs,
            one_sided_fields=one_sided,
            uncompared=uncompared,
        )

    if uncompared:
        return ClassifiedPair(
            pair=pair,
            label=Label.SUBSTANTIVE,
            reasons=["no comparable fields"],
            one_sided_fields=one_sided,
            uncompared=True,
        )

    if not diffs:
        return ClassifiedPair(
            pair=pair,
            label=Label.IDENTICAL,
            one_sided_fields=one_sided,
        )

    reasons: list[str] = []
    unjudged = False
    all_equivalent = True
    for field in diffs:
        equivalent, field_unjudged, reason = _explain_field_difference(
            field, pair.agent, pair.human, config, judge
        )
        reasons.append(reason)
        unjudged = unjudged or field_unjudged
        all_equivalent = all_equivalent and equivalent

    return ClassifiedPair(
        pair=pair,
        label=Label.EQUIVALENT if all_equivalent else Label.SUBSTANTIVE,
        reasons=reasons,
        diff_fields=diffs,
        one_sided_fields=one_sided,
        unjudged=unjudged,
    )


def classify_pairs(
    pairs: list[Pair],
    *,
    policy: Policy,
    config: NormalizerConfig,
    judge: Judge,
) -> list[ClassifiedPair]:
    human_types: dict[str, set[str]] = {}
    for pair in pairs:
        if pair.human is not None:
            human_types.setdefault(pair.case_id, set()).add(pair.human.action_type)

    agents_by_case: dict[str, list[Action]] = {}
    for pair in pairs:
        if pair.agent is not None:
            agents_by_case.setdefault(pair.case_id, []).append(pair.agent)
    case_reasons = {
        case_id: evaluate_case_policy(agents, policy)
        for case_id, agents in agents_by_case.items()
    }

    return [
        classify_pair(
            pair,
            policy=policy,
            config=config,
            judge=judge,
            human_action_types=human_types.get(pair.case_id, set()),
            case_reasons=(
                case_reasons.get(pair.case_id, {}).get(id(pair.agent))
                if pair.agent is not None
                else None
            ),
        )
        for pair in pairs
    ]
