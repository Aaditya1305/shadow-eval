from __future__ import annotations

from shadow_eval.redact import EMAIL_TOKEN, PHONE_TOKEN, redact_data, redact_text


def test_redacts_email() -> None:
    assert redact_text("contact alice@example.com now") == f"contact {EMAIL_TOKEN} now"


def test_redacts_international_and_plain_phones() -> None:
    assert redact_text("call +1 (555) 123-4567") == f"call {PHONE_TOKEN}"
    assert redact_text("call 5551234567") == f"call {PHONE_TOKEN}"
    assert redact_text("call 01712-345678") == f"call {PHONE_TOKEN}"


def test_does_not_redact_iso_dates_or_amounts() -> None:
    assert redact_text("due 2026-12-03") == "due 2026-12-03"
    assert redact_text("amount 1234.50") == "amount 1234.50"
    assert redact_text("case-000123") == "case-000123"


def test_does_not_redact_iso_datetimes() -> None:
    for value in (
        "2026-12-02T20:18:54+00:00",
        "2026-12-02T20:18:54.123456Z",
        "2026-12-02 20:18:54",
        "generated 2026-12-02T20:18:54.123456+00:00 by tool",
    ):
        assert redact_text(value) == value


def test_redacts_nested_structures() -> None:
    data = {
        "email": "a@b.co",
        "items": [{"phone": "+880 1712 345678"}, "plain"],
        "count": 3,
    }
    redacted = redact_data(data)
    assert redacted["email"] == EMAIL_TOKEN
    assert redacted["items"][0]["phone"] == PHONE_TOKEN
    assert redacted["count"] == 3
    assert redacted["items"][1] == "plain"
