"""Claim batches and load them. This is the only module allowed to write to invoice."""

import sqlite3

from conversion.transform import RejectedRow, convert_row, parse_amount

LEASE_SECONDS = 60


def claim(conn: sqlite3.Connection, worker: str, now: int) -> str | None:
    """Take a pending batch, or one whose worker let its lease run out."""
    conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        """
        SELECT batch_id FROM batch_control
        WHERE state = 'pending' OR (state = 'claimed' AND lease_until <= ?)
        ORDER BY batch_id LIMIT 1
        """,
        (now,),
    ).fetchone()
    if row is not None:
        conn.execute(
            """
            UPDATE batch_control SET state = 'claimed', owner = ?, lease_until = ?
            WHERE batch_id = ?
            """,
            (worker, now + LEASE_SECONDS, row["batch_id"]),
        )
    conn.execute("COMMIT")
    return None if row is None else row["batch_id"]


def write_rows(conn: sqlite3.Connection, batch_id: str) -> None:
    """Convert and insert every staged row. The caller owns the transaction."""
    staged = conn.execute("SELECT * FROM stg_invoice WHERE batch_id = ?", (batch_id,)).fetchall()
    for row in map(dict, staged):
        try:
            invoice = convert_row(row)
        except RejectedRow as error:
            conn.execute(
                "INSERT INTO rejected_invoice VALUES (?, ?, ?, ?, ?)",
                (
                    batch_id,
                    row["legacy_id"],
                    row["account_no"],
                    str(error),
                    readable_amount(row["amount"]),
                ),
            )
            continue
        conn.execute(
            """
            INSERT INTO invoice
            (batch_id, legacy_id, account_no, invoice_date, amount_cents, invoice_status)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                invoice.legacy_id,
                invoice.account_no,
                invoice.invoice_date,
                invoice.amount_cents,
                invoice.status,
            ),
        )


def readable_amount(raw: str) -> int | None:
    try:
        return parse_amount(raw)
    except RejectedRow:
        return None


def commit_batch(conn: sqlite3.Connection, batch_id: str) -> bool:
    """Load the rows and mark the batch done in one transaction.

    Returns False, and writes nothing, when another worker already finished the batch.
    This is the "guarded" mode in spec/BatchLoad.tla.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        won = conn.execute(
            "UPDATE batch_control SET state = 'done' WHERE batch_id = ? AND state = 'claimed'",
            (batch_id,),
        ).rowcount
        if won:
            write_rows(conn, batch_id)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return bool(won)
