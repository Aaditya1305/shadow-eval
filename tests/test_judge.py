from __future__ import annotations

import pytest

from shadow_eval.exceptions import JudgeError
from shadow_eval.judge import DemoJudge, LLMJudge, NullJudge, judge_warnings


def test_null_judge_returns_unjudged() -> None:
    assert NullJudge().same_meaning("text", "a", "b") is None


def test_demo_judge_is_deterministic_and_thresholded() -> None:
    judge = DemoJudge(threshold=0.6)
    left = "Refund approved for order 123"
    right = "Refund approved for order 123 please wait"
    assert judge.same_meaning("text", left, right) is True
    assert judge.same_meaning("text", left, right) is True
    assert judge.same_meaning("text", "Refund approved", "Database deleted") is False


def test_null_judge_emits_no_compatibility_warning() -> None:
    assert judge_warnings(NullJudge(), None) == []


def test_llm_judge_same_model_warns_loudly() -> None:
    judge = LLMJudge(base_url="http://localhost:1/v1", api_key="x", model="same-model")
    with pytest.warns(UserWarning, match="JUDGE MODEL RISK"):
        messages = judge_warnings(judge, "same-model")
    assert "same as the agent model" in messages[0]


def test_llm_judge_unknown_agent_model_warns() -> None:
    judge = LLMJudge(base_url="http://localhost:1/v1", api_key="x", model="judge-model")
    with pytest.warns(UserWarning, match="agent model is unknown"):
        messages = judge_warnings(judge, None)
    assert len(messages) == 1


def test_different_models_do_not_warn() -> None:
    judge = LLMJudge(base_url="http://localhost:1/v1", api_key="x", model="judge-model")
    assert judge_warnings(judge, "agent-model") == []


def test_llm_judge_from_env_requires_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "SHADOW_EVAL_JUDGE_BASE_URL",
        "OPENAI_BASE_URL",
        "SHADOW_EVAL_JUDGE_API_KEY",
        "OPENAI_API_KEY",
        "SHADOW_EVAL_JUDGE_MODEL",
        "OPENAI_MODEL",
    ):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(JudgeError, match="missing environment"):
        LLMJudge.from_env()
