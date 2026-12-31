"""Turn one raw legacy row into one clean row, or raise RejectedRow."""

import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

STATUS = {"P": "paid", "O": "open", "V": "void"}
AMOUNT = re.compile(r"\$?((?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)")
ACCOUNT = re.compile(r"[0-9]{8}")


class RejectedRow(ValueError):
    """The row cannot be converted. The message says why."""


@dataclass(frozen=True)
class Invoice:
    legacy_id: str
    account_no: str
    invoice_date: str
    amount_cents: int
    status: str


def parse_amount(raw: str) -> int:
    """'$1,234.50' -> 123450 and '(45.00)' -> -4500 (accounting style negative)."""
    text = raw.strip()
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    match = AMOUNT.fullmatch(text)
    if match is None:
        raise RejectedRow(f"bad amount: {raw!r}")
    cents = int(Decimal(match.group(1).replace(",", "")) * 100)
    return -cents if negative else cents


def parse_date(raw: str) -> str:
    """'01/15/2026' -> '2026-01-15'."""
    try:
        return datetime.strptime(raw.strip(), "%m/%d/%Y").date().isoformat()
    except ValueError as error:
        raise RejectedRow(f"bad date: {raw!r}") from error


def convert_row(row: dict[str, str]) -> Invoice:
    account_no = row["account_no"].strip()
    if ACCOUNT.fullmatch(account_no) is None:
        raise RejectedRow(f"bad account: {account_no!r}")
    if row["status_code"] not in STATUS:
        raise RejectedRow(f"unknown status: {row['status_code']!r}")
    return Invoice(
        legacy_id=row["legacy_id"],
        account_no=account_no,
        invoice_date=parse_date(row["invoice_date"]),
        amount_cents=parse_amount(row["amount"]),
        status=STATUS[row["status_code"]],
    )
