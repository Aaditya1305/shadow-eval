"""Configurable normalisers for action types, targets and fields.

Every string passes through a digit conversion first so Bangla
(০-৯), Arabic-Indic (٠-٩) and extended Arabic-Indic (۰-۹) digits become
ASCII digits. Normalisers are deliberately conservative: the goal is stable
comparison, not semantic rewriting.
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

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
_NUMBER_TOKEN_RE = re.compile(r"[+-]?\d[\d.,]*")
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


def normalise_field_name(name: str) -> str:
    """Canonical field name used by normalisation and policy lookups."""

    return name.strip().lower()


def _parse_token(token: str, decimal_separator: str | None) -> Decimal | None:
    sign = ""
    if token[:1] in "+-":
        sign = "-" if token[0] == "-" else ""
        token = token[1:]
    if not token or not any(character.isdigit() for character in token):
        return None

    has_dot = "." in token
    has_comma = "," in token
    if has_dot and has_comma:
        decimal = "." if token.rfind(".") > token.rfind(",") else ","
        group = "," if decimal == "." else "."
        number = token.replace(group, "").replace(decimal, ".")
    elif has_comma:
        parts = token.split(",")
        if len(parts) == 2 and len(parts[1]) == 3:
            # A lone comma followed by three digits could be grouping or a
            # decimal separator; callers must choose by configuring one.
            if decimal_separator is None:
                return None
            number = (
                f"{parts[0]}.{parts[1]}"
                if decimal_separator == ","
                else f"{parts[0]}{parts[1]}"
            )
        elif decimal_separator == ",":
            integer, fraction = token.rsplit(",", 1)
            number = f"{integer.replace(',', '')}.{fraction}"
        else:
            number = token.replace(",", "")
    elif has_dot:
        number = token.replace(".", "") if decimal_separator == "," else token
    else:
        number = token

    try:
        value = Decimal(f"{sign}{number}")
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def parse_amount(
    value: object, *, decimal_separator: str | None = None
) -> Decimal | None:
    """Parse one amount, rejecting non-finite, empty and multi-number strings."""

    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value)) if math.isfinite(value) else None

    text = normalise_text(value) if isinstance(value, str) else ""
    if not text:
        return None
    if text.lower().lstrip("+-") in {"nan", "inf", "infinity"}:
        return None
    tokens = _NUMBER_TOKEN_RE.findall(text)
    if len(tokens) != 1:
        return None
    return _parse_token(tokens[0], decimal_separator)


def normalise_currency(
    value: Scalar, *, decimal_separator: str | None = None
) -> str:
    raw = normalise_text(value).replace("\u00a0", " ")
    tokens = _NUMBER_TOKEN_RE.findall(raw)
    parsed = [_parse_token(token, decimal_separator) for token in tokens]
    distinct = {amount for amount in parsed if amount is not None}
    if len(distinct) > 1 or (len(tokens) > 1 and any(item is None for item in parsed)):
        # More than one distinct number: do not silently pick one.
        return raw
    if len(tokens) > 1 and len(distinct) == 1:
        amount = next(iter(distinct))
    else:
        amount = parse_amount(value, decimal_separator=decimal_separator)
    if amount is None:
        return raw
    return f"{amount:.2f}"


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
        number = Decimal(raw)
    except InvalidOperation:
        return raw
    if not number.is_finite():
        return raw
    if number == number.to_integral_value():
        return int(number)
    return float(number)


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
    if rule.normalizer == "currency":
        return normalise_currency(value, decimal_separator=rule.decimal_separator)
    return NORMALIZERS[rule.normalizer](value)


def normalise_case_id(value: Scalar, config: NormalizerConfig) -> str:
    """Normalise one case id with the configured case-id rule."""

    case_id = str(normalise_scalar(value, config.case_id) or "")
    if config.case_id_strip_leading_zeros and case_id.isdigit():
        return case_id.lstrip("0") or "0"
    return case_id


def normalise_action(action: Action, config: NormalizerConfig) -> Action:
    """Return a copy of ``action`` with normalised type, target, fields and timestamp."""

    fields: dict[str, Scalar] = {}
    for key, value in action.fields.items():
        name = normalise_field_name(key)
        fields[name] = normalise_scalar(
            value, config.fields.get(name, config.unknown_field)
        )
    return action.model_copy(
        update={
            "case_id": normalise_case_id(action.case_id, config),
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
