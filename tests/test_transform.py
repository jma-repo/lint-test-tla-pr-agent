"""Example tests: the cases somebody thought of. Property tests: thousands nobody did."""

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from conversion.transform import RejectedRow, convert_row, parse_amount, parse_date


@pytest.mark.parametrize(
    ("raw", "cents"),
    [("1,234.50", 123450), ("$89.99", 8999), ("(45.00)", -4500), ("0.29", 29), ("7", 700)],
)
def test_amount_examples(raw, cents):
    assert parse_amount(raw) == cents


@pytest.mark.parametrize("raw", ["", "abc", "1.234", "1,23.00", "(5.00", "NaN", "--5"])
def test_unreadable_amount_is_rejected(raw):
    with pytest.raises(RejectedRow):
        parse_amount(raw)


@given(st.integers(min_value=-(10**12), max_value=10**12))
def test_any_amount_survives_the_round_trip(cents):
    text = f"{abs(cents) // 100:,}.{abs(cents) % 100:02d}"
    assert parse_amount(f"({text})" if cents < 0 else text) == cents


@given(st.dates(min_value=date(1900, 1, 1)))
def test_any_real_date_survives_the_round_trip(day):
    assert parse_date(day.strftime("%m/%d/%Y")) == day.isoformat()


def test_leading_zeros_in_the_account_are_kept():
    row = {
        "legacy_id": "1",
        "account_no": "00012345",
        "invoice_date": "01/15/2026",
        "amount": "1.00",
        "status_code": "P",
    }
    assert convert_row(row).account_no == "00012345"
