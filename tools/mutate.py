"""Test the tests: break the code in small ways and see if anything turns red.

A mutant that no test notices is a survivor: a line that could be wrong today
without anybody finding out. Your own files are never touched.

Usage: python tools/mutate.py [file ...]
"""

import ast
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ["transform.py", "loader.py", "sync.py"]
SKIP = shutil.ignore_patterns(".git", ".venv", ".cache", "evidence", "__pycache__", ".hypothesis")

# Survivors a person looked at and accepted, with the reason.
ACCEPTED = {
    "loader.py 60 -> 61": "the lease length is a choice, one second more is not a bug",
    "sync.py 1 -> 2": "reads one tick again, and copying a change twice is harmless",
}

SWAPS = {
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.And: ast.Or,
    ast.Or: ast.And,
    ast.Add: ast.Sub,
    ast.Sub: ast.Add,
    ast.Mult: ast.Add,
}
SQL = re.compile(r"\b(SELECT|INSERT|UPDATE)\b")
SQL_EDITS = [
    (r" AND [^)]+(?=\)|$)", ""),
    (r"<=", "<"),
    (r"(?<!<)> \?", ">= ?"),
    (r"\bMIN\(", "MAX("),
    (r"\bMAX\(", "MIN("),
    (r"'claimed'", "'pending'"),
]


def edits(node: ast.AST) -> Iterator[tuple[str, dict]]:
    """Yield (description, new attribute values) for every way to break this node."""
    if isinstance(node, ast.Compare) and type(node.ops[0]) in SWAPS:
        new = SWAPS[type(node.ops[0])]
        yield f"{type(node.ops[0]).__name__} -> {new.__name__}", {"ops": [new(), *node.ops[1:]]}
    if isinstance(node, ast.BoolOp | ast.BinOp) and type(node.op) in SWAPS:
        new = SWAPS[type(node.op)]
        yield f"{type(node.op).__name__} -> {new.__name__}", {"op": new()}
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        yield "drop the minus sign", {"op": ast.UAdd()}
    if isinstance(node, ast.IfExp):
        yield "swap the two branches", {"body": node.orelse, "orelse": node.body}
    if isinstance(node, ast.Constant) and type(node.value) is int:
        yield f"{node.value} -> {node.value + 1}", {"value": node.value + 1}
    if isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL.search(node.value):
        for pattern, replacement in SQL_EDITS:
            for match in re.finditer(pattern, node.value, re.M):
                text = node.value[: match.start()] + replacement + node.value[match.end() :]
                yield f"SQL {match.group().strip()!r} -> {replacement!r}", {"value": text}


def mutants(source: str) -> Iterator[tuple[int, str, str]]:
    """Yield (line, description, mutated source), one small change at a time."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        for description, changes in list(edits(node)):
            saved = {name: getattr(node, name) for name in changes}
            for name, value in changes.items():
                setattr(node, name, value)
            yield node.lineno, description, ast.unparse(tree)
            for name, value in saved.items():
                setattr(node, name, value)


def tests_pass(copy: Path) -> bool:
    """Without the random schedules: they are slow, and a survivor should not hang on luck."""
    command = [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider"]
    command += ["--ignore", "tests/test_schedules.py"]
    try:
        return subprocess.run(command, cwd=copy, capture_output=True, timeout=60).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def main(names: list[str]) -> int:
    counts = Counter()
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / "repo"
        shutil.copytree(ROOT, copy, ignore=SKIP)
        if not tests_pass(copy):
            print("The tests are red before any change. Fix that first.")
            return 1
        for name in names or TARGETS:
            target = copy / "src/conversion" / name
            original = target.read_text(encoding="utf-8")
            for line, description, source in mutants(original):
                target.write_text(source, encoding="utf-8")
                verdict = "caught"
                if tests_pass(copy):
                    verdict = "accepted" if f"{name} {description}" in ACCEPTED else "SURVIVED"
                counts[verdict] += 1
                print(f"{verdict:8} {name}:{line} {description}", flush=True)
            target.write_text(original, encoding="utf-8")
    print("\n" + ", ".join(f"{count} {verdict}" for verdict, count in counts.items()))
    return counts["SURVIVED"] > 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
