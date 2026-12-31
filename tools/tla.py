"""Run the TLC model checker.

Usage: python tools/tla.py            check every model
       python tools/tla.py naive      check one, and show how it breaks step by step
"""

import hashlib
import re
import subprocess
import sys
import tempfile
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT / ".cache/tla2tools-1.7.4.jar"
URL = "https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar"
SHA256 = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"

# model name -> (specification, rule that TLC must find broken, or None if it must hold)
MODELS = {
    "naive": ("BatchLoad", "NoDuplicates"),
    "atomic": ("BatchLoad", "NoDuplicates"),
    "guarded": ("BatchLoad", None),
    "sync_naive": ("WatermarkSync", "NothingSkipped"),
    "sync_lookback_1": ("WatermarkSync", "NothingSkipped"),
    "sync_lookback_2": ("WatermarkSync", None),
    "sync_safe": ("WatermarkSync", None),
}


@dataclass(frozen=True)
class Step:
    action: str
    state: dict[str, str]


@dataclass(frozen=True)
class Result:
    broken: str | None
    states: int
    trace: list[Step]
    output: str

    def summary(self) -> str:
        if self.broken:
            schedule = " -> ".join(step.action for step in self.trace[1:])
            return f"{self.broken} broken by {schedule}"
        return f"holds in all {self.states} states"


def ensure_jar() -> Path:
    if not JAR.exists():
        with urllib.request.urlopen(URL, timeout=120) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != SHA256:
            raise RuntimeError("tla2tools.jar does not match the pinned checksum")
        JAR.parent.mkdir(exist_ok=True)
        JAR.write_bytes(content)
    return JAR


def run_tlc(spec: str, config: str, *extra: str) -> tuple[int, str]:
    """Bounded models have a natural end, so reaching it is not reported as a deadlock."""
    with tempfile.TemporaryDirectory() as scratch:
        done = subprocess.run(
            ["java", "-cp", str(ensure_jar()), "tlc2.TLC", "-workers", "1", "-deadlock"]
            + ["-metadir", scratch, "-config", f"cfg/{config}.cfg", *extra, f"{spec}.tla"],
            cwd=ROOT / "spec",
            capture_output=True,
            text=True,
        )
    return done.returncode, done.stdout + done.stderr


def parse_state(text: str) -> dict[str, str]:
    r"""'/\ clock = 0\n/\ synced = {}' -> {'clock': '0', 'synced': '{}'}"""
    return dict(re.findall(r"^/\\ (\w+) = (.*)$", text, re.M))


def check(name: str) -> Result:
    code, output = run_tlc(MODELS[name][0], name)
    broken = re.search(r"Invariant (\w+) is violated", output)
    states = re.search(r"(\d+) distinct states found", output)
    if states is None or (code != 0 and broken is None):
        raise RuntimeError(f"TLC could not check {name}:\n{output}")
    trace = [
        Step(action, parse_state(body))
        for action, body in re.findall(
            r"^State \d+: <(\w+)[^\n]*>\n((?:/\\[^\n]*\n)+)", output, re.M
        )
    ]
    return Result(broken.group(1) if broken else None, int(states.group(1)), trace, output)


def explain(result: Result) -> str:
    """The trace as a list of steps, showing only what each step changed."""
    lines = []
    before: dict[str, str] = {}
    for number, step in enumerate(result.trace):
        lines.append(f"{number}. {step.action}")
        lines += [f"     {k} = {v}" for k, v in step.state.items() if before.get(k) != v]
        before = step.state
    return "\n".join(lines)


def main(names: list[str]) -> int:
    surprises = 0
    for name in names or MODELS:
        result = check(name)
        if names:
            print(explain(result))
        expected = result.broken == MODELS[name][1]
        surprises += not expected
        print(f"{name}: {result.summary()}{'' if expected else '   <-- NOT EXPECTED'}")
    return bool(surprises)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
