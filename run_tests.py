"""Run every codelab's offline tests and report passed, failed and skipped separately.

    python run_tests.py              # everything
    python run_tests.py 01_a2ui      # one part (substring match on the folder path)

Python folders (test_*.py) run with pytest and JavaScript folders (*.test.mjs) with node --test.
Each test folder runs in its own pytest process, so files named test_codelab.py in
different folders do not collide. A skipped test is reported as a skip, never a pass.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
SKIP_DIRS = {".venv", "node_modules", "site", "runs", "__pycache__", ".git"}


def test_dirs(filter_text: str | None, pattern: str) -> list[Path]:
    dirs = {p.parent for p in ROOT.rglob(pattern) if not SKIP_DIRS & set(p.relative_to(ROOT).parts)}
    found = sorted(dirs)
    if filter_text:
        found = [d for d in found if filter_text in d.relative_to(ROOT).as_posix()]
    return found


def count(pattern: str, text: str) -> int:
    m = re.search(rf"(\d+) {pattern}", text)
    return int(m.group(1)) if m else 0


def node_env() -> dict[str, str]:
    """JavaScript tests that call Python use the same interpreter as this script."""
    return {**os.environ, "PYTHON": sys.executable, "OPENUI_TELEMETRY_DISABLED": "1"}


def run_pytest(folder: Path) -> tuple[int, str, dict[str, int], list[str]]:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-rs", "--no-header", "-p", "no:cacheprovider"],
        cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    out = proc.stdout + proc.stderr
    row = {"passed": count("passed", out), "failed": count("failed", out) + count("error", out), "skipped": count("skipped", out)}
    return proc.returncode, out, row, [line for line in out.splitlines() if line.startswith("SKIPPED")]


def run_node(folder: Path) -> tuple[int, str, dict[str, int], list[str]]:
    proc = subprocess.run(
        ["node", "--test", "--test-reporter=tap"],
        cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", env=node_env(),
    )
    out = proc.stdout + proc.stderr

    def total(name: str) -> int:
        m = re.search(rf"^# {name} (\d+)", out, re.M)
        return int(m.group(1)) if m else 0

    row = {"passed": total("pass"), "failed": total("fail") + total("cancelled"), "skipped": total("skipped")}
    return proc.returncode, out, row, ["SKIPPED " + line.strip() for line in out.splitlines() if "# SKIP" in line]


def main() -> int:
    flt = sys.argv[1] if len(sys.argv) > 1 else None
    jobs = [(d, run_pytest) for d in test_dirs(flt, "test_*.py")] + [(d, run_node) for d in test_dirs(flt, "*.test.mjs")]
    totals = {"passed": 0, "failed": 0, "skipped": 0}
    failed_dirs: list[str] = []
    for d, run in sorted(jobs, key=lambda job: job[0]):
        code, out, row, skips = run(d)
        for k in totals:
            totals[k] += row[k]
        rel = d.relative_to(ROOT).as_posix()
        status = "ok" if code == 0 else "FAIL"
        print(f"[{status:4}] {rel}: {row['passed']} passed, {row['failed']} failed, {row['skipped']} skipped")
        for line in skips:
            print(f"         {line}")
        if code != 0:
            failed_dirs.append(rel)
            print(out[-1500:])
    print()
    print(f"TOTAL: {totals['passed']} passed, {totals['failed']} failed, {totals['skipped']} skipped")
    if failed_dirs:
        print("failing folders:", ", ".join(failed_dirs))
    return 1 if failed_dirs else 0


if __name__ == "__main__":
    sys.exit(main())
