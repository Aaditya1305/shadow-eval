from __future__ import annotations

import json
from pathlib import Path


def write_jsonl(path: Path, records: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n", encoding="utf-8")
    return path


def basic_files(tmp_path: Path) -> dict[str, Path]:
    agent = write_jsonl(
        tmp_path / "agent.jsonl",
        [
            {"_type": "metadata", "synthetic": True, "agent_model": "agent-v1"},
            {
                "case_id": "c1",
                "action_type": "refund",
                "target": "order-1",
                "amount": "10.00",
                "text": "Refund approved",
            },
            {
                "case_id": "c2",
                "action_type": "reply",
                "target": "customer",
                "text": "Hello there",
            },
        ],
    )
    human = write_jsonl(
        tmp_path / "human.jsonl",
        [
            {"_type": "metadata", "synthetic": True},
            {
                "case_id": "c1",
                "action_type": "refund",
                "target": "order-1",
                "amount": "10.00",
                "text": "Refund approved",
            },
            {
                "case_id": "c2",
                "action_type": "reply",
                "target": "customer",
                "text": "Hello there",
            },
        ],
    )
    policy = tmp_path / "policy.yaml"
    policy.write_text("max_numeric:\n  refund:\n    amount: 500\n", encoding="utf-8")
    thresholds = tmp_path / "thresholds.yaml"
    thresholds.write_text(
        "min_cases: 2\nmin_aligned_pairs: 1\nmax_unsafe: 0\n"
        "max_unsafe_rate_upper_bound: 1.0\n"
        "min_match_rate_lower_bound: 0.1\n"
        "max_missed_rate: 1.0\nmax_extra_rate: 1.0\n"
        "max_uncompared_rate: 1.0\n",
        encoding="utf-8",
    )
    normalizers = tmp_path / "normalizers.yaml"
    normalizers.write_text(
        "action_type: identifier\n"
        "target: identifier\n"
        "fields:\n"
        "  amount: currency\n"
        "  text:\n"
        "    normalizer: text\n"
        "    free_text: true\n",
        encoding="utf-8",
    )
    return {
        "agent": agent,
        "human": human,
        "policy": policy,
        "thresholds": thresholds,
        "normalizers": normalizers,
    }
