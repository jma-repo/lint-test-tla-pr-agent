"""Bad schedules TLC found in spec/BatchLoad.tla, replayed against the real Python.

TLC only checks the model. These tests are what ties the model to the code.
"""

from conversion import loader, unsafe_loaders
from conversion.loader import LEASE_SECONDS
from conversion.pipeline import reconcile
from tests.test_pipeline import one_batch


def copies(conn):
    return conn.execute("SELECT COUNT(*) FROM invoice").fetchone()[0]


def test_naive_counterexample_really_duplicates_rows():
    """Claim -> NaiveWrite -> Crash -> Claim -> NaiveWrite"""
    conn = one_batch()
    unsafe_loaders.naive_write(conn, loader.claim(conn, "w1", now=0))
    unsafe_loaders.naive_write(conn, loader.claim(conn, "w1", now=LEASE_SECONDS))
    assert copies(conn) == 2


def test_atomic_counterexample_really_duplicates_rows():
    """Claim(w1) -> w1 stalls, Claim(w2) -> AtomicCommit(w1) -> AtomicCommit(w2)"""
    conn = one_batch()
    stalled = loader.claim(conn, "w1", now=0)
    second = loader.claim(conn, "w2", now=LEASE_SECONDS)
    unsafe_loaders.atomic_commit(conn, stalled)
    unsafe_loaders.atomic_commit(conn, second)
    assert copies(conn) == 2


def test_guarded_loader_survives_a_stalled_worker_waking_up_last():
    conn = one_batch()
    stalled = loader.claim(conn, "w1", now=0)
    assert loader.commit_batch(conn, loader.claim(conn, "w2", now=LEASE_SECONDS))
    assert not loader.commit_batch(conn, stalled)
    assert copies(conn) == 1
    assert reconcile(conn)[1] == []


def test_guarded_loader_survives_a_stalled_worker_waking_up_first():
    """Exactly the schedule that breaks the atomic mode, against the loader we ship."""
    conn = one_batch()
    stalled = loader.claim(conn, "w1", now=0)
    second = loader.claim(conn, "w2", now=LEASE_SECONDS)
    assert loader.commit_batch(conn, stalled)
    assert not loader.commit_batch(conn, second)
    assert copies(conn) == 1
