"""Project lint rules. Each one is a review comment nobody has to write twice.

Usage: python tools/custom_lint.py [path ...]
Why each rule exists: docs/lint-rules.md
"""

import ast
import re
import sys
from collections.abc import Iterator
from pathlib import Path

WRITES_INVOICE = re.compile(
    r"\b(insert\s+(or\s+\w+\s+)?into|update|delete\s+from)\s+invoice\b", re.I
)
HIDES_DUPLICATES = re.compile(r"\binsert\s+or\s+(ignore|replace)\b", re.I)
CLOCK_CALLS = {"now", "today", "utcnow", "time"}
CLOCK_OWNERS = {"date", "datetime", "time"}

RULES = {
    "CONV001": "float() can lose a cent. Use Decimal, then store integer cents.",
    "CONV002": "Only loader.py writes to invoice. Use commit_batch().",
    "CONV003": "This hides a failed row. Record it in rejected_invoice, or let it raise.",
    "CONV004": "Reading the clock here makes a rerun differ. Take now as an argument.",
    "CONV005": "INSERT OR IGNORE/REPLACE hides duplicates. Name the key: ON CONFLICT (key).",
}


def violations(node: ast.AST, filename: str) -> Iterator[str]:
    """Yield the code of every rule this one syntax node breaks."""
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "float":
            yield "CONV001"
        if isinstance(node.func, ast.Attribute) and node.func.attr in CLOCK_CALLS:
            owner = node.func.value
            if getattr(owner, "id", getattr(owner, "attr", "")) in CLOCK_OWNERS:
                yield "CONV004"
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if WRITES_INVOICE.search(node.value) and Path(filename).name != "loader.py":
            yield "CONV002"
        if HIDES_DUPLICATES.search(node.value):
            yield "CONV005"
    if isinstance(node, ast.ExceptHandler):
        if all(isinstance(step, ast.Pass | ast.Continue) for step in node.body):
            yield "CONV003"


def check_source(source: str, filename: str) -> list[str]:
    found = [
        (node.lineno, code)
        for node in ast.walk(ast.parse(source))
        for code in violations(node, filename)
    ]
    return [f"{filename}:{line}: {code} {RULES[code]}" for line, code in sorted(found)]


def main(paths: list[str]) -> int:
    files = [file for path in paths for file in sorted(Path(path).rglob("*.py"))]
    problems = [p for file in files for p in check_source(file.read_text("utf-8"), str(file))]
    print("\n".join(problems) or f"{len(files)} files clean")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["src"]))
