"""Apply one of the practice bugs to a throwaway copy and see which layer catches it.

Usage: python tools/try_bug.py 1|2|3|4      Your own files are never touched.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = shutil.ignore_patterns(".git", ".venv", "evidence", "__pycache__", ".*_cache", ".hypothesis")


def git(copy: Path, *args: str) -> None:
    identity = ["-c", "user.name=practice", "-c", "user.email=practice@example.com"]
    subprocess.run(["git", *identity, *args], cwd=copy, check=True, capture_output=True)


def try_bug(number: str) -> dict:
    patch = next((ROOT / "bugs").glob(f"{number}-*.patch"))
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / "repo"
        shutil.copytree(ROOT, copy, ignore=SKIP)
        git(copy, "init", "-q")
        git(copy, "add", "-A")
        git(copy, "commit", "-qm", "before")
        git(copy, "apply", str(patch))
        git(copy, "commit", "-qam", "bug")
        subprocess.run([sys.executable, "tools/verify.py", "--base", "HEAD~1"], cwd=copy)
        return json.loads((copy / "evidence/result.json").read_text("utf-8"))


if __name__ == "__main__":
    result = try_bug(sys.argv[1])
    for check in result["checks"]:
        if not check["ok"]:
            print(f"\n--- {check['name']}\n" + "\n".join(check["output"].splitlines()[-25:]))
    for path in result["protected"]:
        print(f"needs a person: {path}")
