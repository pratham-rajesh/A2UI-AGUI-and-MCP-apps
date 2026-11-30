"""Where a codelab's saved run evidence goes: runs/<part>/<mode>/.

Each demo writes its rendered page and screenshots here. ``capture_runs.py`` adds
stdout.txt and tests.txt by running the demo and the tests. Every file records a
real execution; the label says whether the model was scripted or live.
"""

from __future__ import annotations

import sys
from pathlib import Path

from . import llm
from .shot import snap

ROOT = Path(__file__).resolve().parents[1]

# Every demo imports this module. Piped output on Windows defaults to a legacy code page that
# cannot print some characters the pages show, so demos always write UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class Evidence:
    def __init__(self, part: str, mode: str):
        self.dir = ROOT / "runs" / part / mode
        self.dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def label() -> str:
        return "live model" if llm.live_enabled() else "scripted/offline model"

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def shot(self, page: object | None, name: str) -> str:
        ok = snap(page, self.dir / name)
        return f"saved runs/{self.dir.relative_to(ROOT / 'runs').as_posix()}/{name}" if ok else f"SKIPPED screenshot {name} (no browser)"
