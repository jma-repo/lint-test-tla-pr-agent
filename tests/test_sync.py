"""The incremental sync, including the schedules TLC found in spec/WatermarkSync.tla."""

from conversion import sync
from conversion.pipeline import connect


def source():
    conn = connect()
    sync.create_tables(conn)
    return conn


def test_only_committed_changes_are_copied():
    conn = source()
    sync.begin_change(conn, "c1", now=0)
    sync.begin_change(conn, "c2", now=0)
    sync.commit_change(conn, "c1")
    sync.pull(conn, now=1)
    assert sync.synced(conn) == {"c1"}


def late_commit(conn, pull):
    """Begin(c1) -> Tick -> Begin(c2) -> Commit(c2) -> Pull -> Commit(c1), then pull again."""
    sync.begin_change(conn, "c1", now=0)
    sync.begin_change(conn, "c2", now=1)
    sync.commit_change(conn, "c2")
    pull(1)
    sync.commit_change(conn, "c1")
    pull(2)
    return sync.synced(conn)


def test_newest_timestamp_loses_a_change_that_commits_late():
    conn = source()
    assert late_commit(conn, lambda now: sync.pull_lookback(conn, lag=0)) == {"c2"}


def test_a_lag_as_long_as_the_transaction_is_still_too_short():
    conn = source()
    assert late_commit(conn, lambda now: sync.pull_lookback(conn, lag=1)) == {"c2"}


def test_a_longer_lag_is_enough_for_this_transaction():
    conn = source()
    assert late_commit(conn, lambda now: sync.pull_lookback(conn, lag=2)) == {"c1", "c2"}


def test_safe_watermark_loses_nothing():
    conn = source()
    assert late_commit(conn, lambda now: sync.pull(conn, now)) == {"c1", "c2"}


def test_safe_watermark_waits_for_a_change_in_the_same_tick():
    """Begin(c1) -> Commit(c1) -> Begin(c2) -> Pull -> Commit(c2), all in tick 0"""
    conn = source()
    sync.begin_change(conn, "c1", now=0)
    sync.commit_change(conn, "c1")
    sync.pull(conn, now=0)
    sync.begin_change(conn, "c2", now=0)
    sync.commit_change(conn, "c2")
    sync.pull(conn, now=1)
    assert sync.synced(conn) == {"c1", "c2"}


def test_pulling_an_empty_source_is_fine():
    conn = source()
    sync.pull(conn, now=0)
    sync.pull_lookback(conn, lag=0)
    assert sync.synced(conn) == set()


def test_the_watermark_waits_for_the_oldest_of_several_open_changes():
    """Added after tools/mutate.py showed that waiting for the youngest went unnoticed."""
    conn = source()
    sync.begin_change(conn, "c1", now=0)
    sync.begin_change(conn, "c2", now=5)
    sync.pull(conn, now=9)
    sync.commit_change(conn, "c1")
    sync.pull(conn, now=10)
    assert sync.synced(conn) == {"c1"}


def test_lookback_remembers_the_newest_timestamp():
    conn = source()
    for change_id, now in (("c1", 3), ("c2", 7)):
        sync.begin_change(conn, change_id, now)
        sync.commit_change(conn, change_id)
    sync.pull_lookback(conn, lag=0)
    assert sync.watermark(conn) == 7
