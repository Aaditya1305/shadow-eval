from __future__ import annotations

import pytest

from shadow_eval.config import FieldRule, NormalizerConfig
from shadow_eval.models import Action, Source
from shadow_eval.normalise import (
    convert_digits,
    date_distance_days,
    normalise_action,
    normalise_currency,
    normalise_date,
    normalise_identifier,
    normalise_phone,
    normalise_scalar,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("০১২৩৪৫৬৭৮৯", "0123456789"),
        ("٠١٢٣٤٥٦٧٨٩", "0123456789"),
        ("۰۱۲۳۴۵۶۷۸۹", "0123456789"),
        ("Ticket ১২৩", "Ticket 123"),
        ("١٢٣٫٤٥", "123.45"),
    ],
)
def test_convert_digits(raw: str, expected: str) -> None:
    assert convert_digits(raw) == expected


def test_identifier_trims_and_lowercases() -> None:
    assert normalise_identifier("  ReFund  ") == "refund"
    assert normalise_identifier("Order  123") == "order 123"


def test_currency_canonicalises_symbols_commas_and_bangla_digits() -> None:
    assert normalise_currency("$1,234.5") == "1234.50"
    assert normalise_currency("৳৫০০") == "500.00"
    assert normalise_currency("EUR 12") == "12.00"
    assert normalise_currency("unknown") == "unknown"


def test_phone_keeps_digits_only() -> None:
    assert normalise_phone("+1 (555) 123-4567") == "15551234567"
    assert normalise_phone("০১৭১২-৩৪৫৬৭৮") == "01712345678"


def test_date_normalises_common_formats() -> None:
    assert normalise_date("2026/12/03") == "2026-12-03"
    assert normalise_date("03-12-2026") == "2026-12-03"
    assert normalise_date("2026-12-03T10:30:00Z") == "2026-12-03T10:30:00+00:00"
    assert normalise_date("3 December 2026") == "3 december 2026"


def test_date_distance() -> None:
    assert date_distance_days("2026-12-01", "2026-12-03") == 2.0
    assert date_distance_days("2026-12-01T10:00:00", "2026-12-03T09:00:00") == 2.0
    assert date_distance_days("not-a-date", "2026-12-03") is None


def test_number_normaliser() -> None:
    rule = FieldRule(normalizer="number")
    assert normalise_scalar("42", rule) == 42
    assert normalise_scalar("4.5", rule) == 4.5
    assert normalise_scalar("n/a", rule) == "n/a"


def test_normalise_action_uses_per_field_rules() -> None:
    config = NormalizerConfig(
        fields={
            "amount": FieldRule(normalizer="currency"),
            "text": FieldRule(normalizer="text", free_text=True),
            "phone": FieldRule(normalizer="phone"),
        }
    )
    action = Action(
        case_id="CASE-1",
        source=Source.AGENT,
        action_type=" REFUND ",
        target=" Order-9 ",
        fields={
            "amount": "৳১,২০০.৫",
            "text": "  Thanks   for waiting ",
            "phone": "+880 1712-345678",
            "note": "  hello  ",
        },
        timestamp="2026/12/03",
    )
    normalised = normalise_action(action, config)
    assert normalised.action_type == "refund"
    assert normalised.target == "order-9"
    assert normalised.fields == {
        "amount": "1200.50",
        "text": "Thanks for waiting",
        "phone": "8801712345678",
        "note": "hello",
    }
    assert normalised.timestamp == "2026-12-03"
    assert normalised.raw == action.raw


def test_unknown_normalizer_is_rejected() -> None:
    with pytest.raises(ValueError):
        FieldRule(normalizer="does-not-exist")
