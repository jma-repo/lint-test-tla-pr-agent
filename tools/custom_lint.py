"""Project lint rules. Each one is a review comment nobody has to write twice.

Usage: python tools/custom_lint.py [path ...]
"""

import ast
import re
import sys
from pathlib import Path

WRITES_INVOICE = re.compile(
    r"\b(insert\s+(or\s+\w+\s+)?into|update|delete\s+from)\s+invoice\b", re.I
)
LOADER = "loader.py"


def check_source(source: str, filename: str) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "float":
            found.append(
                (node.lineno, "CONV001 float() loses cents. Use Decimal, then store integer cents.")
            )
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if WRITES_INVOICE.search(node.value) and Path(filename).name != LOADER:
                found.append(
                    (node.lineno, "CONV002 only loader.py writes to invoice. Use commit_batch().")
                )
    return [f"{filename}:{line}: {message}" for line, message in sorted(found)]


def main(paths: list[str]) -> int:
    files = [file for path in paths for file in sorted(Path(path).rglob("*.py"))]
    problems = [p for file in files for p in check_source(file.read_text("utf-8"), str(file))]
    print("\n".join(problems) or f"{len(files)} files clean")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["src"]))
