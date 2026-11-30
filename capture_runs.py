"""Run each codelab's demo and tests and save the real output under runs/<part>/<mode>/.

    python capture_runs.py 01_a2ui        # one part
    python capture_runs.py                # every codelab that has a demo.py

Writes stdout.txt (the demo) and tests.txt (pytest, or node --test for JavaScript codelabs). Demos also write their own page and
screenshots. The first line of stdout.txt says whether the model was scripted or live.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def run(command: list[str], folder: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHON": sys.executable, "OPENUI_TELEMETRY_DISABLED": "1"}
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


def main() -> int:
    flt = sys.argv[1] if len(sys.argv) > 1 else ""
    code = 0
    for demo in sorted([*ROOT.glob("0*_*/*/demo.py"), *ROOT.glob("0*_*/*/demo.mjs")]):
        folder = demo.parent
        part, mode = folder.parent.name, folder.name
        if flt not in f"{part}/{mode}":
            continue
        out = ROOT / "runs" / part / mode
        out.mkdir(parents=True, exist_ok=True)
        javascript = demo.suffix == ".mjs"
        demo_run = run(["node" if javascript else sys.executable, demo.name], folder)
        (out / "stdout.txt").write_text(demo_run.stdout + demo_run.stderr, encoding="utf-8")
        tests = ["node", "--test"] if javascript else [sys.executable, "-m", "pytest", "-q", "-rs", "--no-header", "-p", "no:cacheprovider"]
        test_run = run(tests, folder)
        (out / "tests.txt").write_text(test_run.stdout + test_run.stderr, encoding="utf-8")
        status = "ok" if demo_run.returncode == 0 and test_run.returncode == 0 else "FAIL"
        print(f"[{status}] {part}/{mode}: demo exit {demo_run.returncode}, tests exit {test_run.returncode}")
        code |= demo_run.returncode | test_run.returncode
    return 1 if code else 0


if __name__ == "__main__":
    sys.exit(main())
