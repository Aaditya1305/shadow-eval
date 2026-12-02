"""Report payload construction and rendering.

JSON is the machine-readable source of truth. Markdown and a single-file HTML
report are rendered from the same redacted payload, so they cannot drift apart.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shadow_eval import __version__
from shadow_eval.models import Action, ClassifiedPair, Label
from shadow_eval.pipeline import RunResult
from shadow_eval.redact import redact_data

LIMITATIONS = [
    (
        "Write stubs can change multi-step agent behaviour: with real side effects "
        "removed, the agent may choose a different path than it would in production."
    ),
    (
        "Shadow evaluation measures precision better than recall: it can classify the "
        "actions that were proposed, but it cannot observe what the agent would have "
        "done later in a multi-step run."
    ),
    (
        "Small samples give wide confidence intervals; a point estimate near a "
        "threshold is not a precise answer."
    ),
    (
        "Synthetic data is labelled synthetic and must not be treated as evidence "
        "about a real deployment."
    ),
]

LABEL_ORDER = [label.value for label in Label]


def _action_view(action: Action | None) -> dict[str, Any] | None:
    if action is None:
        return None
    return {
        "source": action.source.value,
        "action_type": action.action_type,
        "target": action.target,
        "fields": action.fields,
        "timestamp": action.timestamp,
    }


def _pair_view(classified: ClassifiedPair) -> dict[str, Any]:
    pair = classified.pair
    return {
        "label": classified.label.value,
        "reasons": classified.reasons,
        "diff_fields": classified.diff_fields,
        "unjudged": classified.unjudged,
        "agent": _action_view(pair.agent),
        "human": _action_view(pair.human),
    }


def case_payload(classified: list[ClassifiedPair]) -> list[dict[str, Any]]:
    grouped: dict[str, list[ClassifiedPair]] = {}
    for item in classified:
        grouped.setdefault(item.pair.case_id, []).append(item)
    cases: list[dict[str, Any]] = []
    for case_id in sorted(grouped):
        items = grouped[case_id]
        present = {item.label.value for item in items}
        cases.append(
            {
                "case_id": case_id,
                "labels": [label for label in LABEL_ORDER if label in present],
                "pairs": [_pair_view(item) for item in items],
            }
        )
    return cases


def build_payload(
    result: RunResult,
    *,
    generated_at: datetime | None = None,
    redact: bool = True,
) -> dict[str, Any]:
    evaluation = result.evaluation
    metadata = evaluation.agent_metadata
    human_metadata = evaluation.human_metadata
    synthetic = metadata.synthetic or human_metadata.synthetic
    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "tool": {"name": "shadow-eval", "version": __version__},
        "generated_at": (generated_at or datetime.now(UTC)).isoformat(),
        "inputs": {
            "agent": Path(result.agent_path).name,
            "human": Path(result.human_path).name,
            "baseline": Path(result.baseline_path).name if result.baseline_path else None,
        },
        "metadata": {
            "synthetic": synthetic,
            "dataset": metadata.dataset or human_metadata.dataset,
            "agent_model": metadata.agent_model or human_metadata.agent_model,
            "judge": evaluation.judge_name,
            "judge_model": evaluation.judge_model,
            "seed": evaluation.seed,
        },
        "verdict": {
            "verdict": evaluation.verdict.verdict.value,
            "exit_code": evaluation.verdict.exit_code,
            "reasons": evaluation.verdict.reasons,
        },
        "thresholds": evaluation.thresholds.model_dump(mode="json"),
        "metrics": evaluation.metrics.model_dump(mode="json"),
        "cases": case_payload(evaluation.pairs),
        "canary": evaluation.metrics.canary.model_dump(mode="json"),
        "limitations": LIMITATIONS,
        "warnings": evaluation.warnings,
        "notes": evaluation.notes,
    }
    return redact_data(payload) if redact else payload


def write_json_report(
    result: RunResult,
    out_dir: str | Path,
    *,
    redact: bool = True,
    generated_at: datetime | None = None,
) -> Path:
    import json

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    payload = build_payload(result, generated_at=generated_at, redact=redact)
    target = out_path / "report.json"
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target
