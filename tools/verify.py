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
from functools import partial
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
    ("model", "code follows the model", [PY, "tools/conformance.py"]),
]
PROTECTED = (
    ".claude/",
    ".github/",
    ".sqlfluff",
    "CLAUDE.md",
    "data/control_accounts.csv",
    "data/control_totals.csv",
    "pyproject.toml",
    "requirements-dev.txt",
    "spec/",
    "sql/reconcile.sql",
    "sql/reconcile_accounts.sql",
    "src/conversion/pipeline.py",
    "tests/",
    "tools/",
)


def run_command(layer: str, name: str, command: list[str]) -> dict:
    env = os.environ | {"PYTHONPATH": "src"}
    done = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    output = (done.stdout + done.stderr).strip()
    return {"layer": layer, "name": name, "ok": done.returncode == 0, "output": output}


def run_model(name: str) -> dict:
    """The broken designs must be caught. If they are not, the model has gone blind."""
    rule = tla.MODELS[name][1]
    try:
        result = tla.check(name)
        ok, output = result.broken == rule, result.summary()
    except (OSError, RuntimeError) as error:
        ok, output = False, f"{error}\nTLC needs Java 11 or newer and one download."
    goal = f"must break {rule}" if rule else "must hold"
    return {"layer": "model", "name": f"{name} {goal}", "ok": ok, "output": output}


def protected_changes(base: str) -> list[str]:
    done = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if done.returncode != 0:
        sys.exit(f"Cannot compare with {base}. Try: git fetch origin\n{done.stderr.strip()}")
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
    jobs = [partial(run_command, *command) for command in COMMANDS]
    jobs += [partial(run_model, name) for name in tla.MODELS]
    for job in jobs:
        check = job()
        checks.append(check)
        print(f"{'ok  ' if check['ok'] else 'FAIL'} {check['layer']:5} {check['name']}", flush=True)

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
