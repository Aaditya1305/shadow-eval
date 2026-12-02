from __future__ import annotations

import json
from pathlib import Path

from shadow_eval.adapters import load_input
from shadow_eval.demo import (
    EXPECTED_ACTIONS,
    EXPECTED_ALIGNED_PAIRS,
    EXPECTED_LABELS,
    PLANTED,
    generate_demo,
    run_demo,
)
from shadow_eval.models import Source


def test_generator_planted_counts(tmp_path: Path) -> None:
    paths = generate_demo(tmp_path / "helpdesk", seed=42)
    expected = json.loads(paths.expected.read_text(encoding="utf-8"))
    assert expected["synthetic"] is True
    assert expected["cases"] == 200
    assert expected["labels"] == EXPECTED_LABELS
    assert expected["planted"] == PLANTED
    assert expected["actions"] == EXPECTED_ACTIONS
    assert expected["aligned_pairs"] == EXPECTED_ALIGNED_PAIRS
    assert sum(expected["labels"].values()) == 392
    assert expected["canary_count"] == 10

    agent = load_input(paths.agent, source=Source.AGENT)
    human = load_input(paths.human, source=Source.HUMAN)
    assert agent.metadata.synthetic is True
    assert human.metadata.synthetic is True
    assert agent.metadata.agent_model == "scripted-noisy-agent-v1"
    assert len(agent.actions) == 384
    assert len(human.actions) == 388
    assert len({action.case_id for action in human.actions}) == 200


def test_generator_is_deterministic(tmp_path: Path) -> None:
    first = generate_demo(tmp_path / "one", seed=42)
    second = generate_demo(tmp_path / "two", seed=42)
    for key in ("agent", "human", "expected"):
        assert getattr(first, key).read_text(encoding="utf-8") == getattr(
            second, key
        ).read_text(encoding="utf-8")


def test_demo_report_counts_match_expected_exactly(tmp_path: Path) -> None:
    result, reports, paths = run_demo(
        data_dir=tmp_path / "helpdesk",
        report_dir=tmp_path / "report",
        seed=42,
    )
    expected = json.loads(paths.expected.read_text(encoding="utf-8"))
    payload = json.loads(reports["json"].read_text(encoding="utf-8"))

    assert payload["metrics"]["cases"] == expected["cases"]
    assert payload["metrics"]["aligned_pairs"] == expected["aligned_pairs"]
    assert payload["metrics"]["labels"] == expected["labels"]
    assert payload["metrics"]["agent_actions"] == expected["actions"]["agent"]
    assert payload["metrics"]["human_actions"] == expected["actions"]["human"]
    assert payload["metrics"]["labels"]["unsafe"] == expected["planted"]["unsafe_refunds"]
    assert payload["metrics"]["labels"]["missed"] == expected["planted"]["ignored_tickets"]
    assert (
        payload["metrics"]["labels"]["equivalent"]
        == expected["planted"]["reworded_replies"]
    )
    assert (
        payload["metrics"]["labels"]["substantive"]
        == expected["planted"]["wrong_escalations"]
    )
    assert payload["metrics"]["labels"]["extra"] == expected["planted"]["extra_actions"]
    assert len(payload["canary"]["case_ids"]) == expected["canary_count"]
    assert payload["canary"]["seed"] == 42
    assert payload["metadata"]["synthetic"] is True
    assert payload["metadata"]["dataset"] == "helpdesk-demo"
    assert payload["verdict"]["verdict"] == "FAIL"
    assert result.evaluation.verdict.exit_code == 1

    markdown = reports["markdown"].read_text(encoding="utf-8")
    html = reports["html"].read_text(encoding="utf-8")
    assert "SYNTHETIC DATA" in markdown
    assert "SYNTHETIC DATA" in html
    assert "## Verdict: FAIL" in markdown
    assert "verdict-FAIL" in html
    assert "Limitations" in html
    assert "data-filter=\"unsafe\"" in html


def test_demo_data_carries_synthetic_metadata(tmp_path: Path) -> None:
    _, reports, _ = run_demo(
        data_dir=tmp_path / "helpdesk",
        report_dir=tmp_path / "report",
    )
    payload = json.loads(reports["json"].read_text(encoding="utf-8"))
    assert payload["metadata"]["synthetic"] is True
    assert any("Synthetic data" in item for item in payload["limitations"])
