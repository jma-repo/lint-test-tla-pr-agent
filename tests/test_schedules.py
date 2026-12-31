"""Random schedules on the real loader: Hypothesis picks who moves next.

TLC tries every order, on a model. This tries some orders, on the code. The two broken
loaders are here to show that the test can fail.
"""

import pytest
from hypothesis import HealthCheck, settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    invariant,
    precondition,
    rule,
    run_state_machine_as_test,
)

from conversion import loader, unsafe_loaders
from tests.test_pipeline import one_batch

SETTINGS = settings(
    max_examples=200,
    stateful_step_count=12,
    deadline=None,
    report_multiple_bugs=False,
    suppress_health_check=[HealthCheck.too_slow],
)


class Workers(RuleBasedStateMachine):
    """Two workers that may claim, finish, crash or stall in any order."""

    def __init__(self):
        super().__init__()
        self.conn = one_batch()
        self.now = 0
        self.holding = {}

    @precondition(lambda self: len(self.holding) < 2)
    @rule()
    def claim(self):
        worker = "w1" if "w1" not in self.holding else "w2"
        batch_id = loader.claim(self.conn, worker, self.now)
        if batch_id is not None:
            self.holding[worker] = batch_id

    @precondition(lambda self: self.holding)
    @rule(data=st.data())
    def finish(self, data):
        worker = data.draw(st.sampled_from(sorted(self.holding)))
        self.commit(self.holding.pop(worker))

    @precondition(lambda self: self.holding)
    @rule(data=st.data())
    def crash(self, data):
        del self.holding[data.draw(st.sampled_from(sorted(self.holding)))]

    @rule()
    def lease_runs_out(self):
        self.now += loader.LEASE_SECONDS

    def commit(self, batch_id):
        loader.commit_batch(self.conn, batch_id)

    @invariant()
    def rows_land_at_most_once(self):
        assert self.conn.execute("SELECT COUNT(*) FROM invoice").fetchone()[0] <= 1

    @invariant()
    def a_done_batch_has_its_rows(self):
        state = self.conn.execute("SELECT state FROM batch_control").fetchone()[0]
        landed = self.conn.execute("SELECT COUNT(*) FROM invoice").fetchone()[0]
        assert state != "done" or landed >= 1

    def teardown(self):
        self.conn.close()


class AtomicWorkers(Workers):
    def commit(self, batch_id):
        unsafe_loaders.atomic_commit(self.conn, batch_id)


class NaiveWorkers(Workers):
    """Finishing takes two separate steps, so a crash can fall between them."""

    def __init__(self):
        super().__init__()
        self.written = {}

    def commit(self, batch_id):
        unsafe_loaders.naive_write(self.conn, batch_id)
        self.written[batch_id] = True

    @precondition(lambda self: self.written)
    @rule()
    def mark(self):
        for batch_id in self.written:
            unsafe_loaders.naive_mark(self.conn, batch_id)
        self.written = {}


def test_no_schedule_breaks_the_guarded_loader():
    run_state_machine_as_test(Workers, settings=SETTINGS)


@pytest.mark.parametrize("broken", [AtomicWorkers, NaiveWorkers])
def test_random_schedules_find_the_broken_loaders(broken):
    """A fixed seed and many tries, because luck alone misses these bugs quite often."""
    patient = settings(SETTINGS, max_examples=5000, derandomize=True)
    with pytest.raises(AssertionError):
        run_state_machine_as_test(broken, settings=patient)
