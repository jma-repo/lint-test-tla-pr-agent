"""Whole-pipeline tests: does everything that went in come out, exactly once?"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from conversion import loader
from conversion.pipeline import connect, reconcile, run, stage

rows = st.fixed_dictionaries(
    {
        "batch_id": st.just("B1"),
        "legacy_id": st.integers(1, 10**6).map(str),
        "account_no": st.sampled_from(["00012345", "bad"]),
        "invoice_date": st.sampled_from(["01/15/2026", "02/30/2026"]),
        "amount": st.integers(0, 10**7).map(lambda cents: f"{cents // 100}.{cents % 100:02d}"),
        "status_code": st.sampled_from("POVX"),
    }
)


def one_batch(amount="10.00"):
    row = {
        "batch_id": "B1",
        "legacy_id": "1",
        "account_no": "00012345",
        "invoice_date": "01/15/2026",
        "amount": amount,
        "status_code": "P",
    }
    conn = connect()
    stage(
        conn,
        [row],
        [{"batch_id": "B1", "row_count": "1", "amount_total": "10.00"}],
        [{"account_no": "00012345", "amount_total": "10.00"}],
    )
    return conn


def test_sample_data_reconciles():
    conn = connect()
    batches, problems = run(conn)
    assert problems == []
    assert len(batches) == 3
    assert conn.execute("SELECT COUNT(*) FROM rejected_invoice").fetchone()[0] == 2


def test_reconcile_notices_a_wrong_amount():
    conn = one_batch(amount="10.01")
    loader.commit_batch(conn, loader.claim(conn, "w1", now=0))
    assert reconcile(conn)[1] == [
        "B1: amount is off by 1 cents",
        "account 00012345: amount is off by 1 cents",
    ]


def test_money_on_the_wrong_account_is_noticed_although_the_batch_adds_up():
    conn = one_batch()
    conn.execute("UPDATE stg_invoice SET account_no = '00099999'")
    loader.commit_batch(conn, loader.claim(conn, "w1", now=0))
    assert reconcile(conn)[1] == [
        "account 00012345: amount is off by -1000 cents",
        "account 00099999: amount is off by 1000 cents",
    ]


def test_reconcile_notices_a_batch_that_never_loaded():
    assert reconcile(one_batch())[1] != []


@given(st.lists(rows, max_size=20, unique_by=lambda row: row["legacy_id"]))
def test_no_row_is_lost_or_invented(staged):
    conn = connect()
    total = {"batch_id": "B1", "row_count": str(len(staged)), "amount_total": "0"}
    stage(conn, staged, [total], [])
    loader.commit_batch(conn, loader.claim(conn, "w1", now=0))
    landed = conn.execute(
        "SELECT legacy_id FROM invoice UNION ALL SELECT legacy_id FROM rejected_invoice"
    ).fetchall()
    assert sorted(r["legacy_id"] for r in landed) == sorted(r["legacy_id"] for r in staged)


def test_crash_in_the_middle_of_a_load_leaves_nothing_behind(monkeypatch):
    conn = one_batch()
    batch_id = loader.claim(conn, "w1", now=0)

    def crash(row):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(loader, "convert_row", crash)
        with pytest.raises(KeyboardInterrupt):
            loader.commit_batch(conn, batch_id)
    assert conn.execute("SELECT COUNT(*) FROM invoice").fetchone()[0] == 0
    assert loader.claim(conn, "w2", now=loader.LEASE_SECONDS) == "B1"
    assert loader.commit_batch(conn, "B1")
    assert reconcile(conn)[1] == []


def test_a_batch_is_not_taken_away_while_its_lease_is_running():
    """Added after tools/mutate.py showed that a lease expiring at once went unnoticed."""
    conn = one_batch()
    assert loader.claim(conn, "w1", now=100) == "B1"
    assert loader.claim(conn, "w2", now=100 + loader.LEASE_SECONDS - 1) is None
    assert loader.claim(conn, "w2", now=100 + loader.LEASE_SECONDS) == "B1"
