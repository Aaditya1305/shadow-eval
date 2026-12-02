"""Best-effort PII redaction for reports.

Redaction is applied to every string in the report payload, including raw input
records when they are present. It is a safety net, not a guarantee: unusual
formats can evade pattern matching.
"""

from __future__ import annotations

import re
from typing import Any

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_CANDIDATE_RE = re.compile(r"(?<![\w])\+?\d[\d\s().-]{5,}\d(?![\w])")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DIGITS_RE = re.compile(r"\D")

EMAIL_TOKEN = "[REDACTED_EMAIL]"
PHONE_TOKEN = "[REDACTED_PHONE]"


def _replace_phone(match: re.Match[str]) -> str:
    text = match.group(0)
    digits = DIGITS_RE.sub("", text)
    if len(digits) < 7 or len(digits) > 15:
        return text
    if ISO_DATE_RE.match(text.strip()):
        return text
    return PHONE_TOKEN


def redact_text(value: str) -> str:
    without_email = EMAIL_RE.sub(EMAIL_TOKEN, value)
    return PHONE_CANDIDATE_RE.sub(_replace_phone, without_email)


def redact_data(value: Any) -> Any:
    """Recursively redact strings in dicts/lists without changing keys."""

    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_data(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_data(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_data(item) for item in value)
    return value
