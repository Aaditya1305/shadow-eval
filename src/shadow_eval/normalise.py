"""Configurable normalisers for action types, targets and fields.

Every string passes through a digit conversion first so Bangla
(০-৯), Arabic-Indic (٠-٩) and extended Arabic-Indic (۰-۹) digits become
ASCII digits. Normalisers are deliberately conservative: the goal is stable
comparison, not semantic rewriting.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

from shadow_eval.config import FieldRule, NormalizerConfig
from shadow_eval.models import Action, Scalar

_BENGALI_ZERO = ord("০")
_ARABIC_INDIC_ZERO = ord("٠")
_EXTENDED_ARABIC_INDIC_ZERO = ord("۰")

_DIGIT_TRANSLATION = str.maketrans(
    {
        **{chr(_BENGALI_ZERO + i): str(i) for i in range(10)},
        **{chr(_ARABIC_INDIC_ZERO + i): str(i) for i in range(10)},
        **{chr(_EXTENDED_ARABIC_INDIC_ZERO + i): str(i) for i in range(10)},
        "\u066b": ".",  # Arabic decimal separator
        "\u066c": ",",  # Arabic thousands separator
    }
)

_WHITESPACE_RE = re.compile(r"\s+")
_CURRENCY_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_NON_DIGIT_RE = re.compile(r"\D")

_DATE_FORMATS = ("%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y")


def convert_digits(value: str) -> str:
    """Convert non-ASCII decimal digits to ASCII without touching other text."""

    return value.translate(_DIGIT_TRANSLATION)


def _stringify(value: Scalar) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _collapse(value: str) -> str:
    return _WHITESPACE_RE.sub(" ", value).strip()


def normalise_text(value: Scalar) -> str:
    return _collapse(unicodedata.normalize("NFC", convert_digits(_stringify(value))))


def normalise_identifier(value: Scalar) -> str:
    return normalise_text(value).lower()


def normalise_currency(value: Scalar) -> str:
    raw = normalise_text(value).replace("\u00a0", " ")
    raw = raw.replace(",", "")
    match = _CURRENCY_NUMBER_RE.search(raw)
    if match is None:
        return raw.lower()
    return f"{float(match.group()):.2f}"


def normalise_phone(value: Scalar) -> str:
    raw = normalise_text(value)
    digits = _NON_DIGIT_RE.sub("", raw)
    return digits or raw.lower()


def normalise_date(value: Scalar) -> str:
    raw = normalise_text(value)
    if not raw:
        return raw
    iso_candidate = raw.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(iso_candidate)
    except ValueError:
        parsed = None
    if parsed is not None:
        if parsed.time() == datetime.min.time():
            return parsed.date().isoformat()
        return parsed.isoformat()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()  # noqa: DTZ007
        except ValueError:
            continue
    return raw.lower()


def normalise_number(value: Scalar) -> int | float | str:
    raw = normalise_text(value)
    if not raw:
        return raw
    try:
        number = float(raw)
    except ValueError:
        return raw
    return int(number) if number.is_integer() else number


def normalise_email(value: Scalar) -> str:
    return normalise_text(value).lower()


def normalise_digits(value: Scalar) -> str:
    return normalise_text(value)


NORMALIZERS = {
    "text": normalise_text,
    "identifier": normalise_identifier,
    "lower": normalise_identifier,
    "currency": normalise_currency,
    "phone": normalise_phone,
    "date": normalise_date,
    "number": normalise_number,
    "email": normalise_email,
    "digits": normalise_digits,
}


def normalise_scalar(value: Scalar, rule: FieldRule) -> Scalar:
    """Apply a field rule to one scalar value."""

    if value is None:
        return None
    if isinstance(value, bool) and rule.normalizer == "number":
        return normalise_text(value)
    return NORMALIZERS[rule.normalizer](value)


def normalise_action(action: Action, config: NormalizerConfig) -> Action:
    """Return a copy of ``action`` with normalised type, target, fields and timestamp."""

    fields = {
        key: normalise_scalar(value, config.fields.get(key, config.unknown_field))
        for key, value in action.fields.items()
    }
    return action.model_copy(
        update={
            "action_type": str(
                normalise_scalar(action.action_type, config.action_type) or ""
            ),
            "target": str(normalise_scalar(action.target, config.target) or ""),
            "fields": fields,
            "timestamp": normalise_date(action.timestamp) if action.timestamp else None,
        }
    )


def normalise_actions(actions: list[Action], config: NormalizerConfig) -> list[Action]:
    return [normalise_action(action, config) for action in actions]


def date_distance_days(left: str, right: str) -> float | None:
    """Distance in days between two normalised date/datetime strings."""

    def as_date(value: str) -> date | None:
        try:
            return datetime.fromisoformat(value).date()
        except ValueError:
            try:
                return date.fromisoformat(value)
            except ValueError:
                return None

    left_date = as_date(left)
    right_date = as_date(right)
    if left_date is None or right_date is None:
        return None
    return float(abs((left_date - right_date).days))
