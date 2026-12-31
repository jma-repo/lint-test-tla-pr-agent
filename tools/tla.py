"""Run TLC on spec/BatchLoad.tla. Usage: python tools/tla.py naive|atomic|guarded"""

import hashlib
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAR = ROOT / ".cache/tla2tools-1.7.4.jar"
URL = "https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar"
SHA256 = "936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"


def ensure_jar() -> Path:
    if not JAR.exists():
        with urllib.request.urlopen(URL, timeout=120) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != SHA256:
            raise RuntimeError("tla2tools.jar does not match the pinned checksum")
        JAR.parent.mkdir(exist_ok=True)
        JAR.write_bytes(content)
    return JAR


def check(mode: str) -> tuple[str, str]:
    """Return ("safe" | "duplicates" | "error", TLC output)."""
    with tempfile.TemporaryDirectory() as scratch:
        done = subprocess.run(
            ["java", "-cp", str(ensure_jar()), "tlc2.TLC", "-workers", "1", "-metadir", scratch]
            + ["-config", f"{mode}.cfg", "BatchLoad.tla"],
            cwd=ROOT / "spec",
            capture_output=True,
            text=True,
        )
    output = done.stdout
    if done.returncode == 0 and "No error has been found" in output:
        return "safe", output
    if "Invariant NoDuplicates is violated" in output:
        return "duplicates", output
    return "error", output + done.stderr


def summary(output: str) -> str:
    """One line: the schedule that breaks, or how many states were covered."""
    steps = re.findall(r"^State \d+: <(\w+)", output, re.M)
    if steps:
        return " -> ".join(step for step in steps if step != "Initial")
    states = re.search(r"(\d+) distinct states found", output)
    return f"{states.group(1)} distinct states, none of them bad" if states else "no summary"


if __name__ == "__main__":
    verdict, text = check(sys.argv[1])
    print(text)
    print(f"{sys.argv[1]}: {verdict}. {summary(text)}")
    sys.exit(verdict != "safe")
