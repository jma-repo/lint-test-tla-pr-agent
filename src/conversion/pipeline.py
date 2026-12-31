"""Set up a database, stage the legacy files, load every batch, reconcile."""

import csv
import sqlite3
from decimal import Decimal
from pathlib import Path

from conversion.loader import claim, commit_batch

ROOT = Path(__file__).resolve().parents[2]


def connect(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn


def stage(
    conn: sqlite3.Connection,
    rows: list[dict[str, str]],
    totals: list[dict[str, str]],
    accounts: list[dict[str, str]],
) -> None:
    """Create the tables, copy the legacy rows in untouched, and store the legacy totals."""
    conn.executescript((ROOT / "sql/schema.sql").read_text(encoding="utf-8"))
    conn.executemany(
        """
        INSERT INTO stg_invoice VALUES
        (:batch_id, :legacy_id, :account_no, :invoice_date, :amount, :status_code)
        """,
        rows,
    )
    for total in totals:
        conn.execute(
            "INSERT INTO control_total VALUES (?, ?, ?)",
            (total["batch_id"], int(total["row_count"]), control_cents(total["amount_total"])),
        )
        conn.execute(
            "INSERT INTO batch_control (batch_id, state) VALUES (?, 'pending')",
            (total["batch_id"],),
        )
    for account in accounts:
        conn.execute(
            "INSERT INTO control_account VALUES (?, ?)",
            (account["account_no"], control_cents(account["amount_total"])),
        )


def control_cents(plain: str) -> int:
    """'-12.35' -> -1235. Not parse_amount: a check must not share code with what it checks."""
    return int(Decimal(plain) * 100)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def reconcile(conn: sqlite3.Connection) -> tuple[list[dict], list[str]]:
    """Compare what landed with the legacy system's own control totals."""
    query = (ROOT / "sql/reconcile.sql").read_text(encoding="utf-8")
    batches = [dict(row) for row in conn.execute(query)]
    problems = []
    for batch in batches:
        name = batch["batch_id"]
        if batch["actual_rows"] != batch["expected_rows"]:
            problems.append(f"{name}: {batch['expected_rows']} rows in, {batch['actual_rows']} out")
        if batch["distinct_rows"] != batch["actual_rows"]:
            problems.append(f"{name}: the same legacy_id landed more than once")
        if batch["actual_cents"] != batch["expected_cents"]:
            gap = batch["actual_cents"] - batch["expected_cents"]
            problems.append(f"{name}: amount is off by {gap} cents")
    by_account = (ROOT / "sql/reconcile_accounts.sql").read_text(encoding="utf-8")
    for account in conn.execute(by_account):
        gap = account["actual_cents"] - account["expected_cents"]
        problems.append(f"account {account['account_no']}: amount is off by {gap} cents")
    return batches, problems


def run(conn: sqlite3.Connection) -> tuple[list[dict], list[str]]:
    data = ROOT / "data"
    stage(
        conn,
        read_csv(data / "legacy_invoices.csv"),
        read_csv(data / "control_totals.csv"),
        read_csv(data / "control_accounts.csv"),
    )
    while (batch_id := claim(conn, "worker-1", now=0)) is not None:
        commit_batch(conn, batch_id)
    return reconcile(conn)
