"""Judge interfaces.

``NullJudge`` is the default and never invents a semantic verdict: free-text
differences become ``unjudged`` and do not count as matches. ``LLMJudge`` is
optional and talks to an OpenAI-compatible chat-completions endpoint using
standard-library HTTP. ``DemoJudge`` is a deterministic, offline heuristic used
only by the synthetic demo; it is not a general-purpose judge.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
import warnings
from typing import Protocol, runtime_checkable

from shadow_eval.exceptions import JudgeError

_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "been",
    "by",
    "for",
    "from",
    "has",
    "have",
    "i",
    "in",
    "is",
    "it",
    "its",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "we",
    "were",
    "will",
    "with",
    "your",
}


@runtime_checkable
class Judge(Protocol):
    name: str
    model_name: str | None

    def same_meaning(self, field: str, left: str, right: str) -> bool | None:
        """Return True/False, or None when the judge cannot decide."""


class NullJudge:
    name = "null"
    model_name = None

    def same_meaning(self, field: str, left: str, right: str) -> bool | None:
        return None


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in _STOPWORDS
    }


class DemoJudge:
    """Deterministic token-overlap judge for the synthetic helpdesk demo only.

    It exists so the demo can exercise the ``equivalent`` label offline. Do not
    use it to make decisions about real agent output.
    """

    name = "demo-heuristic-v1"
    model_name = "demo-heuristic-v1"

    def __init__(self, threshold: float = 0.6) -> None:
        self.threshold = threshold
        self._cache: dict[tuple[str, str, str], bool] = {}

    def same_meaning(self, field: str, left: str, right: str) -> bool | None:
        key = (field, left, right)
        if key in self._cache:
            return self._cache[key]
        left_tokens = _tokens(left)
        right_tokens = _tokens(right)
        if not left_tokens or not right_tokens:
            result = False
        else:
            overlap = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
            result = overlap >= self.threshold
        self._cache[key] = result
        return result


class LLMJudge:
    """OpenAI-compatible judge configured from environment variables.

    Reads ``SHADOW_EVAL_JUDGE_BASE_URL`` (fallback ``OPENAI_BASE_URL``),
    ``SHADOW_EVAL_JUDGE_API_KEY`` (fallback ``OPENAI_API_KEY``) and
    ``SHADOW_EVAL_JUDGE_MODEL`` (fallback ``OPENAI_MODEL``).
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.model_name = model
        self.name = f"llm:{model}"
        self.timeout = timeout
        self._cache: dict[tuple[str, str, str], bool] = {}

    @classmethod
    def from_env(cls) -> LLMJudge:
        base_url = os.environ.get("SHADOW_EVAL_JUDGE_BASE_URL") or os.environ.get(
            "OPENAI_BASE_URL"
        )
        api_key = os.environ.get("SHADOW_EVAL_JUDGE_API_KEY") or os.environ.get(
            "OPENAI_API_KEY"
        )
        model = os.environ.get("SHADOW_EVAL_JUDGE_MODEL") or os.environ.get("OPENAI_MODEL")
        missing = [
            name
            for name, value in (
                ("SHADOW_EVAL_JUDGE_BASE_URL/OPENAI_BASE_URL", base_url),
                ("SHADOW_EVAL_JUDGE_API_KEY/OPENAI_API_KEY", api_key),
                ("SHADOW_EVAL_JUDGE_MODEL/OPENAI_MODEL", model),
            )
            if not value
        ]
        if missing:
            raise JudgeError("LLM judge is missing environment variable(s): " + ", ".join(missing))
        timeout = float(os.environ.get("SHADOW_EVAL_JUDGE_TIMEOUT", "30"))
        return cls(base_url=base_url, api_key=api_key, model=model, timeout=timeout)

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def _request(self, field: str, left: str, right: str) -> bool:
        prompt = (
            "You compare two values from the same field of two actions performed on "
            "the same case. Decide whether they have the same operational meaning. "
            "Ignore tone and phrasing. Return JSON only: {\"same_meaning\": true|false}.\n\n"
            f"Field: {field}\nValue A: {left}\nValue B: {right}"
        )
        payload = {
            "model": self.model_name,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a strict evaluator. Reply with JSON only.",
                },
                {"role": "user", "content": prompt},
            ],
        }
        request = urllib.request.Request(
            self._endpoint(),
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise JudgeError(f"judge request failed: {exc}") from exc

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise JudgeError("judge response did not contain choices[0].message.content") from exc
        text = str(content).strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise JudgeError(f"judge did not return JSON: {text[:200]!r}") from exc
        if isinstance(parsed, bool):
            return parsed
        if not isinstance(parsed, dict) or "same_meaning" not in parsed:
            raise JudgeError(f"judge JSON lacks same_meaning: {parsed!r}")
        return bool(parsed["same_meaning"])

    def same_meaning(self, field: str, left: str, right: str) -> bool | None:
        key = (field, left, right)
        if key not in self._cache:
            self._cache[key] = self._request(field, left, right)
        return self._cache[key]


def judge_warnings(judge: Judge, agent_model: str | None) -> list[str]:
    """Loud warnings required when judge/agent model identity is risky."""

    if isinstance(judge, NullJudge):
        return []
    messages: list[str] = []
    if not agent_model:
        messages.append(
            "JUDGE MODEL RISK: the agent model is unknown, so shadow-eval cannot "
            "verify that the judge differs from the agent model."
        )
    elif judge.model_name and judge.model_name == agent_model:
        messages.append(
            f"JUDGE MODEL RISK: judge model {judge.model_name!r} is the same as the "
            "agent model; self-judging inflates agreement."
        )
    for message in messages:
        warnings.warn(message, UserWarning, stacklevel=2)
    return messages
