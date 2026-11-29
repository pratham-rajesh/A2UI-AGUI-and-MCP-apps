"""Run every codelab's offline tests and report passed, failed and skipped separately.

    python run_tests.py              # everything
    python run_tests.py 01_a2ui      # one part (substring match on the folder path)

Each test folder runs in its own pytest process, so files named test_codelab.py in
different folders do not collide. A skipped test is reported as a skip, never a pass.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
SKIP_DIRS = {".venv", "node_modules", "site", "runs", "__pycache__", ".git"}


def test_dirs(filter_text: str | None) -> list[Path]:
    dirs = {p.parent for p in ROOT.rglob("test_*.py") if not SKIP_DIRS & set(p.relative_to(ROOT).parts)}
    found = sorted(dirs)
    if filter_text:
        found = [d for d in found if filter_text in d.relative_to(ROOT).as_posix()]
    return found


def count(pattern: str, text: str) -> int:
    m = re.search(rf"(\d+) {pattern}", text)
    return int(m.group(1)) if m else 0


def main() -> int:
    totals = {"passed": 0, "failed": 0, "skipped": 0, "error": 0}
    failed_dirs: list[str] = []
    for d in test_dirs(sys.argv[1] if len(sys.argv) > 1 else None):
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-rs", "--no-header", "-p", "no:cacheprovider"],
            cwd=d, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        out = proc.stdout + proc.stderr
        row = {k: count(k, out) for k in totals}
        for k in totals:
            totals[k] += row[k]
        rel = d.relative_to(ROOT).as_posix()
        status = "ok" if proc.returncode == 0 else "FAIL"
        print(f"[{status:4}] {rel}: {row['passed']} passed, {row['failed']} failed, {row['skipped']} skipped")
        for line in out.splitlines():
            if line.startswith("SKIPPED"):
                print(f"         {line}")
        if proc.returncode != 0:
            failed_dirs.append(rel)
            print(out[-1500:])
    print(f"\nTOTAL: {totals['passed']} passed, {totals['failed'] + totals['error']} failed, {totals['skipped']} skipped")
    if failed_dirs:
        print("failing folders:", ", ".join(failed_dirs))
    return 1 if failed_dirs else 0


if __name__ == "__main__":
    sys.exit(main())
