"""Fail if a fresh benchmark run changes the detection counts in the committed RESULTS.md.

Timings vary between machines, so only the 'detected' and 'false alarms' columns are compared.
    python -m benchmarks.check_counts
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPORT = Path(__file__).resolve().parent / "RESULTS.md"
ROW = re.compile(r"^\| ([^|]+?) \| (\d+/\d+) \|.*?\| (\d+/\d+) \|", re.M)


def counts(text: str) -> list[tuple[str, str, str]]:
    return ROW.findall(text)


def main() -> int:
    committed = subprocess.run(
        ["git", "show", "HEAD:benchmarks/RESULTS.md"], capture_output=True, text=True, check=True
    ).stdout
    fresh = REPORT.read_text(encoding="utf-8")
    if counts(fresh) != counts(committed):
        print("benchmark counts changed")
        print("committed:", counts(committed))
        print("fresh:    ", counts(fresh))
        return 1
    print("benchmark counts unchanged:", counts(fresh))
    return 0


if __name__ == "__main__":
    sys.exit(main())
