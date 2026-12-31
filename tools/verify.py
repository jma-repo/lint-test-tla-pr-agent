"""Accept or refuse a change, and leave evidence. Used by people, agents and CI alike.

Usage: python tools/verify.py [--base origin/main]

Verdicts
    PASS         every layer is green
    NEEDS_HUMAN  every layer is green, but the change touches the checks themselves
    FAIL         at least one layer is red (exit code 1)
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import tla  # noqa: E402

PY = sys.executable
COMMANDS = [
    ("lint", "ruff", [PY, "-m", "ruff", "check", "."]),
    ("lint", "ruff format", [PY, "-m", "ruff", "format", "--check", "."]),
    ("lint", "project rules", [PY, "tools/custom_lint.py", "src"]),
    ("lint", "sqlfluff", [PY, "-m", "sqlfluff", "lint", "sql"]),
    ("test", "pytest", [PY, "-m", "pytest", "-q"]),
    ("data", "reconciliation", [PY, "-m", "conversion"]),
]
MODELS = [("naive", "duplicates"), ("atomic", "duplicates"), ("guarded", "safe")]
PROTECTED = (
    ".claude/",
    ".github/",
    ".sqlfluff",
    "AGENTS.md",
    "data/control_totals.csv",
    "pyproject.toml",
    "requirements-dev.txt",
    "spec/",
    "sql/reconcile.sql",
    "src/conversion/pipeline.py",
    "tests/",
    "tools/",
)


def run_command(layer: str, name: str, command: list[str]) -> dict:
    env = os.environ | {"PYTHONPATH": "src"}
    done = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    output = (done.stdout + done.stderr).strip()
    return {"layer": layer, "name": name, "ok": done.returncode == 0, "output": output}


def run_model(mode: str, expected: str) -> dict:
    """The broken modes must be caught. If they are not, the model has gone blind."""
    try:
        actual, output = tla.check(mode)
    except (OSError, RuntimeError) as error:
        actual, output = "error", f"{error}\nTLC needs Java 11 or newer and one download."
    detail = output if actual == "error" else tla.summary(output)
    return {
        "layer": "tla",
        "name": f"{mode} must be {expected}",
        "ok": actual == expected,
        "output": f"{actual}: {detail}",
    }


def protected_changes(base: str) -> list[str]:
    done = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [path for path in done.stdout.splitlines() if path.startswith(PROTECTED)]


def decide(checks: list[dict], touched: list[str]) -> str:
    if not all(check["ok"] for check in checks):
        return "FAIL"
    return "NEEDS_HUMAN" if touched else "PASS"


def report(verdict: str, checks: list[dict], touched: list[str]) -> str:
    lines = [f"# Verdict: {verdict}", "", "| Layer | Check | Result |", "|---|---|---|"]
    lines += [f"| {c['layer']} | {c['name']} | {'ok' if c['ok'] else 'FAIL'} |" for c in checks]
    if touched:
        lines += ["", "## A person must review these: they decide what counts as correct", ""]
        lines += [f"- `{path}`" for path in touched]
    lines += ["", "## Evidence"]
    for check in checks:
        tail = "\n".join(check["output"].splitlines()[-40:])
        lines += ["", f"### {check['name']}", "", "```text", tail, "```"]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="git ref the change is compared with")
    args = parser.parse_args()

    touched = protected_changes(args.base) if args.base else []
    checks = []
    for layer, name, command in COMMANDS:
        checks.append(run_command(layer, name, command))
        print(f"{'ok  ' if checks[-1]['ok'] else 'FAIL'} {layer:5} {name}", flush=True)
    for mode, expected in MODELS:
        checks.append(run_model(mode, expected))
        print(f"{'ok  ' if checks[-1]['ok'] else 'FAIL'} tla   {checks[-1]['name']}", flush=True)

    verdict = decide(checks, touched)
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "report.md").write_text(report(verdict, checks, touched), encoding="utf-8")
    result = {"verdict": verdict, "protected": touched, "checks": checks}
    (evidence / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"\n{verdict}  (evidence/report.md)")
    return verdict == "FAIL"


if __name__ == "__main__":
    sys.exit(main())
