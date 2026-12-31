"""Does the Python behave like the TLA+ model? TLC never reads the Python, so ask here.

TLC writes down every state of a small model and every step between them. This script
walks each step on the real code, in a fresh database, and compares the two afterwards.

Usage: python tools/conformance.py
"""

import re
import sqlite3
import sys
import tempfile
from collections import defaultdict, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from conversion import loader, sync  # noqa: E402
from conversion.pipeline import connect, stage  # noqa: E402
from tools.tla import parse_state, run_tlc  # noqa: E402

State = dict[str, str]
Edge = tuple[State, str, State]


def function(text: str) -> dict[str, str]:
    """'[w1 |-> "idle", w2 |-> "working"]' -> {'w1': 'idle', 'w2': 'working'}"""
    return {key: value.strip('"') for key, value in re.findall(r"(\w+) \|-> ([^,\]]+)", text)}


def changed(before: State, after: State, variable: str) -> str:
    """The one worker or change that this step moved."""
    old, new = function(before[variable]), function(after[variable])
    return next(key for key in old if old[key] != new[key])


class LoaderDriver:
    """Plays BatchLoad.tla steps on conversion.loader."""

    spec, config = "BatchLoad", "guarded_conformance"

    def __init__(self) -> None:
        self.db: sqlite3.Connection = connect()
        self.now = 0
        self.holding: dict[str, str] = {}
        row = {
            "batch_id": "b1",
            "legacy_id": "1",
            "account_no": "00012345",
            "invoice_date": "01/15/2026",
            "amount": "10.00",
            "status_code": "P",
        }
        stage(self.db, [row], [{"batch_id": "b1", "row_count": "1", "amount_total": "10"}], [])

    def play(self, action: str, before: State, after: State) -> None:
        worker = changed(before, after, "pc")
        if action == "Claim":
            self.now += loader.LEASE_SECONDS
            self.holding[worker] = loader.claim(self.db, worker, self.now)
        elif action == "GuardedCommit":
            loader.commit_batch(self.db, self.holding.pop(worker))
        elif action == "Crash":
            del self.holding[worker]
        else:
            raise ValueError(f"the model has a step this driver does not know: {action}")

    def differences(self, model: State) -> list[str]:
        status = self.db.execute("SELECT state FROM batch_control").fetchone()[0]
        copies = self.db.execute("SELECT COUNT(*) FROM invoice").fetchone()[0]
        expected = (function(model["status"])["b1"], int(function(model["copies"])["b1"]))
        if (status, copies) == expected:
            return []
        return [f"model says {expected}, the database says {(status, copies)}"]


class SyncDriver:
    """Plays WatermarkSync.tla steps on conversion.sync."""

    spec, config = "WatermarkSync", "sync_conformance"

    def __init__(self) -> None:
        self.db: sqlite3.Connection = connect()
        self.now = 0
        sync.create_tables(self.db)

    def play(self, action: str, before: State, after: State) -> None:
        if action == "Tick":
            self.now += 1
        elif action == "Begin":
            sync.begin_change(self.db, changed(before, after, "state"), self.now)
        elif action == "Commit":
            sync.commit_change(self.db, changed(before, after, "state"))
        elif action == "Pull":
            sync.pull(self.db, self.now)
        else:
            raise ValueError(f"the model has a step this driver does not know: {action}")

    def differences(self, model: State) -> list[str]:
        expected = (set(re.findall(r'"(\w+)"', model["synced"])), int(model["watermark"]))
        actual = (sync.synced(self.db), sync.watermark(self.db))
        return [] if actual == expected else [f"model says {expected}, the code says {actual}"]


def state_graph(spec: str, config: str) -> tuple[dict[str, State], str, list[tuple[str, str, str]]]:
    """Every reachable state, the first one, and every step between two different states."""
    with tempfile.TemporaryDirectory() as scratch:
        dot = Path(scratch) / "graph.dot"
        code, output = run_tlc(spec, config, "-dump", "dot,actionlabels", str(dot))
        if code != 0:
            raise RuntimeError(f"TLC could not explore {config}:\n{output}")
        text = dot.read_text(encoding="utf-8")
    nodes = {
        node: parse_state(label.replace("\\\\", "\\").replace('\\"', '"').replace("\\n", "\n"))
        for node, label in re.findall(
            r'^(-?\d+) \[label="(.*?)"(?:,style = filled)?\];?$', text, re.M
        )
    }
    first = re.search(r"^(-?\d+) \[label=.*style = filled\]", text, re.M).group(1)
    edges = re.findall(r'^(-?\d+) -> (-?\d+) \[label="(\w+)"', text, re.M)
    return nodes, first, [(a, action, b) for a, b, action in edges if a != b]


def shortest_paths(first: str, edges: list[tuple[str, str, str]]) -> dict[str, list]:
    leaving = defaultdict(list)
    for edge in edges:
        leaving[edge[0]].append(edge)
    paths = {first: []}
    queue = deque([first])
    while queue:
        node = queue.popleft()
        for edge in leaving[node]:
            if edge[2] not in paths:
                paths[edge[2]] = [*paths[node], edge]
                queue.append(edge[2])
    return paths


def check(driver_class) -> tuple[int, int, str | None]:
    """Return (states, steps, first disagreement or None)."""
    nodes, first, edges = state_graph(driver_class.spec, driver_class.config)
    paths = shortest_paths(first, edges)
    for edge in edges:
        driver = driver_class()
        walked = []
        for start, action, end in [*paths[edge[0]], edge]:
            driver.play(action, nodes[start], nodes[end])
            walked.append(action)
            if problems := driver.differences(nodes[end]):
                return len(nodes), len(edges), f"after {' -> '.join(walked)}: {problems[0]}"
    return len(nodes), len(edges), None


def main() -> int:
    failed = False
    for driver_class in (LoaderDriver, SyncDriver):
        states, steps, problem = check(driver_class)
        failed |= problem is not None
        verdict = problem or f"code and model agree on all {steps} steps between {states} states"
        print(f"{driver_class.spec}: {verdict}")
    return failed


if __name__ == "__main__":
    sys.exit(main())
