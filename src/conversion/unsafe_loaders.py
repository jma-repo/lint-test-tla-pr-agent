"""Two plausible but broken ways to finish a batch. For lesson 3 only, never for real use."""

import sqlite3

from conversion.loader import write_rows


def naive_write(conn: sqlite3.Connection, batch_id: str) -> None:
    """Step 1 of the "naive" mode: the rows land in their own transaction."""
    conn.execute("BEGIN IMMEDIATE")
    write_rows(conn, batch_id)
    conn.execute("COMMIT")


def naive_mark(conn: sqlite3.Connection, batch_id: str) -> None:
    """Step 2 of the "naive" mode: a crash before this line loses the bookkeeping."""
    conn.execute("UPDATE batch_control SET state = 'done' WHERE batch_id = ?", (batch_id,))


def atomic_commit(conn: sqlite3.Connection, batch_id: str) -> None:
    """The "atomic" mode: one transaction, but nobody checks if the batch is already done."""
    conn.execute("BEGIN IMMEDIATE")
    write_rows(conn, batch_id)
    conn.execute("UPDATE batch_control SET state = 'done' WHERE batch_id = ?", (batch_id,))
    conn.execute("COMMIT")
