"""Incremental sync: after the first load, copy only what changed since last time.

A real database hides rows of open transactions. SQLite allows one writer at a time, so
the practice source marks them with is_committed instead, and pull() never copies them.
"""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript((ROOT / "sql/sync_schema.sql").read_text(encoding="utf-8"))


def begin_change(conn: sqlite3.Connection, change_id: str, now: int) -> None:
    """The source application stamps the row when it writes it, not when it commits."""
    conn.execute(
        "INSERT INTO source_change (change_id, updated_at) VALUES (?, ?)", (change_id, now)
    )


def commit_change(conn: sqlite3.Connection, change_id: str) -> None:
    conn.execute("UPDATE source_change SET is_committed = 1 WHERE change_id = ?", (change_id,))


def pull(conn: sqlite3.Connection, now: int) -> None:
    """Copy committed changes above the watermark, then move the watermark.

    The watermark stops below the oldest change that is still open, and below the current
    tick, because a row with such a timestamp can still appear.
    This is the "safe" mode in spec/WatermarkSync.tla.
    """
    conn.execute("BEGIN IMMEDIATE")
    copy_changes(conn, above=watermark(conn))
    oldest_open = conn.execute(
        "SELECT MIN(updated_at) FROM source_change WHERE is_committed = 0"
    ).fetchone()[0]
    limit = now if oldest_open is None else min(now, oldest_open)
    conn.execute("UPDATE sync_state SET watermark = ?", (limit - 1,))
    conn.execute("COMMIT")


def pull_lookback(conn: sqlite3.Connection, lag: int) -> None:
    """The popular version: remember the newest timestamp, re-read a little before it.

    Right only while every source transaction is shorter than the lag. A lag of 0 is the
    naive version. For lesson 4, not for real use.
    """
    conn.execute("BEGIN IMMEDIATE")
    copy_changes(conn, above=watermark(conn) - lag)
    newest = conn.execute(
        "SELECT MAX(updated_at) FROM source_change WHERE is_committed = 1"
    ).fetchone()[0]
    if newest is not None:
        conn.execute("UPDATE sync_state SET watermark = ?", (newest,))
    conn.execute("COMMIT")


def watermark(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT watermark FROM sync_state").fetchone()[0]


def copy_changes(conn: sqlite3.Connection, above: int) -> None:
    """Copying the same change twice is harmless: change_id is the key."""
    conn.execute(
        """
        INSERT INTO synced_change (change_id)
        SELECT change_id FROM source_change WHERE is_committed = 1 AND updated_at > ?
        ON CONFLICT (change_id) DO NOTHING
        """,
        (above,),
    )


def synced(conn: sqlite3.Connection) -> set[str]:
    return {row[0] for row in conn.execute("SELECT change_id FROM synced_change")}
